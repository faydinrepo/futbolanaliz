"""Validate a source-bound starting XI against a held-out player experiment."""

from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import urlparse

from train_goal_model import ROOT, calibrated_score_probabilities
from train_player_context import (PLAYER_PRIOR_STARTS, TEAM_PRIOR_LINEUPS,
                                  adjusted_rates, centered_vector)


def load_experiment(slug: str, score_sha256: str) -> dict:
    path = ROOT / "data/model" / f"{slug}_player_context.json"
    experiment = json.loads(path.read_text(encoding="utf-8"))
    if (experiment.get("model") != "tff_starter_residual_association_v1"
            or experiment.get("player_prior_starts") != PLAYER_PRIOR_STARTS
            or experiment.get("team_prior_lineups") != TEAM_PRIOR_LINEUPS):
        raise ValueError("Player experiment parameters differ from runtime code")
    if experiment["score_data_sha256"] != score_sha256:
        raise ValueError("Player experiment and score source versions differ")
    selected = experiment["selected_on_2025_26_validation"]
    best = min(experiment["validation_candidates"],
               key=lambda item: item["one_x_two_log_loss"])
    if selected["weight"] != best["weight"]:
        raise ValueError("Player validation selection differs from its candidates")
    base = experiment["test_2026_27_baseline"]
    player = experiment["test_2026_27_player"]
    validated = (selected["weight"] > 0
                 and player["one_x_two_log_loss"] < base["one_x_two_log_loss"]
                 and player["exact_score_log_loss"] < base["exact_score_log_loss"])
    if experiment["active_in_score_forecast"] != validated:
        raise ValueError("Player activation flag differs from held-out results")
    for season, digest in experiment["lineup_hashes"].items():
        source = ROOT / "data" / slug / f"lineups_{season}.csv"
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError("Player experiment and official lineup data differ")
    return experiment


def player_lineup_scenario(news: dict, experiment: dict,
                           home: str, away: str, home_id: str, away_id: str,
                           base_home: float, base_away: float,
                           temperature: float) -> dict:
    lineups = {}
    for side, team in (("home", home), ("away", away)):
        selected = [entry for entry in news["entries"] if entry["team"] == team
                    and entry["status"] in ("expected_starter", "confirmed_starter")]
        if len(selected) != 11:
            return {"status": "incomplete_lineup", "reason": "Both teams need 11 sourced starters"}
        if len({entry["status"] for entry in selected}) != 1:
            return {"status": "invalid_lineup", "reason": "One team cannot mix expected and confirmed starters"}
        player_ids = [str(entry.get("player_id", "")) for entry in selected]
        if any(not player_id.isdecimal() for player_id in player_ids) or len(set(player_ids)) != 11:
            return {"status": "missing_player_ids", "reason": "Each starter needs a distinct TFF player ID"}
        lineups[side] = {"ids": player_ids, "kind": selected[0]["status"]}
    history = {(team, player): values
               for team, players in experiment["player_history"].items()
               for player, values in players.items()}
    known = {"home": sum((home_id, player) in history for player in lineups["home"]["ids"]),
             "away": sum((away_id, player) in history for player in lineups["away"]["ids"])}
    result = {"status": "not_validated", "lineup_type": {
        side: lineups[side]["kind"] for side in ("home", "away")},
              "known_player_histories": known,
              "validation_weight": experiment["selected_on_2025_26_validation"]["weight"],
              "heldout_baseline": experiment["test_2026_27_baseline"],
              "heldout_player": experiment["test_2026_27_player"]}
    fully_confirmed = all(lineups[side]["kind"] == "confirmed_starter"
                          for side in ("home", "away"))
    if fully_confirmed:
        source_hash = news.get("source_html_sha256")
        if (not isinstance(source_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", source_hash)
                or any(urlparse(entry["source_url"]).hostname not in ("tff.org", "www.tff.org")
                       for entry in news["entries"] if entry["status"] == "confirmed_starter")):
            result["status"] = "unverified_confirmed_source"
            result["reason"] = "Official confirmed lineups require a TFF source and captured page hash"
            return result
    if min(known.values()) < 8:
        result["status"] = "insufficient_player_history"
        return result
    if not experiment["active_in_score_forecast"]:
        return result
    home_vector = centered_vector(home_id, lineups["home"]["ids"], history,
                                  experiment["team_reference"])
    away_vector = centered_vector(away_id, lineups["away"]["ids"], history,
                                  experiment["team_reference"])
    home_rate, away_rate = adjusted_rates(
        base_home, base_away, home_vector, away_vector,
        experiment["selected_on_2025_26_validation"]["weight"])
    probabilities, scores = calibrated_score_probabilities(home_rate, away_rate, temperature)
    chance = lambda predicate: round(sum(p for h, a, p in scores if predicate(h, a)), 4)
    result.update({"status": "validated_conditional_forecast",
                   "expected_goals": {"home": home_rate, "away": away_rate},
                   "probabilities": {"home_win": round(probabilities[0], 4),
                                     "draw": round(probabilities[1], 4),
                                     "away_win": round(probabilities[2], 4)},
                   "both_teams_score": chance(lambda h, a: h > 0 and a > 0),
                   "over_2_5": chance(lambda h, a: h + a >= 3),
                   "result_and_both_teams_score": {
                       "home_win": chance(lambda h, a: h > a and h > 0 and a > 0),
                       "away_win": chance(lambda h, a: a > h and h > 0 and a > 0)},
                   "top_scores": [{"home": h, "away": a, "probability": round(p, 4)}
                                  for h, a, p in sorted(scores, key=lambda x: x[2], reverse=True)[:3]],
                   "apply_to_main_forecast": fully_confirmed})
    return result
