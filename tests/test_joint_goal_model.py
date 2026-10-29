"""Numerical derivatives, posterior approximation and chronological isolation."""

import json
import math
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from evaluate_goal_model import enrich, replay
from joint_goal_model import JointGoalModel, design_matrix, objective
import train_joint_goal_model as training
from train_goal_model import calibrated_score_probabilities


def match(day, home="A", away="B", gh=2, ga=1, season="2024-25"):
    return {"competition": "Test", "season": season, "date": day,
            "match_date": date.fromisoformat(day), "home": home, "away": away,
            "goals_home": gh, "goals_away": ga, "source_id": day, "source_line": "1"}


def history():
    return [match(f"2024-01-{i:02}", "A" if i % 2 else "B", "B" if i % 2 else "A", 2, i % 3)
            for i in range(1, 9)]


class JointGoalTest(unittest.TestCase):
    def test_analytic_gradient_matches_finite_differences(self):
        design, goals = design_matrix(history(), {"A": 0, "B": 1})
        theta = np.array([0.2, 0.25, 0.1, -0.1, 0.15, -0.15])
        weights = np.linspace(0.5, 1, len(goals))
        precision, center = np.ones(6) * 5, np.zeros(6)
        _, gradient = objective(theta, design, goals, weights, precision, center)
        numeric = []
        for index in range(len(theta)):
            step = np.zeros_like(theta)
            step[index] = 1e-6
            plus = objective(theta + step, design, goals, weights, precision, center)[0]
            minus = objective(theta - step, design, goals, weights, precision, center)[0]
            numeric.append((plus - minus) / 2e-6)
        np.testing.assert_allclose(gradient, numeric, rtol=1e-6, atol=1e-6)

    def test_fit_rejects_current_and_future_results(self):
        with self.assertRaisesRegex(ValueError, "precede"):
            JointGoalModel().fit(history(), date(2024, 1, 8))
        with self.assertRaisesRegex(ValueError, "history"):
            JointGoalModel().fit([], date(2024, 1, 9))

    def test_fit_is_deterministic_under_row_permutation(self):
        a = JointGoalModel().fit(history(), date(2024, 1, 9))
        b = JointGoalModel().fit(list(reversed(history())), date(2024, 1, 9))
        np.testing.assert_allclose(a.parameters, b.parameters, atol=1e-12)
        np.testing.assert_allclose(a.covariance, b.covariance, atol=1e-12)

    def test_laplace_covariance_inverts_the_actual_objective_hessian(self):
        rows, cutoff = history(), date(2024, 1, 9)
        model = JointGoalModel().fit(rows, cutoff)
        design, goals = design_matrix(rows, model.teams)
        weights = np.repeat([0.5 ** ((cutoff - row["match_date"]).days / 365) for row in rows], 2)
        precision = np.full(len(model.parameters), 15.0)
        precision[:2] = [0.5, 2]
        center = np.zeros(len(model.parameters))
        center[:2] = [math.log(1.15), math.log(1.45 / 1.15)]
        columns = []
        for index in range(len(model.parameters)):
            delta = np.zeros(len(model.parameters))
            delta[index] = 1e-5
            plus = objective(model.parameters + delta, design, goals, weights, precision, center)[1]
            minus = objective(model.parameters - delta, design, goals, weights, precision, center)[1]
            columns.append((plus - minus) / 2e-5)
        hessian = np.column_stack(columns)
        np.testing.assert_allclose(hessian @ model.covariance, np.eye(len(model.parameters)), atol=1e-7)

    def test_uncertain_forecast_is_a_normalized_positive_score_law(self):
        model = JointGoalModel().fit(history(), date(2024, 1, 9))
        forecast = model.forecast("A", "B", date(2024, 1, 10), True)
        matrix = forecast["matrix"]
        self.assertAlmostEqual(float(matrix.sum()), 1)
        self.assertTrue(np.all(np.isfinite(matrix)))
        self.assertTrue(np.all(matrix >= 0))
        self.assertGreater(forecast["retained_mass"], 1 - 1e-7)
        counts = np.arange(matrix.shape[0])
        self.assertAlmostEqual(forecast["expected_goals"][0], float(np.dot(matrix.sum(axis=1), counts)))
        self.assertAlmostEqual(forecast["expected_goals"][1], float(np.dot(matrix.sum(axis=0), counts)))

    def test_prediction_covariance_is_positive_and_unknown_teams_keep_uncertainty(self):
        model = JointGoalModel(team_precision=15).fit(history(), date(2024, 1, 9))
        _, known = model.log_rate_distribution("A", "B", date(2024, 1, 10))
        _, unknown = model.log_rate_distribution("New", "Other", date(2024, 1, 10))
        self.assertGreater(np.linalg.eigvalsh(known).min(), 0)
        self.assertGreaterEqual(unknown[0, 0], 2 / 15)
        self.assertGreaterEqual(unknown[1, 1], 2 / 15)
        self.assertTrue(np.all(np.isfinite(model.forecast("New", "Other", date(2024, 1, 10))["matrix"])))

    def test_zero_covariance_quadrature_recovers_point_forecast(self):
        model = JointGoalModel().fit(history(), date(2024, 1, 9))
        model.covariance[:] = 0
        uncertain = model.forecast("A", "B", date(2024, 1, 10), True)
        point = model.forecast("A", "B", date(2024, 1, 10), False)
        np.testing.assert_allclose(uncertain["matrix"], point["matrix"], atol=1e-14)

    def test_roundtrip_restores_future_distribution(self):
        model = JointGoalModel().fit(history(), date(2024, 1, 9))
        restored = JointGoalModel.restore(json.loads(json.dumps(model.export())))
        np.testing.assert_allclose(model.forecast("A", "B", date(2024, 1, 10))["matrix"],
                                   restored.forecast("A", "B", date(2024, 1, 10))["matrix"], atol=1e-14)

    def test_corrupt_covariance_and_dates_are_rejected(self):
        model = JointGoalModel().fit(history(), date(2024, 1, 9))
        state = model.export()
        state["covariance"][0][0] = -10
        with self.assertRaisesRegex(ValueError, "covariance"):
            JointGoalModel.restore(state)
        with self.assertRaises(ValueError):
            model.forecast("A", "B", date(2024, 1, 8))
        with self.assertRaises(ValueError):
            model.forecast("A", "A", date(2024, 1, 10))

    def test_monthly_replay_uses_only_strictly_earlier_results(self):
        rows = history() + [match("2025-01-01", season="2025-26"),
                            match("2025-01-08", "B", "A", season="2025-26"),
                            match("2025-02-01", season="2025-26")]
        a = training.joint_replay(rows, "2025-26", 365, 15)
        changed = [{**row, "goals_home": 9} if row["date"] == "2025-01-01" else row for row in rows]
        b = training.joint_replay(changed, "2025-26", 365, 15)
        np.testing.assert_array_equal(a[0]["point"]["outcomes"], b[0]["point"]["outcomes"])
        np.testing.assert_array_equal(a[1]["point"]["outcomes"], b[1]["point"]["outcomes"])
        self.assertFalse(np.allclose(a[2]["point"]["outcomes"], b[2]["point"]["outcomes"]))
        for item in a:
            self.assertLess(item["latest_training_result"], item["key"][0])
            self.assertLessEqual(item["fitted_before"], item["key"][0])

    def test_zero_blend_recovers_every_baseline_metric_exactly(self):
        rows = history()
        baseline = [enrich(row, 0.85) for row in replay(rows, 10, 180, "2024-25")]
        raw = [{"key": (row["date"], row["home"], row["away"])} for row in baseline]
        result = training.mixture_predictions(raw, baseline, {"blend": 0, "temperature": 1, "uncertainty": False})
        for actual, expected in zip(result, baseline):
            for field in ("probabilities", "log_loss", "score_log_loss", "over_2_5", "btts"):
                self.assertEqual(actual[field], expected[field])

    def test_mixture_metrics_match_an_explicitly_combined_score_matrix(self):
        baseline = [enrich(row, 0.85) for row in replay(history(), 10, 180, "2024-25")][:1]
        row = baseline[0]
        _, base_scores = calibrated_score_probabilities(row["expected_goals_home"], row["expected_goals_away"], 0.85)
        _, new_scores = calibrated_score_probabilities(2, 1, 1)
        raw_matrix = np.zeros((13, 13))
        for h, a, p in new_scores:
            raw_matrix[h, a] = p
        raw = [{"key": (row["date"], row["home"], row["away"]), "point": training.features(raw_matrix, row),
                "fitted_before": row["date"], "latest_training_result": "2023-12-31", "retained_mass": 1}]
        measured = training.mixture_predictions(raw, baseline, {"blend": 0.5, "temperature": 1, "uncertainty": False})[0]
        combined = [(h, a, 0.5 * p + 0.5 * new_scores[i][2]) for i, (h, a, p) in enumerate(base_scores)]
        self.assertAlmostEqual(measured["over_2_5"], sum(p for h, a, p in combined if h + a >= 3))
        self.assertAlmostEqual(measured["btts"], sum(p for h, a, p in combined if h and a))
        cell = next(p for h, a, p in combined if (h, a) == (row["goals_home"], row["goals_away"]))
        self.assertAlmostEqual(measured["score_log_loss"], -math.log(cell))
        # Zero and nonzero blends share a schema across different test seasons.
        null = training.mixture_predictions(raw, baseline, {"blend": 0, "temperature": 1, "uncertainty": False})[0]
        self.assertEqual(set(null), set(measured))
        self.assertNotIn("calibration_delta_log_loss", training.metrics([measured]))

    def test_selection_rejects_test_season_data(self):
        with self.assertRaisesRegex(ValueError, "test-season"):
            training.select_joint([match("2026-08-01", season="2026-27")], "2025-26", [])

    def test_invalid_mixture_weights_are_rejected(self):
        for weight in (-1, 2, float("nan")):
            with self.assertRaises(ValueError):
                training.mixture_predictions([], [], {"blend": weight, "temperature": 1})

    def test_optimizer_failure_is_not_silently_exported_as_a_model(self):
        with patch("joint_goal_model.minimize") as optimizer:
            optimizer.return_value.success = False
            optimizer.return_value.message = "test failure"
            with self.assertRaisesRegex(ValueError, "optimization failed"):
                JointGoalModel().fit(history(), date(2024, 1, 9))


if __name__ == "__main__":
    unittest.main()
