"""Check low-score probability coherence and chronological parameter selection."""

import math
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from low_score_model import low_score_probabilities
from train_goal_model import calibrated_score_probabilities
import train_low_score_model as training
from evaluate_goal_model import replay


def match(day, season, home="A", away="B", gh=2, ga=1):
    return {"competition": "Test", "season": season, "date": day,
            "match_date": date.fromisoformat(day), "home": home, "away": away,
            "goals_home": gh, "goals_away": ga, "source_id": day, "source_line": "1"}


class LowScoreTest(unittest.TestCase):
    def test_zero_correction_exactly_recovers_baseline(self):
        self.assertEqual(low_score_probabilities(1.7, 1.2, 0.85, 0),
                         calibrated_score_probabilities(1.7, 1.2, 0.85))

    def test_probability_partitions_share_one_normalized_distribution(self):
        for rho in (-0.2, -0.1, 0.05):
            outcomes, scores = low_score_probabilities(4, 4, 0.85, rho)
            self.assertAlmostEqual(sum(p for _, _, p in scores), 1)
            self.assertTrue(all(p >= 0 and math.isfinite(p) for _, _, p in scores))
            self.assertAlmostEqual(outcomes[0], sum(p for h, a, p in scores if h > a))
            self.assertAlmostEqual(outcomes[1], sum(p for h, a, p in scores if h == a))
            self.assertAlmostEqual(outcomes[2], sum(p for h, a, p in scores if h < a))

    def test_negative_rho_increases_low_draws_and_reduces_one_nil(self):
        baseline = {(h, a): p for h, a, p in low_score_probabilities(1.7, 1.2, 1, 0)[1]}
        corrected = {(h, a): p for h, a, p in low_score_probabilities(1.7, 1.2, 1, -0.1)[1]}
        for score in ((0, 0), (1, 1)):
            self.assertGreater(corrected[score], baseline[score])
        for score in ((1, 0), (0, 1)):
            self.assertLess(corrected[score], baseline[score])
        self.assertAlmostEqual(corrected[(0, 0)] / baseline[(0, 0)], 1 + 1.7 * 1.2 * 0.1)

    def test_uncalibrated_correction_preserves_team_marginals_and_high_totals(self):
        base = low_score_probabilities(1.7, 1.2, 1, 0)[1]
        new = low_score_probabilities(1.7, 1.2, 1, -0.2)[1]
        for goal in range(13):
            self.assertAlmostEqual(sum(p for h, _, p in base if h == goal),
                                   sum(p for h, _, p in new if h == goal))
            self.assertAlmostEqual(sum(p for _, a, p in base if a == goal),
                                   sum(p for _, a, p in new if a == goal))
        self.assertAlmostEqual(sum(p for h, a, p in base if h + a >= 3),
                               sum(p for h, a, p in new if h + a >= 3))

    def test_swapping_teams_transposes_score_probabilities(self):
        outcomes, scores = low_score_probabilities(1.7, 1.2, 0.85, -0.1)
        swapped_outcomes, swapped = low_score_probabilities(1.2, 1.7, 0.85, -0.1)
        swapped = {(a, h): p for h, a, p in swapped}
        for h, a, p in scores:
            self.assertAlmostEqual(p, swapped[(h, a)])
        for a, b in zip(outcomes, reversed(swapped_outcomes)):
            self.assertAlmostEqual(a, b)

    def test_invalid_parameters_are_rejected_instead_of_clipped(self):
        for args in ((4, 4, 1, 0.1), (4, 4, 1, -0.3), (1, 1, 0, 0),
                     (0, 1, 1, 0), (1, 1, 1, float("nan")), (float("inf"), 1, 1, 0)):
            with self.assertRaises(ValueError):
                low_score_probabilities(*args)

    def test_all_declared_candidates_are_valid_over_operational_rate_bounds(self):
        for rho in training.RHO_GRID:
            for home in (0.2, 1.5, 4):
                for away in (0.2, 1.5, 4):
                    outcomes, _ = low_score_probabilities(home, away, 0.85, rho)
                    self.assertAlmostEqual(sum(outcomes), 1)

    def test_selection_keeps_null_available_and_respects_validation_constraints(self):
        rows = [match("2024-08-01", "2024-25", gh=0, ga=0),
                match("2024-08-08", "2024-25", "B", "A", 1, 1)]
        predictions = replay(rows, 10, 180, "2024-25")
        rho, candidates = training.select_rho(predictions, 0.85)
        base = next(item for item in candidates if item["rho"] == 0)
        selected = next(item for item in candidates if item["rho"] == rho)
        self.assertLessEqual(selected["log_loss"], base["log_loss"] + 1e-12)
        self.assertLessEqual(selected["score_log_loss"], base["score_log_loss"] + 1e-12)
        self.assertLess(rho, 0)

    def test_selector_rejects_mixed_validation_and_test_seasons(self):
        with self.assertRaisesRegex(ValueError, "one validation season"):
            training.select_rho([{"season": "2025-26"}, {"season": "2026-27"}], 1)

    def test_current_season_outcomes_do_not_select_their_own_correction(self):
        rows = [match("2024-08-01", "2024-25"), match("2025-08-01", "2025-26", gh=0, ga=0),
                match("2026-08-01", "2026-27"), match("2026-08-08", "2026-27", "B", "A")]
        settings = {"prior_goals": 10, "half_life_days": 180, "temperature": 0.85,
                    "validation_log_loss": 1, "candidates": 1}
        with patch.object(training, "select_parameters", return_value=settings) as selector:
            first, _, a = training.compare_fold(rows, "2026-27", date(2026, 10, 28), bootstrap=10)
            changed = [{**row, "goals_home": 9} if row["season"] == "2026-27" else row for row in rows]
            second, _, b = training.compare_fold(changed, "2026-27", date(2026, 10, 28), bootstrap=10)
        self.assertEqual(first["selected"], second["selected"])
        self.assertEqual(a[0]["probabilities"], b[0]["probabilities"])
        self.assertTrue(first["partial_season"])
        for call in selector.call_args_list:
            self.assertTrue(all(row["season"] <= "2025-26" for row in call.args[0]))

    def test_cutoff_prevents_inclusion_of_later_results(self):
        rows = [match("2024-08-01", "2024-25"), match("2025-08-01", "2025-26"),
                match("2026-08-01", "2026-27"), match("2026-08-08", "2026-27")]
        settings = {"prior_goals": 10, "half_life_days": 180, "temperature": 1,
                    "validation_log_loss": 1, "candidates": 1}
        with patch.object(training, "select_parameters", return_value=settings):
            fold, _, rows = training.compare_fold(rows, "2026-27", date(2026, 8, 3), bootstrap=10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(fold["test_through"], "2026-08-01")

    def test_enriched_markets_and_metrics_use_corrected_score_law(self):
        row = replay([match("2024-08-01", "2024-25")], 10, 180, "2024-25")[0]
        measured = training.correct(row, 0.85, -0.1)
        probabilities, scores = low_score_probabilities(row["expected_goals_home"], row["expected_goals_away"], 0.85, -0.1)
        self.assertEqual(measured["probabilities"], probabilities)
        self.assertAlmostEqual(measured["over_2_5"], sum(p for h, a, p in scores if h + a >= 3))
        self.assertAlmostEqual(measured["btts"], sum(p for h, a, p in scores if h > 0 and a > 0))
        actual = next(p for h, a, p in scores if h == 2 and a == 1)
        self.assertAlmostEqual(measured["score_log_loss"], -math.log(actual))


if __name__ == "__main__":
    unittest.main()
