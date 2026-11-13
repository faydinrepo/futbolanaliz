"""Replay a held-out historical fixture with xG, shot and corner distributions."""

import argparse
import csv
import hashlib
import json
import math
from datetime import date

from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities
from train_wyscout_event_models import CountHistory, count_log_pmf


def replay(match_id):
    model = json.loads((ROOT / "data/model/wyscout_event_models.json").read_text(encoding="utf-8"))
    source = ROOT / "data/wyscout/event_features.csv"
    if hashlib.sha256(source.read_bytes()).hexdigest() != model["event_features_sha256"]:
        raise ValueError("Event source differs from tested models")
    with source.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    fixtures = [r for r in rows if r["match_id"] == match_id]
    if len(fixtures) != 1:
        raise ValueError("Unknown or unverified Wyscout match ID")
    fixture = fixtures[0]
    if fixture["date"] < model["test_from"]:
        raise ValueError("Historical replay is available only after validation has ended")
    history = sorted([r for r in rows if r["competition"] == fixture["competition"] and r["date"] < fixture["date"]],
                     key=lambda r: (r["date"], r["match_id"]))
    goal, xg, shot, corner = RunningLeague(8., 180.), RunningLeague(8., 180.), CountHistory(12.), CountHistory(5.)
    for row in history:
        event = {"match_date": date.fromisoformat(row["date"]), "home": row["home_id"], "away": row["away_id"]}
        goal.update({**event, "goals_home": int(row["home_goals"]), "goals_away": int(row["away_goals"])})
        xg.update({**event, "goals_home": float(row["home_xg"]), "goals_away": float(row["away_xg"])})
        for counter, field in ((shot, "shots"), (corner, "corners")):
            counter.update(event["home"], event["away"], int(row[f"home_{field}"]), int(row[f"away_{field}"]))
    event = {"match_date": date.fromisoformat(fixture["date"]), "home": fixture["home_id"], "away": fixture["away_id"]}
    weight = model["goal_model"]["selected_xg_weight"]
    rates = [(1 - weight) * base + weight * quality for base, quality in zip(goal.predict(event)[2:], xg.predict(event)[2:])]
    probabilities, distribution = calibrated_score_probabilities(*rates, 1.)
    output = {"status": "historical_pre_match_replay", "competition": fixture["competition"],
              "date": fixture["date"], "home": fixture["home"], "away": fixture["away"],
              "expected_goals": dict(zip(("home", "away"), rates)),
              "one_x_two": dict(zip(("home", "draw", "away"), probabilities)),
              "top_scores": [{"home": h, "away": a, "probability": p}
                             for h, a, p in sorted(distribution, key=lambda r: r[2], reverse=True)[:5]],
              "source": "Wyscout open data, CC BY 4.0; Pappalardo & Massucco (2019)",
              "source_sha256": model["event_features_sha256"],
              "last_history_date": max(r["date"] for r in history),
              "xg_weight": weight, "current_season_forecast": False}
    for target, counter, lines in (("shots", shot, (19, 23, 27)), ("corners", corner, (8, 9, 10))):
        h, a = counter.predict(event["home"], event["away"])
        k = model["count_models"][target]["selected_k"]
        upper = max(lines)
        # Exact convolution for the required CDF; no omitted-tail renormalization.
        ph = [math.exp(count_log_pmf(y, h, k)) for y in range(upper + 1)]
        pa = [math.exp(count_log_pmf(y, a, k)) for y in range(upper + 1)]
        output[target] = {"expected_home": h, "expected_away": a, "dispersion_k": k,
                          "total_over": {str(line + .5): 1 - sum(ph[i] * pa[j] for i in range(line + 1)
                                                                               for j in range(line + 1 - i)) for line in lines}}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--match-id", required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.match_id), ensure_ascii=False, indent=2))
