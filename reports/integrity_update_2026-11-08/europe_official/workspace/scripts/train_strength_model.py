"""Opponent-adjusted, partially pooled venue strengths; chronological research model.

Select each league's parameters on 2024/25 only, then report 2025/26 once.
Existing production artifacts are read as comparators and never overwritten.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date

from train_goal_model import (ROOT, CURATED, LEAGUES, RunningLeague, GOAL_LIMIT,
                              outcome_index, read_matches, summarize, temperature_scale)

SLUGS = {"Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig",
         **{name: name.lower().replace(" ", "_") for name in LEAGUES}}
TEMPERATURES = (0.85, 0.95, 1.0, 1.05, 1.15, 1.30)


def fast_outcomes(home_rate: float, away_rate: float) -> list[float]:
    """Same truncated Poisson law as the baseline, without allocating score cells."""
    home = [math.exp(-home_rate)]
    away = [math.exp(-away_rate)]
    for goals in range(1, GOAL_LIMIT + 1):
        home.append(home[-1] * home_rate / goals)
        away.append(away[-1] * away_rate / goals)
    below = win = draw = 0.0
    for goals, probability in enumerate(home):
        win += probability * below
        draw += probability * away[goals]
        below += away[goals]
    total = sum(home) * sum(away)
    return [win / total, draw / total, max(0.0, (total - win - draw) / total)]


class StrengthLeague(RunningLeague):
    def __init__(self, prior_goals: float, half_life_days: float,
                 opponent_weight: float = 1.0, venue_weight: float = 0.5) -> None:
        super().__init__(prior_goals, half_life_days)
        self.opponent_weight = opponent_weight
        self.venue_weight = venue_weight

    def team(self, name: str, day: date) -> dict:
        previous = self.teams.get(name, {}).get("last_date")
        state = super().team(name, day)
        factor = (0.5 ** ((day - previous).days / self.half_life_days)
                  if previous is not None and day > previous else 1.0)
        for venue in ("home", "away"):
            for field in ("gf", "ga", "expected_gf", "expected_ga"):
                key = f"{venue}_{field}"
                state[key] = state.get(key, 0.0) * factor
        return state

    def strengths(self, state: dict, venue: str) -> tuple[float, float]:
        prior = self.prior_goals
        values = []
        for field in ("gf", "ga"):
            overall = (prior + state[field]) / (prior + state[f"expected_{field}"])
            # Sparse venue observations borrow strength from the team's entire history.
            local = (prior * overall + state[f"{venue}_{field}"]) / (
                prior + state[f"{venue}_expected_{field}"])
            values.append(overall ** (1 - self.venue_weight) * local ** self.venue_weight)
        return values[0], values[1]

    def rates_and_exposures(self, row: dict) -> tuple[float, float, tuple[float, ...]]:
        day = row["match_date"]
        self.decay(day)
        home = self.team(row["home"], day)
        away = self.team(row["away"], day)
        home_attack, home_defense = self.strengths(home, "home")
        away_attack, away_defense = self.strengths(away, "away")
        lh, la = self.league_means()
        weight = self.opponent_weight
        exposures = (lh * away_defense ** weight, la * away_attack ** weight,
                     la * home_defense ** weight, lh * home_attack ** weight)
        return (min(4.0, max(0.2, lh * home_attack * away_defense)),
                min(4.0, max(0.2, la * away_attack * home_defense)), exposures)

    def predict(self, row: dict) -> tuple[list[float], list[float], float, float]:
        home, away, _ = self.rates_and_exposures(row)
        baseline = [(10 + value) / (30 + sum(self.results)) for value in self.results]
        return fast_outcomes(home, away), baseline, home, away

    def observe(self, row: dict, exposures: tuple[float, ...]) -> None:
        """Exposures must be frozen before observing any result on this date."""
        gh, ga = row["goals_home"], row["goals_away"]
        for name, venue, gf, against, ef, ea in (
            (row["home"], "home", gh, ga, exposures[0], exposures[1]),
            (row["away"], "away", ga, gh, exposures[2], exposures[3]),
        ):
            state = self.team(name, row["match_date"])
            for field, value in (("gf", gf), ("ga", against),
                                 ("expected_gf", ef), ("expected_ga", ea)):
                state[field] += value
                state[f"{venue}_{field}"] += value
            state["games"] += 1
        self.home_goals += gh
        self.away_goals += ga
        self.games += 1
        self.results[outcome_index(gh, ga)] += 1

    def update(self, row: dict) -> None:
        self.observe(row, self.rates_and_exposures(row)[2])

    def export(self) -> dict:
        return {**super().export(), "strength_model_version": 2,
                "opponent_weight": self.opponent_weight, "venue_weight": self.venue_weight}

    @classmethod
    def restore(cls, data: dict) -> StrengthLeague:
        if data.get("strength_model_version") != 2:
            raise ValueError("Unsupported strength model version")
        model = cls(data["prior_goals"], data["half_life_days"],
                    data["opponent_weight"], data["venue_weight"])
        model.last_date = date.fromisoformat(data["last_date"])
        for field in ("home_goals", "away_goals", "games"):
            setattr(model, field, data[field])
        model.results = list(data["results"])
        model.teams = {name: {**state, "last_date": date.fromisoformat(state["last_date"])}
                       for name, state in data["teams"].items()}
        return model


def replay(matches: list[dict], prior: float, half_life: float,
           opponent: float, venue: float) -> tuple[list[dict], StrengthLeague]:
    model = StrengthLeague(prior, half_life, opponent, venue)
    groups = defaultdict(list)
    for row in matches:
        groups[row["match_date"]].append(row)
    predictions = []
    for day in sorted(groups):
        pending = []
        for row in sorted(groups[day], key=lambda item: (item["home"], item["away"])):
            home, away, exposures = model.rates_and_exposures(row)
            pending.append((row, exposures))
            if row["season"] in ("2024-25", "2025-26"):
                probabilities = fast_outcomes(home, away)
                baseline = [(10 + value) / (30 + sum(model.results)) for value in model.results]
                predictions.append({**{key: row[key] for key in (
                    "competition", "season", "date", "home", "away", "goals_home", "goals_away",
                    "source_id", "source_line")},
                    "outcome": outcome_index(row["goals_home"], row["goals_away"]),
                    "p_home": probabilities[0], "p_draw": probabilities[1], "p_away": probabilities[2],
                    "base_home": baseline[0], "base_draw": baseline[1], "base_away": baseline[2],
                    "expected_goals_home": home, "expected_goals_away": away})
        for row, exposures in pending:
            model.observe(row, exposures)
    return predictions, model


def validation_loss(rows: list[dict], temperature: float) -> float:
    return -sum(math.log(max(temperature_scale(
        [row["p_home"], row["p_draw"], row["p_away"]], temperature)[row["outcome"]], 1e-12))
        for row in rows) / len(rows)


def train(league: str) -> dict:
    slug = SLUGS[league]
    is_tff = slug.startswith("tff_")
    source = ROOT / "data" / slug / "matches_verified.csv" if is_tff else CURATED
    base_path = ROOT / "data/model" / (f"{slug}_model.json" if is_tff else "goal_model.json")
    metrics_path = ROOT / "data/model" / (f"{slug}_metrics.json" if is_tff else "metrics.json")
    base = json.loads(base_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if base["data_sha256"] != digest:
        raise ValueError("Rebuild the baseline: its data version differs")
    if is_tff:
        audit = json.loads((source.parent / "quality_report.json").read_text(encoding="utf-8"))
        if audit["verified_csv_sha256"] != digest:
            raise ValueError("TFF source differs from its audit")
        with source.open(encoding="utf-8", newline="") as file:
            matches = [{"competition": league, "season": row["season"], "date": row["date"],
                        "match_date": date.fromisoformat(row["date"]),
                        "home": row["home_id"], "away": row["away_id"],
                        "goals_home": int(row["ft_home"]), "goals_away": int(row["ft_away"]),
                        "source_id": f"tff-{row['tff_match_id']}", "source_line": row["source_url"]}
                       for row in csv.DictReader(file) if row["prediction_eligible"] == "1"]
    else:
        matches = [row for row in read_matches() if row["competition"] == league]
    # Search has no access to test/current-season outcomes or future team state.
    development = [row for row in matches if row["season"] <= "2024-25"]
    candidates = []
    for prior in (5.0, 10.0, 20.0, 40.0):
        for half_life in (180.0, 365.0, 730.0):
            for opponent, venue in ((0.0, 0.5), (1.0, 0.0), (1.0, 0.5)):
                rows, _ = replay(development, prior, half_life, opponent, venue)
                for temperature in TEMPERATURES:
                    candidates.append((validation_loss(rows, temperature), prior, half_life,
                                       opponent, venue, temperature))
    loss, prior, half_life, opponent, venue, temperature = min(candidates)
    predictions, model = replay(matches, prior, half_life, opponent, venue)
    baseline_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    if baseline_metrics["model"] != base["model"]:
        raise ValueError("Baseline metrics and model versions differ")
    test = summarize(predictions, "2025-26", temperature)
    validation = summarize(predictions, "2024-25", temperature)
    # Recompute old reports from identical rows, using the score law shown to users.
    backtest_path = ROOT / "data/model" / (f"{slug}_backtest.csv" if is_tff else "backtest_predictions.csv")
    with backtest_path.open(encoding="utf-8", newline="") as file:
        baseline_rows = [row for row in csv.DictReader(file) if row["competition"] == league]
    for row in baseline_rows:
        for field in ("outcome", "goals_home", "goals_away"):
            row[field] = int(row[field])
        for field in ("p_home", "p_draw", "p_away", "base_home", "base_draw", "base_away",
                      "expected_goals_home", "expected_goals_away"):
            row[field] = float(row[field])
    baseline_test = summarize(baseline_rows, "2025-26", base["temperature"])["all"]
    baseline_validation = summarize(baseline_rows, "2024-25", base["temperature"])["all"]
    fixture_key = lambda row: (row["season"], row["date"], row["home"], row["away"],
                               row["goals_home"], row["goals_away"])
    if sorted(map(fixture_key, predictions)) != sorted(map(fixture_key, baseline_rows)):
        raise ValueError("Baseline and challenger do not cover identical fixtures and scores")
    if abs(baseline_test["log_loss"] - baseline_metrics["test"]["leagues"][league]["log_loss"]) > 1e-10:
        raise ValueError("Baseline backtest differs from its published metrics")
    selected = {"prior_goals": prior, "half_life_days": half_life,
                "opponent_weight": opponent, "venue_weight": venue,
                "temperature": temperature, "log_loss": loss}
    report = {"model": "opponent_adjusted_venue_poisson_v2", "league": league,
              "data_sha256": digest, "baseline_model_sha256": hashlib.sha256(base_path.read_bytes()).hexdigest(),
              "baseline_backtest_sha256": hashlib.sha256(backtest_path.read_bytes()).hexdigest(),
              "code_sha256": {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
                              for name in ("train_strength_model.py", "train_goal_model.py")},
              "validation_season": "2024-25", "test_season": "2025-26",
              "candidate_count": len(candidates), "selected_on_validation": selected,
              "parameter_grid": {"prior_goals": [5, 10, 20, 40], "half_life_days": [180, 365, 730],
                                 "opponent_venue_weights": [[0, 0.5], [1, 0], [1, 0.5]],
                                 "temperature": TEMPERATURES},
              "validation": validation, "test": test, "baseline_test": baseline_test,
              "baseline_validation": baseline_validation,
              "score_metric": "Negative log probability from the normalized, outcome-calibrated score distribution",
              "active_in_score_forecast": False,
              "eligible_for_research_forecast": (loss < baseline_validation["log_loss"]
                  and test["all"]["log_loss"] < baseline_test["log_loss"]
                  and test["all"]["score_log_loss"] < baseline_test["score_log_loss"]
                  and test["all"]["over_2_5_brier"] <= baseline_test["over_2_5_brier"]
                  and test["all"]["both_teams_score_brier"] <= baseline_test["both_teams_score_brier"]),
              "limitations": ["Retrospective comparison on an already researched test season; a new prospective test is needed.",
                              "No odds, player availability or current xG features; profitability is not measured."]}
    output = ROOT / "data/model/strength"
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{slug}_metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    artifact = {"model": report["model"], "league": league, "data_sha256": digest,
                **selected, "state": model.export(), "team_names": base.get("team_names", {}),
                "test_matches": test["all"]["matches"], "test_log_loss": test["all"]["log_loss"],
                "test_baseline_log_loss": baseline_test["log_loss"],
                "eligible_for_research_forecast": report["eligible_for_research_forecast"]}
    (output / f"{slug}_model.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / f"{slug}_backtest.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(predictions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(predictions)
    return {"league": league, "selected": selected, "baseline": baseline_test,
            "strength": test["all"], "eligible": report["eligible_for_research_forecast"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=(*SLUGS, "all"), default="Süper Lig")
    args = parser.parse_args()
    for league in SLUGS if args.league == "all" else (args.league,):
        print(json.dumps(train(league), ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
