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
    generate_game_state_calibrated_scores,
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
        # Positive EV selection: odds 2.20, model says 54%, fair market says 46%.
        # Stakes require evidence that the model beats the market.
        audit = evaluate_market_selection("over", odds=2.20, model_prob=0.54, fair_market_prob=0.46,
                                          stake_allowed=True)
        self.assertEqual(audit["verdict"], "VALUE")
        self.assertGreater(audit["expected_value"], 0.05)
        self.assertGreater(audit["quarter_kelly_stake_pct"], 0.5)
        self.assertIn("+EV DEĞERLİ", audit["verdict_badge"])

    def test_quarter_kelly_bounds(self):
        # Bounded between 0.5% and 2.5%
        stake = calculate_kelly_stake(model_prob=0.80, odds=2.50, fraction=0.25)
        self.assertLessEqual(stake, 2.5)
        self.assertGreaterEqual(stake, 0.5)

    def test_minority_trap_directional_veto(self):
        # Fix 4 verification: Galatasaray vs Amed SK scenario
        # Model predicts Over 2.5 with 56.6%, Under 2.5 with only 43.4%
        # Bookmaker offers high odds (2.51) on Under 2.5, creating a naive +EV of +8.9%
        audit = evaluate_market_selection(
            selection="under",
            odds=2.51,
            model_prob=0.434,
            fair_market_prob=0.380,
            market_name="total_goals_2_5",
            opposite_model_prob=0.566,
        )
        self.assertEqual(audit["verdict"], "TRAP")
        self.assertIn("AZINLIK TUZAĞI", audit["verdict_badge"])
        self.assertEqual(audit["quarter_kelly_stake_pct"], 0.0)
        self.assertIn("YÖN ÇELİŞKİSİ VETOSU", audit["reason"])

    def test_game_state_calibrated_scores_coherence_and_dampening(self):
        # Fix 3 verification: Heavy favorite game management and low tempo compression
        outcomes, scores = generate_game_state_calibrated_scores(1.95, 0.75, temperature=1.05)
        # Must be valid probability distribution summing to 1.0
        self.assertAlmostEqual(sum(p for _, _, p in scores), 1.0, places=5)
        self.assertAlmostEqual(sum(outcomes), 1.0, places=5)

        # 2-0 and 1-0 should have solid probability mass reflecting game control
        p_20 = next(p for h, a, p in scores if (h, a) == (2, 0))
        p_10 = next(p for h, a, p in scores if (h, a) == (1, 0))
        self.assertGreater(p_20, 0.12)
        self.assertGreater(p_10, 0.08)

        # Low tempo grind match
        low_outcomes, low_scores = generate_game_state_calibrated_scores(1.00, 0.80, temperature=1.05)
        p_00 = next(p for h, a, p in low_scores if (h, a) == (0, 0))
        self.assertGreater(p_00, 0.14)


if __name__ == "__main__":
    unittest.main()

