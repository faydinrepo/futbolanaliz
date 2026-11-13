"""Test league-fixture rest and congestion features without future leakage.

The source covers league fixtures only. Cup, international and friendly matches
are absent, so these counts are lower bounds on actual match workload.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from datetime import date

from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities, read_matches
from train_match_context import tff_matches


LEAGUE_SLUG = {
    "Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig",
    "Premier League": "premier_league", "Championship": "championship",
    "La Liga": "la_liga", "Bundesliga": "bundesliga",
    "Serie A": "serie_a", "Ligue 1": "ligue_1"}
WEIGHTS = (-0.15, -0.075, 0.0, 0.075, 0.15)


def schedule_features(history: dict[str, list[date]], home: str, away: str,
                      day: date) -> dict:
    result = {}
    for side, team in (("home", home), ("away", away)):
        previous = [played for played in history.get(team, []) if played < day]
        result[f"{side}_rest_days"] = (day - previous[-1]).days if previous else None
        result[f"{side}_league_matches_14d"] = sum(0 < (day - played).days <= 14
                                                    for played in previous)
    home_rest, away_rest = result["home_rest_days"], result["away_rest_days"]
    result["rest_difference_scaled"] = (max(-7, min(7, home_rest - away_rest)) / 7
                                        if home_rest is not None and away_rest is not None else 0.0)
    result["congestion_difference"] = max(-2, min(2,
        result["away_league_matches_14d"] - result["home_league_matches_14d"]))
    return result


def adjusted_rates(home: float, away: float, row: dict,
                   rest_weight: float, congestion_weight: float) -> tuple[float, float]:
    advantage = (rest_weight * row["rest_difference_scaled"]
                 + congestion_weight * row["congestion_difference"])
    return (min(4.0, max(0.2, home * math.exp(advantage))),
            min(4.0, max(0.2, away * math.exp(-advantage))))


def load_league(league: str) -> tuple[list[dict], dict, str]:
    slug = LEAGUE_SLUG[league]
    if slug.startswith("tff_"):
        artifact = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
        matches, digest = tff_matches(slug)
        if artifact["data_sha256"] != digest:
            raise ValueError("TFF schedule and score artifact differ")
    else:
        artifact = json.loads((ROOT / "data/model/goal_model.json").read_text(encoding="utf-8"))
        matches = [row for row in read_matches() if row["competition"] == league]
        digest = hashlib.sha256((ROOT / "data/matches_curated.csv").read_bytes()).hexdigest()
        if artifact["data_sha256"] != digest:
            raise ValueError("League schedule and score artifact differ")
    return matches, artifact, digest


def chronological_rows(matches: list[dict], prior: float, half_life: float,
                       external_dates: dict[str, list[date]] | None = None) -> list[dict]:
    model = RunningLeague(prior, half_life)
    history: dict[str, list[date]] = defaultdict(list)
    by_day: dict[date, list[dict]] = defaultdict(list)
    for row in matches:
        by_day[row["match_date"]].append(row)
    predictions = []
    for day in sorted(by_day):
        for row in by_day[day]:
            _, _, base_home, base_away = model.predict(row)
            if external_dates is None:
                features = schedule_features(history, row["home"], row["away"], day)
            else:
                combined = {team: sorted(history.get(team, []) + external_dates.get(team, []))
                            for team in (row["home"], row["away"])}
                features = schedule_features(combined, row["home"], row["away"], day)
            if row["season"] in ("2024-25", "2025-26"):
                predictions.append({"season": row["season"], "date": str(day),
                                    "base_home": base_home, "base_away": base_away,
                                    "goals_home": row["goals_home"],
                                    "goals_away": row["goals_away"], **features})
        for row in by_day[day]:
            model.update(row)
            history[row["home"]].append(day)
            history[row["away"]].append(day)
    return predictions


def evaluate(rows: list[dict], season: str, temperature: float,
             rest_weight: float, congestion_weight: float) -> dict:
    selected = [row for row in rows if row["season"] == season]
    losses, score_losses = [], []
    for row in selected:
        home, away = adjusted_rates(row["base_home"], row["base_away"], row,
                                    rest_weight, congestion_weight)
        result, scores = calibrated_score_probabilities(home, away, temperature)
        target = 0 if row["goals_home"] > row["goals_away"] else 1 if row["goals_home"] == row["goals_away"] else 2
        losses.append(-math.log(max(result[target], 1e-12)))
        score_probability = next((p for h, a, p in scores
                                  if h == row["goals_home"] and a == row["goals_away"]), 1e-12)
        score_losses.append(-math.log(max(score_probability, 1e-12)))
    return {"matches": len(selected), "one_x_two_log_loss": sum(losses) / len(selected),
            "exact_score_log_loss": sum(score_losses) / len(selected)}


def train(league: str) -> dict:
    matches, artifact, digest = load_league(league)
    rows = chronological_rows(matches, artifact["prior_goals"], artifact["half_life_days"])
    candidates = [(evaluate(rows, "2024-25", artifact["temperature"], rest, count)["one_x_two_log_loss"],
                   rest, count) for rest in WEIGHTS for count in WEIGHTS]
    _, rest_weight, congestion_weight = min(candidates)
    baseline = evaluate(rows, "2025-26", artifact["temperature"], 0.0, 0.0)
    selected = evaluate(rows, "2025-26", artifact["temperature"], rest_weight, congestion_weight)
    improves = (selected["one_x_two_log_loss"] + 1e-4 < baseline["one_x_two_log_loss"]
                and selected["exact_score_log_loss"] + 1e-4 < baseline["exact_score_log_loss"])
    output = {"model": "league_schedule_context_v1", "league": league,
              "source_data_sha256": digest, "base_model": artifact["model"],
              "selected_on_validation": {"rest_weight": rest_weight,
                                         "congestion_weight": congestion_weight,
                                         "one_x_two_log_loss": min(candidates)[0]},
              "test_baseline": baseline, "test_schedule": selected,
              "heldout_both_metrics_improve": improves,
              "active_in_score_forecast": False,
              "coverage": "League matches only; actual rest may be shorter and workload higher",
              "limitations": ["Cup, continental, national-team and friendly matches not included",
                              "No player minutes or travel distance", "No causal fatigue inference",
                              "Activation requires multi-competition schedule coverage"]}
    path = ROOT / "data/model" / f"{LEAGUE_SLUG[league]}_schedule.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(path), "selected": output["selected_on_validation"],
            "baseline": baseline, "schedule": selected,
            "heldout_both_metrics_improve": improves,
            "active_in_score_forecast": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=tuple(LEAGUE_SLUG), required=True)
    args = parser.parse_args()
    print(json.dumps(train(args.league), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
