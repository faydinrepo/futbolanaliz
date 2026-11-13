"""Build an attributed xG/shot/corner coverage pilot from StatsBomb Open Data.

Only the published Bayer Leverkusen Bundesliga 2023/24 match subset is used.
Raw event JSON is retained locally but ignored by Git; derived rows are separate
from the CC0 score warehouse and never used to train the live goal model.
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/validation/statsbomb/SB04.json"
OUT = ROOT / "data/validation/statsbomb"
RAW = OUT / "events"
FIELDS = ["competition", "season", "date", "match_id", "home", "away",
          "home_goals", "away_goals", "home_shots", "away_shots", "home_xg",
          "away_xg", "home_corners", "away_corners", "source_url"]


def extract(events: list[dict], match: dict, url: str) -> dict:
    home = match["home_team"]["home_team_name"]
    away = match["away_team"]["away_team_name"]
    names = {home, away}
    shots = {name: 0 for name in names}
    xg = {name: 0.0 for name in names}
    corners = {name: 0 for name in names}
    for event in events:
        if event.get("period") not in (1, 2):
            continue
        team = event.get("team", {}).get("name")
        if team not in names:
            raise ValueError(f"Unknown event team: {match['match_id']} {team}")
        kind = event["type"]["name"]
        if kind == "Shot":
            value = event.get("shot", {}).get("statsbomb_xg")
            if value is None or not 0 <= value <= 1:
                raise ValueError(f"Missing/invalid shot xG: {match['match_id']}")
            shots[team] += 1
            xg[team] += value
        elif kind == "Pass" and event.get("pass", {}).get("type", {}).get("name") == "Corner":
            corners[team] += 1
    return {"competition": "Bundesliga", "season": "2023-24",
            "date": match["match_date"], "match_id": match["match_id"],
            "home": home, "away": away, "home_goals": match["home_score"],
            "away_goals": match["away_score"],
            "home_shots": shots[home], "away_shots": shots[away],
            "home_xg": f"{xg[home]:.4f}", "away_xg": f"{xg[away]:.4f}",
            "home_corners": corners[home], "away_corners": corners[away],
            "source_url": url}


def main() -> None:
    matches = json.loads(SOURCE.read_bytes())
    if len(matches) != 34 or len({match["match_id"] for match in matches}) != 34:
        raise ValueError("Unexpected StatsBomb Bundesliga subset")
    RAW.mkdir(exist_ok=True)
    rows = []
    files = []
    for number, match in enumerate(sorted(matches, key=lambda item: item["match_id"]), 1):
        match_id = match["match_id"]
        url = f"https://raw.githubusercontent.com/hudl/open-data/master/data/events/{match_id}.json"
        path = RAW / f"{match_id}.json"
        if path.exists():
            raw = path.read_bytes()
        else:
            request = urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (local research)"})
            with urllib.request.urlopen(request, timeout=40) as response:
                raw = response.read()
            json.loads(raw)
            path.write_bytes(raw)
            time.sleep(0.25)
        events = json.loads(raw)
        row = extract(events, match, url)
        rows.append(row)
        files.append({"match_id": match_id, "url": url,
                      "sha256": hashlib.sha256(raw).hexdigest(), "events": len(events)})
        print(f"{number}/34 {match_id}", flush=True)
    csv_path = OUT / "bundesliga_2023-24_event_pilot.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = {"provider": "Hudl/StatsBomb Open Data",
              "terms_url": "https://github.com/hudl/open-data/blob/master/README.md",
              "attribution": "StatsBomb Open Data; source attribution and logo required for published research",
              "retrieved_utc": datetime.now(timezone.utc).isoformat(),
              "match_list_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
              "matches": len(rows), "league_fixture_total": 306,
              "coverage_fraction": len(rows) / 306,
              "nonmissing_shot_xg_corner_matches": sum(
                  all(row[key] != "" for key in ("home_shots", "away_shots", "home_xg",
                                                  "away_xg", "home_corners", "away_corners")) for row in rows),
              "live_model_eligible": False,
              "reason": "Only one club's 34 of 306 Bundesliga matches; no comparable multi-season, league-wide held-out test",
              "files": files}
    (OUT / "bundesliga_2023-24_event_pilot.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "files"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
