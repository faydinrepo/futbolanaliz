"""Held-out comparison of a shared-pace bivariate negative binomial score law.

The same chronological team-strength model supplies goal rates. Dispersion is
selected only on 2024/25; 2025/26 remains untouched until the final test.
"""

from __future__ import annotations

import hashlib
import json
import math

from train_goal_model import (CURATED, GOAL_LIMIT, ROOT, outcome_index, read_matches,
                              run, score_probabilities, temperature_scale)


DISPERSION = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 1000000.0)


def bivariate_scores(home_rate: float, away_rate: float, k: float) -> list[tuple[int, int, float]]:
    if k >= 1000000:
        return score_probabilities(home_rate, away_rate)[1]
    denominator = k + home_rate + away_rate
    values = []
    for home in range(GOAL_LIMIT + 1):
        for away in range(GOAL_LIMIT + 1):
            log_probability = (math.lgamma(k + home + away) - math.lgamma(k)
                               - math.lgamma(home + 1) - math.lgamma(away + 1)
                               + k * math.log(k / denominator)
                               + home * math.log(home_rate / denominator)
                               + away * math.log(away_rate / denominator))
            values.append((home, away, math.exp(log_probability)))
    total = sum(value for _, _, value in values)
    return [(home, away, value / total) for home, away, value in values]


def evaluate(rows: list[dict], k: float, temperature: float) -> dict:
    score_loss = outcome_loss = over_brier = btts_brier = 0.0
    for row in rows:
        scores = bivariate_scores(row["expected_goals_home"], row["expected_goals_away"], k)
        outcomes = [sum(prob for home, away, prob in scores if outcome_index(home, away) == result)
                    for result in range(3)]
        calibrated = temperature_scale(outcomes, temperature)
        score = next((prob * calibrated[outcome_index(home, away)] / outcomes[outcome_index(home, away)]
                      for home, away, prob in scores
                      if home == row["goals_home"] and away == row["goals_away"]), 1e-12)
        score_loss -= math.log(max(score, 1e-12))
        outcome_loss -= math.log(max(calibrated[row["outcome"]], 1e-12))
        over = sum(prob * calibrated[outcome_index(home, away)] / outcomes[outcome_index(home, away)]
                   for home, away, prob in scores if home + away >= 3)
        btts = sum(prob * calibrated[outcome_index(home, away)] / outcomes[outcome_index(home, away)]
                   for home, away, prob in scores if home and away)
        over_brier += (over - int(row["goals_home"] + row["goals_away"] >= 3)) ** 2
        btts_brier += (btts - int(bool(row["goals_home"] and row["goals_away"]))) ** 2
    size = len(rows)
    return {"matches": size, "exact_score_log_loss": score_loss / size,
            "one_x_two_log_loss": outcome_loss / size,
            "over_2_5_brier": over_brier / size, "btts_brier": btts_brier / size}


def main() -> None:
    artifact = json.loads((ROOT / "data/model/goal_model.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(CURATED.read_bytes()).hexdigest()
    if artifact["data_sha256"] != digest:
        raise ValueError("Rebuild the base goal model before testing distributions")
    predictions, _ = run(read_matches(), artifact["prior_goals"], artifact["half_life_days"])
    validation = [row for row in predictions if row["season"] == "2024-25"]
    test = [row for row in predictions if row["season"] == "2025-26"]
    candidates = {str(k): evaluate(validation, k, artifact["temperature"]) for k in DISPERSION}
    selected = min(DISPERSION, key=lambda k: candidates[str(k)]["exact_score_log_loss"])
    baseline = evaluate(test, 1000000.0, artifact["temperature"])
    alternative = evaluate(test, selected, artifact["temperature"])
    improved = (alternative["exact_score_log_loss"] < baseline["exact_score_log_loss"] - 1e-4 and
                alternative["one_x_two_log_loss"] < baseline["one_x_two_log_loss"] - 1e-4 and
                alternative["over_2_5_brier"] < baseline["over_2_5_brier"] - 1e-4 and
                alternative["btts_brier"] < baseline["btts_brier"] - 1e-4)
    report = {"model": "shared_gamma_bivariate_negative_binomial_experiment",
              "data_sha256": digest, "selected_on": "2024-25", "tested_on": "2025-26",
              "dispersion_candidates": candidates, "selected_k": selected,
              "test_poisson": baseline, "test_bivariate_negative_binomial": alternative,
              "all_four_metrics_improve": improved,
              "active_in_score_forecast": False,
              "note": "Score-only experiment; current xG/event coverage is insufficient for a live xG model."}
    output = ROOT / "data/model/bivariate_negative_binomial_experiment.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("selected_k", "test_poisson",
                                              "test_bivariate_negative_binomial",
                                              "all_four_metrics_improve")}, indent=2))


if __name__ == "__main__":
    main()
