"""Joint regularized Poisson attack/defense fit with Laplace predictive uncertainty.

log(lambda_home) = intercept + home_advantage + attack_home + defense_away
log(lambda_away) = intercept + attack_away + defense_home

Gaussian priors identify/shrink team effects; past observations decay by age.
The inverse penalized likelihood Hessian supplies a local Gaussian approximation,
integrated with bivariate Gauss–Hermite quadrature. This is an approximation,
not a full Bayesian posterior or the exact Baio–Blangiardo model.
"""

from __future__ import annotations

import math
from datetime import date

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.optimize import minimize
from scipy.sparse import coo_matrix


def design_matrix(matches: list[dict], teams: dict[str, int]):
    n, size = len(matches), 2 + 2 * len(teams)
    rows, columns, values, goals = [], [], [], []
    for i, match in enumerate(matches):
        h, a = teams[match["home"]], teams[match["away"]]
        for row, cols, goal in ((2 * i, (0, 1, 2 + h, 2 + len(teams) + a), match["goals_home"]),
                                (2 * i + 1, (0, 2 + a, 2 + len(teams) + h), match["goals_away"])):
            rows.extend([row] * len(cols))
            columns.extend(cols)
            values.extend([1.0] * len(cols))
            goals.append(goal)
    return coo_matrix((values, (rows, columns)), shape=(2 * n, size)).tocsr(), np.asarray(goals, dtype=float)


def objective(parameters, design, goals, weights, precision, center):
    eta = design @ parameters
    rates = np.exp(eta)
    residual = parameters - center
    value = np.dot(weights, rates - goals * eta) + 0.5 * np.dot(precision, residual * residual)
    gradient = np.asarray(design.T @ (weights * (rates - goals))) + precision * residual
    return float(value), gradient


