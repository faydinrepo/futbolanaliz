"""Evaluate score-derived football markets on untouched 2025/26 results.

The baseline is each market's 2024/25 league frequency with one pseudo-count
per selection. No parameter is selected using the test season.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from market_odds import market_probabilities
from train_goal_model import calibrated_score_probabilities


ROOT = Path(__file__).resolve().parents[1]
MARKETS = ("result", "total_goals_2_5", "both_teams_score",
           "result_and_total_goals_2_5", "result_and_btts",
           "total_goals_2_5_and_btts")
SOURCES = (
    ("data/model/backtest_predictions.csv", "data/model/goal_model.json"),
    ("data/model/tff_superlig_backtest.csv", "data/model/tff_superlig_model.json"),
    ("data/model/tff_1lig_backtest.csv", "data/model/tff_1lig_model.json"),
)


def evaluate(rows: list[dict], temperature: float) -> dict:
    validation = [row for row in rows if row["season"] == "2024-25"]
    test = [row for row in rows if row["season"] == "2025-26"]
    if not validation or not test:
        raise ValueError("Both validation and held-out test seasons are required")
    report = {}
    for market in MARKETS:
        options = tuple(market_probabilities([(0, 0, 1.0)], market))
        counts = Counter()
        for row in validation:
            actual = market_probabilities(
                [(int(row["goals_home"]), int(row["goals_away"]), 1.0)], market)
            counts[next(option for option, probability in actual.items() if probability)] += 1
        baseline = {option: (counts[option] + 1) / (len(validation) + len(options))
                    for option in options}
        totals = Counter()
        for row in test:
            _, scores = calibrated_score_probabilities(
                float(row["expected_goals_home"]), float(row["expected_goals_away"]),
                temperature)
            forecast = market_probabilities(scores, market)
            actual = market_probabilities(
                [(int(row["goals_home"]), int(row["goals_away"]), 1.0)], market)
            winner = next(option for option, probability in actual.items() if probability)
            totals["model_log_loss"] -= math.log(max(forecast[winner], 1e-12))
            totals["baseline_log_loss"] -= math.log(baseline[winner])
            totals["model_brier"] += sum((forecast[option] - actual[option]) ** 2
                                         for option in options)
            totals["baseline_brier"] += sum((baseline[option] - actual[option]) ** 2
                                            for option in options)
        report[market] = {"test_matches": len(test), "selections": len(options),
                          **{key: round(totals[key] / len(test), 5)
                             for key in ("model_log_loss", "baseline_log_loss",
                                         "model_brier", "baseline_brier")}}
    return report


def main() -> None:
    output = {"validation_season": "2024-25", "test_season": "2025-26",
              "baseline": "Validation-season league frequency with one pseudo-count per selection",
              "markets": {}, "sources": []}
    for csv_name, model_name in SOURCES:
        csv_path, model_path = ROOT / csv_name, ROOT / model_name
        with csv_path.open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
        model = json.loads(model_path.read_text(encoding="utf-8"))
        output["sources"].append({"backtest_file": csv_name,
                                  "backtest_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                                  "model_file": model_name,
                                  "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest()})
        leagues = sorted({row["competition"] for row in rows})
        for league in leagues:
            output["markets"][league] = evaluate(
                [row for row in rows if row["competition"] == league],
                model["temperature"])
    destination = ROOT / "data/model/market_backtest.json"
    destination.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"Wrote {destination} for {len(output['markets'])} leagues")


if __name__ == "__main__":
    main()
