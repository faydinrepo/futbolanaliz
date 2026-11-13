"""Validate timestamped team news and calculate an explicit analyst scenario.

This is a controlled input for unavailable players and expected lineups. A
source URL establishes provenance, but its contents are not verified by this
module. Percentage impacts are analyst assumptions, not fitted parameters.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from train_goal_model import calibrated_score_probabilities


STATUSES = {"injured", "suspended", "doubtful", "expected_starter", "confirmed_starter"}


def load_team_news(path: Path, league: str, home: str, away: str,
                   match_date: date, kickoff: datetime | None = None) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("league"), data.get("date"), data.get("home"), data.get("away")) != (
            league, str(match_date), home, away):
        raise ValueError("Team news does not match the selected fixture")
    as_of = datetime.fromisoformat(data["as_of"])
    if as_of.tzinfo is None:
        raise ValueError("Team-news as_of must include a timezone")
    if as_of > datetime.now(timezone.utc):
        raise ValueError("Team news cannot be dated in the future")
    if as_of.date() > match_date:
        raise ValueError("Team news cannot postdate the selected fixture")
    if (match_date - as_of.date()).days > 7:
        raise ValueError("Team news must be refreshed within seven days of the fixture")
    if kickoff is not None and as_of >= kickoff:
        raise ValueError("Team news must predate kickoff")
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Team news requires at least one sourced entry")
    seen = set()
    seen_ids = set()
    impacts = {"home": {"attack": 0.0, "defense": 0.0},
               "away": {"attack": 0.0, "defense": 0.0}}
    for entry in entries:
        if entry.get("team") not in (home, away) or entry.get("status") not in STATUSES:
            raise ValueError("Unknown team or player status in team news")
        player = entry.get("player", "").strip()
        if not player or (entry["team"], player) in seen:
            raise ValueError("Team news needs distinct named players")
        seen.add((entry["team"], player))
        if "player_id" in entry:
            player_id = str(entry["player_id"])
            if not player_id.isdecimal() or (entry["team"], player_id) in seen_ids:
                raise ValueError("TFF player IDs must be numeric and distinct per team")
            seen_ids.add((entry["team"], player_id))
        source = urlparse(entry.get("source_url", ""))
        if source.scheme != "https" or not source.netloc:
            raise ValueError("Each team-news entry needs an HTTPS source URL")
        source_time = entry.get("source_published_at") or entry.get("source_observed_at")
        if not source_time:
            raise ValueError("Each entry needs a source publication or observation time")
        published = datetime.fromisoformat(source_time)
        if published.tzinfo is None or published > as_of:
            raise ValueError("Source time must include timezone and predate as_of")
        side = "home" if entry["team"] == home else "away"
        for kind in ("attack", "defense"):
            amount = entry.get(f"{kind}_impact_pct", 0)
            if not isinstance(amount, (int, float)) or not math.isfinite(amount) or abs(amount) > 30:
                raise ValueError("Each analyst impact must be a finite percentage within +/-30")
            if amount and not entry.get("impact_basis", "").strip():
                raise ValueError("A nonzero impact requires an explicit analyst basis")
            impacts[side][kind] += amount
    if any(abs(value) > 30 for side in impacts.values() for value in side.values()):
        raise ValueError("Combined team-news impact must stay within +/-30 percent")
    for team in (home, away):
        starters = [entry for entry in entries if entry["team"] == team
                    and entry["status"] == "confirmed_starter"]
        if starters and len(starters) != 11:
            raise ValueError("Confirmed lineup must contain exactly 11 players per team")
    return {"as_of": data["as_of"], "entries": entries, "impacts": impacts,
            "source_html_sha256": data.get("source_html_sha256"),
            "source_verification": "URLs and timestamps validated; source claims not independently checked",
            "impact_note": "Percent impacts are analyst assumptions, not backtested model coefficients"}


def availability_scenario(base_home: float, base_away: float, temperature: float,
                          impacts: dict) -> dict:
    """Show conditional rates without replacing the calibrated baseline forecast."""
    home = base_home * (1 + impacts["home"]["attack"] / 100) * (
        1 + impacts["away"]["defense"] / 100)
    away = base_away * (1 + impacts["away"]["attack"] / 100) * (
        1 + impacts["home"]["defense"] / 100)
    home, away = min(4.0, max(0.2, home)), min(4.0, max(0.2, away))
    result, scores = calibrated_score_probabilities(home, away, temperature)
    chance = lambda predicate: round(sum(prob for h, a, prob in scores if predicate(h, a)), 4)
    return {"expected_goals": {"home": round(home, 3), "away": round(away, 3)},
            "probabilities": {"home_win": round(result[0], 4),
                              "draw": round(result[1], 4),
                              "away_win": round(result[2], 4)},
            "over_2_5": chance(lambda h, a: h + a >= 3),
            "both_teams_score": chance(lambda h, a: h > 0 and a > 0),
            "top_scores": [{"home": h, "away": a, "probability": round(p, 4)}
                           for h, a, p in sorted(scores, key=lambda item: item[2], reverse=True)[:3]],
            "status": "analyst_scenario_unvalidated"}
