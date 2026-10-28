"""Apply a sourced Ligue 1 score and fixture overlay to the curated table."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

from fetch_thesportsdb_scores import LEAGUES, alias, norm


ROOT = Path(__file__).resolve().parents[1]
UPDATE_PATH = ROOT / "data/validation/ligue1_updates_2026-10-26.json"
API_PATH = ROOT / "data/validation/thesportsdb/ligue1_2026-10-26.json"


def apply_updates(rows: list[dict]) -> dict:
    raw = UPDATE_PATH.read_bytes()
    update = json.loads(raw)
    if update["competition"] != "Ligue 1" or update["season"] != "2026-27":
        raise ValueError("Unexpected Ligue 1 overlay identity")
    if len(update["results"]) != 26 or len(update["fixture_updates"]) != 2:
        raise ValueError("Incomplete Ligue 1 update manifest")
    api_raw = API_PATH.read_bytes()
    api_results = json.loads(api_raw)["results"]
    api_index = {(item["home"], item["away"], item["date"]): item for item in api_results}
    if len(api_results) != 26 or len(api_index) != 26:
        raise ValueError("Incomplete or duplicate Ligue 1 API verification")
    league_rows = [row for row in rows if row["competition"] == "Ligue 1"
                   and row["season"] == "2026-27"]
    index = {(row["competition"], row["season"], row["home"], row["away"]): row
             for row in league_rows}
    if len(index) != len(league_rows):
        raise ValueError("Duplicate fixture pairing in curated table")
    selected = lambda home, away: index[("Ligue 1", "2026-27", home, away)]
    seen = set()
    for home, away, old_date, new_date, time in update["fixture_updates"]:
        if (home, away) in seen:
            raise ValueError("Duplicate fixture correction")
        seen.add((home, away))
        date.fromisoformat(new_date)
        row = selected(home, away)
        if row["date"] != old_date or row["ft_home"] or row["ft_away"]:
            raise ValueError(f"Unexpected fixture state: {home} - {away}")
        row["date"] = new_date
        row["time"] = time
        row["fixture_date_origin"] = "Ligue 1 official"
    seen.clear()
    for home, away, match_date, home_goals, away_goals in update["results"]:
        if (home, away) in seen:
            raise ValueError("Duplicate score update")
        seen.add((home, away))
        date.fromisoformat(match_date)
        if not (home_goals.isdecimal() and away_goals.isdecimal()):
            raise ValueError("Score must be non-negative integers")
        api = api_index.get((home, away, match_date))
        if (api is None or api["status"] != "accepted" or
                str(api["idLeague"]) != LEAGUES["Ligue 1"][0] or
                api["strLeague"] != LEAGUES["Ligue 1"][1] or
                api["strSeason"] != "2026-2027" or api["dateEvent"] != match_date or
                norm(api["strHomeTeam"]) != norm(alias(home)) or
                norm(api["strAwayTeam"]) != norm(alias(away)) or
                api["strStatus"] != "FT" or
                (str(api["intHomeScore"]), str(api["intAwayScore"])) != (home_goals, away_goals)):
            raise ValueError(f"Ligue 1 API verification failed: {home} - {away}")
        row = selected(home, away)
        if row["date"] != match_date or row["ft_home"] or row["ft_away"]:
            raise ValueError(f"Unexpected score state: {home} - {away}")
        row["ft_home"], row["ft_away"] = str(api["intHomeScore"]), str(api["intAwayScore"])
        row["score_origin"] = "TheSportsDB"
        row["score_licence"] = "TheSportsDB_API_terms"
        row["verification"] = "single_api_source"
        row["prediction_eligible"] = "1"
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "api_snapshot_sha256": hashlib.sha256(api_raw).hexdigest(),
            "retrieved_utc": max(item["retrieved_utc"] for item in api_results),
            "score_sources": update["score_sources"],
            "fixture_source": update["fixture_source"],
            "toulouse_fixture_source": update["toulouse_fixture_source"],
            "scores_added": len(update["results"]),
            "fixture_dates_corrected": len(update["fixture_updates"])}
