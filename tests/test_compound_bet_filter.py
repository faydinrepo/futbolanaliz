"""Unit tests for Compound Bet Veto Gate & Conditional Dependency Analyzer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from compound_bet_filter import (
    decompose_compound_selection,
    evaluate_compound_bet,
    validate_single_bet_safety,
    audit_and_optimize_coupon,
)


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


    def test_fake_banko_and_clean_sheet_single_safety_vetoes(self):
        # In self.scores:
        # cs_home = sum(p for sh, sa, p in self.scores if sa == 0) = 0.25 (2-0) + 0.20 (1-0) + 0.10 (3-0) = 0.55 (55%!)
        # BTTS yes probability is 0.15 (2-1) + 0.15 (1-1) = 0.30
        # If bookmaker offers 1.41 on BTTS yes:
        res_fake_banko = validate_single_bet_safety(
            self.scores,
            market="both_teams_score",
            selection="yes",
            odds=1.41,
        )
        self.assertFalse(res_fake_banko["approved"])
        self.assertTrue(any("Yalancı Banko" in r for r in res_fake_banko["reasons"]))
        self.assertTrue(any("Clean-Sheet" in r for r in res_fake_banko["reasons"]))

    def test_audit_and_optimize_coupon(self):
        scores_by_fixture = {
            "Match A": self.scores,
            "Match B": [
                (1, 2, 0.40),
                (0, 2, 0.35),
                (1, 1, 0.25),
            ],
        }
        coupon_legs = [
            {
                "key": "Match A",
                "home": "Team A1",
                "away": "Team A2",
                "market": "both_teams_score",
                "sel": "yes",
                "odds": 1.41,
                "name": "Match A KG Var",
            },
            {
                "key": "Match B",
                "home": "Team B1",
                "away": "Team B2",
                "market": "double_chance",
                "sel": "X2",
                "odds": 1.45,
                "name": "Match B X2",
            },
        ]
        audit = audit_and_optimize_coupon(coupon_legs, scores_by_fixture, max_combo_legs=2)
        # Match A should be vetoed due to clean sheet / fake banko
        self.assertEqual(len(audit["vetoed_legs"]), 1)
        self.assertEqual(audit["vetoed_legs"][0]["key"], "Match A")

        # Match B should be approved
        self.assertEqual(len(audit["approved_legs"]), 1)
        self.assertEqual(audit["approved_legs"][0]["key"], "Match B")

        # Optimized coupon must select the approved leg
        self.assertEqual(len(audit["optimized_legs"]), 1)
        self.assertEqual(audit["optimized_legs"][0]["key"], "Match B")
        self.assertGreater(audit["optimized_coupon"]["joint_probability_pct"], audit["original_coupon"]["joint_probability_pct"])


if __name__ == "__main__":
    unittest.main()

