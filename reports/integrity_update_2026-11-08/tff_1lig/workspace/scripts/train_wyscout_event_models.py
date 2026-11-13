"""Chronological shot-xG, goal, shot-count and corner-count research models.

Shot quality is fitted on pre-2018 attempts only; January/February select
parameters and March onward is held out. Event features for a fixture use
only earlier match dates. The 2017/18 models are never a current-season feed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date

from build_wyscout_events import OUT, write_csv
from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities

TRAIN_END = "2018-01-01"
TEST_START = "2018-03-01"
FEATURES = ("intercept", "distance_40m", "goal_angle_pi", "header", "penalty", "free_kick")


def shot_features(row):
    forward, lateral = (100 - float(row["x"])) * 1.05, (float(row["y"]) - 50) * .68
    distance = math.hypot(forward, lateral)
    angle = abs(math.atan2(7.32 * max(forward, .001), forward ** 2 + lateral ** 2 - 3.66 ** 2))
    return (1.0, distance / 40, angle / math.pi, float(row["header"]),
            float(row["penalty"]), float(row["free_kick"]))


def sigmoid(value):
    return 1 / (1 + math.exp(-max(-30, min(30, value))))


def predict_xg(features, weights):
    return sigmoid(sum(x * w for x, w in zip(features, weights)))


def fit_shots(rows, ridge):
    weights = [-2., -2., 4., -.8, 2., -.5]
    for _ in range(250):
        gradient = [0.] * len(weights)
        for features, target in rows:
            residual = predict_xg(features, weights) - target
            for j, x in enumerate(features):
                gradient[j] += residual * x
        for j in range(len(weights)):
            weights[j] -= .6 * (gradient[j] / len(rows) + (ridge * weights[j] if j else 0))
    return weights


def shot_metrics(rows, weights=None, constant=None):
    loss, brier, bins = 0., 0., [[0., 0., 0] for _ in range(10)]
    for features, target in rows:
        p = constant if constant is not None else predict_xg(features, weights)
        loss -= target * math.log(max(p, 1e-12)) + (1 - target) * math.log(max(1 - p, 1e-12))
        brier += (p - target) ** 2
        bucket = bins[min(9, int(p * 10))]
        bucket[0] += p
        bucket[1] += target
        bucket[2] += 1
    return {"shots": len(rows), "log_loss": loss / len(rows), "brier": brier / len(rows),
            "calibration": [{"shots": n, "mean_xg": p / n, "goal_rate": y / n}
                            for p, y, n in bins if n]}


class CountHistory:
    def __init__(self, mean):
        self.mean, self.teams, self.total = mean, defaultdict(list), [0., 0., 0]

    def predict(self, home, away):
        league_h = (30 * self.mean * 1.1 + self.total[0]) / (30 + self.total[2])
        league_a = (30 * self.mean * .9 + self.total[1]) / (30 + self.total[2])
        mean = (league_h + league_a) / 2
        def team_rates(team):
            history = self.teams[team][-12:]
            return tuple((5 * mean + sum(row[k] for row in history)) / (5 + len(history)) for k in (0, 1))
        hf, ha = team_rates(home)
        af, aa = team_rates(away)
        return (max(.05, min(40, math.sqrt(hf * aa) * league_h / mean)),
                max(.05, min(40, math.sqrt(af * ha) * league_a / mean)))

    def update(self, home, away, h, a):
        self.teams[home].append((h, a))
        self.teams[away].append((a, h))
        self.total = [self.total[0] + h, self.total[1] + a, self.total[2] + 1]


def count_log_pmf(y, mean, k):
    if k >= 1e6:
        return y * math.log(mean) - mean - math.lgamma(y + 1)
    return (math.lgamma(y + k) - math.lgamma(k) - math.lgamma(y + 1) +
            k * math.log(k / (k + mean)) + y * math.log(mean / (k + mean)))


def count_metrics(rows, target, k):
    losses, errors = [], []
    for row in rows:
        rates, observed = row[target + "_rates"], row[target + "_actual"]
        losses.append(-sum(count_log_pmf(y, mu, k) for y, mu in zip(observed, rates)))
        errors.append(abs(sum(rates) - sum(observed)))
    return {"matches": len(rows), "joint_count_log_loss": sum(losses) / len(rows),
            "total_count_mae": sum(errors) / len(rows)}


def goal_metrics(rows, blend):
    losses, scores, totals, btts = [], [], [], []
    for row in rows:
        h, a = row["goals_actual"]
        rates = [(1 - blend) * base + blend * xg for base, xg in zip(row["goal_rates"], row["xg_rates"])]
        p, distribution = calibrated_score_probabilities(*rates, 1.)
        target = 0 if h > a else 1 if h == a else 2
        losses.append(-math.log(max(1e-12, p[target])))
        scores.append(-sum(count_log_pmf(y, mu, 1e6) for y, mu in zip((h, a), rates)))
        totals.append((sum(prob for gh, ga, prob in distribution if gh + ga >= 3) - int(h + a >= 3)) ** 2)
        btts.append((sum(prob for gh, ga, prob in distribution if gh and ga) - int(h > 0 and a > 0)) ** 2)
    return {"matches": len(rows), "one_x_two_log_loss": sum(losses) / len(rows),
            "exact_score_log_loss": sum(scores) / len(rows), "over_2_5_brier": sum(totals) / len(rows),
            "btts_brier": sum(btts) / len(rows)}


def chronological_predictions(matches):
    models, groups = {}, defaultdict(list)
    for row in matches:
        groups[row["date"]].append(row)
    rows = []
    for day in sorted(groups):
        for row in groups[day]:
            league = row["competition"]
            if league not in models:
                models[league] = (RunningLeague(8., 180.), RunningLeague(8., 180.), CountHistory(12.), CountHistory(5.))
            goal, xg, shot, corner = models[league]
            fixture = {"match_date": date.fromisoformat(day), "home": row["home_id"], "away": row["away_id"]}
            rates = goal.predict(fixture)[2:]
            quality = xg.predict(fixture)[2:]
            if day >= TRAIN_END:
                rows.append({"competition": league, "date": day, "home": row["home"], "away": row["away"],
                             "goal_rates": rates, "xg_rates": quality,
                             "goals_actual": (int(row["home_goals"]), int(row["away_goals"])),
                             "shots_rates": shot.predict(fixture["home"], fixture["away"]),
                             "corners_rates": corner.predict(fixture["home"], fixture["away"]),
                             "shots_actual": (int(row["home_shots"]), int(row["away_shots"])),
                             "corners_actual": (int(row["home_corners"]), int(row["away_corners"]))})
        for row in groups[day]:
            goal, xg, shot, corner = models[row["competition"]]
            fixture = {"match_date": date.fromisoformat(day), "home": row["home_id"], "away": row["away_id"]}
            goal.update({**fixture, "goals_home": int(row["home_goals"]), "goals_away": int(row["away_goals"])})
            xg.update({**fixture, "goals_home": float(row["home_xg"]), "goals_away": float(row["away_xg"])})
            for model, field in ((shot, "shots"), (corner, "corners")):
                model.update(fixture["home"], fixture["away"], int(row[f"home_{field}"]), int(row[f"away_{field}"]))
    return rows


def main():
    report = json.loads((OUT / "coverage.json").read_text(encoding="utf-8"))
    for name, key in (("match_metrics.csv", "metrics_sha256"), ("shots.csv", "shots_sha256")):
        if hashlib.sha256((OUT / name).read_bytes()).hexdigest() != report[key]:
            raise ValueError("Wyscout derived source hash changed")
    with (OUT / "match_metrics.csv").open(encoding="utf-8", newline="") as f:
        matches = [r for r in csv.DictReader(f) if r["coverage_status"] == "complete"]
    accepted = {r["match_id"] for r in matches}
    with (OUT / "shots.csv").open(encoding="utf-8", newline="") as f:
        shots = [r for r in csv.DictReader(f) if r["match_id"] in accepted]
    split = {"train": [], "validation": [], "test": []}
    for row in shots:
        part = "train" if row["date"] < TRAIN_END else "validation" if row["date"] < TEST_START else "test"
        split[part].append((shot_features(row), int(row["goal"])))
    candidates = []
    for ridge in (.001, .01):
        weights = fit_shots(split["train"], ridge)
        metrics = shot_metrics(split["validation"], weights)
        candidates.append({"ridge": ridge, "weights": weights, "validation": metrics})
    selected = min(candidates, key=lambda c: c["validation"]["log_loss"])
    train_rate = sum(y for _, y in split["train"]) / len(split["train"])
    xgs = defaultdict(float)
    for row in shots:
        xgs[row["match_id"], row["team_id"]] += predict_xg(shot_features(row), selected["weights"])
    for row in matches:
        for side in ("home", "away"):
            row[side + "_xg"] = round(xgs[row["match_id"], row[side + "_id"]], 6)
        row["xg_definition"] = "derived_distance_angle_logistic_pre_2018_fit"
    write_csv(OUT / "event_features.csv", matches)
    predictions = chronological_predictions(matches)
    validation = [r for r in predictions if r["date"] < TEST_START]
    test = [r for r in predictions if r["date"] >= TEST_START]
    blends = [{"xg_weight": w, **goal_metrics(validation, w)} for w in (0., .25, .5, .75, 1.)]
    best_blend = min(blends, key=lambda c: c["exact_score_log_loss"])["xg_weight"]
    count_models = {}
    for target in ("shots", "corners"):
        options = [{"k": k, **count_metrics(validation, target, k)} for k in (1., 2., 4., 8., 16., 32., 1e6)]
        best = min(options, key=lambda c: c["joint_count_log_loss"])["k"]
        count_models[target] = {"validation_candidates": options, "selected_k": best,
                                "test_poisson": count_metrics(test, target, 1e6),
                                "test_selected": count_metrics(test, target, best)}
    results = {"model": "wyscout_2017_18_xg_shots_corners_research_v1",
               "source_metrics_sha256": report["metrics_sha256"], "source_shots_sha256": report["shots_sha256"],
               "event_features_sha256": hashlib.sha256((OUT / "event_features.csv").read_bytes()).hexdigest(),
               "train_before": TRAIN_END, "validation_before": TEST_START, "test_from": TEST_START,
               "shot_model": {"features": FEATURES, "candidates": candidates, "selected_ridge": selected["ridge"],
                              "weights": selected["weights"], "train_shots": len(split["train"]),
                              "test": shot_metrics(split["test"], selected["weights"]),
                              "test_constant_reference": shot_metrics(split["test"], constant=train_rate)},
               "goal_model": {"validation_candidates": blends, "selected_xg_weight": best_blend,
                              "test_poisson": goal_metrics(test, 0.), "test_xg": goal_metrics(test, best_blend)},
               "count_models": count_models,
               "test_by_league": {league: {"goals_baseline": goal_metrics([r for r in test if r["competition"] == league], 0.),
                                           "goals_xg": goal_metrics([r for r in test if r["competition"] == league], best_blend)}
                                  for league in sorted({r["competition"] for r in test})},
               "active_in_current_score_forecast": False,
               "excluded_matches": report["matches"] - len(matches),
               "limitations": ["Full 2017/18 season only; no current or 2021-26 league event coverage",
                               "Matches with event-score mismatch excluded, not treated as zero events",
                               "xG is an independently fitted research model, not Wyscout or StatsBomb provider xG",
                               "Single-season temporal test does not establish multi-season generalization"]}
    output = ROOT / "data/model/wyscout_event_models.json"
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    backtest = []
    for row in test:
        item = {k: row[k] for k in ("competition", "date", "home", "away")}
        for side, index in (("home", 0), ("away", 1)):
            item[side + "_expected_goals"] = round((1 - best_blend) * row["goal_rates"][index] + best_blend * row["xg_rates"][index], 6)
            for target in ("shots", "corners"):
                item[side + "_expected_" + target] = round(row[target + "_rates"][index], 6)
                item[side + "_actual_" + target] = row[target + "_actual"][index]
        backtest.append(item)
    write_csv(OUT / "event_backtest.csv", backtest)
    print(json.dumps({"output": str(output), "shot_test": results["shot_model"]["test"],
                      "goals": results["goal_model"], "counts": count_models}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
