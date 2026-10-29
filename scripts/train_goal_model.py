"""Train and backtest a time-ordered Poisson score model on verified-format league scores.

Usage: python scripts/train_goal_model.py
The 2024/25 season selects parameters; 2025/26 is held out for reporting.
Neither season is shuffled, and matches on the same calendar day are predicted
before any of that day's results update the model.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CURATED = ROOT / "data/matches_curated.csv"
LEAGUES = ("Premier League", "Championship", "La Liga", "Bundesliga", "Serie A", "Ligue 1")
FIRST_SEASON = "2021-22"
VALIDATION_SEASON = "2024-25"
TEST_SEASON = "2025-26"
GOAL_LIMIT = 12


def read_matches() -> list[dict]:
    enrichment = json.loads((ROOT / "data/validation/openligadb/enrichment_report.json").read_text(
        encoding="utf-8"))
    if hashlib.sha256(CURATED.read_bytes()).hexdigest() != enrichment["curated_sha256"]:
        raise ValueError("Curated table differs from the pinned enrichment report")
    rows = []
    with CURATED.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["competition"] not in LEAGUES or row["prediction_eligible"] != "1":
                continue
            row["match_date"] = date.fromisoformat(row["date"])
            row["goals_home"] = int(row["ft_home"])
            row["goals_away"] = int(row["ft_away"])
            rows.append(row)
    return sorted(rows, key=lambda row: (row["competition"], row["match_date"], row["home"], row["away"]))


def poisson(goal_count: int, rate: float) -> float:
    return math.exp(-rate + goal_count * math.log(rate) - math.lgamma(goal_count + 1))


def score_probabilities(home_rate: float, away_rate: float) -> tuple[list[float], list[tuple[int, int, float]]]:
    home_probs = [poisson(goals, home_rate) for goals in range(GOAL_LIMIT + 1)]
    away_probs = [poisson(goals, away_rate) for goals in range(GOAL_LIMIT + 1)]
    scores = [(home, away, home_probs[home] * away_probs[away])
              for home in range(GOAL_LIMIT + 1) for away in range(GOAL_LIMIT + 1)]
    total = sum(prob for _, _, prob in scores)
    scores = [(home, away, prob / total) for home, away, prob in scores]
    outcome = [sum(prob for home, away, prob in scores if home > away),
               sum(prob for home, away, prob in scores if home == away),
               sum(prob for home, away, prob in scores if home < away)]
    return outcome, scores


def temperature_scale(probabilities: list[float], temperature: float) -> list[float]:
    adjusted = [max(prob, 1e-12) ** (1.0 / temperature) for prob in probabilities]
    total = sum(adjusted)
    return [prob / total for prob in adjusted]


def calibrated_score_probabilities(home_rate: float, away_rate: float, temperature: float) -> tuple[list[float], list[tuple[int, int, float]]]:
    """Preserve the score distribution while calibrating its 1-X-2 marginals."""
    raw_outcomes, raw_scores = score_probabilities(home_rate, away_rate)
    outcomes = temperature_scale(raw_outcomes, temperature)
    scores = [(home, away, probability * outcomes[outcome_index(home, away)]
               / raw_outcomes[outcome_index(home, away)])
              for home, away, probability in raw_scores]
    return outcomes, scores


def outcome_index(home: int, away: int) -> int:
    return 0 if home > away else 1 if home == away else 2


def log_loss(probabilities: list[float], outcome: int) -> float:
    return -math.log(max(probabilities[outcome], 1e-12))


def brier(probabilities: list[float], outcome: int) -> float:
    return sum((prob - int(index == outcome)) ** 2 for index, prob in enumerate(probabilities))


class RunningLeague:
    def __init__(self, prior_goals: float, half_life_days: float) -> None:
        self.prior_goals = prior_goals
        self.half_life_days = half_life_days
        self.last_date: date | None = None
        self.home_goals = 0.0
        self.away_goals = 0.0
        self.games = 0.0
        self.results = [0.0, 0.0, 0.0]
        self.teams: dict[str, dict] = {}

    def decay(self, day: date) -> None:
        if self.last_date is not None and day > self.last_date:
            factor = 0.5 ** ((day - self.last_date).days / self.half_life_days)
            self.home_goals *= factor
            self.away_goals *= factor
            self.games *= factor
            self.results = [value * factor for value in self.results]
        self.last_date = day

    def team(self, name: str, day: date) -> dict:
        state = self.teams.setdefault(name, {"last_date": None, "gf": 0.0, "ga": 0.0,
                                             "expected_gf": 0.0, "expected_ga": 0.0,
                                             "games": 0.0})
        previous = state["last_date"]
        if previous is not None and day > previous:
            factor = 0.5 ** ((day - previous).days / self.half_life_days)
            for field in ("gf", "ga", "expected_gf", "expected_ga", "games"):
                state[field] *= factor
        state["last_date"] = day
        return state

    def league_means(self) -> tuple[float, float]:
        # Priors stabilize promoted teams and the first matches of a season.
        prior_games = 30.0
        return ((1.45 * prior_games + self.home_goals) / (prior_games + self.games),
                (1.15 * prior_games + self.away_goals) / (prior_games + self.games))

    def predict(self, row: dict) -> tuple[list[float], list[float], float, float]:
        day = row["match_date"]
        self.decay(day)
        home = self.team(row["home"], day)
        away = self.team(row["away"], day)
        league_home, league_away = self.league_means()
        prior = self.prior_goals
        home_attack = (prior + home["gf"]) / (prior + home["expected_gf"])
        home_defense = (prior + home["ga"]) / (prior + home["expected_ga"])
        away_attack = (prior + away["gf"]) / (prior + away["expected_gf"])
        away_defense = (prior + away["ga"]) / (prior + away["expected_ga"])
        rate_home = min(4.0, max(0.2, league_home * home_attack * away_defense))
        rate_away = min(4.0, max(0.2, league_away * away_attack * home_defense))
        probabilities, _ = score_probabilities(rate_home, rate_away)
        baseline = [(10.0 + value) / (30.0 + sum(self.results)) for value in self.results]
        return probabilities, baseline, rate_home, rate_away

    def update(self, row: dict) -> None:
        day = row["match_date"]
        self.decay(day)
        home = self.team(row["home"], day)
        away = self.team(row["away"], day)
        league_home, league_away = self.league_means()
        goals_home, goals_away = row["goals_home"], row["goals_away"]
        home["gf"] += goals_home
        home["ga"] += goals_away
        home["expected_gf"] += league_home
        home["expected_ga"] += league_away
        home["games"] += 1
        away["gf"] += goals_away
        away["ga"] += goals_home
        away["expected_gf"] += league_away
        away["expected_ga"] += league_home
        away["games"] += 1
        self.home_goals += goals_home
        self.away_goals += goals_away
        self.games += 1
        self.results[outcome_index(goals_home, goals_away)] += 1

    def export(self) -> dict:
        return {"last_date": str(self.last_date), "prior_goals": self.prior_goals,
                "half_life_days": self.half_life_days, "home_goals": self.home_goals,
                "away_goals": self.away_goals, "games": self.games,
                "results": self.results,
                "teams": {name: {**state, "last_date": str(state["last_date"])}
                          for name, state in self.teams.items()}}


def run(matches: list[dict], prior: float, half_life: float,
        league_names: tuple[str, ...] = LEAGUES) -> tuple[list[dict], dict[str, RunningLeague]]:
    leagues = {name: RunningLeague(prior, half_life) for name in league_names}
    predictions = []
    groups: dict[tuple[str, date], list[dict]] = defaultdict(list)
    for row in matches:
        groups[(row["competition"], row["match_date"])].append(row)
    for (league_name, _), day_matches in sorted(groups.items()):
        model = leagues[league_name]
        day_predictions = []
        for row in day_matches:
            probabilities, baseline, rate_home, rate_away = model.predict(row)
            if row["season"] in (VALIDATION_SEASON, TEST_SEASON):
                day_predictions.append({"competition": league_name, "season": row["season"],
                                        "date": row["date"], "home": row["home"], "away": row["away"],
                                        "goals_home": row["goals_home"], "goals_away": row["goals_away"],
                                        "outcome": outcome_index(row["goals_home"], row["goals_away"]),
                                        "p_home": probabilities[0], "p_draw": probabilities[1],
                                        "p_away": probabilities[2], "base_home": baseline[0],
                                        "base_draw": baseline[1], "base_away": baseline[2],
                                        "expected_goals_home": rate_home,
                                        "expected_goals_away": rate_away,
                                        "source_id": row["source_id"], "source_line": row["source_line"]})
        predictions.extend(day_predictions)
        for row in day_matches:
            model.update(row)
    return predictions, leagues


def summarize(predictions: list[dict], season: str, temperature: float) -> dict:
    selected = [row for row in predictions if row["season"] == season]
    per_league = defaultdict(list)
    for row in selected:
        per_league[row["competition"]].append(row)

    def metrics(rows: list[dict]) -> dict:
        model_log, base_log, model_brier, base_brier = [], [], [], []
        score_log, total_goal_error, over_25_brier, btts_brier = [], [], [], []
        calibration_bins = [[0.0, 0.0, 0] for _ in range(10)]
        for row in rows:
            probabilities = temperature_scale([row["p_home"], row["p_draw"], row["p_away"]], temperature)
            baseline = [row["base_home"], row["base_draw"], row["base_away"]]
            model_log.append(log_loss(probabilities, row["outcome"]))
            base_log.append(log_loss(baseline, row["outcome"]))
            model_brier.append(brier(probabilities, row["outcome"]))
            base_brier.append(brier(baseline, row["outcome"]))
            total_goal_error.append(abs(row["expected_goals_home"] + row["expected_goals_away"]
                                        - row["goals_home"] - row["goals_away"]))
            _, scores = calibrated_score_probabilities(row["expected_goals_home"],
                                                       row["expected_goals_away"], temperature)
            observed_score = next((prob for home, away, prob in scores
                                   if home == row["goals_home"] and away == row["goals_away"]), 0.0)
            score_log.append(-math.log(max(observed_score, 1e-12)))
            over_25 = sum(prob for home, away, prob in scores if home + away >= 3)
            btts = sum(prob for home, away, prob in scores if home and away)
            over_25_brier.append((over_25 - int(row["goals_home"] + row["goals_away"] >= 3)) ** 2)
            btts_brier.append((btts - int(bool(row["goals_home"] and row["goals_away"]))) ** 2)
            for index, probability in enumerate(probabilities):
                bin_index = min(9, int(probability * 10))
                calibration_bins[bin_index][0] += probability
                calibration_bins[bin_index][1] += int(index == row["outcome"])
                calibration_bins[bin_index][2] += 1
        count = len(rows)
        calibration_error = sum(abs(predicted - observed) for predicted, observed, _ in calibration_bins) / (count * 3)
        return {"matches": count, "log_loss": sum(model_log) / count,
                "baseline_log_loss": sum(base_log) / count,
                "brier": sum(model_brier) / count,
                "baseline_brier": sum(base_brier) / count,
                "score_log_loss": sum(score_log) / count,
                "total_goals_mae": sum(total_goal_error) / count,
                "over_2_5_brier": sum(over_25_brier) / count,
                "both_teams_score_brier": sum(btts_brier) / count,
                "pooled_calibration_error": calibration_error}

    return {"all": metrics(selected), "leagues": {name: metrics(rows) for name, rows in per_league.items()}}


def main() -> None:
    matches = read_matches()
    candidates = []
    for prior in (5.0, 10.0, 20.0, 40.0):
        for half_life in (180.0, 365.0, 730.0):
            predictions, _ = run(matches, prior, half_life)
            for temperature in (0.85, 0.95, 1.0, 1.05, 1.15, 1.30):
                score = summarize(predictions, VALIDATION_SEASON, temperature)["all"]["log_loss"]
                candidates.append((score, prior, half_life, temperature))
    validation_loss, prior, half_life, temperature = min(candidates)
    predictions, leagues = run(matches, prior, half_life)
    report = {"model": "time_ordered_shrunk_poisson_v1", "train_seasons": ["2021-22", "2022-23", "2023-24"],
              "validation_season": VALIDATION_SEASON, "test_season": TEST_SEASON,
              "selected_on_validation": {"prior_goals": prior, "half_life_days": half_life,
                                         "temperature": temperature, "log_loss": validation_loss},
              "validation": summarize(predictions, VALIDATION_SEASON, temperature),
              "test": summarize(predictions, TEST_SEASON, temperature),
              "limitations": ["Only six domestic leagues have sufficient multi-season open results in this corpus.",
                              "Club aliases across competitions and player/corner/event data are not included.",
                              "This is a research baseline, not a validated betting or financial edge."]}
    output = ROOT / "data/model"
    output.mkdir(parents=True, exist_ok=True)
    (output / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    artifact = {"model": report["model"], "trained_through": max(row["season"] for row in matches),
                "data_sha256": hashlib.sha256(CURATED.read_bytes()).hexdigest(),
                "prior_goals": prior, "half_life_days": half_life,
                "temperature": temperature,
                "leagues": {name: model.export() for name, model in leagues.items()}}
    (output / "goal_model.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "backtest_predictions.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(predictions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(predictions)
    print(json.dumps({"selected": report["selected_on_validation"],
                      "validation": report["validation"]["all"],
                      "test": report["test"]["all"]}, indent=2))


if __name__ == "__main__":
    main()
