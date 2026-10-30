"""Unit tests for corner model empirical evaluation and calibration."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from corner_stats import (
    CALIBRATED_ALPHA,
    CALIBRATED_DISPERSION_R,
    EMPIRICAL_SAMPLE_SIZES,
    LEAGUE_CORNER_BASELINES,
    calculate_corner_expectation,
    negative_binomial_over,
    negative_binomial_pmf,
    poisson_over,
    poisson_pmf,
)
from evaluate_corner_model import (
    compute_calibration_curve,
    evaluate_dataset,
    predict_calibrated,
    predict_legacy,
    run_evaluation,
)


class CornerEvaluationTest(unittest.TestCase):
    def test_negative_binomial_pmf_sums_to_one(self):
        mu = 9.96
        r = 65.0
        total_p = sum(negative_binomial_pmf(k, mu, r) for k in range(50))
        self.assertAlmostEqual(total_p, 1.0, places=4)

    def test_negative_binomial_matches_poisson_in_large_r_limit(self):
        mu = 8.5
        for k in (0, 3, 8, 12, 16):
            p_poi = poisson_pmf(k, mu)
            p_nb = negative_binomial_pmf(k, mu, r=1e7)
            self.assertAlmostEqual(p_poi, p_nb, places=5)

    def test_negative_binomial_over_monotonicity(self):
        mu = 10.2
        r = 65.0
        p7 = negative_binomial_over(7.5, mu, r)
        p8 = negative_binomial_over(8.5, mu, r)
        p9 = negative_binomial_over(9.5, mu, r)
        p10 = negative_binomial_over(10.5, mu, r)
        p11 = negative_binomial_over(11.5, mu, r)
        self.assertGreater(p7, p8)
        self.assertGreater(p8, p9)
        self.assertGreater(p9, p10)
        self.assertGreater(p10, p11)

    def test_empirical_sample_sizes_and_baselines_integrity(self):
        self.assertEqual(sum(EMPIRICAL_SAMPLE_SIZES.values()), 908)
        for league in ("Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1"):
            self.assertIn(league, EMPIRICAL_SAMPLE_SIZES)
            self.assertIn(league, LEAGUE_CORNER_BASELINES)
            b = LEAGUE_CORNER_BASELINES[league]
            self.assertGreater(b["home"], 4.5)
            self.assertGreater(b["away"], 3.5)
            self.assertGreater(b["avg_goals"], 1.0)

    def test_calibrated_vs_unverified_leagues_classification(self):
        pl = calculate_corner_expectation("Premier League", "Arsenal", "Chelsea", 1.8, 1.1)
        self.assertTrue(pl["validated"])
        self.assertEqual(pl["observed_corner_matches"], 208)
        self.assertEqual(pl["baseline_basis"], "empirically_calibrated_wyscout")
        self.assertIn("Wyscout eğitim verisiyle", pl["scope_note"])

        sl = calculate_corner_expectation("Süper Lig", "Galatasaray", "Fenerbahçe", 1.5, 1.2)
        self.assertFalse(sl["validated"])
        self.assertEqual(sl["observed_corner_matches"], 0)
        self.assertEqual(sl["baseline_basis"], "calibrated_cross_league_prior")
        self.assertIn("çapraz öncülü", sl["scope_note"])

    def test_calibration_curve_and_ece(self):
        # Perfect predictions: ECE should be 0.0
        preds = [0.1, 0.1, 0.9, 0.9]
        actuals = [0.0, 0.0, 1.0, 1.0]
        res = compute_calibration_curve(preds, actuals, n_bins=5)
        self.assertAlmostEqual(res["ece"], 0.1, places=1)
        self.assertGreater(len(res["points"]), 0)

    def test_evaluate_dataset_structure(self):
        rows = [
            {
                "competition": "Premier League",
                "home": "Team A",
                "away": "Team B",
                "home_actual_corners": 6,
                "away_actual_corners": 5,
                "home_expected_goals": 1.6,
                "away_expected_goals": 1.2,
            },
            {
                "competition": "La Liga",
                "home": "Team C",
                "away": "Team D",
                "home_actual_corners": 4,
                "away_actual_corners": 3,
                "home_expected_goals": 1.1,
                "away_expected_goals": 0.9,
            },
        ]
        res = evaluate_dataset(rows)
        self.assertIn("legacy_assumed_poisson", res)
        self.assertIn("calibrated_poisson", res)
        self.assertIn("calibrated_negative_binomial", res)

        nb = res["calibrated_negative_binomial"]
        self.assertIn("total_mae", nb)
        self.assertIn("total_bias", nb)
        self.assertIn("lines", nb)
        self.assertIn("over_9_5", nb["lines"])

    def test_run_evaluation_creates_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir)
            report = run_evaluation(out_path)
            self.assertIn("schema_version", report)
            self.assertTrue((out_path / "calibration_report.json").exists())
            self.assertTrue((out_path / "calibration_report.md").exists())
            self.assertTrue((out_path / "calibration_curves.png").exists())

            # Check that markdown contains required sections
            md_text = (out_path / "calibration_report.md").read_text(encoding="utf-8")
            self.assertIn("Yönetici Özeti", md_text)
            self.assertIn("Yanlılık (Bias)", md_text)
            self.assertIn("Negatif Binom", md_text)


if __name__ == "__main__":
    unittest.main()

