"""Check chronological strength updates and the score law used in evaluation."""

import math
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from train_goal_model import RunningLeague, calibrated_score_probabilities, score_probabilities, summarize
from train_strength_model import StrengthLeague, fast_outcomes, replay


def match(day, home="A", away="B", gh=2, ga=1):
    return {"competition": "Test", "season": "2024-25", "date": str(day),
            "match_date": day, "home": home, "away": away,
            "goals_home": gh, "goals_away": ga, "source_id": "test", "source_line": "1"}


class StrengthModelTest(unittest.TestCase):
    def test_fast_outcomes_match_full_score_distribution(self):
        for home, away in ((0.2, 4), (4, 0.2), (1.45, 1.15), (4, 4)):
            for actual, expected in zip(fast_outcomes(home, away), score_probabilities(home, away)[0]):
                self.assertAlmostEqual(actual, expected, places=12)

    def test_zero_weights_recover_baseline_for_one_match_per_date(self):
        base = RunningLeague(10, 365)
        model = StrengthLeague(10, 365, 0, 0)
        for index in range(20):
            row = match(date(2024, 8, 1) + timedelta(days=index * 7), gh=index % 4)
            for actual, expected in zip(model.predict(row)[2:], base.predict(row)[2:]):
                self.assertAlmostEqual(actual, expected)
            model.update(row)
            base.update(row)

    def test_results_cannot_change_their_own_prediction(self):
        rows = [match(date(2024, 8, 1)), match(date(2024, 8, 8))]
        first, _ = replay(rows, 10, 365, 1, 0.5)
        rows[-1] = {**rows[-1], "goals_home": 9, "goals_away": 0}
        second, _ = replay(rows, 10, 365, 1, 0.5)
        self.assertEqual(first[-1]["p_home"], second[-1]["p_home"])

    def test_same_day_input_order_does_not_change_predictions_or_state(self):
        rows = [match(date(2024, 8, 1)), match(date(2024, 8, 1), "C", "D", 0, 4),
                match(date(2024, 8, 8), "A", "D")]
        first, a = replay(rows, 10, 365, 1, 0.5)
        second, b = replay(list(reversed(rows)), 10, 365, 1, 0.5)
        self.assertEqual(first, second)
        self.assertEqual(a.export(), b.export())
        # Both matches use the league means before any result that day.
        self.assertEqual(first[0]["expected_goals_home"], first[1]["expected_goals_home"])

    def test_venue_history_decays_once_and_unseen_teams_are_finite(self):
        model = StrengthLeague(10, 10)
        model.update(match(date(2024, 8, 1)))
        first = model.team("A", date(2024, 8, 11))["home_gf"]
        self.assertEqual(first, 1)
        self.assertEqual(model.team("A", date(2024, 8, 11))["home_gf"], first)
        probabilities, _, home, away = model.predict(match(date(2024, 8, 11), "New", "Other"))
        self.assertAlmostEqual(sum(probabilities), 1)
        self.assertTrue(all(math.isfinite(value) and value > 0 for value in (home, away)))

    def test_strong_defense_reduces_opponent_expected_goal_exposure(self):
        model = StrengthLeague(10, 365, 1, 0)
        day = date(2024, 8, 1)
        weak = model.rates_and_exposures(match(day))[2][0]
        defense = model.team("B", day)
        defense["expected_ga"] = 20
        strong = model.rates_and_exposures(match(day))[2][0]
        self.assertLess(strong, weak)

    def test_export_restore_preserves_future_forecast(self):
        _, model = replay([match(date(2024, 8, 1))], 10, 365, 1, 0.5)
        restored = StrengthLeague.restore(model.export())
        row = match(date(2024, 8, 8))
        self.assertEqual(model.predict(row), restored.predict(row))

    def test_score_metric_uses_the_calibrated_distribution(self):
        rows, _ = replay([match(date(2024, 8, 1))], 10, 365, 1, 0.5)
        row = rows[0]
        _, scores = calibrated_score_probabilities(row["expected_goals_home"],
                                                   row["expected_goals_away"], 0.85)
        observed = next(p for h, a, p in scores if (h, a) == (2, 1))
        metrics = summarize(rows, "2024-25", 0.85)["all"]
        self.assertAlmostEqual(metrics["score_log_loss"], -math.log(observed))


if __name__ == "__main__":
    unittest.main()
