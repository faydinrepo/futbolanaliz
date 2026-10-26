"""Apply a sourced Ligue 1 score and fixture overlay to the curated table."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UPDATE_PATH = ROOT / "data/validation/ligue1_updates_2026-10-26.json"


def apply_updates(rows: list[dict]) -> dict:
    raw = UPDATE_PATH.read_bytes()
    update = json.loads(raw)
    if update["competition"] != "Ligue 1" or update["season"] != "2026-27":
        raise ValueError("Unexpected Ligue 1 overlay identity")
    if len(update["results"]) != 26 or len(update["fixture_updates"]) != 2:
        raise ValueError("Incomplete Ligue 1 update manifest")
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
        row = selected(home, away)
        if row["date"] != match_date or row["ft_home"] or row["ft_away"]:
            raise ValueError(f"Unexpected score state: {home} - {away}")
        row["ft_home"], row["ft_away"] = home_goals, away_goals
        row["score_origin"] = "FootballWebPages+SkySports"
        row["score_licence"] = "source_terms_unreviewed"
        row["verification"] = "two_score_pages_agree"
        row["prediction_eligible"] = "1"
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "retrieved_utc": update["retrieved_utc"],
            "score_sources": update["score_sources"],
            "fixture_source": update["fixture_source"],
            "toulouse_fixture_source": update["toulouse_fixture_source"],
            "scores_added": len(update["results"]),
            "fixture_dates_corrected": len(update["fixture_updates"])}
