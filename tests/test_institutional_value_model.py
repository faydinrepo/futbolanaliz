"""Unit tests for the Institutional Value Betting & De-vigging Model."""

from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from institutional_value_model import (
    calculate_devigged_fair_probs,
    calculate_kelly_stake,
    evaluate_market_selection,
    analyze_fixture_institutional,
)


class InstitutionalValueModelTest(unittest.TestCase):
    def test_devigging_removes_overround_consistently(self):
        # 1X2 odds with ~8% bookmaker margin
        offered = {"1": 2.00, "X": 3.40, "2": 3.80}
        fair_probs, overround = calculate_devigged_fair_probs(offered)
        
        self.assertAlmostEqual(sum(fair_probs.values()), 1.0, places=3)
        self.assertGreater(overround, 0.04)
        self.assertLess(overround, 0.12)
        # De-vigged prob must be strictly less than raw 1/odds
        self.assertLess(fair_probs["1"], 1.0 / offered["1"])

    def test_trap_detection_flags_negative_ev_favorites(self):
        # Classic 1.30 "banko" trap where bookmaker requires 76.9% but model only has 68%
        audit = evaluate_market_selection("1", odds=1.30, model_prob=0.68, fair_market_prob=0.72)
        self.assertEqual(audit["verdict"], "TRAP")
        self.assertLess(audit["expected_value"], 0.0)
        self.assertEqual(audit["quarter_kelly_stake_pct"], 0.0)
        self.assertIn("TUZAK ORAN", audit["verdict_badge"])

    def test_value_detection_approves_positive_edge_with_stake(self):
        # Positive EV selection: odds 2.20, model says 54%, fair market says 46%
        audit = evaluate_market_selection("over", odds=2.20, model_prob=0.54, fair_market_prob=0.46)
        self.assertEqual(audit["verdict"], "VALUE")
        self.assertGreater(audit["expected_value"], 0.05)
        self.assertGreater(audit["quarter_kelly_stake_pct"], 0.5)
        self.assertIn("+EV DEĞERLİ", audit["verdict_badge"])

    def test_quarter_kelly_bounds(self):
        # Bounded between 0.5% and 2.5%
        stake = calculate_kelly_stake(model_prob=0.80, odds=2.50, fraction=0.25)
        self.assertLessEqual(stake, 2.5)
        self.assertGreaterEqual(stake, 0.5)


if __name__ == "__main__":
    unittest.main()

