"""Unit tests for team-level corner capabilities and strict betting eligibility."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from corner_stats import (
    calculate_corner_expectation,
    find_team_corner_capability,
    load_team_capabilities,
    validate_corner_market_eligibility,
)


class TeamCornerModelTest(unittest.TestCase):
    def test_team_capabilities_loaded(self):
        caps = load_team_capabilities()
        self.assertGreaterEqual(len(caps), 90)
        self.assertIn("Arsenal", caps)
        self.assertIn("Real Madrid", caps)
        self.assertIn("Borussia Dortmund", caps)

    def test_find_team_corner_capability_fuzzy(self):
        # Exact and fuzzy lookup
        arsenal = find_team_corner_capability("Arsenal FC")
        self.assertIsNotNone(arsenal)
        self.assertEqual(arsenal["team"], "Arsenal")
        self.assertGreater(arsenal["attack_factor"], 0.5)

        dortmund = find_team_corner_capability("B. Dortmund")
        self.assertIsNotNone(dortmund)
        self.assertEqual(dortmund["team"], "Borussia Dortmund")

    def test_validate_corner_market_eligibility_missing_teams(self):
        # Unknown club missing from Wyscout tracking
        eligible, reason = validate_corner_market_eligibility("Champions League", "Fenerbahçe", "Liverpool")
        # Fenerbahçe has no Wyscout corner event sample in 5 major leagues
        self.assertFalse(eligible)
        self.assertIn("VETO", reason)
        self.assertIn("Fenerbahçe", reason)

    def test_validate_corner_market_eligibility_high_bookmaker_margin(self):
        # Both teams verified (Arsenal vs Chelsea), but bookmaker margin is exorbitant (e.g. 15%)
        eligible, reason = validate_corner_market_eligibility("Premier League", "Arsenal", "Chelsea", bookmaker_margin=0.15)
        self.assertFalse(eligible)
        self.assertIn("exceeds safety threshold", reason)

    def test_validate_corner_market_eligibility_success(self):
        # Both teams verified with normal margin
        eligible, reason = validate_corner_market_eligibility("Premier League", "Arsenal", "Chelsea", bookmaker_margin=0.06)
        self.assertTrue(eligible)
        self.assertIn("ELIGIBLE", reason)

    def test_team_factors_differentiate_expectations(self):
        # Real Madrid (high corner volume team) vs defensive team
        rm_res = calculate_corner_expectation("La Liga", "Real Madrid", "Getafe", 2.0, 0.8)
        self.assertTrue(rm_res["is_bet_eligible"])
        self.assertGreater(rm_res["expected_corners"]["home"], 5.0)

        # Team with low corner generation
        amiens_res = calculate_corner_expectation("Ligue 1", "Amiens SC", "Angers", 1.0, 1.0)
        self.assertTrue(amiens_res["is_bet_eligible"])
        self.assertLess(amiens_res["expected_corners"]["home"], rm_res["expected_corners"]["home"])

    def test_ineligible_match_has_warning_and_veto(self):
        res = calculate_corner_expectation("Champions League", "Slavia Prag", "Arsenal", 1.0, 1.8)
        self.assertFalse(res["is_bet_eligible"])
        self.assertIn("UYARI", res["summary_text"])
        self.assertIn("VETO", res["veto_reason"])


if __name__ == "__main__":
    unittest.main()

