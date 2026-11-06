"""Unit tests for descriptive corner expectations."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from corner_stats import calculate_corner_expectation, poisson_over, poisson_pmf


class CornerStatsTest(unittest.TestCase):
    def test_invalid_goal_rates_are_rejected(self):
        for value in (-1, float("nan"), float("inf")):
            for home, away in ((value, 1.0), (1.0, value)):
                with self.subTest(home=home, away=away), self.assertRaises(ValueError):
                    calculate_corner_expectation("Süper Lig", "A", "B", home, away)

    def test_assumed_parameters_are_explicit(self):
        result = calculate_corner_expectation("Unknown League", "A", "B", 1.2, 1.2)
        self.assertFalse(result["validated"])
        self.assertEqual(result["observed_corner_matches"], 0)
        self.assertEqual(result["baseline_basis"], "assumed_generic_constants")
        self.assertIn("varsayım", result["scope_note"])

    def test_poisson_pmf_and_over_sanity(self):
        # Mean of 10
        lmbda = 10.0
        # Sum of pmf over range 0..30 should be very close to 1
        total_p = sum(poisson_pmf(k, lmbda) for k in range(35))
        self.assertAlmostEqual(total_p, 1.0, places=4)

        # Monotonicity of over thresholds
        p7 = poisson_over(7.5, lmbda)
        p8 = poisson_over(8.5, lmbda)
        p9 = poisson_over(9.5, lmbda)
        p10 = poisson_over(10.5, lmbda)
        self.assertGreater(p7, p8)
        self.assertGreater(p8, p9)
        self.assertGreater(p9, p10)

    def test_corner_expectation_structure_and_bounds(self):
        res = calculate_corner_expectation("Süper Lig", "Konyaspor", "Galatasaray", 1.05, 1.64)
        self.assertEqual(res["status"], "statistical_context")
        self.assertIn("expected_corners", res)
        exp = res["expected_corners"]
        self.assertGreaterEqual(exp["home"], 2.0)
        self.assertLessEqual(exp["home"], 9.5)
        self.assertGreaterEqual(exp["away"], 1.8)
        self.assertLessEqual(exp["away"], 8.5)
        self.assertAlmostEqual(exp["total"], exp["home"] + exp["away"], places=2)
        self.assertEqual(exp["rounded_estimate"], int(round(exp["total"])))

    def test_higher_expected_goals_increase_expected_corners(self):
        low = calculate_corner_expectation("Premier League", "Team A", "Team B", 0.7, 0.7)
        high = calculate_corner_expectation("Premier League", "Team A", "Team B", 2.2, 2.2)
        self.assertGreater(high["expected_corners"]["total"], low["expected_corners"]["total"])
        self.assertGreater(high["total_corners"]["over_9_5"], low["total_corners"]["over_9_5"])

    def test_unknown_league_fallback(self):
        res = calculate_corner_expectation("Unknown League", "A", "B", 1.2, 1.2)
        self.assertEqual(res["status"], "statistical_context")
        self.assertGreater(res["expected_corners"]["total"], 5.0)

    def test_scandinavian_safety_brake_auto_detection(self):
        bodo_res = calculate_corner_expectation("Champions League", "Bodø/Glimt", "Lille", 1.25, 1.02)
        self.assertTrue(bodo_res["environmental_context"]["scandinavian_safety_brake"])
        self.assertEqual(bodo_res["environmental_context"]["pitch_type"], "artificial_turf")
        self.assertIn("İskandinavya/Zemin Güvenlik Freni Devrede", bodo_res["summary_text"])

        # Compare with natural grass normal venue with identical xG
        normal_res = calculate_corner_expectation("Champions League", "Real Madrid", "Lille", 1.25, 1.02, pitch_type="natural_grass")
        self.assertFalse(normal_res["environmental_context"]["scandinavian_safety_brake"])
        self.assertGreater(normal_res["expected_corners"]["total"], bodo_res["expected_corners"]["total"])

    def test_weather_modifiers_impact(self):
        base = calculate_corner_expectation("Premier League", "Arsenal", "Chelsea", 1.6, 1.2, weather="normal")
        wet = calculate_corner_expectation("Premier League", "Arsenal", "Chelsea", 1.6, 1.2, weather="wet_pitch")
        cold = calculate_corner_expectation("Premier League", "Arsenal", "Chelsea", 1.6, 1.2, weather="extreme_cold")

        self.assertGreater(wet["expected_corners"]["total"], base["expected_corners"]["total"])
        self.assertLess(cold["expected_corners"]["total"], base["expected_corners"]["total"])


if __name__ == "__main__":
    unittest.main()

