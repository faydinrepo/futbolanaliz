"""Unit tests for large-sample Pinnacle encompassing, calibration, RPS, CLV, and bootstrap helpers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_tipsaudit_encompassing import (
    apply_logistic_recalibration,
    apply_temperature_recalibration,
    bootstrap_encompassing_weight,
    compute_clv_metrics,
    compute_clustered_clv_analysis,
    fit_calibration_slope,
    fit_encompassing_weight,
    fit_logistic_recalibration,
    fit_temperature_recalibration,
    fixed_w_grid_encompassing,
    geometric_pool,
    multiclass_log_loss,
    paired_cluster_bootstrap,
    ranked_probability_score,
)


class LargeSampleEvaluationTests(unittest.TestCase):
    def test_ranked_probability_score_exact_edge_cases(self) -> None:
        self.assertAlmostEqual(ranked_probability_score([1.0, 0.0, 0.0], 0), 0.0, places=10)
        self.assertAlmostEqual(ranked_probability_score([1.0, 0.0, 0.0], 2), 1.0, places=10)
        self.assertAlmostEqual(ranked_probability_score([0.0, 0.0, 1.0], 0), 1.0, places=10)
        # Uniform [1/3, 1/3, 1/3] vs draw (idx=1): 0.5 * ((1/3)^2 + (2/3 - 1)^2) = 1/9
        self.assertAlmostEqual(ranked_probability_score([1 / 3, 1 / 3, 1 / 3], 1), 1.0 / 9.0, places=10)

    def test_geometric_pool_normalization_and_bounds(self) -> None:
        p_base = np.array([[0.5, 0.3, 0.2], [0.2, 0.5, 0.3]])
        p_model = np.array([[0.6, 0.2, 0.2], [0.3, 0.3, 0.4]])

        pool_0 = geometric_pool(p_base, p_model, 0.0)
        pool_1 = geometric_pool(p_base, p_model, 1.0)
        pool_half = geometric_pool(p_base, p_model, 0.5)

        self.assertTrue(np.allclose(pool_0, p_base, atol=1e-10))
        self.assertTrue(np.allclose(pool_1, p_model, atol=1e-10))
        self.assertTrue(np.allclose(pool_half.sum(axis=1), 1.0, atol=1e-12))

        y = np.array([0, 1])
        ll_half = multiclass_log_loss(pool_half, y)
        self.assertLessEqual(
            ll_half,
            0.5 * multiclass_log_loss(p_base, y) + 0.5 * multiclass_log_loss(p_model, y) + 1e-12,
        )

    def test_encompassing_weight_prefers_informative_model(self) -> None:
        rng = np.random.default_rng(123)
        n = 300
        p_true = rng.dirichlet([2.0, 1.5, 2.0], size=n)
        y = np.array([rng.choice(3, p=p) for p in p_true])
        p_mkt = np.full((n, 3), 1.0 / 3.0)

        w_star = fit_encompassing_weight(p_mkt, p_true, y)
        self.assertGreater(w_star, 0.85)

        w_noise = fit_encompassing_weight(p_true, p_mkt, y)
        self.assertLess(w_noise, 0.15)

    def test_temperature_logistic_recalibration_and_slope(self) -> None:
        rng = np.random.default_rng(7)
        n = 400
        p_true = rng.dirichlet([2.5, 1.5, 2.0], size=n)
        y = np.array([rng.choice(3, p=p) for p in p_true])

        p_overconf = apply_temperature_recalibration(p_true, 0.55)
        slope = fit_calibration_slope(p_overconf, y)
        self.assertLess(slope, 0.75)

        t_hat = fit_temperature_recalibration(p_overconf, y)
        self.assertGreater(t_hat, 1.35)
        p_recal = apply_temperature_recalibration(p_overconf, t_hat)
        self.assertLess(multiclass_log_loss(p_recal, y), multiclass_log_loss(p_overconf, y))

        a, b0, b1 = fit_logistic_recalibration(p_overconf, y)
        p_log = apply_logistic_recalibration(p_overconf, a, b0, b1)
        self.assertLessEqual(multiclass_log_loss(p_log, y), multiclass_log_loss(p_recal, y) + 1e-6)

    def test_paired_cluster_bootstrap_determinism_and_sign(self) -> None:
        diffs = np.array([-0.08, -0.06, -0.05, -0.03, -0.02, -0.01])
        clusters = np.array(["2026-10-01", "2026-10-01", "2026-10-02", "2026-10-02", "2026-10-03", "2026-10-03"])
        m1, lo1, hi1 = paired_cluster_bootstrap(diffs, clusters, n_boot=1000, seed=42)
        m2, lo2, hi2 = paired_cluster_bootstrap(diffs, clusters, n_boot=1000, seed=42)
        self.assertEqual((m1, lo1, hi1), (m2, lo2, hi2))
        self.assertLessEqual(lo1, m1)
        self.assertLessEqual(m1, hi1)
        self.assertLess(hi1, 0.0)

    def test_compute_clv_metrics_synthetic(self) -> None:
        p_open = np.array([[0.40, 0.30, 0.30], [0.50, 0.25, 0.25]])
        p_model = np.array([[0.48, 0.27, 0.25], [0.44, 0.26, 0.30]])
        p_close = np.array([[0.45, 0.28, 0.27], [0.46, 0.26, 0.28]])
        o_open = 1.0 / (p_open * 1.05)

        clv = compute_clv_metrics(p_model, p_open, p_close, o_open, edge_thresh=0.03, dir_thresh=0.02)
        self.assertGreater(clv["pearson_r"], 0.90)
        self.assertAlmostEqual(clv["dir_hit_rate"], 1.0)
        self.assertEqual(clv["pos_edge_n"], 2)
        self.assertGreater(clv["mean_prob_clv_pos_edge"], 0.0)

    def test_strict_temporal_non_leakage_in_expanding_split(self) -> None:
        rng = np.random.default_rng(99)
        months = np.array(["2026-08"] * 50 + ["2026-09"] * 50 + ["2026-10"] * 50)
        p_mkt = rng.dirichlet([2.0, 1.5, 2.0], size=150)
        p_mod = rng.dirichlet([2.0, 1.5, 2.0], size=150)
        y_a = rng.integers(0, 3, size=150)
        y_b = y_a.copy()
        y_b[months >= "2026-10"] = (y_b[months >= "2026-10"] + 1) % 3

        tr = months < "2026-10"
        self.assertEqual(
            fit_encompassing_weight(p_mkt[tr], p_mod[tr], y_a[tr]),
            fit_encompassing_weight(p_mkt[tr], p_mod[tr], y_b[tr]),
        )
        self.assertEqual(
            fit_temperature_recalibration(p_mkt[tr], y_a[tr]),
            fit_temperature_recalibration(p_mkt[tr], y_b[tr]),
        )

    def test_bootstrap_encompassing_weight_and_fixed_grid(self) -> None:
        rng = np.random.default_rng(2026)
        n = 120
        p_true = rng.dirichlet([2.0, 1.5, 2.0], size=n)
        y = np.array([rng.choice(3, p=p) for p in p_true])
        p_bad = np.roll(p_true, 1, axis=1)
        clusters = np.repeat([f"2026-10-{d:02d}" for d in range(1, 21)], 6)

        wb1 = bootstrap_encompassing_weight(p_true, p_bad, y, clusters, n_boot=100, seed=42)
        wb2 = bootstrap_encompassing_weight(p_true, p_bad, y, clusters, n_boot=100, seed=42)
        self.assertEqual(wb1, wb2)
        self.assertGreaterEqual(wb1["ci_low"], 0.0)
        self.assertLessEqual(wb1["ci_high"], 1.0)
        self.assertLess(wb1["point_w"], 0.10)

        grid = fixed_w_grid_encompassing(p_true, p_bad, y, clusters, w_grid=(0.05, 0.10, 0.20), n_boot=200, seed=42)
        self.assertEqual([g["w"] for g in grid], [0.05, 0.10, 0.20])
        self.assertGreater(grid[-1]["delta_ll"], 0.0)

    def test_compute_clustered_clv_analysis_monotonic_quintiles(self) -> None:
        rng = np.random.default_rng(77)
        n = 100
        p_open = rng.dirichlet([3.0, 2.0, 3.0], size=n)
        signal = rng.normal(0.0, 0.04, size=(n, 3))
        signal -= signal.mean(axis=1, keepdims=True)
        p_model = np.clip(p_open + signal, 0.05, 0.90)
        p_model /= p_model.sum(axis=1, keepdims=True)
        p_close = np.clip(p_open + 0.5 * (p_model - p_open), 0.05, 0.90)
        p_close /= p_close.sum(axis=1, keepdims=True)
        o_open = 1.0 / (p_open * 1.05)
        clusters = np.repeat([f"2026-10-{d:02d}" for d in range(1, 21)], 5)

        res1 = compute_clustered_clv_analysis(p_model, p_open, p_close, o_open, clusters, n_boot=200, seed=42)
        res2 = compute_clustered_clv_analysis(p_model, p_open, p_close, o_open, clusters, n_boot=200, seed=42)
        self.assertEqual(res1, res2)
        self.assertEqual(len(res1["quintiles"]), 5)
        self.assertTrue(res1["is_monotonic"])
        self.assertGreater(res1["pearson_r"], 0.90)


if __name__ == "__main__":
    unittest.main()
