"""Pin and validate upcoming league kickoffs from the public TheSportsDB API.

Soccer API times are UTC per https://www.thesportsdb.com/forum_topic.php?t=4168.
Only exact fixture identities with not-started status and a fresh snapshot pass.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path

from fetch_thesportsdb_scores import LEAGUES, ROOT, alias, fetch, norm


FOLDER = ROOT / "data/validation/thesportsdb"


def identity(row: dict) -> tuple:
    return tuple(row[field] for field in ("competition", "season", "date", "home", "away"))


def verified_kickoff(row: dict, now: datetime | None = None) -> dict | None:
    path = FOLDER / f"kickoffs_{row['date']}.json"
    if not path.exists():
        return None
    raw = path.read_bytes()
    state = json.loads(raw)
    if state.get("terms_url") != "https://www.thesportsdb.com/docs_terms_of_use.php":
        raise ValueError("Unexpected kickoff source")
    candidates = [item for item in state["results"] if identity(item) == identity(row)]
    if len(candidates) > 1:
        raise ValueError("Duplicate kickoff fixture identity")
    if not candidates:
        return None
    item = candidates[0]
    if item["status"] != "not_final" or item.get("strStatus") != "NS":
        return None
    league_id, league_name = LEAGUES[row["competition"]]
    if (str(item["idLeague"]) != league_id or item["strLeague"] != league_name or
            item["strSeason"] != "2026-2027" or item["dateEvent"] != row["date"] or
            norm(item["strHomeTeam"]) != norm(alias(row["home"])) or
            norm(item["strAwayTeam"]) != norm(alias(row["away"]))):
        raise ValueError("Kickoff snapshot failed fixture identity validation")
    retrieved = datetime.fromisoformat(item["retrieved_utc"])
    if retrieved.utcoffset() is None:
        raise ValueError("Kickoff retrieval time has no timezone")
    age = ((now or datetime.now(timezone.utc)) - retrieved).total_seconds()
    if not 0 <= age <= 86400:
        return None
    stamp = item.get("strTimestamp")
    if not stamp or not item.get("strTime"):
        return None
    scheduled = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if scheduled.utcoffset() is None:
        scheduled = scheduled.replace(tzinfo=timezone.utc)
    scheduled = scheduled.astimezone(timezone.utc)
    if (scheduled.date().isoformat() != row["date"] or
            scheduled.strftime("%H:%M:%S") != item["strTime"]):
        raise ValueError("Kickoff timestamp and UTC event date/time conflict")
    return {"kickoff_utc": scheduled.isoformat(), "source": "TheSportsDB API",
            "source_url": item["api_url"], "retrieved_utc": item["retrieved_utc"],
            "snapshot_sha256": hashlib.sha256(raw).hexdigest(), "event_id": item["idEvent"]}


def verified_provider_kickoff(data: dict, row: dict, now: datetime | None = None) -> dict:
    """Validate a pre-match sportsbookv2.iddaa.com snapshot as kickoff evidence for a local fixture."""
    from datetime import timedelta
    from fetch_thesportsdb_scores import MAX_DATE_SHIFT_DAYS
    from log_iddaa_odds import same_club
    from market_odds import validate_odds

    if not isinstance(data, dict):
        raise ValueError("Kickoff evidence must be a JSON object")
    event_id = data.get("event_id")
    expected_url = f"https://sportsbookv2.iddaa.com/sportsbook/event/{event_id}"
    if not event_id or data.get("source_url") != expected_url:
        raise ValueError("Kickoff evidence lacks a verified sportsbookv2.iddaa.com event URL")
    scheduled = datetime.fromisoformat(data["kickoff"])
    captured = datetime.fromisoformat(data["captured_at"])
    if scheduled.utcoffset() is None or captured.utcoffset() is None:
        raise ValueError("Kickoff evidence timestamps must include a timezone")
    current = now or datetime.now(timezone.utc)
    validate_odds(data, data["league"], data["home"], data["away"],
                  date.fromisoformat(data["date"]), kickoff=scheduled, now=current)
    if data["league"] != row["competition"]:
        raise ValueError("Kickoff evidence league does not match fixture")
    if not same_club(data["home"], row["home"]) or not same_club(data["away"], row["away"]):
        raise ValueError("Kickoff evidence clubs do not match fixture")
    if abs((date.fromisoformat(data["date"]) - date.fromisoformat(row["date"])).days) > MAX_DATE_SHIFT_DAYS:
        raise ValueError("Kickoff evidence date is outside the allowed shift window")
    return {
        "kickoff_utc": scheduled.astimezone(timezone.utc).isoformat(),
        "source": "sportsbookv2.iddaa.com pre-match API",
        "source_url": data["source_url"],
        "retrieved_utc": captured.astimezone(timezone.utc).isoformat(),
        "event_id": str(event_id),
    }


def verified_odds_log_kickoff(row: dict, now: datetime | None = None,
                              log_dir: Path | None = None) -> dict | None:
    """Search recent append-only data/odds_log runs for fresh future-kickoff evidence."""
    from datetime import timedelta

    folder = log_dir or (ROOT / "data/odds_log")
    if not folder.is_dir():
        return None
    current = now or datetime.now(timezone.utc)
    cutoff = current - timedelta(hours=14)
    for path in sorted(folder.glob("*.json"), reverse=True):
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        started_raw = run.get("started_at")
        if isinstance(started_raw, str):
            try:
                started = datetime.fromisoformat(started_raw)
                if started.utcoffset() is not None and started < cutoff:
                    break
            except ValueError:
                pass
        for record in reversed(run.get("records", [])):
            try:
                evidence = verified_provider_kickoff(record, row, now=current)
            except (ValueError, KeyError, TypeError):
                continue
            if datetime.fromisoformat(evidence["kickoff_utc"]) > current:
                return evidence
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--league", choices=tuple(LEAGUES))
    args = parser.parse_args()
    with (ROOT / "data/matches_curated.csv").open(encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["season"] == "2026-27" and
                row["competition"] in LEAGUES and row["date"] == str(args.date) and
                not row["ft_home"] and (not args.league or row["competition"] == args.league)]
    path = FOLDER / f"kickoffs_{args.date}.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"results": []}
    index = {identity(item): item for item in state["results"]}
    for number, row in enumerate(rows):
        if number:
            time.sleep(5)
        item = fetch(row)
        index[identity(row)] = item
        state = {"source": "TheSportsDB public API", "terms_url":
                 "https://www.thesportsdb.com/docs_terms_of_use.php", "results": list(index.values())}
        FOLDER.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        verified = verified_kickoff(row)
        print(json.dumps({"fixture": f"{row['home']} - {row['away']}",
                          "kickoff": verified, "status": item["status"]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
