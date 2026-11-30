"""Unit tests for Club Goal Model v3 promotion/relegation priors, off-season decay, and calibration."""

from __future__ import annotations

import csv
import math
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from goal_model_v2 import matrix_outcomes
from goal_model_v3 import (
    JointGoalModelV3,
    PriorAwareRunningLeague,
    classify_season_teams,
    estimate_transition_priors,
    load_higher_tier_teams,
    previous_season,
    season_start_year,
)
from train_goal_model import RunningLeague


def _make_season_matches(season: str, start: date, teams: list[str], strong: str | None = None, weak: str | None = None) -> list[dict]:
    rows = []
    day = start
    for i, h in enumerate(teams):
        for j, a in enumerate(teams):
            if i == j:
                continue
            gh = 2 if h == strong else (0 if h == weak else 1)
            ga = 2 if a == strong else (0 if a == weak else 1)
            if h == weak and a != weak:
                ga = max(ga, 2)
            if a == weak and h != weak:
                gh = max(gh, 2)
            rows.append({
                "season": season,
                "date": str(day),
                "match_date": day,
                "home": h,
                "away": a,
                "goals_home": gh,
                "goals_away": ga,
            })
            day += timedelta(days=2)
    return rows


class GoalModelV3Test(unittest.TestCase):
    def test_season_helpers_and_team_classification(self):
        self.assertEqual(season_start_year("2025-26"), 2025)
        self.assertEqual(previous_season("2026-27"), "2025-26")
        self.assertEqual(previous_season("2000-01"), "1999-00")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            csv_path = Path(tmp) / "curated.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["competition", "season", "home", "away"])
                w.writeheader()
                w.writerow({"competition": "Premier League", "season": "2025-26", "home": "RelClub", "away": "StayPL"})
            higher = load_higher_tier_teams(csv_path)

        matches = _make_season_matches("2025-26", date(2025, 8, 10), ["EstA", "EstB", "EstC"])
        matches += _make_season_matches("2026-27", date(2026, 8, 10), ["EstA", "PromClub", "RelClub"])
        statuses = classify_season_teams("Championship", matches, "2026-27", higher)
        self.assertEqual(statuses["EstA"], "established")
        self.assertEqual(statuses["PromClub"], "promoted")
        self.assertEqual(statuses["RelClub"], "relegated")

    def test_transition_priors_are_leak_free(self):
        # 2023-24 established teams; 2024-25 promoted team WeakProm scores 0 and concedes 2+;
        # 2025-26 promoted team SuperProm scores 3+ (must NOT leak into before_season='2025-26'!).
        m_23 = _make_season_matches("2023-24", date(2023, 8, 10), ["A", "B", "C", "D"])
        m_24 = _make_season_matches("2024-25", date(2024, 8, 10), ["A", "B", "C", "WeakProm"], weak="WeakProm")
        m_25 = _make_season_matches("2025-26", date(2025, 8, 10), ["A", "B", "C", "SuperProm"], strong="SuperProm")

        priors_25 = estimate_transition_priors({"TestLeague": m_23 + m_24 + m_25}, {}, "2025-26", shrinkage_k=0.0)
        priors_26 = estimate_transition_priors({"TestLeague": m_23 + m_24 + m_25}, {}, "2026-27", shrinkage_k=0.0)

        self.assertLess(priors_25["promoted"][0], 0.0)
        self.assertGreater(priors_25["promoted"][1], 0.0)
        # Adding SuperProm in 2025-26 changes priors_26, proving priors_25 never touched 2025-26.
        self.assertGreater(priors_26["promoted"][0], priors_25["promoted"][0])

    def test_v3_fit_applies_priors_for_unseen_teams_and_produces_valid_matrix(self):
        hist = _make_season_matches("2025-26", date(2025, 8, 10), ["EstA", "EstB", "EstC", "EstD"])
        statuses = {"EstA": "established", "EstB": "established", "PromNew": "promoted", "RelNew": "relegated"}
        priors = {"established": (0.0, 0.0), "promoted": (-0.25, 0.15), "relegated": (0.20, -0.20)}

        model = JointGoalModelV3(half_life_days=365.0, team_precision=15.0, offseason_decay=0.75).fit(
            hist, date(2026, 8, 15), "2026-27", statuses, priors
        )

        # Unseen promoted vs established should predict lower home expected goals than unseen relegated vs established
        mat_prom = model.score_matrix("PromNew", "EstA", date(2026, 8, 16), rho=-0.06, uncertainty=True, temperature=1.0)
        mat_rel = model.score_matrix("RelNew", "EstA", date(2026, 8, 16), rho=-0.06, uncertainty=True, temperature=1.0)

        self.assertAlmostEqual(float(mat_prom.sum()), 1.0, places=9)
        self.assertAlmostEqual(float(mat_rel.sum()), 1.0, places=9)
        self.assertTrue(np.all(mat_prom >= 0.0))
        self.assertTrue(np.all(mat_rel >= 0.0))

        p_prom = matrix_outcomes(mat_prom)
        p_rel = matrix_outcomes(mat_rel)
        self.assertAlmostEqual(float(p_prom.sum()), 1.0, places=9)
        self.assertGreater(p_rel[0], p_prom[0])

    def test_v3_rejects_target_date_or_later_training_data(self):
        hist = _make_season_matches("2025-26", date(2025, 8, 10), ["EstA", "EstB", "EstC"])
        with self.assertRaises(ValueError):
            JointGoalModelV3().fit(hist, date(2025, 8, 12), "2025-26")

    def test_prior_aware_running_league_matches_baseline_for_established_and_shifts_new(self):
        hist = _make_season_matches("2025-26", date(2025, 8, 10), ["EstA", "EstB", "EstC"])
        base = RunningLeague(5.0, 365.0)
        aware = PriorAwareRunningLeague(
            5.0,
            365.0,
            team_priors={
                ("2026-27", "PromNew"): (-0.25, 0.15),
                ("2026-27", "RelNew"): (0.20, -0.20),
            },
        )
        for row in hist:
            base.update(row)
            aware.update(row)

        q_est = {"match_date": date(2026, 8, 15), "season": "2026-27", "home": "EstA", "away": "EstB"}
        self.assertEqual(base.predict(q_est)[:2], aware.predict(q_est)[:2])

        _, _, rh_prom, ra_prom = aware.predict(
            {"match_date": date(2026, 8, 15), "season": "2026-27", "home": "PromNew", "away": "EstA"}
        )
        _, _, rh_rel, ra_rel = aware.predict(
            {"match_date": date(2026, 8, 15), "season": "2026-27", "home": "RelNew", "away": "EstA"}
        )
        self.assertLess(rh_prom, rh_rel)
        self.assertGreater(ra_prom, ra_rel)


if __name__ == "__main__":
    unittest.main()

