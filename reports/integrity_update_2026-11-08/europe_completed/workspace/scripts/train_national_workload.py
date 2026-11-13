"""Test observed Turkey player-minute load using sourced TFF starting elevens.

This is a partial workload association, not total fatigue. Official postmatch
elevens are used as if confirmed before kickoff; unknown foreign minutes are
not asserted to be zero. Coverage prevents automatic live activation.
"""

import argparse
import json
import math
from collections import defaultdict

from national_workload import load_minutes, player_load
from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities
from train_lineup_impact import load_source


def metrics(rows, weight, temperature):
    losses, scores = [], []
    for row in rows:
        advantage = weight * (row["away_minutes"] - row["home_minutes"]) / 990
        home, away = row["base_home"] * math.exp(advantage), row["base_away"] * math.exp(-advantage)
        result, distribution = calibrated_score_probabilities(home, away, temperature)
        h, a = row["goals_home"], row["goals_away"]
        target = 0 if h > a else 1 if h == a else 2
        losses.append(-math.log(max(result[target], 1e-12)))
        scores.append(-math.log(max(next((p for gh, ga, p in distribution if gh == h and ga == a), 0), 1e-12)))
    return {"matches": len(rows), "one_x_two_log_loss": sum(losses) / len(rows),
            "exact_score_log_loss": sum(scores) / len(rows),
            "matches_with_observed_minutes": sum(r["home_minutes"] + r["away_minutes"] > 0 for r in rows)}


def train(slug):
    artifact = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
    matches, lineups, _, hashes = load_source(slug, artifact)
    by_player, report = load_minutes()
    model, days, rows = RunningLeague(artifact["prior_goals"], artifact["half_life_days"]), defaultdict(list), []
    for row in matches:
        days[row["match_date"]].append(row)
    for day in sorted(days):
        for row in days[day]:
            base_home, base_away = model.predict(row)[2:]
            players = [lineups.get((row["match_id"], side), []) for side in ("home", "away")]
            if row["season"] not in ("2025-26", "2026-27") or any(len(p) != 11 for p in players):
                continue
            loads = [sum(player_load(player, day, by_player, 14) for player in squad) for squad in players]
            rows.append({**row, "base_home": base_home, "base_away": base_away,
                         "home_minutes": loads[0], "away_minutes": loads[1]})
        for row in days[day]:
            model.update(row)
    validation = [r for r in rows if r["season"] == "2025-26"]
    test = [r for r in rows if r["season"] == "2026-27"]
    candidates = [{"weight": w, **metrics(validation, w, artifact["temperature"])} for w in (0., .025, .05, .1, .2)]
    selected = min(candidates, key=lambda c: c["exact_score_log_loss"])["weight"]
    output = {"model": "observed_turkey_national_minutes_association_v1", "score_data_sha256": artifact["data_sha256"],
              "national_minutes_sha256": report["csv_sha256"], "lineup_hashes": hashes,
              "validation_season": "2025-26", "test_season": "2026-27", "validation_candidates": candidates,
              "selected_weight": selected, "test_baseline": metrics(test, 0., artifact["temperature"]),
              "test_workload": metrics(test, selected, artifact["temperature"]),
              "active_in_score_forecast": False,
              "limitations": ["Only observed Turkey senior-team minutes; other countries absent",
                              "Actual match elevens represent a conditional confirmed-XI scenario",
                              "2026/27 test is an incomplete season; load is an observational lower bound"]}
    path = ROOT / "data/model" / f"{slug}_national_workload.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(path), "weight": selected, "baseline": output["test_baseline"],
                      "workload": output["test_workload"]}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), required=True)
    args = parser.parse_args()
    train("tff_" + args.competition)
