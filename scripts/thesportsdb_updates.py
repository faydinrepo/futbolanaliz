"""Apply strictly matched final scores from the pinned TheSportsDB API snapshot."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from fetch_thesportsdb_scores import ACCEPTED, LEAGUES, MAX_DATE_SHIFT_DAYS, norm, alias


ROOT = Path(__file__).resolve().parents[1]
UPDATE = ROOT / "data/validation/thesportsdb/scores_2026-10-25.json"
OFFICIAL = ROOT / "data/validation/thesportsdb/official_laliga_2026-10-25.json"
CURRENT_OFFICIAL = ROOT / "data/validation/thesportsdb/official_results_2026-10-26.json"
ROLLING = ROOT / "data/validation/thesportsdb/rolling_results.json"


def valid_play_date(item: dict) -> bool:
    """Same day for a dated lookup; one to three days either way for a moved fixture."""
    if item["status"] == "accepted":
        return item["dateEvent"] == item["date"]
    played = date.fromisoformat(item["dateEvent"])
    shift = abs((played - date.fromisoformat(item["date"])).days)
    return (1 <= shift <= MAX_DATE_SHIFT_DAYS and
            played <= datetime.fromisoformat(item["retrieved_utc"]).date())


def apply_rolling_updates(rows: list[dict]) -> dict:
    if not ROLLING.exists():
        return {"scores_added": 0, "dates_moved": 0, "snapshot_sha256": None}
    raw = ROLLING.read_bytes()
    snapshot = json.loads(raw)
    if snapshot.get("terms_url") != "https://www.thesportsdb.com/docs_terms_of_use.php":
        raise ValueError("Unexpected rolling score source")
    index = {(row["competition"], row["season"], row["date"], row["home"], row["away"]): row
             for row in rows}
    seen = set()
    added = moved = 0
    for item in snapshot["results"]:
        key = (item["competition"], item["season"], item["date"], item["home"], item["away"])
        if key in seen or key not in index:
            raise ValueError(f"Duplicate or unmatched rolling fixture: {key}")
        seen.add(key)
        if item["status"] not in ACCEPTED:
            continue
        league_id, league_name = LEAGUES[item["competition"]]
        if (str(item["idLeague"]) != league_id or item["strLeague"] != league_name or
                item["strSeason"] != "2026-2027" or not valid_play_date(item) or
                norm(item["strHomeTeam"]) != norm(alias(item["home"])) or
                norm(item["strAwayTeam"]) != norm(alias(item["away"])) or
                item["strStatus"] != "FT" or
                not str(item["intHomeScore"]).isdecimal() or
                not str(item["intAwayScore"]).isdecimal()):
            raise ValueError(f"Rolling result failed identity revalidation: {key}")
        row = index[key]
        score = (str(item["intHomeScore"]), str(item["intAwayScore"]))
        if row["ft_home"] or row["ft_away"]:
            if (row["ft_home"], row["ft_away"]) != score:
                raise ValueError(f"Rolling score conflicts with curated result: {key}")
            continue
        row["ft_home"], row["ft_away"] = score
        row["score_basis"] = "league_regular_time"
        row["prediction_eligible"] = "1"
        row["score_origin"] = "TheSportsDB"
        row["score_licence"] = "TheSportsDB_API_terms"
        row["verification"] = "single_api_source"
        added += 1
        if item["dateEvent"] != row["date"]:
            row.setdefault("source_date", row["date"])
            row["date"] = item["dateEvent"]
            row["fixture_date_origin"] = "TheSportsDB"
            moved += 1
    return {"scores_added": added, "dates_moved": moved, "snapshot_sha256": hashlib.sha256(raw).hexdigest(),
            "unresolved": sum(item["status"] not in ACCEPTED for item in snapshot["results"])}


def apply_updates(rows: list[dict]) -> dict:
    raw = UPDATE.read_bytes()
    snapshot = json.loads(raw)
    updates = snapshot["results"]
    if len(updates) != 103:
        raise ValueError(f"Incomplete TheSportsDB snapshot: {len(updates)}/103")
    index = {(row["competition"], row["season"], row["date"], row["home"], row["away"]): row
             for row in rows}
    if len(index) != len(rows):
        raise ValueError("Duplicate curated fixture identity")
    seen = set()
    for item in updates:
        key = (item["competition"], item["season"], item["date"], item["home"], item["away"])
        if key in seen or key not in index:
            raise ValueError(f"Duplicate or unmatched TheSportsDB fixture: {key}")
        seen.add(key)
        row = index[key]
        if row["ft_home"] or row["ft_away"]:
            raise ValueError(f"Already scored curated fixture: {key}")
        if item["status"] != "accepted":
            continue
        league_id, league_name = LEAGUES[item["competition"]]
        if (str(item["idLeague"]) != league_id or item["strLeague"] != league_name or
                item["strSeason"] != "2026-2027" or item["dateEvent"] != item["date"] or
                norm(item["strHomeTeam"]) != norm(alias(item["home"])) or
                norm(item["strAwayTeam"]) != norm(alias(item["away"])) or
                item["strStatus"] != "FT" or
                not str(item["intHomeScore"]).isdecimal() or
                not str(item["intAwayScore"]).isdecimal()):
            raise ValueError(f"TheSportsDB accepted score failed revalidation: {key}")
        row["ft_home"], row["ft_away"] = str(item["intHomeScore"]), str(item["intAwayScore"])
        row["score_basis"] = "league_regular_time"
        row["prediction_eligible"] = "1"
        row["score_origin"] = "TheSportsDB"
        row["score_licence"] = "TheSportsDB_API_terms"
        row["verification"] = "single_api_source"
    official_raw = OFFICIAL.read_bytes()
    official = json.loads(official_raw)
    if official["competition"] != "La Liga" or official["season"] != "2026-27" or len(official["results"]) != 3:
        raise ValueError("Unexpected La Liga official results manifest")
    official_seen = set()
    official_fallbacks = 0
    official_crosschecks = 0
    for item in official["results"]:
        key = ("La Liga", "2026-27", item["date"], item["home"], item["away"])
        if key in official_seen or key not in index:
            raise ValueError(f"Duplicate or unmatched official fixture: {key}")
        official_seen.add(key)
        api = next((result for result in updates if
                    (result["competition"], result["season"], result["date"], result["home"], result["away"]) == key), None)
        if api is None or api["status"] not in ("no_event", "accepted"):
            raise ValueError(f"Official result has unexpected API state: {key}")
        if not item["url"].startswith("https://www.laliga.com/") or not item["ft_home"].isdecimal() or not item["ft_away"].isdecimal():
            raise ValueError(f"Invalid official score evidence: {key}")
        row = index[key]
        if api["status"] == "accepted":
            if (row["ft_home"], row["ft_away"]) != (item["ft_home"], item["ft_away"]):
                raise ValueError(f"Official La Liga and API scores conflict: {key}")
            row["score_origin"] = "TheSportsDB+La Liga official"
            row["score_licence"] = "TheSportsDB_API_terms+official_factual_result"
            row["verification"] = "official_confirms_api"
            official_crosschecks += 1
            continue
        if row["ft_home"] or row["ft_away"]:
            raise ValueError(f"Official fallback would overwrite a score: {key}")
        row["ft_home"], row["ft_away"] = item["ft_home"], item["ft_away"]
        row["score_basis"] = "league_regular_time"
        row["prediction_eligible"] = "1"
        row["score_origin"] = "La Liga official"
        row["score_licence"] = "official_factual_result"
        row["verification"] = "official_final_result"
        official_fallbacks += 1
    current_raw = CURRENT_OFFICIAL.read_bytes()
    current = json.loads(current_raw)
    if len(current["results"]) != 2:
        raise ValueError("Unexpected 26 October official results manifest")
    current_seen = set()
    for item in current["results"]:
        key = (item["competition"], item["season"], item["date"], item["home"], item["away"])
        if key in current_seen or key not in index:
            raise ValueError(f"Duplicate or unmatched 26 October fixture: {key}")
        current_seen.add(key)
        if (item["competition"] not in ("La Liga", "Ligue 1") or item["season"] != "2026-27" or
                item["date"] != "2026-10-26" or
                not item["url"].startswith(("https://www.laliga.com/", "https://www.psg.fr/")) or
                not item["ft_home"].isdecimal() or not item["ft_away"].isdecimal()):
            raise ValueError(f"Invalid official result evidence: {key}")
        row = index[key]
        if row["ft_home"] or row["ft_away"]:
            raise ValueError(f"26 October official result would overwrite a score: {key}")
        row["ft_home"], row["ft_away"] = item["ft_home"], item["ft_away"]
        row["score_basis"] = "league_regular_time"
        row["prediction_eligible"] = "1"
        row["score_origin"] = item["source"]
        row["score_licence"] = "official_factual_result"
        row["verification"] = "official_final_result"
    counts = Counter(item["status"] for item in updates)
    return {"snapshot_sha256": hashlib.sha256(raw).hexdigest(),
            "terms_url": snapshot["terms_url"], "results_requested": len(updates),
            "status_counts": dict(counts), "official_laliga_sha256": hashlib.sha256(official_raw).hexdigest(),
            "official_laliga_scores_added": official_fallbacks,
            "official_laliga_api_crosschecks": official_crosschecks,
            "official_26_oct_sha256": hashlib.sha256(current_raw).hexdigest(),
            "official_26_oct_scores_added": len(current_seen),
            "scores_added": counts["accepted"] + official_fallbacks + len(current_seen)}
