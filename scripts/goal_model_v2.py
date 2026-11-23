"""Club Goal Model v2: Opponent-adjusted conjugate rates, Dixon-Coles correlation, and matrix calibration.

Addresses the three structural mathematical limitations identified in v1:
1. RunningLeague v1 accumulated league-average expected goals instead of opponent-adjusted expectations.
2. Independent Poisson outer products ignored low-score correlation (Dixon-Coles rho).
3. 1X2-only temperature scaling distorted Over/Under and BTTS marginals asymmetrically.
"""

from __future__ import annotations

import math
from datetime import date

import numpy as np
from numpy.polynomial.hermite import hermgauss

from joint_goal_model import JointGoalModel
from train_goal_model import RunningLeague, outcome_index


def dixon_coles_tau(home_goals: int, away_goals: int, home_rate: float, away_rate: float, rho: float) -> float:
    """Dixon-Coles (1997) low-score dependence factor for (0-0, 0-1, 1-0, 1-1)."""
    if rho == 0.0:
        return 1.0
    if home_goals == 0 and away_goals == 0:
        return 1.0 - home_rate * away_rate * rho
    if home_goals == 0 and away_goals == 1:
        return 1.0 + home_rate * rho
    if home_goals == 1 and away_goals == 0:
        return 1.0 + away_rate * rho
    if home_goals == 1 and away_goals == 1:
        return 1.0 - rho
    return 1.0


def score_matrix_dixon_coles(
    home_rate: float,
    away_rate: float,
    rho: float = 0.0,
    goal_limit: int | None = None,
) -> np.ndarray:
    """Build normalized bivariate score probability matrix with optional Dixon-Coles adjustment."""
    if goal_limit is None:
        peak = max(home_rate, away_rate, 0.25)
        goal_limit = min(100, max(12, math.ceil(peak + 10.0 * math.sqrt(peak) + 6)))

    h_probs = np.zeros(goal_limit + 1, dtype=float)
    a_probs = np.zeros(goal_limit + 1, dtype=float)
    h_probs[0] = math.exp(-home_rate)
    a_probs[0] = math.exp(-away_rate)
    for g in range(1, goal_limit + 1):
        h_probs[g] = h_probs[g - 1] * home_rate / g
        a_probs[g] = a_probs[g - 1] * away_rate / g

    mat = np.outer(h_probs, a_probs)
    if rho != 0.0:
        # Clamp rho locally only if an extreme quadrature node would push a cell negative.
        for hg, ag in ((0, 0), (0, 1), (1, 0), (1, 1)):
            tau = max(1e-6, dixon_coles_tau(hg, ag, home_rate, away_rate, rho))
            mat[hg, ag] *= tau

    total = float(mat.sum())
    return mat / total if total > 0.0 else mat


def matrix_temperature_scale(matrix: np.ndarray, temperature: float) -> np.ndarray:
    """Calibrate sharpness uniformly across the full score matrix without distorting 1X2 vs O/U."""
    if temperature == 1.0:
        total = float(matrix.sum())
        return matrix / total if total > 0.0 else matrix
    if not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError("Temperature must be finite and positive")
    scaled = np.power(np.maximum(matrix, 1e-15), 1.0 / temperature)
    total = float(scaled.sum())
    return scaled / total if total > 0.0 else scaled


def matrix_outcomes(matrix: np.ndarray) -> np.ndarray:
    """Extract [P(1), P(X), P(2)] from a score matrix."""
    h_idx, a_idx = np.indices(matrix.shape)
    return np.array([
        float(matrix[h_idx > a_idx].sum()),
        float(matrix[h_idx == a_idx].sum()),
        float(matrix[h_idx < a_idx].sum()),
    ], dtype=float)


class OpponentAdjustedRunningLeague(RunningLeague):
    """Conjugate Gamma-Poisson running strength model adjusting expected goals by opponent rating."""

    def update(self, row: dict) -> None:
        day = row["match_date"]
        self.decay(day)
        home = self.team(row["home"], day)
        away = self.team(row["away"], day)
        league_home, league_away = self.league_means()
        prior = self.prior_goals

        # Opponent ratings prior to updating this match's goals.
        home_attack = (prior + home["gf"]) / (prior + home["expected_gf"])
        home_defense = (prior + home["ga"]) / (prior + home["expected_ga"])
        away_attack = (prior + away["gf"]) / (prior + away["expected_gf"])
        away_defense = (prior + away["ga"]) / (prior + away["expected_ga"])

        goals_home, goals_away = row["goals_home"], row["goals_away"]
        home["gf"] += goals_home
        home["ga"] += goals_away
        home["expected_gf"] += league_home * away_defense
        home["expected_ga"] += league_away * away_attack
        home["games"] += 1

        away["gf"] += goals_away
        away["ga"] += goals_home
        away["expected_gf"] += league_away * home_defense
        away["expected_ga"] += league_home * home_attack
        away["games"] += 1

        self.home_goals += goals_home
        self.away_goals += goals_away
        self.games += 1
        self.results[outcome_index(goals_home, goals_away)] += 1


def joint_forecast_matrix(
    model: JointGoalModel,
    home: str,
    away: str,
    day: date,
    rho: float = 0.0,
    uncertainty: bool = False,
) -> np.ndarray:
    """Compute JointGoalModel score matrix with optional Dixon-Coles rho and Laplace quadrature."""
    mean, covariance = model.log_rate_distribution(home, away, day)
    if uncertainty:
        values, vectors = np.linalg.eigh(covariance)
        root = vectors @ np.diag(np.sqrt(np.maximum(values, 0.0)))
        nodes, masses = hermgauss(3)
        log_rates, weights = [], []
        for i, x in enumerate(nodes):
            for j, y in enumerate(nodes):
                log_rates.append(mean + math.sqrt(2.0) * root @ np.array([x, y]))
                weights.append(float(masses[i] * masses[j] / math.pi))
        rates = np.exp(np.asarray(log_rates))
    else:
        rates, weights = np.exp(mean)[None, :], [1.0]

    maximum = float(np.max(rates))
    goal_limit = min(100, max(12, math.ceil(maximum + 10.0 * math.sqrt(maximum) + 6)))
    matrix = np.zeros((goal_limit + 1, goal_limit + 1), dtype=float)
    for (hr, ar), w in zip(rates, weights):
        matrix += w * score_matrix_dixon_coles(float(hr), float(ar), rho=rho, goal_limit=goal_limit)
    total = float(matrix.sum())
    return matrix / total if total > 0.0 else matrix


def blend_score_matrices(base_mat: np.ndarray, joint_mat: np.ndarray, blend: float) -> np.ndarray:
    """Combine two score matrices of potentially different goal limits cleanly."""
    if blend <= 0.0:
        return base_mat
    if blend >= 1.0:
        return joint_mat
    dim = max(base_mat.shape[0], joint_mat.shape[0])
    out = np.zeros((dim, dim), dtype=float)
    out[:base_mat.shape[0], :base_mat.shape[1]] += (1.0 - blend) * base_mat
    out[:joint_mat.shape[0], :joint_mat.shape[1]] += blend * joint_mat
    total = float(out.sum())
    return out / total if total > 0.0 else out
