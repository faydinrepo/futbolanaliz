"""Club Goal Model v3: Promotion/relegation Bayesian priors, off-season decay,
Dixon-Coles low-score correlation, Laplace quadrature uncertainty, and pooled calibration.

Designed strictly without target-season leakage: promotion/relegation priors and
hyperparameters are estimated only from seasons preceding the evaluated season.
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.optimize import minimize

from goal_model_v2 import (
    blend_score_matrices,
    matrix_outcomes,
    matrix_temperature_scale,
    score_matrix_dixon_coles,
)
from joint_goal_model import design_matrix, objective
from train_goal_model import RunningLeague, score_probabilities

HIGHER_TIER_MAP = {
    "Championship": ("Premier League",),
}


def season_start_year(season: str) -> int:
    """Parse '2025-26' -> 2025."""
    return int(str(season).split("-")[0])


def previous_season(season: str) -> str:
    """Return the immediate prior season string, e.g. '2026-27' -> '2025-26'."""
    y = season_start_year(season) - 1
    return f"{y}-{(y + 1) % 100:02d}"


def load_higher_tier_teams(curated_csv: Path) -> dict[tuple[str, str], set[str]]:
    """Index {(competition, season): set_of_teams} from curated match history."""
    teams: dict[tuple[str, str], set[str]] = defaultdict(set)
    if not curated_csv.exists():
        return teams
    with curated_csv.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            comp, season = row.get("competition", ""), row.get("season", "")
            if comp and season:
                teams[(comp, season)].add(row["home"])
                teams[(comp, season)].add(row["away"])
    return teams


def estimate_transition_priors(
    league_matches_map: dict[str, list[dict]],
    higher_tier_teams: dict[tuple[str, str], set[str]],
    before_season: str,
    shrinkage_k: float = 10.0,
) -> dict[str, tuple[float, float]]:
    """Estimate empirical (attack_offset, defense_offset) for promoted and relegated teams.

    Strictly uses seasons < before_season to avoid any data leakage.
    """
    cutoff_year = season_start_year(before_season)
    prom_att, prom_def = [], []
    rel_att, rel_def = [], []

    for lg, matches in league_matches_map.items():
        seasons = sorted({r["season"] for r in matches if season_start_year(r["season"]) < cutoff_year})
        teams_in_s = {
            s: {r[side] for r in matches if r["season"] == s for side in ("home", "away")}
            for s in seasons
        }
        name_map = {}
        for r in matches:
            if "home_name" in r:
                name_map[r["home"]] = r["home_name"]
            if "away_name" in r:
                name_map[r["away"]] = r["away_name"]

        for i in range(1, len(seasons)):
            prev_s, cur_s = seasons[i - 1], seasons[i]
            if season_start_year(cur_s) - season_start_year(prev_s) != 1:
                continue
            cur_m = [r for r in matches if r["season"] == cur_s]
            if not cur_m:
                continue
            avg_goals = float(np.mean([r["goals_home"] + r["goals_away"] for r in cur_m])) / 2.0
            if avg_goals <= 0.0:
                continue
            gf, ga = defaultdict(list), defaultdict(list)
            for r in cur_m:
                gf[r["home"]].append(r["goals_home"])
                ga[r["home"]].append(r["goals_away"])
                gf[r["away"]].append(r["goals_away"])
                ga[r["away"]].append(r["goals_home"])

            for t in teams_in_s[cur_s] - teams_in_s[prev_s]:
                att_off = math.log(max(float(np.mean(gf[t])), 0.2) / avg_goals)
                def_off = math.log(max(float(np.mean(ga[t])), 0.2) / avg_goals)
                t_name = name_map.get(t, t)
                is_relegated = any(
                    t_name in higher_tier_teams.get((higher_lg, prev_s), ())
                    for higher_lg in HIGHER_TIER_MAP.get(lg, ())
                )
                if is_relegated:
                    rel_att.append(att_off)
                    rel_def.append(def_off)
                else:
                    prom_att.append(att_off)
                    prom_def.append(def_off)

    def _shrunk_mean(vals: list[float]) -> float:
        if not vals:
            return 0.0
        return float(sum(vals) / (len(vals) + shrinkage_k))

    return {
        "established": (0.0, 0.0),
        "promoted": (_shrunk_mean(prom_att), _shrunk_mean(prom_def)),
        "relegated": (_shrunk_mean(rel_att), _shrunk_mean(rel_def)),
    }


def classify_season_teams(
    league: str,
    matches: list[dict],
    target_season: str,
    higher_tier_teams: dict[tuple[str, str], set[str]],
    candidate_teams: set[str] | None = None,
) -> dict[str, str]:
    """Classify teams in target_season as 'established', 'promoted', or 'relegated'."""
    prev_s = previous_season(target_season)
    prev_teams = {r[side] for r in matches if r["season"] == prev_s for side in ("home", "away")}
    if not prev_teams:
        return {}

    cur_teams = {r[side] for r in matches if r["season"] == target_season for side in ("home", "away")}
    if candidate_teams:
        cur_teams |= set(candidate_teams)

    name_map = {}
    for r in matches:
        if "home_name" in r:
            name_map[r["home"]] = r["home_name"]
        if "away_name" in r:
            name_map[r["away"]] = r["away_name"]

    statuses = {}
    for t in cur_teams:
        if t in prev_teams:
            statuses[t] = "established"
        else:
            t_name = name_map.get(t, t)
            is_rel = any(
                t_name in higher_tier_teams.get((higher_lg, prev_s), ())
                for higher_lg in HIGHER_TIER_MAP.get(league, ())
            )
            statuses[t] = "relegated" if is_rel else "promoted"
    return statuses


class JointGoalModelV3:
    """Joint regularized Poisson fit with informative promotion/relegation priors and off-season decay."""

    def __init__(
        self,
        half_life_days: float = 365.0,
        team_precision: float = 15.0,
        offseason_decay: float = 0.70,
        new_team_precision: float | None = None,
    ) -> None:
        if not all(math.isfinite(x) and x > 0 for x in (half_life_days, team_precision, offseason_decay)):
            raise ValueError("Hyperparameters must be finite and positive")
        self.half_life_days = float(half_life_days)
        self.team_precision = float(team_precision)
        self.offseason_decay = float(offseason_decay)
        self.new_team_precision = float(new_team_precision if new_team_precision is not None else team_precision)
        self.teams: dict[str, int] = {}
        self.team_priors: dict[str, tuple[float, float]] = {}
        self.parameters: np.ndarray | None = None
        self.covariance: np.ndarray | None = None
        self.fitted_before: date | None = None
        self.latest_training_result: date | None = None

    def fit(
        self,
        matches: list[dict],
        before: date,
        target_season: str,
        team_statuses: dict[str, str] | None = None,
        transition_priors: dict[str, tuple[float, float]] | None = None,
    ) -> JointGoalModelV3:
        if not matches:
            raise ValueError("Training history is required")
        if any(row["match_date"] >= before for row in matches):
            raise ValueError("Training must precede the forecast cutoff strictly")

        matches = sorted(matches, key=lambda row: (row["match_date"], row["home"], row["away"]))
        teams = {
            name: index
            for index, name in enumerate(sorted({row[side] for row in matches for side in ("home", "away")}))
        }
        design, goals = design_matrix(matches, teams)

        target_year = season_start_year(target_season)
        ages = np.array([(before - row["match_date"]).days for row in matches], dtype=float)
        gaps = np.array([max(0, target_year - season_start_year(row["season"])) for row in matches], dtype=float)
        match_weights = np.power(0.5, ages / self.half_life_days) * np.power(self.offseason_decay, gaps)
        weights = np.repeat(match_weights, 2)

        n_teams = len(teams)
        size = 2 + 2 * n_teams
        center = np.zeros(size, dtype=float)
        center[:2] = [math.log(1.15), math.log(1.45 / 1.15)]
        precision = np.full(size, self.team_precision, dtype=float)
        precision[:2] = [0.5, 2.0]

        team_statuses = team_statuses or {}
        transition_priors = transition_priors or {"established": (0.0, 0.0), "promoted": (0.0, 0.0), "relegated": (0.0, 0.0)}
        self.team_priors = {}
        for name, idx in teams.items():
            st = team_statuses.get(name, "established")
            att_p, def_p = transition_priors.get(st, (0.0, 0.0))
            self.team_priors[name] = (att_p, def_p)
            center[2 + idx] = att_p
            center[2 + n_teams + idx] = def_p
            if st != "established":
                precision[2 + idx] = self.new_team_precision
                precision[2 + n_teams + idx] = self.new_team_precision

        for name, st in team_statuses.items():
            if name not in self.team_priors:
                self.team_priors[name] = transition_priors.get(st, (0.0, 0.0))

        result = minimize(
            objective,
            center.copy(),
            args=(design, goals, weights, precision, center),
            method="L-BFGS-B",
            jac=True,
            bounds=[(-2, 2), (-1.5, 1.5)] + [(-2.5, 2.5)] * (size - 2),
            options={"maxiter": 250, "ftol": 1e-11, "gtol": 1e-6},
        )
        if not result.success or not np.isfinite(result.fun):
            raise ValueError(f"JointGoalModelV3 optimization failed: {result.message}")

        rates = np.exp(design @ result.x)
        hessian = (design.T @ design.multiply((weights * rates)[:, None])).toarray()
        hessian += np.diag(precision)
        covariance = np.linalg.solve(hessian, np.eye(size))
        if not np.all(np.isfinite(covariance)):
            raise ValueError("Invalid Laplace covariance")

        self.teams = teams
        self.parameters = result.x
        self.covariance = covariance
        self.fitted_before = before
        self.latest_training_result = max(row["match_date"] for row in matches)
        return self

    def log_rate_distribution(self, home: str, away: str, day: date) -> tuple[np.ndarray, np.ndarray]:
        if self.parameters is None or self.fitted_before is None:
            raise ValueError("Model must be fitted before prediction")
        if day < self.fitted_before or (self.latest_training_result and day <= self.latest_training_result):
            raise ValueError("Forecast date must follow all training results")
        if home == away:
            raise ValueError("Home and away teams must differ")

        n_teams = len(self.teams)
        features = np.zeros((2, len(self.parameters)), dtype=float)
        features[:, 0] = 1.0
        features[0, 1] = 1.0
        unknown_mean = np.zeros(2, dtype=float)
        unknown_variance = np.zeros(2, dtype=float)

        for row, attack, defense in ((0, home, away), (1, away, home)):
            for idx_role, name, offset in ((0, attack, 2), (1, defense, 2 + n_teams)):
                if name in self.teams:
                    features[row, offset + self.teams[name]] = 1.0
                else:
                    prior_pair = self.team_priors.get(name, (0.0, 0.0))
                    unknown_mean[row] += prior_pair[idx_role]
                    prec = self.new_team_precision if name in self.team_priors else self.team_precision
                    unknown_variance[row] += 1.0 / prec

        mean = features @ self.parameters + unknown_mean
        covariance = features @ self.covariance @ features.T + np.diag(unknown_variance)
        return mean, (covariance + covariance.T) / 2.0

    def score_matrix(
        self,
        home: str,
        away: str,
        day: date,
        rho: float = 0.0,
        uncertainty: bool = True,
        temperature: float = 1.0,
    ) -> np.ndarray:
        """Build calibrated bivariate score matrix using Laplace quadrature and Dixon-Coles rho."""
        mean, covariance = self.log_rate_distribution(home, away, day)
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
        if total > 0.0:
            matrix /= total
        return matrix_temperature_scale(matrix, temperature)


class PriorAwareRunningLeague(RunningLeague):
    """Conjugate Gamma-Poisson running strength model with promotion/relegation priors."""

    def __init__(
        self,
        prior_goals: float = 5.0,
        half_life_days: float = 365.0,
        team_priors: dict | None = None,
    ) -> None:
        super().__init__(prior_goals, half_life_days)
        self.team_priors = dict(team_priors or {})

    def _multipliers(self, name: str, season: str | None) -> tuple[float, float]:
        pair = (
            self.team_priors[(season, name)]
            if season is not None and (season, name) in self.team_priors
            else self.team_priors.get(name, (0.0, 0.0))
        )
        return math.exp(pair[0]), math.exp(pair[1])

    def predict(self, row: dict) -> tuple[list[float], list[float], float, float]:
        day = row["match_date"]
        season = row.get("season")
        self.decay(day)
        home = self.team(row["home"], day)
        away = self.team(row["away"], day)
        league_home, league_away = self.league_means()
        prior = self.prior_goals
        h_m_att, h_m_def = self._multipliers(row["home"], season)
        a_m_att, a_m_def = self._multipliers(row["away"], season)
        home_attack = (prior * h_m_att + home["gf"]) / (prior + home["expected_gf"])
        home_defense = (prior * h_m_def + home["ga"]) / (prior + home["expected_ga"])
        away_attack = (prior * a_m_att + away["gf"]) / (prior + away["expected_gf"])
        away_defense = (prior * a_m_def + away["ga"]) / (prior + away["expected_ga"])
        rate_home = min(4.0, max(0.2, league_home * home_attack * away_defense))
        rate_away = min(4.0, max(0.2, league_away * away_attack * home_defense))
        probabilities, _ = score_probabilities(rate_home, rate_away)
        baseline = [(10.0 + value) / (30.0 + sum(self.results)) for value in self.results]
        return probabilities, baseline, rate_home, rate_away

