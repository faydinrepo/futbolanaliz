"""Refresh completed six-league results and rebuild pinned forecast artifacts.

Run after a match day. Only earlier dates are queried; unfinished results remain
unscored and are retried on a later run. No API key or third-party package needed.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fetch_thesportsdb_scores import LEAGUES, ROOT, fetch


CURATED = ROOT / "data/matches_curated.csv"
OUTPUT = ROOT / "data/validation/thesportsdb/rolling_results.json"
SCHEDULE_LEAGUES = ("Premier League", "Championship", "La Liga", "Bundesliga", "Serie A", "Ligue 1")


def key(item: dict) -> tuple[str, str, str, str, str]:
    return tuple(item[field] for field in ("competition", "season", "date", "home", "away"))


def pending(through: date) -> list[dict]:
    with CURATED.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if row["season"] == "2026-27" and
            row["competition"] in LEAGUES and row["date"] <= through.isoformat() and
            not row["ft_home"] and row.get("quality_flag") != "postponed"]


def rebuild() -> None:
    commands = [[sys.executable, "scripts/enrich_openligadb.py"],
                [sys.executable, "scripts/train_goal_model.py"]]
    commands += [[sys.executable, "scripts/train_schedule_context.py", "--league", league]
                 for league in SCHEDULE_LEAGUES]
    commands.append([sys.executable, "scripts/backtest_markets.py"])
    commands.append([sys.executable, "scripts/test_bivariate_negative_binomial.py"])
    for command in commands:
        subprocess.run(command, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=date.fromisoformat,
                        help="Last match date to check; defaults to yesterday in Istanbul")
    parser.add_argument("--no-rebuild", action="store_true", help="Fetch only; rebuild later")
    args = parser.parse_args()
    yesterday = datetime.now(ZoneInfo("Europe/Istanbul")).date() - timedelta(days=1)
    through = args.through or yesterday
    if through > yesterday:
        parser.error("Only completed earlier match dates can be refreshed")
    matches = pending(through)
    state = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"results": []}
    index = {key(item): item for item in state["results"]}
    if len(index) != len(state["results"]):
        raise ValueError("Duplicate rolling result identity")
    accepted = 0
    ready = 0
    for row in matches:
        identity = key(row)
        if identity in index and index[identity]["status"] == "accepted":
            ready += 1
            continue
        result = fetch(row)
        index[identity] = result
        state = {"source": "TheSportsDB free v1 API", "terms_url":
                 "https://www.thesportsdb.com/docs_terms_of_use.php",
                 "results": list(index.values())}
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        accepted += result["status"] == "accepted"
        ready += result["status"] == "accepted"
        print(f"{result['status']} {row['competition']} {row['date']} {row['home']} - {row['away']}", flush=True)
        time.sleep(5)
    if ready and not args.no_rebuild:
        rebuild()
    print(json.dumps({"through": through.isoformat(), "pending_checked": len(matches),
                      "new_scores": accepted, "scores_ready_for_rebuild": ready,
                      "model_rebuilt": bool(ready and not args.no_rebuild)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
