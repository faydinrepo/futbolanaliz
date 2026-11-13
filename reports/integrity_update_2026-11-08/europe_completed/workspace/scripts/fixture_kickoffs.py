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
