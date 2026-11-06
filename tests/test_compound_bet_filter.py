"""Unit tests for Compound Bet Veto Gate & Conditional Dependency Analyzer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from compound_bet_filter import decompose_compound_selection, evaluate_compound_bet


class CompoundBetFilterTest(unittest.TestCase):
    def setUp(self):
        # Synthetic score distribution: Home favorite (e.g. 2-0, 2-1, 1-0, etc.)
        self.scores = [
            (2, 0, 0.25),
            (1, 0, 0.20),
            (3, 0, 0.10),
            (2, 1, 0.15),
            (1, 1, 0.15),
            (0, 1, 0.10),
            (0, 2, 0.05),
        ]

    def test_decompose_compound_selection(self):
        decomp1 = decompose_compound_selection("result_and_btts", "1_yes")
        self.assertEqual(decomp1, ("result", "1", "both_teams_score", "yes"))

        decomp2 = decompose_compound_selection("result_and_total_goals_1_5", "2_over")
        self.assertEqual(decomp2, ("result", "2", "total_goals_1_5", "over"))

        decomp3 = decompose_compound_selection("total_goals_2_5_and_btts", "over_yes")
        self.assertEqual(decomp3, ("total_goals_2_5", "over", "both_teams_score", "yes"))

        decomp_none = decompose_compound_selection("result", "1")
        self.assertIsNone(decomp_none)

    def test_veto_compound_bet_with_low_conditional_prob(self):
        # In self.scores:
        # P(1) = 0.25 + 0.20 + 0.10 + 0.15 = 0.70
        # P(1 and yes) = 0.15 (only 2-1)
        # P(yes | 1) = 0.15 / 0.70 = ~0.214 (< 0.70)
        res = evaluate_compound_bet(
            self.scores,
            market="result_and_btts",
            selection="1_yes",
            compound_odds=3.20,
            primary_odds=1.45,
        )
        self.assertFalse(res["approved"])
        self.assertIn("VETO", res["verdict"])
        self.assertGreater(res["risk_inflation"], 2.0)
        self.assertLess(res["p_secondary_given_primary"], 0.70)

    def test_atomic_market_bypasses_veto(self):
        res = evaluate_compound_bet(
            self.scores,
            market="result",
            selection="1",
            compound_odds=1.45,
        )
        self.assertTrue(res["approved"])
        self.assertFalse(res["is_compound"])
        self.assertIn("ATOMIC", res["verdict"])


if __name__ == "__main__":
    unittest.main()

