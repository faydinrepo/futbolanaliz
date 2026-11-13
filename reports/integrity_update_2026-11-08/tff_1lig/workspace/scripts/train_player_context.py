"""Chronologically test starter associations with goal residuals.

Historical TFF starting elevens are observed after matches. This experiment
uses each match's eleven only as if it had been confirmed before kickoff;
player statistics, team references and score-model state come solely from
earlier dates. Injury causes and expected-XI publication are not inferred.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from datetime import date

from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities
from train_lineup_impact import load_source


PLAYER_PRIOR_STARTS = 12.0
TEAM_PRIOR_LINEUPS = 4.0
WEIGHTS = (0.0, 0.25, 0.5, 1.0)


def player_vector(team: str, player: str, history: dict) -> tuple[float, float]:
    starts, attack_sum, defense_sum = history.get((team, player), (0, 0.0, 0.0))
    divisor = PLAYER_PRIOR_STARTS + starts
    return attack_sum / divisor, defense_sum / divisor


def lineup_vector(team: str, players: list[str], history: dict) -> tuple[float, float]:
    if len(players) != 11 or len(set(players)) != 11:
        raise ValueError("A player feature requires 11 distinct starters")
    values = [player_vector(team, player, history) for player in players]
    return tuple(sum(value[index] for value in values) / 11 for index in (0, 1))


def centered_vector(team: str, players: list[str], history: dict,
                    team_reference: dict) -> tuple[float, float]:
    current = lineup_vector(team, players, history)
    reference = team_reference.get(team, (0.0, 0.0, 0.0))
    return tuple(max(-0.35, min(0.35, current[index] - reference[index] / (
        TEAM_PRIOR_LINEUPS + reference[2]))) for index in (0, 1))


def adjusted_rates(base_home: float, base_away: float,
                   home_vector: tuple[float, float],
                   away_vector: tuple[float, float], weight: float) -> tuple[float, float]:
    home_feature = max(-0.6, min(0.6, home_vector[0] + away_vector[1]))
    away_feature = max(-0.6, min(0.6, away_vector[0] + home_vector[1]))
    return (min(4.0, max(0.2, base_home * math.exp(weight * home_feature))),
            min(4.0, max(0.2, base_away * math.exp(weight * away_feature))))


def chronological_features(matches: list[dict], lineups: dict,
                           artifact: dict) -> tuple[list[dict], dict, dict]:
    model = RunningLeague(artifact["prior_goals"], artifact["half_life_days"])
    player_history: dict[tuple[str, str], list[float]] = {}
    team_reference: dict[str, list[float]] = {}
    by_day: dict[date, list[dict]] = defaultdict(list)
    for row in matches:
        by_day[row["match_date"]].append(row)
    predictions = []
    for day in sorted(by_day):
        staged = []
        for row in by_day[day]:
            _, _, base_home, base_away = model.predict(row)
            starters = {side: lineups.get((row["match_id"], side), [])
                        for side in ("home", "away")}
            available = all(len(starters[side]) == 11 and len(set(starters[side])) == 11
                            for side in ("home", "away"))
            if available:
                vectors = {side: centered_vector(row[side], starters[side],
                                                 player_history, team_reference)
                           for side in ("home", "away")}
                if row["season"] in ("2025-26", "2026-27"):
                    predictions.append({"season": row["season"], "date": str(day),
                                        "match_id": row["match_id"],
                                        "base_home": base_home, "base_away": base_away,
                                        "home_vector": vectors["home"],
                                        "away_vector": vectors["away"],
                                        "goals_home": row["goals_home"],
                                        "goals_away": row["goals_away"]})
            staged.append((row, starters, available, base_home, base_away))
        for row, starters, available, base_home, base_away in staged:
            if available:
                for side in ("home", "away"):
                    team = row[side]
                    vector = lineup_vector(team, starters[side], player_history)
                    reference = team_reference.setdefault(team, [0.0, 0.0, 0.0])
                    reference[0] += vector[0]
                    reference[1] += vector[1]
                    reference[2] += 1
                    own_goals = row["goals_home"] if side == "home" else row["goals_away"]
                    conceded = row["goals_away"] if side == "home" else row["goals_home"]
                    own_base = base_home if side == "home" else base_away
                    conceded_base = base_away if side == "home" else base_home
                    for player in starters[side]:
                        state = player_history.setdefault((team, player), [0.0, 0.0, 0.0])
                        state[0] += 1
                        state[1] += own_goals - own_base
                        state[2] += conceded - conceded_base
            model.update(row)
    return predictions, player_history, team_reference


def evaluate(rows: list[dict], weight: float, temperature: float) -> dict:
    result_loss, score_loss = 0.0, 0.0
    for row in rows:
        home, away = adjusted_rates(row["base_home"], row["base_away"],
                                    row["home_vector"], row["away_vector"], weight)
        outcome, scores = calibrated_score_probabilities(home, away, temperature)
        actual = (row["goals_home"], row["goals_away"])
        target = 0 if actual[0] > actual[1] else 1 if actual[0] == actual[1] else 2
        result_loss -= math.log(max(outcome[target], 1e-12))
        score_loss -= math.log(max(next((p for h, a, p in scores if (h, a) == actual), 1e-12), 1e-12))
    return {"matches": len(rows), "one_x_two_log_loss": result_loss / len(rows),
            "exact_score_log_loss": score_loss / len(rows)}


def train(slug: str) -> dict:
    artifact = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
    matches, lineups, _, hashes = load_source(slug, artifact)
    rows, history, reference = chronological_features(matches, lineups, artifact)
    previous = [row for row in rows if row["season"] == "2025-26"]
    test = [row for row in rows if row["season"] == "2026-27"]
    split_day = previous[len(previous) * 2 // 3]["date"]
    validation = [row for row in previous if row["date"] >= split_day]
    if len(validation) < 50 or len(test) < 50:
        raise ValueError("Too few historical starter lineups for validation and test")
    candidates = [(evaluate(validation, weight, artifact["temperature"]), weight)
                  for weight in WEIGHTS]
    selected_metrics, weight = min(candidates, key=lambda item: item[0]["one_x_two_log_loss"])
    base = evaluate(test, 0.0, artifact["temperature"])
    selected = evaluate(test, weight, artifact["temperature"])
    active = (weight > 0 and selected["one_x_two_log_loss"] < base["one_x_two_log_loss"]
              and selected["exact_score_log_loss"] < base["exact_score_log_loss"])
    output = {"model": "tff_starter_residual_association_v1", "league": artifact["league"],
              "score_data_sha256": artifact["data_sha256"], "lineup_hashes": hashes,
              "player_prior_starts": PLAYER_PRIOR_STARTS,
              "team_prior_lineups": TEAM_PRIOR_LINEUPS,
              "validation_candidates": [{"weight": candidate_weight, **candidate_metrics}
                                        for candidate_metrics, candidate_weight in candidates],
              "selected_on_2025_26_validation": {"weight": weight, **selected_metrics},
              "test_2026_27_baseline": base, "test_2026_27_player": selected,
              "active_in_score_forecast": active,
              "player_history": {
                  team: {player: values for (team_id, player), values in history.items()
                         if team_id == team}
                  for team in {team_id for team_id, _ in history}},
              "team_reference": reference,
              "limitations": ["Starter association is predictive, not a causal injury effect",
                              "Historical starters come from postmatch pages; pre-kickoff availability was not archived",
                              "Expected-XI source accuracy is unmeasured",
                              "Two seasons of starter detail; no player position or minute-level exposure"]}
    path = ROOT / "data/model" / f"{slug}_player_context.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(path), "validation_baseline": candidates[0][0],
            "validation_selected": output["selected_on_2025_26_validation"],
            "test_baseline": base, "test_selected": selected, "active": active}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), required=True)
    args = parser.parse_args()
    slug = "tff_superlig" if args.competition == "superlig" else "tff_1lig"
    print(json.dumps(train(slug), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
