"""Chronologically test venue and head-to-head goal residuals against the base model.

The 2024/25 season selects context weights; 2025/26 is untouched until the
weights are fixed. Fixtures on the same date are predicted before updating.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities


CONTEXT_PRIOR = 12.0
VENUE_WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)
H2H_WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)


class ResidualHistory:
    def __init__(self, half_life_days: float) -> None:
        self.half_life_days = half_life_days
        self.rows: dict[str, dict] = {}

    def item(self, key: str, day: date) -> dict:
        item = self.rows.setdefault(key, {"date": str(day), "goals": 0.0,
                                          "expected": 0.0, "games": 0.0})
        previous = date.fromisoformat(item["date"])
        if day > previous:
            factor = 0.5 ** ((day - previous).days / self.half_life_days)
            for field in ("goals", "expected", "games"):
                item[field] *= factor
            item["date"] = str(day)
        return item

    def residual(self, key: str, day: date) -> float:
        item = self.item(key, day)
        return math.log((CONTEXT_PRIOR + item["goals"])
                        / (CONTEXT_PRIOR + item["expected"]))

    def update(self, key: str, day: date, goals: int, expected: float) -> None:
        item = self.item(key, day)
        item["goals"] += goals
        item["expected"] += expected
        item["games"] += 1


def features(venue: ResidualHistory, h2h: ResidualHistory, row: dict) -> tuple[float, float, float, float]:
    day, home, away = row["match_date"], row["home"], row["away"]
    return (venue.residual(f"{home}|home|for", day)
            + venue.residual(f"{away}|away|against", day),
            venue.residual(f"{away}|away|for", day)
            + venue.residual(f"{home}|home|against", day),
            h2h.residual(f"{home}|{away}", day),
            h2h.residual(f"{away}|{home}", day))


def update_histories(venue: ResidualHistory, h2h: ResidualHistory, row: dict,
                     base_home: float, base_away: float) -> None:
    day, home, away = row["match_date"], row["home"], row["away"]
    goals_home, goals_away = row["goals_home"], row["goals_away"]
    for key, goals, expected in (
        (f"{home}|home|for", goals_home, base_home),
        (f"{home}|home|against", goals_away, base_away),
        (f"{away}|away|for", goals_away, base_away),
        (f"{away}|away|against", goals_home, base_home),
    ):
        venue.update(key, day, goals, expected)
    h2h.update(f"{home}|{away}", day, goals_home, base_home)
    h2h.update(f"{away}|{home}", day, goals_away, base_away)


def adjusted_rates(base_home: float, base_away: float, context: tuple[float, ...],
                   venue_weight: float, h2h_weight: float) -> tuple[float, float]:
    home = base_home * math.exp(venue_weight * context[0] + h2h_weight * context[2])
    away = base_away * math.exp(venue_weight * context[1] + h2h_weight * context[3])
    return min(4.0, max(0.2, home)), min(4.0, max(0.2, away))


def tff_matches(slug: str) -> tuple[list[dict], str]:
    source = ROOT / "data" / slug / "matches_verified.csv"
    with source.open(encoding="utf-8", newline="") as file:
        rows = [{"season": row["season"], "match_date": date.fromisoformat(row["date"]),
                 "home": row["home_id"], "away": row["away_id"],
                 "goals_home": int(row["ft_home"]), "goals_away": int(row["ft_away"])}
                for row in csv.DictReader(file) if row["prediction_eligible"] == "1"]
    return sorted(rows, key=lambda row: (row["match_date"], row["home"], row["away"])), hashlib.sha256(source.read_bytes()).hexdigest()


def chronological_rows(matches: list[dict], prior: float, half_life: float) -> tuple[list[dict], ResidualHistory, ResidualHistory]:
    model = RunningLeague(prior, half_life)
    venue, h2h = ResidualHistory(half_life), ResidualHistory(half_life)
    by_day: dict[date, list[dict]] = defaultdict(list)
    for row in matches:
        by_day[row["match_date"]].append(row)
    predictions = []
    for day in sorted(by_day):
        staged = []
        for row in by_day[day]:
            _, _, base_home, base_away = model.predict(row)
            context = features(venue, h2h, row)
            staged.append((row, base_home, base_away, context))
            if row["season"] in ("2024-25", "2025-26"):
                predictions.append({"season": row["season"], "base_home": base_home,
                                    "base_away": base_away, "context": context,
                                    "goals_home": row["goals_home"],
                                    "goals_away": row["goals_away"]})
        for row, base_home, base_away, _ in staged:
            update_histories(venue, h2h, row, base_home, base_away)
            model.update(row)
    return predictions, venue, h2h


def evaluate(rows: list[dict], season: str, temperature: float,
             venue_weight: float, h2h_weight: float) -> dict:
    selected = [row for row in rows if row["season"] == season]
    losses, score_losses = [], []
    for row in selected:
        home, away = adjusted_rates(row["base_home"], row["base_away"], row["context"],
                                    venue_weight, h2h_weight)
        outcomes, scores = calibrated_score_probabilities(home, away, temperature)
        target = 0 if row["goals_home"] > row["goals_away"] else 1 if row["goals_home"] == row["goals_away"] else 2
        losses.append(-math.log(max(outcomes[target], 1e-12)))
        score_probability = next((prob for h, a, prob in scores
                                  if h == row["goals_home"] and a == row["goals_away"]), 1e-12)
        score_losses.append(-math.log(max(score_probability, 1e-12)))
    return {"matches": len(selected), "one_x_two_log_loss": sum(losses) / len(losses),
            "exact_score_log_loss": sum(score_losses) / len(score_losses)}


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), required=True)
    args = parser.parse_args()
    slug = "tff_superlig" if args.competition == "superlig" else "tff_1lig"
    artifact = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
    matches, digest = tff_matches(slug)
    if digest != artifact["data_sha256"]:
        raise ValueError("Score model and source data versions differ")
    rows, venue, h2h = chronological_rows(matches, artifact["prior_goals"], artifact["half_life_days"])
    candidates = []
    for venue_weight in VENUE_WEIGHTS:
        for h2h_weight in H2H_WEIGHTS:
            validation = evaluate(rows, "2024-25", artifact["temperature"], venue_weight, h2h_weight)
            candidates.append((validation["one_x_two_log_loss"], venue_weight, h2h_weight))
    _, venue_weight, h2h_weight = min(candidates)
    baseline = evaluate(rows, "2025-26", artifact["temperature"], 0.0, 0.0)
    selected = evaluate(rows, "2025-26", artifact["temperature"], venue_weight, h2h_weight)
    improves = selected["one_x_two_log_loss"] < baseline["one_x_two_log_loss"]
    result = {"model": "tff_context_residual_v1", "league": artifact["league"],
              "score_data_sha256": digest, "base_model": artifact["model"],
              "half_life_days": artifact["half_life_days"],
              "context_prior": CONTEXT_PRIOR,
              "selected_on_validation": {"venue_weight": venue_weight,
                                         "h2h_weight": h2h_weight,
                                         "one_x_two_log_loss": min(candidates)[0]},
              "test_baseline": baseline, "test_context": selected,
              "active_in_score_forecast": improves,
              "venue_history": venue.rows, "h2h_history": h2h.rows,
              "limitations": ["Head-to-head residuals are not proof of a psychological effect",
                              "Weights are used only if held-out 1-X-2 log loss improves"]}
    path = ROOT / "data/model" / f"{slug}_context.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(path), "weights": result["selected_on_validation"],
                      "baseline": baseline, "context": selected,
                      "active_in_score_forecast": improves}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
