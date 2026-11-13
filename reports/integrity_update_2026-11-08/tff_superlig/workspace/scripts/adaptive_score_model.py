"""Daily Bayesian score mixture with forgetting and shrinkage to rho=0.

Protocol constants are fixed before retrospective evaluation, not selected on
the current season: 80% prior mass at zero correction, 90-day evidence half-life,
and 30 effective games of shrinkage. These are design choices, not proven optima.
"""

from __future__ import annotations

import math
from datetime import date

from low_score_model import low_score_probabilities
from train_goal_model import outcome_index

RHO_GRID = (-0.20, -0.15, -0.10, -0.05, 0.0, 0.025, 0.05)


class AdaptiveScoreMixture:
    def __init__(self, half_life_days: float = 90, shrinkage_games: float = 30,
                 null_prior: float = 0.8) -> None:
        if not all(math.isfinite(x) and x > 0 for x in (half_life_days, shrinkage_games)):
            raise ValueError("Half-life and shrinkage must be finite and positive")
        if not 0 < null_prior < 1:
            raise ValueError("Null prior must be strictly between zero and one")
        self.half_life_days = half_life_days
        self.shrinkage_games = shrinkage_games
        self.null_prior = null_prior
        self.null_index = RHO_GRID.index(0)
        self.prior = [null_prior if rho == 0 else (1 - null_prior) / (len(RHO_GRID) - 1)
                      for rho in RHO_GRID]
        self.evidence = [0.0] * len(RHO_GRID)
        self.effective_games = 0.0
        self.last_date: date | None = None
        self.observed_through: date | None = None

    def prepare(self, day: date) -> None:
        if self.last_date is not None and day < self.last_date:
            raise ValueError("Dates must be chronological")
        if self.last_date is not None and day > self.last_date:
            decay = 0.5 ** ((day - self.last_date).days / self.half_life_days)
            self.evidence = [value * decay for value in self.evidence]
            self.effective_games *= decay
        self.last_date = day

    def weights(self, day: date) -> list[float]:
        if self.observed_through is not None and day <= self.observed_through:
            raise ValueError("Cannot forecast a date whose results have been observed")
        self.prepare(day)
        logs = [math.log(prior) + evidence for prior, evidence in zip(self.prior, self.evidence)]
        peak = max(logs)
        posterior = [math.exp(value - peak) for value in logs]
        total = sum(posterior)
        fraction = self.effective_games / (self.shrinkage_games + self.effective_games)
        return [fraction * value / total + ((1 - fraction) if i == self.null_index else 0)
                for i, value in enumerate(posterior)]

    def forecast(self, day: date, home_rate: float, away_rate: float, temperature: float) -> dict:
        experts = [low_score_probabilities(home_rate, away_rate, temperature, rho)[1] for rho in RHO_GRID]
        weights = self.weights(day)
        scores = [(h, a, sum(weight * expert[index][2] for weight, expert in zip(weights, experts)))
                  for index, (h, a, _) in enumerate(experts[0])]
        outcomes = [sum(p for h, a, p in scores if outcome_index(h, a) == result) for result in range(3)]
        return {"probabilities": outcomes, "scores": scores, "weights": weights,
                "experts": experts, "effective_games": self.effective_games}

    def observe_day(self, day: date, likelihoods: list[list[float]]) -> None:
        if self.observed_through is not None and day <= self.observed_through:
            raise ValueError("A date can be observed only once, after its forecasts")
        if not likelihoods or any(len(row) != len(RHO_GRID) for row in likelihoods):
            raise ValueError("A complete vector of expert likelihoods is required")
        if any(not math.isfinite(p) or not 0 <= p <= 1 for row in likelihoods for p in row):
            raise ValueError("Expert likelihoods must be finite probabilities")
        self.prepare(day)
        increments = [sum(math.log(max(row[i], 1e-12)) - math.log(max(row[self.null_index], 1e-12))
                          for row in likelihoods) for i in range(len(RHO_GRID))]
        self.evidence = [previous + increment for previous, increment in zip(self.evidence, increments)]
        self.effective_games += len(likelihoods)
        self.observed_through = day

    def export(self) -> dict:
        return {"version": 1, "rho_grid": list(RHO_GRID), "half_life_days": self.half_life_days,
                "shrinkage_games": self.shrinkage_games, "null_prior": self.null_prior,
                "evidence": list(self.evidence), "effective_games": self.effective_games,
                "last_date": str(self.last_date) if self.last_date else None,
                "observed_through": str(self.observed_through) if self.observed_through else None}

    @classmethod
    def restore(cls, state: dict) -> AdaptiveScoreMixture:
        if state.get("version") != 1 or state.get("rho_grid") != list(RHO_GRID):
            raise ValueError("Unsupported adaptive mixture state")
        model = cls(state["half_life_days"], state["shrinkage_games"], state["null_prior"])
        if len(state["evidence"]) != len(RHO_GRID) or not all(math.isfinite(x) for x in state["evidence"]):
            raise ValueError("Invalid expert evidence")
        if not math.isfinite(state["effective_games"]) or state["effective_games"] < 0:
            raise ValueError("Invalid effective game count")
        model.evidence = list(state["evidence"])
        model.effective_games = state["effective_games"]
        model.last_date = date.fromisoformat(state["last_date"]) if state["last_date"] else None
        model.observed_through = date.fromisoformat(state["observed_through"]) if state["observed_through"] else None
        if model.observed_through and (not model.last_date or model.observed_through > model.last_date):
            raise ValueError("Inconsistent mixture observation dates")
        return model
