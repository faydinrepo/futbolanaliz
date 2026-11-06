"""Unit tests for dynamic team strength ratings and cross-league variance policies."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dynamic_team_ratings import (
    get_team_dynamic_profile,
    resolve_dynamic_fixture_rates,
    validate_cross_league_market,
)


class DynamicTeamRatingsTest(unittest.TestCase):
    def test_team_profile_current_season_active(self):
        # Como 1907 and RC Lens are in data/current/matches.csv
        como_prof = get_team_dynamic_profile("Como 1907")
        self.assertTrue(como_prof["is_empirically_grounded"])
        self.assertGreaterEqual(como_prof["sample_sizes"]["current_season"], 4)
        self.assertGreater(como_prof["venue"]["away_attack"], 1.0)

        lens_prof = get_team_dynamic_profile("Racing Club de Lens")
        self.assertTrue(lens_prof["is_empirically_grounded"])
        self.assertGreaterEqual(lens_prof["sample_sizes"]["current_season"], 4)
        self.assertGreater(lens_prof["venue"]["home_defense"], 1.0)

    def test_lens_como_cross_league_under_veto(self):
        # The exact fixture where the hardcoded fallback caused catastrophic failure
        rates = resolve_dynamic_fixture_rates("RC Lens", "Como 1907", "Champions League")
        self.assertIn("current_season_dynamic_empirical", rates["basis"])
        self.assertGreater(rates["total_expected_goals"], 3.0)
        self.assertTrue(rates["under_veto"]["under_2_5_vetoed"])
        self.assertTrue(rates["under_veto"]["under_3_5_vetoed"])

        # Market validation must strictly veto Under 3.5
        eligible, reason = validate_cross_league_market("RC Lens", "Como 1907", "Champions League", "total_goals_3_5", "under")
        self.assertFalse(eligible)
        self.assertIn("VETO", reason)

    def test_uefa_competition_empirical_grounding(self):
        # Slavia Prag has 42 UEFA matches
        slavia = get_team_dynamic_profile("Slavia Prag")
        self.assertTrue(slavia["is_empirically_grounded"])
        self.assertGreaterEqual(slavia["sample_sizes"]["uefa_competitions"], 30)

        rates = resolve_dynamic_fixture_rates("Slavia Prag", "Arsenal", "Champions League")
        self.assertEqual(rates["basis"], "uefa_historical_dynamic_empirical")
        self.assertGreater(rates["sample_size"], 40)

    def test_unknown_team_prior_and_veto(self):
        rates = resolve_dynamic_fixture_rates("Fictional FC", "Nonexistent United", "Champions League")
        self.assertFalse(rates["is_empirically_grounded"])
        self.assertTrue(rates["under_veto"]["under_2_5_vetoed"])

        eligible, reason = validate_cross_league_market("Fictional FC", "Nonexistent United", "Champions League", "total_goals_2_5", "under")
        self.assertFalse(eligible)
        self.assertIn("VETO", reason)


if __name__ == "__main__":
    unittest.main()

