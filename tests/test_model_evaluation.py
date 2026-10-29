"""Prevent future leakage and verify calibration/error diagnostics."""

import math
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evaluate_goal_model as evaluation
from train_goal_model import calibrated_score_probabilities


def match(day, season, home="A", away="B", gh=2, ga=1):
    return {"competition": "Test", "season": season, "date": day,
            "match_date": date.fromisoformat(day), "home": home, "away": away,
            "goals_home": gh, "goals_away": ga, "source_id": day, "source_line": "1"}


def history():
    return [match("2021-08-01", "2021-22"), match("2022-08-01", "2022-23"),
            match("2022-08-08", "2022-23", "B", "A", 0, 0),
            match("2023-08-01", "2023-24"), match("2023-08-08", "2023-24", "B", "A")]


class EvaluationTest(unittest.TestCase):
    def test_as_of_cutoff_excludes_later_scored_fixtures(self):
        rows = history()
        with patch.object(evaluation, "PRIOR_GRID", (10.0,)), patch.object(
                evaluation, "HALF_LIFE_GRID", (180.0,)):
            fold, predictions = evaluation.evaluate_fold(rows, "2023-24", bootstrap=10,
                                                         as_of=date(2023, 8, 3))
        self.assertEqual(len(predictions), 1)
        self.assertEqual(fold["test_through"], "2023-08-01")
        self.assertEqual(fold["as_of"], "2023-08-03")
        self.assertFalse(fold["partial_season"])

    def test_current_season_is_partial_and_never_selects_its_own_parameters(self):
        rows = history() + [match("2024-08-01", "2024-25"),
                            match("2025-08-01", "2025-26"),
                            match("2026-08-01", "2026-27"),
                            match("2026-08-08", "2026-27", "B", "A")]
        with patch.object(evaluation, "PRIOR_GRID", (10.0,)), patch.object(
                evaluation, "HALF_LIFE_GRID", (180.0,)):
            first, a = evaluation.evaluate_fold(rows, "2026-27", bootstrap=10, as_of=date(2026, 10, 28))
            changed = [{**row, "goals_home": 9} if row["season"] == "2026-27" else row for row in rows]
            second, b = evaluation.evaluate_fold(changed, "2026-27", bootstrap=10, as_of=date(2026, 10, 28))
        self.assertTrue(first["partial_season"])
        self.assertEqual(first["validation_season"], "2025-26")
        self.assertEqual(first["selected"], second["selected"])
        self.assertEqual(a[0]["probabilities"], b[0]["probabilities"])
        self.assertNotIn("2026-27", first["train_seasons"])

    def test_no_matches_before_cutoff_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no development or test"):
            evaluation.evaluate_fold(history(), "2023-24", bootstrap=10, as_of=date(2023, 7, 1))

    def test_missing_current_calibration_is_not_a_zero_success_rate(self):
        curves = evaluation.reliability([])
        self.assertEqual(evaluation.metrics([]), {"matches": 0})
        for curve in curves.values():
            self.assertIsNone(curve["mean_probability"])
            self.assertIsNone(curve["observed_rate"])
            self.assertIsNone(curve["ece"])

    def test_test_outcomes_do_not_choose_parameters_or_change_own_prediction(self):
        with patch.object(evaluation, "PRIOR_GRID", (10.0,)), patch.object(
                evaluation, "HALF_LIFE_GRID", (180.0,)):
            first, a = evaluation.evaluate_fold(history(), "2023-24", bootstrap=10)
            changed = history()
            changed[3] = {**changed[3], "goals_home": 9, "goals_away": 0}
            second, b = evaluation.evaluate_fold(changed, "2023-24", bootstrap=10)
        self.assertEqual(first["selected"], second["selected"])
        self.assertEqual(a[0]["probabilities"], b[0]["probabilities"])
        self.assertLess(first["development_through"], first["test_from"])
        self.assertEqual(first["train_seasons"], ["2021-22"])

    def test_parameter_selector_rejects_future_seasons(self):
        with self.assertRaisesRegex(ValueError, "future season"):
            evaluation.select_parameters(history(), "2022-23")

    def test_overlapping_development_and_test_dates_are_rejected(self):
        rows = history()
        rows[2] = {**rows[2], "date": "2023-08-02", "match_date": date(2023, 8, 2)}
        with self.assertRaisesRegex(ValueError, "dates overlap"):
            evaluation.evaluate_fold(rows, "2023-24", bootstrap=10)

    def test_same_day_predictions_do_not_consume_same_day_results(self):
        rows = history()[:3] + [match("2023-08-01", "2023-24", "A", "B"),
                               match("2023-08-01", "2023-24", "C", "D", 0, 0)]
        original = evaluation.replay(rows, 10, 180, "2023-24")
        changed = [{**row, "goals_home": 8} if row["home"] == "A" and row["season"] == "2023-24"
                   else row for row in rows]
        updated = evaluation.replay(changed, 10, 180, "2023-24")
        for a, b in zip(original, updated):
            self.assertEqual(a["raw_probabilities"], b["raw_probabilities"])
        self.assertEqual(original, evaluation.replay(list(reversed(rows)), 10, 180, "2023-24"))

    def test_history_features_are_counted_before_current_result(self):
        rows = evaluation.replay(history(), 10, 180, "2023-24")
        self.assertEqual(rows[0]["prior_team_matches_min"], 3)
        self.assertEqual(rows[0]["season_team_matches_min"], 0)
        self.assertEqual(rows[1]["season_team_matches_min"], 1)
        self.assertFalse(rows[0]["no_previous_season_history"])

    def test_empty_calibration_bins_are_missing_not_zero_success(self):
        row = evaluation.enrich(evaluation.replay(history(), 10, 180, "2023-24")[0], 1)
        curves = evaluation.reliability([row])
        for curve in curves.values():
            self.assertEqual(sum(item["matches"] for item in curve["bins"]), 1)
            for item in curve["bins"]:
                if not item["matches"]:
                    self.assertIsNone(item["observed_rate"])
                    self.assertIsNone(item["gap"])
                self.assertTrue(item["small_sample"])

    def test_calibrated_metrics_and_markets_share_the_score_distribution(self):
        row = evaluation.enrich(evaluation.replay(history(), 10, 180, "2023-24")[0], 0.85)
        probabilities, scores = calibrated_score_probabilities(
            row["expected_goals_home"], row["expected_goals_away"], 0.85)
        self.assertEqual(row["probabilities"], probabilities)
        actual = next(p for h, a, p in scores if (h, a) == (row["goals_home"], row["goals_away"]))
        self.assertAlmostEqual(row["score_log_loss"], -math.log(actual))
        self.assertAlmostEqual(row["over_2_5"], sum(p for h, a, p in scores if h + a >= 3))
        unscaled = evaluation.enrich(row, 1.0)
        self.assertEqual(unscaled["log_loss"], unscaled["raw_log_loss"])

    def test_post_match_slices_are_explicitly_marked(self):
        rows = [evaluation.enrich(row, 1) for row in evaluation.replay(history(), 10, 180, "2023-24")]
        slices = evaluation.error_slices(rows)
        for field in ("actual_result", "realized_total", "surprise"):
            self.assertTrue(all(not group["known_before_kickoff"] for group in slices[field].values()))
        self.assertTrue(all(group["known_before_kickoff"] for group in slices["history_group"].values()))
        self.assertEqual(sum(group["matches"] for group in slices["actual_result"].values()), len(rows))

    def test_paired_bootstrap_preserves_constant_delta_and_is_reproducible(self):
        rows = [{"date": f"2025-01-{day:02}", "log_loss": 0.8, "reference_log_loss": 1.0}
                for day in (1, 8, 15, 22)]
        a = evaluation.block_interval(rows, "reference_log_loss", repetitions=100)
        b = evaluation.block_interval(rows, "reference_log_loss", repetitions=100)
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["mean_delta"], -0.2)
        for bound in a["ci_95"]:
            self.assertAlmostEqual(bound, -0.2)


if __name__ == "__main__":
    unittest.main()
