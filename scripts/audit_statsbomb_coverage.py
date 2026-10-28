"""Audit open event-match coverage against this project's six league seasons."""

from __future__ import annotations

import csv
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = "https://raw.githubusercontent.com/hudl/open-data/master/data"
OUT = ROOT / "data/validation/statsbomb/source_coverage_2026-10-27.json"
LEAGUES = {"Premier League", "Championship", "La Liga", "1. Bundesliga", "Serie A", "Ligue 1"}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (local research)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def main() -> None:
    with (ROOT / "data/matches_all.csv").open(encoding="utf-8", newline="") as file:
        warehouse = list(csv.DictReader(file))
    expected = {}
    for row in warehouse:
        if row["competition"] in (LEAGUES - {"1. Bundesliga"}) | {"Bundesliga"}:
            expected[row["competition"], row["season"]] = expected.get(
                (row["competition"], row["season"]), 0) + 1
    catalog_url = f"{BASE}/competitions.json"
    raw = fetch(catalog_url)
    catalog = json.loads(raw)
    seasons = []
    for item in catalog:
        if (item["competition_gender"] != "male" or item["competition_name"] not in LEAGUES
                or not item["season_name"].startswith(("2021", "2022", "2023", "2024", "2025"))):
            continue
        league = "Bundesliga" if item["competition_name"] == "1. Bundesliga" else item["competition_name"]
        season = item["season_name"].replace("/20", "-")
        url = f"{BASE}/matches/{item['competition_id']}/{item['season_id']}.json"
        match_raw = fetch(url)
        matches = json.loads(match_raw)
        base_count = expected.get((league, season))
        seasons.append({"competition": league, "season": season,
                        "statsbomb_competition_id": item["competition_id"],
                        "statsbomb_season_id": item["season_id"],
                        "source_url": url, "source_sha256": hashlib.sha256(match_raw).hexdigest(),
                        "listed_matches": len(matches),
                        "warehouse_fixtures": base_count,
                        "coverage_fraction": len(matches) / base_count if base_count else None})
    report = {"provider": "Hudl/StatsBomb Open Data",
              "terms_url": "https://github.com/hudl/open-data/blob/master/README.md",
              "retrieved_utc": datetime.now(timezone.utc).isoformat(),
              "catalog_url": catalog_url, "catalog_sha256": hashlib.sha256(raw).hexdigest(),
              "scope": "Male top-five European leagues plus Championship, 2021/22–2025/26",
              "listed_seasons": seasons,
              "full_seasons_available": sum(x["coverage_fraction"] is not None
                                            and x["coverage_fraction"] >= 0.95 for x in seasons)}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