class JointGoalModel:
    def __init__(self, half_life_days: float = 365, team_precision: float = 15) -> None:
        if not all(math.isfinite(x) and x > 0 for x in (half_life_days, team_precision)):
            raise ValueError("Half-life and prior precision must be finite and positive")
        self.half_life_days = float(half_life_days)
        self.team_precision = float(team_precision)
        self.teams: dict[str, int] = {}
        self.parameters = None
        self.covariance = None
        self.fitted_before: date | None = None
        self.latest_training_result: date | None = None
        self.optimization = None

    def fit(self, matches: list[dict], before: date) -> JointGoalModel:
        if not matches:
            raise ValueError("Training history is required")
        if any(row["match_date"] >= before for row in matches):
            raise ValueError("Training must precede the forecast cutoff strictly")
        matches = sorted(matches, key=lambda row: (row["match_date"], row["home"], row["away"]))
        if any(row["home"] == row["away"] or min(row["goals_home"], row["goals_away"]) < 0 for row in matches):
            raise ValueError("Invalid training fixture")
        teams = {name: index for index, name in enumerate(sorted({row[side] for row in matches for side in ("home", "away")}))}
        design, goals = design_matrix(matches, teams)
        age = np.repeat([(before - row["match_date"]).days for row in matches], 2)
        weights = np.power(0.5, age / self.half_life_days)
        size = design.shape[1]
        center = np.zeros(size)
        center[:2] = [math.log(1.15), math.log(1.45 / 1.15)]
        precision = np.full(size, self.team_precision)
        precision[:2] = [0.5, 2.0]
        result = minimize(objective, center.copy(), args=(design, goals, weights, precision, center),
            method="L-BFGS-B", jac=True, bounds=[(-2, 2), (-1.5, 1.5)] + [(-2.5, 2.5)] * (size - 2),
            options={"maxiter": 250, "ftol": 1e-11, "gtol": 1e-6})
        if not result.success or not np.isfinite(result.fun):
            raise ValueError(f"Joint goal optimization failed: {result.message}")
        rates = np.exp(design @ result.x)
        hessian = (design.T @ design.multiply((weights * rates)[:, None])).toarray()
        hessian += np.diag(precision)
        covariance = np.linalg.solve(hessian, np.eye(size))
        if not np.all(np.isfinite(covariance)):
            raise ValueError("Invalid Laplace covariance")
        self.teams, self.parameters, self.covariance = teams, result.x, covariance
        self.fitted_before = before
        self.latest_training_result = max(row["match_date"] for row in matches)
        self.optimization = {"success": True, "iterations": int(result.nit),
                             "objective": float(result.fun), "training_matches": len(matches)}
        return self

    def log_rate_distribution(self, home: str, away: str, day: date):
        if self.parameters is None or self.fitted_before is None:
            raise ValueError("Model must be fitted before prediction")
        if day < self.fitted_before or day <= self.latest_training_result:
            raise ValueError("Forecast date must follow all training results")
        if home == away:
            raise ValueError("Home and away teams must differ")
        features = np.zeros((2, len(self.parameters)))
        features[:, 0], features[0, 1] = 1, 1
        unknown_variance = np.zeros(2)
        for row, attack, defense in ((0, home, away), (1, away, home)):
            for name, offset in ((attack, 2), (defense, 2 + len(self.teams))):
                if name in self.teams:
                    features[row, offset + self.teams[name]] = 1
                else:
                    unknown_variance[row] += 1 / self.team_precision
        mean = features @ self.parameters
        covariance = features @ self.covariance @ features.T + np.diag(unknown_variance)
        return mean, (covariance + covariance.T) / 2

    def forecast(self, home: str, away: str, day: date, uncertainty: bool = True) -> dict:
        mean, covariance = self.log_rate_distribution(home, away, day)
        if uncertainty:
            values, vectors = np.linalg.eigh(covariance)
            if min(values) < -1e-9:
                raise ValueError("Predictive covariance is not positive semidefinite")
            root = vectors @ np.diag(np.sqrt(np.maximum(values, 0)))
            nodes, masses = hermgauss(3)
            log_rates, weights = [], []
            for i, x in enumerate(nodes):
                for j, y in enumerate(nodes):
                    log_rates.append(mean + math.sqrt(2) * root @ np.array([x, y]))
                    weights.append(float(masses[i] * masses[j] / math.pi))
            rates = np.exp(np.asarray(log_rates))
        else:
            rates, weights = np.exp(mean)[None, :], [1.0]
        maximum = float(np.max(rates))
        if not math.isfinite(maximum) or maximum > 100:
            raise ValueError("Predictive rate outside supported numerical domain")
        goal_limit = min(100, max(12, math.ceil(maximum + 10 * math.sqrt(maximum) + 10)))
        matrix = np.zeros((goal_limit + 1, goal_limit + 1))
        for (home_rate, away_rate), weight in zip(rates, weights):
            h, a = np.zeros(goal_limit + 1), np.zeros(goal_limit + 1)
            h[0], a[0] = math.exp(-home_rate), math.exp(-away_rate)
            for goals in range(1, goal_limit + 1):
                h[goals], a[goals] = h[goals - 1] * home_rate / goals, a[goals - 1] * away_rate / goals
            matrix += weight * np.outer(h, a)
        mass = float(matrix.sum())
        if mass < 1 - 1e-7:
            raise ValueError("Excessive unrepresented score tail")
        matrix /= mass
        counts = np.arange(goal_limit + 1)
        return {"matrix": matrix, "log_rate_mean": mean.tolist(), "log_rate_covariance": covariance.tolist(),
                "expected_goals": [float(np.dot(matrix.sum(axis=1), counts)), float(np.dot(matrix.sum(axis=0), counts))],
                "retained_mass": mass, "fitted_before": str(self.fitted_before),
                "latest_training_result": str(self.latest_training_result)}

    def export(self) -> dict:
        if self.parameters is None:
            raise ValueError("Cannot export an unfitted model")
        return {"version": 1, "half_life_days": self.half_life_days, "team_precision": self.team_precision,
                "teams": self.teams, "parameters": self.parameters.tolist(), "covariance": self.covariance.tolist(),
                "fitted_before": str(self.fitted_before), "latest_training_result": str(self.latest_training_result),
                "optimization": self.optimization}

    @classmethod
    def restore(cls, state: dict) -> JointGoalModel:
        if state.get("version") != 1:
            raise ValueError("Unsupported joint model state")
        model = cls(state["half_life_days"], state["team_precision"])
        model.teams = dict(state["teams"])
        model.parameters = np.asarray(state["parameters"], dtype=float)
        model.covariance = np.asarray(state["covariance"], dtype=float)
        size = 2 + 2 * len(model.teams)
        if (sorted(model.teams.values()) != list(range(len(model.teams))) or model.parameters.shape != (size,)
                or model.covariance.shape != (size, size) or not np.all(np.isfinite(model.parameters))
                or not np.all(np.isfinite(model.covariance))):
            raise ValueError("Invalid joint model dimensions or values")
        if (not np.allclose(model.covariance, model.covariance.T, atol=1e-10)
                or np.linalg.eigvalsh(model.covariance).min() < -1e-10):
            raise ValueError("Joint covariance must be symmetric and positive semidefinite")
        model.fitted_before = date.fromisoformat(state["fitted_before"])
        model.latest_training_result = date.fromisoformat(state["latest_training_result"])
        if model.latest_training_result >= model.fitted_before:
            raise ValueError("Invalid joint training cutoff")
        model.optimization = state["optimization"]
        return model
