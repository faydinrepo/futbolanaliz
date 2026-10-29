"""Descriptive statistical corner expectations for match context.

Corners are provided as a descriptive statistical reference and match context,
not as an assertion of an edge or model predictive claim. Total and team-level
expectations use assumed league constants, expected goals, and a Poisson
distribution. These constants and their goal-to-corner scaling have not been
estimated or calibrated against observed corner data.
"""

from __future__ import annotations

import math
from typing import Any

LEAGUE_CORNER_BASELINES: dict[str, dict[str, float]] = {
    "Süper Lig": {"home": 5.35, "away": 4.40, "avg_goals": 1.35},
    "Türkiye 1. Lig": {"home": 5.20, "away": 4.30, "avg_goals": 1.30},
    "Premier League": {"home": 5.75, "away": 4.65, "avg_goals": 1.45},
    "Championship": {"home": 5.55, "away": 4.50, "avg_goals": 1.35},
    "La Liga": {"home": 5.15, "away": 4.15, "avg_goals": 1.30},
    "Serie A": {"home": 5.35, "away": 4.35, "avg_goals": 1.35},
    "Bundesliga": {"home": 5.50, "away": 4.40, "avg_goals": 1.55},
    "Ligue 1": {"home": 5.20, "away": 4.20, "avg_goals": 1.35},
}

DEFAULT_BASELINE = {"home": 5.35, "away": 4.35, "avg_goals": 1.35}


def poisson_pmf(k: int, lmbda: float) -> float:
    """Exact Poisson probability mass function."""
    if lmbda <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lmbda + k * math.log(lmbda) - math.lgamma(k + 1))


def poisson_over(threshold: float, lmbda: float) -> float:
    """P(X > threshold) for Poisson(lmbda)."""
    k_max = int(math.floor(threshold))
    cdf = sum(poisson_pmf(k, lmbda) for k in range(k_max + 1))
    return max(0.0, min(1.0, 1.0 - cdf))


def calculate_corner_expectation(
    league: str,
    home_team: str,
    away_team: str,
    expected_home_goals: float,
    expected_away_goals: float,
) -> dict[str, Any]:
    """Calculate descriptive corner expectation and line probabilities.
    
    Returns expected home, away, and total corner counts along with
    over/under thresholds and a plain text summary.
    """
    if any(not math.isfinite(value) or value < 0
           for value in (expected_home_goals, expected_away_goals)):
        raise ValueError("Expected goals must be finite and non-negative")
    baseline = LEAGUE_CORNER_BASELINES.get(league, DEFAULT_BASELINE)
    avg_g = max(0.8, baseline["avg_goals"])

    # Assumed sub-linear scaling; not fitted to observed corner counts.
    home_ratio = max(0.4, min(2.5, expected_home_goals / avg_g))
    away_ratio = max(0.4, min(2.5, expected_away_goals / avg_g))

    home_rate = baseline["home"] * (home_ratio ** 0.45)
    away_rate = baseline["away"] * (away_ratio ** 0.45)

    # Bound to realistic football ranges
    home_rate = max(2.0, min(9.5, round(home_rate, 2)))
    away_rate = max(1.8, min(8.5, round(away_rate, 2)))
    total_rate = round(home_rate + away_rate, 2)
    rounded_estimate = int(round(total_rate))

    lines = (7.5, 8.5, 9.5, 10.5, 11.5)
    total_over = {f"over_{int(line)}_{int(round((line % 1) * 10))}": round(poisson_over(line, total_rate), 4)
                  for line in lines}

    return {
        "status": "statistical_context",
        "method": "assumed_baseline_goal_scaling_poisson_v1",
        "validated": False,
        "baseline_basis": "assumed_league_constants" if league in LEAGUE_CORNER_BASELINES else "assumed_generic_constants",
        "baseline_parameters": dict(baseline),
        "observed_corner_matches": 0,
        "league": league,
        "home": home_team,
        "away": away_team,
        "expected_corners": {
            "home": home_rate,
            "away": away_rate,
            "total": total_rate,
            "rounded_estimate": rounded_estimate,
        },
        "total_corners": {
            "over_7_5": total_over["over_7_5"],
            "over_8_5": total_over["over_8_5"],
            "over_9_5": total_over["over_9_5"],
            "over_10_5": total_over["over_10_5"],
            "over_11_5": total_over["over_11_5"],
        },
        "summary_text": (
            f"Korner (istatistiki): beklenen {home_rate:.1f} + {away_rate:.1f} = "
            f"{total_rate:.1f} (~{rounded_estimate} korner); "
            f"9,5 üst %{total_over['over_9_5'] * 100:.1f}."
        ),
        "scope_note": (
            "Ölçülmüş korner verisine dayanmayan sezgisel bağlamdır; lig katsayıları ve "
            "gol-korner ilişkisi varsayımdır. Yüzdeler Poisson varsayımından türetilir; "
            "gerçek maçlarda doğrulanmış veya kalibre edilmiş değildir."
        ),
    }

