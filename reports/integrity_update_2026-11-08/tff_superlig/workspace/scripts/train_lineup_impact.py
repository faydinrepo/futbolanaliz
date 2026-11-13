"""Test whether official starting elevens improve the chronological goal model.

Only information from earlier match dates estimates each starter's scoring
rate. Weight selection uses late 2025/26; 2026/27 is held out for reporting.
Postmatch TFF lineups stand in for lineups that would have been confirmed just
before kickoff; they are never used to claim an earlier injury forecast.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date

from train_goal_model import ROOT, RunningLeague, calibrated_score_probabilities


PRIOR_STARTS = 8.0
PRIOR_PLAYER_GOALS_PER_START = 1.35 / 11
TEAM_PRIOR_GAMES = 4.0
WEIGHTS = (0.0, 0.25, 0.5, 1.0, 1.5)


def load_source(slug: str, artifact: dict) -> tuple[list[dict], dict, dict, dict]:
    folder = ROOT / "data" / slug
    source = folder / "matches_verified.csv"
    if hashlib.sha256(source.read_bytes()).hexdigest() != artifact["data_sha256"]:
        raise ValueError("Score model and TFF fixture source differ")
    with source.open(encoding="utf-8", newline="") as file:
        matches = [{"match_date": date.fromisoformat(row["date"]), "season": row["season"],
                    "match_id": row["tff_match_id"], "home": row["home_id"],
                    "away": row["away_id"], "goals_home": int(row["ft_home"]),
                    "goals_away": int(row["ft_away"])}
                   for row in csv.DictReader(file) if row["prediction_eligible"] == "1"]
    lineups, goals, hashes = {}, Counter(), {}
    for season in ("2025-26", "2026-27"):
        report = json.loads((folder / f"lineups_{season}_report.json").read_text(encoding="utf-8"))
        path = folder / f"lineups_{season}.csv"
        if hashlib.sha256(path.read_bytes()).hexdigest() != report["lineup_csv_sha256"]:
            raise ValueError("Lineup table differs from its pinned report")
        hashes[season] = report["lineup_csv_sha256"]
        with path.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                lineups.setdefault((row["tff_match_id"], row["side"]), []).append(row["player_id"])
        with (folder / f"events_{season}_players.csv").open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                if row["type"] == "goal" and row["player_id"]:
                    goals[row["tff_match_id"], row["side"], row["player_id"]] += 1
    return sorted(matches, key=lambda row: (row["match_date"], row["match_id"])), lineups, goals, hashes


def lineup_strength(players: list[str], team: str, history: dict) -> float:
    return sum((PRIOR_STARTS * PRIOR_PLAYER_GOALS_PER_START
                + history.get((team, player), [0, 0])[1])
               / (PRIOR_STARTS + history.get((team, player), [0, 0])[0])
               for player in players)


def chronological_features(matches: list[dict], lineups: dict, goals: dict,
                           artifact: dict) -> list[dict]:
    model = RunningLeague(artifact["prior_goals"], artifact["half_life_days"])
    player_history: dict[tuple[str, str], list[int]] = {}
    team_strength: dict[str, list[float]] = {}
    by_day: dict[date, list[dict]] = defaultdict(list)
    for row in matches:
        by_day[row["match_date"]].append(row)
    predictions = []
    for day in sorted(by_day):
        staged = []
        for row in by_day[day]:
            _, _, base_home, base_away = model.predict(row)
            this_lineup = {side: lineups.get((row["match_id"], side), [])
                           for side in ("home", "away")}
            feature = {}
            if all(len(this_lineup[side]) == 11 for side in ("home", "away")):
                for side in ("home", "away"):
                    team = row[side]
                    strength = lineup_strength(this_lineup[side], team, player_history)
                    previous_sum, previous_games = team_strength.get(team, [0.0, 0.0])
                    reference = (TEAM_PRIOR_GAMES * 1.35 + previous_sum) / (
                        TEAM_PRIOR_GAMES + previous_games)
                    feature[side] = max(-0.5, min(0.5, math.log(strength / reference)))
                if row["season"] in ("2025-26", "2026-27"):
                    predictions.append({"season": row["season"], "date": str(day),
                                        "base_home": base_home, "base_away": base_away,
                                        "feature_home": feature["home"],
                                        "feature_away": feature["away"],
                                        "goals_home": row["goals_home"],
                                        "goals_away": row["goals_away"]})
            staged.append((row, this_lineup, base_home, base_away))
        for row, this_lineup, _, _ in staged:
            for side in ("home", "away"):
                players = this_lineup[side]
                if len(players) != 11:
                    continue
                team = row[side]
                strength = lineup_strength(players, team, player_history)
                state = team_strength.setdefault(team, [0.0, 0.0])
                state[0] += strength
                state[1] += 1
                for player in players:
                    item = player_history.setdefault((team, player), [0, 0])
                    item[0] += 1
                    item[1] += goals[row["match_id"], side, player]
            model.update(row)
    return predictions


def evaluate(rows: list[dict], selected: list[dict], weight: float,
             temperature: float) -> dict:
    losses, score_losses = [], []
    for row in selected:
        home = min(4.0, max(0.2, row["base_home"] * math.exp(weight * row["feature_home"])))
        away = min(4.0, max(0.2, row["base_away"] * math.exp(weight * row["feature_away"])))
        result, scores = calibrated_score_probabilities(home, away, temperature)
        target = 0 if row["goals_home"] > row["goals_away"] else 1 if row["goals_home"] == row["goals_away"] else 2
        losses.append(-math.log(max(result[target], 1e-12)))
        score_probability = next((p for h, a, p in scores
                                  if (h, a) == (row["goals_home"], row["goals_away"])), 1e-12)
        score_losses.append(-math.log(max(score_probability, 1e-12)))
    return {"matches": len(selected), "one_x_two_log_loss": sum(losses) / len(selected),
            "exact_score_log_loss": sum(score_losses) / len(selected)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), required=True)
    args = parser.parse_args()
    slug = "tff_superlig" if args.competition == "superlig" else "tff_1lig"
    artifact = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
    matches, lineups, goals, hashes = load_source(slug, artifact)
    rows = chronological_features(matches, lineups, goals, artifact)
    previous = [row for row in rows if row["season"] == "2025-26"]
    test = [row for row in rows if row["season"] == "2026-27"]
    split_day = previous[len(previous) * 2 // 3]["date"]
    validation = [row for row in previous if row["date"] >= split_day]
    if len(validation) < 50 or len(test) < 50:
        raise ValueError("Too few complete lineups for chronological validation/test")
    candidates = [(evaluate(rows, validation, weight, artifact["temperature"])["one_x_two_log_loss"], weight)
                  for weight in WEIGHTS]
    _, weight = min(candidates)
    base = evaluate(rows, test, 0.0, artifact["temperature"])
    selected = evaluate(rows, test, weight, artifact["temperature"])
    active = (selected["one_x_two_log_loss"] < base["one_x_two_log_loss"]
              and selected["exact_score_log_loss"] < base["exact_score_log_loss"])
    output = {"model": "tff_starting_lineup_goal_contribution_v1",
              "league": artifact["league"], "score_data_sha256": artifact["data_sha256"],
              "lineup_hashes": hashes, "selected_on_2025_26_validation": {
                  "weight": weight, "log_loss": min(candidates)[0], "matches": len(validation)},
              "test_2026_27_baseline": base, "test_2026_27_lineup": selected,
              "active_in_score_forecast": active,
              "method": "Prior goals per official starter compared with the team's earlier lineup strength",
              "limitations": ["Confirmed lineup only; injury and expected-lineup reports are not inferred",
                              "2026/27 test covers only currently complete match details",
                              "Historical lineup is known from postmatch pages, before-match publication time unverified"]}
    path = ROOT / "data/model" / f"{slug}_lineup_impact.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(path), "validation": output["selected_on_2025_26_validation"],
                      "baseline": base, "lineup": selected,
                      "active_in_score_forecast": active}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
