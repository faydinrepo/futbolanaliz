"""Log real İddaa prices next to the model forecast for upcoming league matches.

Every run writes one new file under data/odds_log/ and never edits an older one,
so the files show what was known before kickoff. Prices are stored even when the
fixture cannot be matched or the model refuses a forecast; the reason is stored
with them. The test these records feed is fixed in PRE_REGISTRATION_IDDAA_BLEND.md.
This script does not change any forecast, bulletin or dashboard.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dynamic_team_ratings import _clean_tokens, normalize_text, team_key
from fetch_footballdata_historical import _norm_key
from fetch_thesportsdb_scores import MAX_DATE_SHIFT_DAYS
from live_odds_scraper import (ISTANBUL, fetch_iddaa_competitions, fetch_iddaa_event_detail,
                               fetch_iddaa_events, parse_iddaa_markets, source_fixture)
from market_odds import devig_probabilities, validate_odds

LOG_DIR = ROOT / "data/odds_log"
# Task Scheduler starts without this setting; the updater's own children inherit it.
CHILD_ENV = {**os.environ, "PYTHONUTF8": "1"}
SOURCES = {
    "data/matches_curated.csv": ("Premier League", "Championship", "La Liga", "Bundesliga", "Serie A", "Ligue 1"),
    "data/tff_superlig/matches_verified.csv": ("Süper Lig",),
    "data/tff_1lig/matches_verified.csv": ("Türkiye 1. Lig",),
}
LEAGUES = {league for leagues in SOURCES.values() for league in leagues}
# Short names that share no word with the full local name. Leagues on winter break when
# this was written could not be checked against the live bulletin; `--status` lists misses.
CLUB_NAMES = {
    "barcelona": "FC Barcelona", "bayern munih": "FC Bayern München", "brest": "Stade Brestois 29",
    "lyon": "Olympique Lyonnais", "marsilya": "Olympique de Marseille", "paris fc": "Paris FC",
    "paris saint germain": "Paris Saint-Germain FC", "paris sg": "Paris Saint-Germain FC",
    "psg": "Paris Saint-Germain FC", "rennes": "Stade Rennais FC 1901",
}
FORECAST_FIELDS = ("model", "latest_result", "forecast_generated_at", "pending_prior_fixtures",
                   "expected_goals", "probabilities", "total_goals", "both_teams_score")


def load_fixtures(root: Path = ROOT) -> list[dict]:
    """Current-season fixtures without a score, from the same files the model uses."""
    fixtures = []
    for relative, leagues in SOURCES.items():
        with (root / relative).open(encoding="utf-8", newline="") as handle:
            fixtures.extend({"league": row["competition"], "date": row["date"], "home": row["home"], "away": row["away"]}
                            for row in csv.DictReader(handle)
                            if row["competition"] in leagues and row["season"] == "2026-27"
                            and not row["ft_home"] and row.get("quality_flag") != "postponed")
    return fixtures


def same_club(provider: str, local: str) -> bool:
    """Compare a short provider name ("Tottenham") with a full local one ("Tottenham Hotspur FC")."""
    known = CLUB_NAMES.get(normalize_text(provider).strip())
    if known:
        return team_key(known) == team_key(local)
    if _norm_key(provider) == _norm_key(local):
        return True
    prov_key = team_key(provider)
    if prov_key and prov_key == team_key(local):
        return True
    short, full = _clean_tokens(provider), _clean_tokens(local)
    return bool(short and full) and (short <= full or full <= short)


def match_fixture(event: dict, fixtures: list[dict]) -> dict | None:
    """Both clubs, the league and the date must point to a single fixture.

    Local dates can be provisional until broadcasters or TFF fix the round, so they may
    differ by the same three days the updater accepts.
    """
    day = date.fromisoformat(event["date"])
    found = [row for row in fixtures if row["league"] == event["league"]
             and abs((date.fromisoformat(row["date"]) - day).days) <= MAX_DATE_SHIFT_DAYS
             and same_club(event["home"], row["home"]) and same_club(event["away"], row["away"])]
    return found[0] if len(found) == 1 else None


def model_forecast(fixture: dict, record: dict | None = None) -> dict:
    """Ask the production command; its own freshness and kickoff checks stay in force."""
    command = [sys.executable, str(ROOT / "scripts/predict_goal.py"), "--league", fixture["league"],
               "--home", fixture["home"], "--away", fixture["away"], "--date", fixture["date"]]
    temp_path: Path | None = None
    try:
        if record is not None:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json", delete=False) as handle:
                temp_path = Path(handle.name)
                json.dump(record, handle, ensure_ascii=False)
            command.extend(["--kickoff-evidence", str(temp_path)])
        process = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                 cwd=ROOT, env=CHILD_ENV, timeout=300)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    if process.returncode:
        lines = process.stderr.strip().splitlines()
        return {"status": "unavailable", "reason": lines[-1] if lines else f"exit code {process.returncode}"}
    output = json.loads(process.stdout)
    return {"status": "ready", **{name: output[name] for name in FORECAST_FIELDS}}


def price_record(event: dict, detail: dict, captured: datetime) -> dict:
    """Validate one provider event under its own names and return the stored price record."""
    markets, _ = parse_iddaa_markets(detail.get("m", []))
    if "result" not in markets:
        raise ValueError("Provider event has no complete 1X2 market")
    record = {"league": event["league"], "home": event["home"], "away": event["away"], "date": event["date"],
              "kickoff": event["kickoff"], "captured_at": captured.isoformat(), "event_id": event["event_id"],
              "source_url": f"https://sportsbookv2.iddaa.com/sportsbook/event/{event['event_id']}",
              "source_fixture": event,
              "markets": {name: markets[name] for name in ("result", "total_goals_2_5", "both_teams_score")
                          if name in markets}}
    validate_odds(record, event["league"], event["home"], event["away"], date.fromisoformat(event["date"]),
                  kickoff=datetime.fromisoformat(event["kickoff"]), now=captured)
    record["result_margin"] = round(devig_probabilities(markets["result"])[1], 5)
    return record


def upcoming_events(events: list[dict], competitions: dict, now: datetime, hours: float) -> list[dict]:
    """The eight modelled leagues only, not started, inside the look-ahead window."""
    selected = []
    for raw in events:
        try:
            event = source_fixture(raw, competitions)
        except (KeyError, TypeError, ValueError):
            continue
        if event["league"] in LEAGUES and now < datetime.fromisoformat(event["kickoff"]) <= now + timedelta(hours=hours):
            selected.append(event)
    return sorted(selected, key=lambda event: (event["kickoff"], str(event["event_id"])))


def with_retry(call, attempts: int = 3, wait: float = 60):
    """The computer may just have woken up; give the connection a moment."""
    for attempt in range(attempts):
        try:
            return call()
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(wait)


def collect(hours: float, pause: float = 1.0) -> dict:
    competitions = with_retry(fetch_iddaa_competitions)
    index = with_retry(fetch_iddaa_events)
    fixtures = load_fixtures()
    result = {"provider_events": len(index), "records": [], "errors": []}
    for event in upcoming_events(index, competitions, datetime.now(ISTANBUL), hours):
        label = f"{event['league']}: {event['home']} - {event['away']}"
        try:
            detail = fetch_iddaa_event_detail(event["event_id"])
            captured = datetime.now(ISTANBUL)
            if source_fixture(detail, competitions) != event:
                raise ValueError("Event detail does not match index identity")
            record = price_record(event, detail, captured)
        except Exception as error:
            result["errors"].append({"event": label, "error": str(error)})
            continue
        record["fixture"] = match_fixture(event, fixtures)
        try:
            record["forecast"] = (model_forecast(record["fixture"], record) if record["fixture"] else
                                  {"status": "unavailable", "reason": "No single matching local fixture"})
        except Exception as error:
            record["forecast"] = {"status": "unavailable", "reason": str(error)}
        result["records"].append(record)
        time.sleep(pause)
    return result


def update_data(timeout: float = 7200) -> dict:
    """Bring results and models up to date first; finish an interrupted update if there is one."""
    from daily_update import process_alive
    lock = ROOT / "reports/daily_update/update.lock"
    commands = [[]]
    if lock.exists():
        owner = json.loads(lock.read_text(encoding="utf-8"))
        if process_alive(owner["pid"]):
            return {"status": "skipped", "reason": "Another update is running"}
        commands.insert(0, ["--resume", owner["run_id"]])
    codes = []
    for extra in commands:
        try:
            process = subprocess.run([sys.executable, str(ROOT / "scripts/daily_update.py"), *extra], capture_output=True,
                                     text=True, encoding="utf-8", cwd=ROOT, env=CHILD_ENV, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "exit_codes": codes}
        codes.append(process.returncode)
    summary = {"status": "completed" if codes[-1] == 0 else "incomplete", "exit_codes": codes}
    if codes[-1] not in (0, 2):
        summary["error"] = process.stderr.strip()[-600:]
    return summary


def write_run(run: dict, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (datetime.fromisoformat(run["started_at"]).strftime("%Y-%m-%d_%H%M%S") + ".json")
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(run, ensure_ascii=False, indent=1) + "\n")
    return path


def status(folder: Path = LOG_DIR) -> dict:
    """Count matches, not captures: one match can be priced on two days."""
    runs = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.json"))]
    priced, forecast = set(), set()
    for run in runs:
        for record in run["records"]:
            priced.add(record["event_id"])
            if record["forecast"]["status"] == "ready":
                forecast.add(record["event_id"])
    unmatched = sorted({f"{record['league']}: {record['home']} - {record['away']}" for run in runs
                        for record in run["records"] if not record["fixture"]})
    return {"runs": len(runs), "last_run": runs[-1]["started_at"] if runs else None,
            "last_run_status": runs[-1]["status"] if runs else None,
            "last_run_errors": len(runs[-1]["errors"]) if runs else None,
            "matches_with_price": len(priced), "matches_with_price_and_forecast": len(forecast),
            "unmatched": unmatched}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="Run daily_update.py first (used by the scheduled task)")
    parser.add_argument("--hours", type=float, default=48, help="Look-ahead window before kickoff")
    parser.add_argument("--status", action="store_true", help="Only count what has been logged")
    args = parser.parse_args()
    if args.status:
        print(json.dumps(status(), ensure_ascii=False, indent=2))
        return 0
    run = {"started_at": datetime.now(ISTANBUL).isoformat(), "hours": args.hours, "status": "failed",
           "update": {"status": "not_requested"}, "provider_events": 0, "records": [], "errors": []}
    try:
        if args.update:
            try:
                run["update"] = update_data()
            except Exception as error:
                # Prices cannot be fetched again later, so a failed update must not stop them.
                run["update"] = {"status": "failed", "error": str(error)}
        run.update(collect(args.hours))
        # No match in the window is normal (winter break); matches without a single price are not.
        run["status"] = "completed" if run["records"] or not run["errors"] else "failed"
    except Exception:
        run["errors"].append({"event": None, "error": traceback.format_exc()[-1500:]})
    run["finished_at"] = datetime.now(ISTANBUL).isoformat()
    path = write_run(run, LOG_DIR)
    ready = sum(record["forecast"]["status"] == "ready" for record in run["records"])
    # Under pythonw there is no console; the run file is the log.
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
        print(f"{run['status']}: {len(run['records'])} matches priced, {ready} with a forecast, "
              f"{len(run['errors'])} errors -> {path}")
    return 0 if run["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
