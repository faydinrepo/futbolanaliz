"""Consistency checks for views derived from the calibrated score distribution."""

import sys
import unittest
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from predict_goal import (apply_validated_player_forecast, comprehensive_details,
                          prior_fixture_gaps, scorer_candidates)
from player_context import player_lineup_scenario
from train_goal_model import calibrated_score_probabilities


class ComprehensivePredictionTest(unittest.TestCase):
    def test_future_intervening_fixtures_are_pending_not_missing_results(self):
        fixtures = [
            {"date": "2026-10-26", "ft_home": "2"},
            {"date": "2026-10-28", "ft_home": ""},
            {"date": "2026-10-30", "ft_home": ""},
            {"date": "2026-10-31", "ft_home": ""},
            {"date": "2026-11-02", "ft_home": ""},
        ]
        self.assertEqual(prior_fixture_gaps(
            fixtures, date(2026, 10, 31), date(2026, 10, 28)), (0, 2, 0))
        self.assertEqual(prior_fixture_gaps(
            fixtures, date(2026, 10, 31), date(2026, 10, 31)), (2, 0, 0))

    def test_overdue_gaps_still_block_and_postponements_stay_separate(self):
        fixtures = [
            {"date": "2026-10-25", "ft_home": ""},
            {"date": "2026-10-26", "ft_home": "", "quality_flag": "postponed"},
            {"date": "2026-10-30", "ft_home": ""},
        ]
        self.assertEqual(prior_fixture_gaps(
            fixtures, date(2026, 10, 31), date(2026, 10, 28)), (1, 1, 1))

    def test_player_adjustment_requires_validated_experiment_and_complete_ids(self):
        entries = ([{"team": "Home", "player": f"H{number}",
                     "player_id": str(number), "status": "confirmed_starter",
                     "source_url": "https://www.tff.org/Default.aspx?pageID=29&macId=1"}
                    for number in range(1, 12)]
                   + [{"team": "Away", "player": f"A{number}",
                       "player_id": str(number + 20), "status": "confirmed_starter",
                       "source_url": "https://www.tff.org/Default.aspx?pageID=29&macId=1"}
                      for number in range(1, 12)])
        news = {"entries": entries, "source_html_sha256": "a" * 64}
        experiment = {
            "active_in_score_forecast": False,
            "selected_on_2025_26_validation": {"weight": 0.5},
            "test_2026_27_baseline": {"matches": 50},
            "test_2026_27_player": {"matches": 50},
            "player_history": {
                "100": {str(number): [12, 4.0, 0.0] for number in range(1, 12)},
                "200": {str(number + 20): [12, 0.0, 0.0] for number in range(1, 12)}},
            "team_reference": {"100": [0.0, 0.0, 1], "200": [0.0, 0.0, 1]}}
        withheld = player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                           1.5, 1.1, 1.0)
        self.assertEqual(withheld["status"], "not_validated")
        self.assertNotIn("probabilities", withheld)
        experiment["active_in_score_forecast"] = True
        calculated = player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                             1.5, 1.1, 1.0)
        self.assertTrue(calculated["apply_to_main_forecast"])
        self.assertGreater(calculated["expected_goals"]["home"], 1.5)
        self.assertGreater(calculated["probabilities"]["home_win"], 0.45)
        news["source_html_sha256"] = None
        self.assertEqual(player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                                1.5, 1.1, 1.0)["status"],
                         "unverified_confirmed_source")
        news["source_html_sha256"] = "a" * 64
        news["entries"][0]["status"] = "expected_starter"
        self.assertEqual(player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                                1.5, 1.1, 1.0)["status"], "invalid_lineup")

    def test_player_adjustment_rebuilds_all_score_markets(self):
        output = {"expected_goals": {"home": 1.4, "away": 1.0},
                  "probabilities": {"home_win": 0.45, "draw": 0.25, "away_win": 0.30},
                  "both_teams_score": 0.50,
                  "comprehensive": {"provenance": {"source": "test"}}}
        metrics = {"test_season": "2025-26", "matches": 50, "log_loss": 1.0,
                   "baseline_log_loss": 1.1, "over_2_5_brier": 0.24,
                   "both_teams_score_brier": 0.25}
        apply_validated_player_forecast(output, 1.7, 1.0, 1.0, metrics)
        self.assertEqual(output["baseline_without_player_context"]["probabilities"]["home_win"], 0.45)
        self.assertAlmostEqual(sum(output["probabilities"].values()), 1.0, delta=0.00015)
        self.assertAlmostEqual(output["both_teams_score"],
                               sum(output["comprehensive"]["result_and_both_teams_score"][result]["yes"]
                                   for result in ("home_win", "draw", "away_win")), delta=0.0002)

    def test_probability_partitions_share_one_distribution(self):
        outcomes, scores = calibrated_score_probabilities(1.8, 1.4, 0.85)
        details = comprehensive_details(scores, {
            "test_season": "2025-26", "matches": 100,
            "log_loss": 1.0, "baseline_log_loss": 1.1,
            "over_2_5_brier": 0.24, "both_teams_score_brier": 0.25})

        for partition in (details["team_goals"]["home"]["exact"],
                          details["team_goals"]["away"]["exact"],
                          details["exact_total_goals"], details["winning_margin"]):
            self.assertAlmostEqual(sum(partition.values()), 1.0, delta=0.0004)

        joint = details["result_and_both_teams_score"]
        for name, probability in zip(("home_win", "draw", "away_win"), outcomes):
            self.assertAlmostEqual(sum(joint[name].values()), probability, delta=0.00015)
        self.assertAlmostEqual(sum(joint[name]["yes"] for name in joint),
                               sum(p for home, away, p in scores if home and away),
                               delta=0.00015)

    def test_scorer_candidates_are_source_bound_and_expire(self):
        current = scorer_candidates("Süper Lig", "GALATASARAY A.Ş.",
                                    "FENERBAHÇE A.Ş.", date(2026, 10, 26))
        self.assertEqual(current["status"], "candidate_ranking")
        self.assertEqual(current["home"][0]["player"], "VICTOR JAMES OSIMHEN")
        self.assertEqual(current["away"][0]["season_goals"], 7)
        self.assertEqual(scorer_candidates("Süper Lig", "GALATASARAY A.Ş.",
                                           "FENERBAHÇE A.Ş.", date(2026, 11, 3))["status"],
                         "unavailable")
        self.assertEqual(scorer_candidates("Bundesliga", "A", "B", date(2026, 10, 26))["status"],
                         "unavailable")


if __name__ == "__main__":
    unittest.main()
