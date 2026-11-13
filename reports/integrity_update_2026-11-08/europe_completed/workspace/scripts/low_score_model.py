"""Dixon–Coles low-score correction followed by coherent outcome calibration.

Only 0–0, 0–1, 1–0 and 1–1 receive a dependence correction. This extends the
existing running-strength model; it is not a refit of the original regression.
Reference: Dixon & Coles (1997), doi:10.1111/1467-9876.00065, equation 4.2.
"""

from __future__ import annotations

import math

from train_goal_model import (calibrated_score_probabilities, outcome_index,
                              score_probabilities, temperature_scale)


def low_score_probabilities(home_rate: float, away_rate: float,
                            temperature: float, rho: float = 0.0
                            ) -> tuple[list[float], list[tuple[int, int, float]]]:
    if not all(math.isfinite(value) for value in (home_rate, away_rate, temperature, rho)):
        raise ValueError("Score parameters must be finite")
    if min(home_rate, away_rate, temperature) <= 0:
        raise ValueError("Goal rates and temperature must be positive")
    factors = {(0, 0): 1 - home_rate * away_rate * rho,
               (0, 1): 1 + home_rate * rho,
               (1, 0): 1 + away_rate * rho,
               (1, 1): 1 - rho}
    if min(factors.values()) <= 0:
        raise ValueError("Rho produces a non-positive low-score probability")
    if rho == 0:
        return calibrated_score_probabilities(home_rate, away_rate, temperature)
    _, raw = score_probabilities(home_rate, away_rate)
    corrected = [(home, away, probability * factors.get((home, away), 1.0))
                 for home, away, probability in raw]
    total = sum(p for _, _, p in corrected)
    corrected = [(h, a, p / total) for h, a, p in corrected]
    outcomes = [sum(p for h, a, p in corrected if outcome_index(h, a) == result)
                for result in range(3)]
    calibrated = temperature_scale(outcomes, temperature)
    scores = [(h, a, p * calibrated[outcome_index(h, a)] / outcomes[outcome_index(h, a)])
              for h, a, p in corrected]
    return calibrated, scores
