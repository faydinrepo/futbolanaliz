"""Capture a TFF-confirmed starting eleven once clubs publish it before kickoff.

This tool makes one request to the official match detail. It writes no file
until at least one complete starting eleven is present. The observation time
is recorded because TFF does not expose a reliable publication timestamp.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from build_tff_events import DetailParser, ROOT, URL, fetch


def capture(league: str, home: str, away: str, match_date: date,
            output: Path | None = None) -> dict:
    slug = {"Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig"}[league]
    folder = ROOT / "data" / slug
    source = folder / "matches_verified.csv"
    model = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != model["data_sha256"]:
        raise ValueError("Fixture source and score model differ")
    with source.open(encoding="utf-8", newline="") as file:
        fixtures = [row for row in csv.DictReader(file)
                    if row["date"] == str(match_date) and row["home"] == home
                    and row["away"] == away and row["competition"] == league]
    if len(fixtures) != 1 or fixtures[0]["ft_home"]:
        raise ValueError("Exactly one future unscored TFF fixture is required")
    fixture = fixtures[0]
    if not fixture["time"]:
        raise ValueError("Fixture has no verified kickoff time")
    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    kickoff = datetime.fromisoformat(f"{match_date}T{fixture['time']}").replace(
        tzinfo=ZoneInfo("Europe/Istanbul"))
    if now >= kickoff:
        raise ValueError("Kickoff has passed; a pre-match lineup cannot be captured")
    url = URL.format(fixture["tff_match_id"])
    raw = fetch(url)
    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    if now >= kickoff:
        raise ValueError("Kickoff passed during retrieval; discard this capture")
    parser = DetailParser()
    parser.feed(raw.decode("windows-1254"))
    entries = []
    for side, team in (("home", home), ("away", away)):
        players = [item for item in parser.starters if item["side"] == side]
        if len(players) == 11 and all(item["player_id"] and item["player"] for item in players):
            entries.extend({"team": team, "player": item["player"],
                            "player_id": item["player_id"],
                            "status": "confirmed_starter", "source_url": url,
                            "source_observed_at": now.isoformat()}
                           for item in players)
    if not entries:
        return {"status": "not_published", "source_url": url,
                "observed_at": now.isoformat(), "output": None}
    path = output or ROOT / "data/team_news" / f"{fixture['tff_match_id']}_confirmed.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    result = {"league": league, "date": str(match_date), "home": home, "away": away,
              "as_of": now.isoformat(), "entries": entries,
              "source_html_sha256": hashlib.sha256(raw).hexdigest(),
              "source_note": "TFF official match-detail starting eleven, first observed at as_of"}
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "published", "teams": len(entries) // 11,
            "source_url": url, "observed_at": now.isoformat(), "output": str(path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=("Süper Lig", "Türkiye 1. Lig"), required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--away", required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(capture(args.league, args.home, args.away, args.date, args.output),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
