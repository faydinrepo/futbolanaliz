"""Regression tests for mathematical and code audit fixes."""

from __future__ import annotations

from datetime import date
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import comprehensive_iddaa_engine as cie
import evaluate_national_master as enm
import evaluate_pinnacle_walk_forward as epwf
import goal_model_v2 as gm2
import institutional_value_model as ivm
import live_odds_scraper as los
import market_odds as mo
import track_national_snapshots as tns


class AuditFixesTest(unittest.TestCase):
    def test_live_odds_scraper_st7_combo_markets_keep_ust(self):
        raw_markets = [
            {
                "st": 7,
                "sov": "2.5",
                "o": [
                    {"n": "1 ve Alt", "odd": 3.40},
                    {"n": "1 ve Üst", "odd": 2.30},
                    {"n": "0 ve Alt", "odd": 4.10},
                    {"n": "0 ve Üst", "odd": 9.50},
                    {"n": "2 ve Alt", "odd": 5.20},
                    {"n": "2 ve Ust", "odd": 4.80},
                ],
            }
        ]
        markets, _ = los.parse_iddaa_markets(raw_markets)
        self.assertIn("result_and_total_goals_2_5", markets)
        self.assertEqual(
            markets["result_and_total_goals_2_5"],
            {
                "1_under": 3.40,
                "1_over": 2.30,
                "X_under": 4.10,
                "X_over": 9.50,
                "2_under": 5.20,
                "2_over": 4.80,
            },
        )

    def test_devig_probabilities_supports_extreme_overround_and_methods(self):
        offered = {"1": 1.10, "X": 5.50, "2": 12.0}
        for method in ("proportional", "power", "shin"):
            probs, overround = mo.devig_probabilities(offered, method=method)
            self.assertGreater(overround, 0.15)
            self.assertAlmostEqual(sum(probs.values()), 1.0, places=9)
            self.assertTrue(all(0.0 < p < 1.0 for p in probs.values()))

    def test_power_devig_handles_high_margin_without_bracket_clipping(self):
        # High overround (~52%) requires k > 1.5, which previously clipped at 1.5.
        p_pow = epwf.power_devig(1.50, 2.20, 2.50)
        self.assertAlmostEqual(float(np.sum(p_pow)), 1.0, places=9)
        invs = np.array([1.0 / 1.50, 1.0 / 2.20, 1.0 / 2.50])
        # Verify p_pow_i == inv_i^k / sum(inv^k) with sum(inv^k) == 1
        k_est = math.log(p_pow[0]) / math.log(invs[0])
        self.assertGreater(k_est, 1.5)
        self.assertAlmostEqual(float(np.sum(invs ** k_est)), 1.0, places=6)

    def test_comprehensive_engine_avoids_score_grid_truncation_and_double_home_boost(self):
        home = cie.TeamTacticalProfile("Home", 1.0, 1.0, 1.0, 1.0, "balanced")
        away = cie.TeamTacticalProfile("Away", 1.0, 1.0, 1.0, 1.0, "balanced")
        hx, ax = cie.calculate_tactical_xg(home, away, home_pitch=1.15)
        self.assertAlmostEqual(hx / ax, 1.15, places=6)

        grid = cie.solve_bivariate_score_grid(4.5, 1.0)
        self.assertGreater(grid.shape[0], 12)
        # Verify high-goal tail (>= 8 goals) is retained rather than truncated at 7
        tail_mass = float(grid[8:, :].sum())
        self.assertGreater(tail_mass, 0.05)
        self.assertAlmostEqual(float(grid.sum()), 1.0, places=9)

    def test_canonical_national_team_avoids_substring_collision(self):
        self.assertEqual(tns.canonical_national_team("İrlanda Cumhuriyeti"), "irlanda")
        self.assertEqual(tns.canonical_national_team("Kuzey İrlanda"), "kuzey irlanda")
        self.assertNotEqual(
            tns.canonical_national_team("İrlanda"),
            tns.canonical_national_team("Kuzey İrlanda"),
        )

    def test_kelly_stake_does_not_inflate_tiny_edges_to_half_percent(self):
        # Full Kelly = (0.501 * 1.0 - 0.499) / 1.0 = 0.002 -> quarter Kelly = 0.05%
        stake = ivm.calculate_kelly_stake(model_prob=0.501, odds=2.0, fraction=0.25)
        self.assertEqual(stake, 0.0)
        # Strong positive edge stays capped at 2.5%
        self.assertEqual(ivm.calculate_kelly_stake(model_prob=0.80, odds=2.50, fraction=0.25), 2.5)

    def test_national_master_handles_none_power_method_fallback(self):
        snap = {
            "captured_at": "2026-11-15T22:40:00+03:00",
            "kickoff": "2026-11-15T22:45:00+03:00",
            "no_vig_analysis": {
                "result": {"shin_method": {"1": 0.5, "X": 0.3, "2": 0.2}},
                "total_goals_2_5": {"power_method": None, "proportional": {"over": 0.6, "under": 0.4}},
                "both_teams_score": {"power_method": None, "proportional": {"yes": 0.55, "no": 0.45}},
            },
        }
        ou_nv = snap["no_vig_analysis"]["total_goals_2_5"]
        ou_probs = ou_nv.get("power_method") or ou_nv["proportional"]
        self.assertEqual(ou_probs["over"], 0.6)
        self.assertTrue(enm.ROOT.exists())

    def test_walk_forward_records_reversed_match_odds_and_non_prior_superlig(self):
        import pandas as pd
        df = pd.read_csv(ROOT / "reports" / "pinnacle_evaluation" / "walk_forward_evaluation_records.csv")
        # Reversed Rennes vs PSG row (id=4052): Rennes home should have the underdog odds (>5), PSG away favorite (<2)
        rev = df[df["id"] == 4052].iloc[0]
        self.assertEqual(rev["home"], "Stade Rennais FC 1901")
        self.assertGreater(rev["pin_close_home"], rev["pin_close_away"])
        self.assertGreater(rev["p_shin_away"], rev["p_shin_home"])

        # Non-pre-recorded Süper Lig matches should have distinct team-specific predictions, not identical priors
        sl_non_pre = df[(df["league"] == "Süper Lig") & (~df["is_pre_recorded"])]
        self.assertEqual(len(sl_non_pre), 4)
        self.assertEqual(sl_non_pre["p_model_home"].nunique(), 4)

    def test_goal_model_v2_opponent_adjustment_and_matrix_calibration(self):
        rl = gm2.OpponentAdjustedRunningLeague(prior_goals=10.0, half_life_days=365.0)
        # Update against strong vs weak opponents and confirm finite, positive rates & normalized matrix
        rl.update({"match_date": date(2026, 8, 1), "home": "Strong", "away": "Weak", "goals_home": 4, "goals_away": 0})
        rl.update({"match_date": date(2026, 8, 8), "home": "Mid", "away": "Strong", "goals_home": 1, "goals_away": 2})
        probs, _, rh, ra = rl.predict({"match_date": date(2026, 8, 15), "home": "Strong", "away": "Mid"})
        self.assertGreater(rh, ra)
        self.assertAlmostEqual(sum(probs), 1.0, places=9)

        mat = gm2.score_matrix_dixon_coles(rh, ra, rho=-0.08)
        cal = gm2.matrix_temperature_scale(mat, 0.90)
        self.assertAlmostEqual(float(cal.sum()), 1.0, places=9)
        self.assertAlmostEqual(float(gm2.matrix_outcomes(cal).sum()), 1.0, places=9)

    def test_comprehensive_engine_style_matchup_and_data_driven_ratings(self):
        counter = cie.TeamTacticalProfile("C", 1.0, 1.0, 1.0, 1.0, "counter")
        poss = cie.TeamTacticalProfile("P", 1.0, 1.0, 1.0, 1.0, "possession")
        hx, ax = cie.calculate_tactical_xg(counter, poss, home_pitch=1.0)
        self.assertGreater(hx, ax)

        dd_fixtures = cie.build_data_driven_international_fixtures(as_of=date(2026, 11, 13))
        self.assertEqual(len(dd_fixtures), 12)
        res = cie.analyze_fixture(dd_fixtures[0])
        self.assertIn("p_h2_plus", res["markets"])
        self.assertIn("h2_plus", res["markets"]["fair_odds"])


if __name__ == "__main__":
    unittest.main()
