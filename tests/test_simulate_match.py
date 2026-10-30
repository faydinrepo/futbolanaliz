"""Unit tests for match scenario Monte Carlo simulation."""

from __future__ import annotations

import json
import math
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from simulate_match import (
    format_markdown_output,
    format_text_output,
    run_model_forecast,
    simulate_match_scenarios,
)


class SimulateMatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Synthetic forecast artifact for fast, deterministic unit testing
        cls.mock_forecast = {
            "league": "Premier League",
            "home": "Team A",
            "away": "Team B",
            "date": "2026-10-31",
            "score_distribution": [
                [0, 0, 0.10],
                [1, 0, 0.20],
                [0, 1, 0.15],
                [1, 1, 0.25],
                [2, 0, 0.10],
                [2, 1, 0.10],
                [0, 2, 0.05],
                [1, 2, 0.05],
            ],
            "expected_goals": {"home": 1.30, "away": 0.90},
            "corners": {
                "status": "statistical_context",
                "baseline_basis": "empirically_calibrated_wyscout",
                "observed_corner_matches": 379,
                "expected_corners": {"home": 5.75, "away": 4.53, "total": 10.28},
                "distribution": {"dispersion_r": 65.0, "elasticity_alpha": 0.35},
            },
            "yellow_cards": {
                "status": "unavailable",
                "reason": "No card model for this league",
            },
        }

    def test_reproducibility_with_same_seed(self):
        res1 = simulate_match_scenarios(self.mock_forecast, n_simulations=1000, seed=123)
        res2 = simulate_match_scenarios(self.mock_forecast, n_simulations=1000, seed=123)
        self.assertEqual(res1["top_10_scores"], res2["top_10_scores"])
        self.assertEqual(res1["metrics"], res2["metrics"])

    def test_different_seeds_produce_different_draws(self):
        res1 = simulate_match_scenarios(self.mock_forecast, n_simulations=1000, seed=123)
        res2 = simulate_match_scenarios(self.mock_forecast, n_simulations=1000, seed=456)
        self.assertNotEqual(res1["top_10_scores"][0]["simulated_count"], res2["top_10_scores"][0]["simulated_count"])

    def test_convergence_to_analytical_probabilities(self):
        res = simulate_match_scenarios(self.mock_forecast, n_simulations=10000, seed=42)
        for m in res["metrics"]:
            p_ana = m["analytical_prob"]
            p_sim = m["simulated_prob"]
            mcse = m["mcse"]
            if p_ana is not None and mcse > 0:
                # Within 3 standard errors (99.7% confidence bound)
                self.assertLessEqual(abs(p_sim - p_ana), 3.0 * mcse + 1e-4, f"Metric {m['label']} deviated: sim={p_sim}, ana={p_ana}")

    def test_top_scores_strictly_ranked_by_analytical_model_probability(self):
        res = simulate_match_scenarios(self.mock_forecast, n_simulations=5000, seed=42)
        top = res["top_10_scores"]
        model_probs = [s["model_prob"] for s in top]
        self.assertEqual(model_probs, sorted(model_probs, reverse=True))
        # Top score in mock_forecast is 1-1 with 0.25
        self.assertEqual(top[0]["score"], "1 - 1")
        self.assertEqual(top[0]["model_prob"], 0.25)

    def test_unavailable_yellow_cards_handled_gracefully(self):
        res = simulate_match_scenarios(self.mock_forecast, n_simulations=1000, seed=42)
        card_metrics = [m for m in res["metrics"] if "Sarı Kart" in m["category"]]
        self.assertGreater(len(card_metrics), 0)
        for m in card_metrics:
            self.assertIsNone(m["analytical_prob"])
            self.assertIsNone(m["simulated_prob"])
            self.assertIn("bulunmuyor", m["note"])

    def test_available_tff_yellow_cards_simulation(self):
        tff_forecast = dict(self.mock_forecast)
        tff_forecast["yellow_cards"] = {
            "status": "research_model",
            "expected_yellow": {"home": 2.4, "away": 2.0, "total": 4.4},
        }
        res = simulate_match_scenarios(tff_forecast, n_simulations=5000, seed=42)
        card_metrics = [m for m in res["metrics"] if "Sarı Kart" in m["category"]]
        for m in card_metrics:
            self.assertIsNotNone(m["analytical_prob"])
            self.assertIsNotNone(m["simulated_prob"])
            self.assertIn("araştırma modeli", m["note"])

    def test_missing_corner_and_card_inputs_return_none_without_defaulting(self):
        empty_forecast = {
            "league": "Premier League",
            "home": "Team A",
            "away": "Team B",
            "date": "2026-10-31",
            "score_distribution": [[0, 0, 0.5], [1, 1, 0.5]],
            "expected_goals": {"home": 1.0, "away": 1.0},
            # Missing corners completely
            "corners": None,
            # Card marked as research model but missing total
            "yellow_cards": {"status": "research_model", "expected_yellow": {}},
        }
        res = simulate_match_scenarios(empty_forecast, n_simulations=500, seed=42)
        corner_metrics = [m for m in res["metrics"] if "Korner" in m["category"]]
        self.assertGreater(len(corner_metrics), 0)
        for m in corner_metrics:
            self.assertIsNone(m["analytical_prob"])
            self.assertIsNone(m["simulated_prob"])
            self.assertIn("eksik", m["note"])

        card_metrics = [m for m in res["metrics"] if "Sarı Kart" in m["category"]]
        for m in card_metrics:
            self.assertIsNone(m["analytical_prob"])
            self.assertIsNone(m["simulated_prob"])
            self.assertIn("eksik", m["note"])

        self.assertIsNone(res["summary"]["corners"]["model_expected_total"])
        self.assertIsNone(res["summary"]["yellow_cards"]["model_expected_total"])

        # Crucial check: Formatting must handle None without TypeError!
        txt = format_text_output(res)
        self.assertIn("girdisi bulunmuyor", txt)
        self.assertIn("beklenti girdisi eksik", txt)

        md = format_markdown_output(res)
        self.assertIn("girdisi bulunmuyor", md)
        self.assertIn("beklenti girdisi eksik", md)

    def test_missing_dispersion_r_does_not_silently_fallback(self):
        forecast_missing_r = {
            "league": "Premier League",
            "home": "Team A",
            "away": "Team B",
            "date": "2026-10-31",
            "score_distribution": [[0, 0, 0.5], [1, 1, 0.5]],
            "expected_goals": {"home": 1.0, "away": 1.0},
            "corners": {
                "status": "statistical_context",
                "expected_corners": {"home": 5.0, "away": 4.0, "total": 9.0},
                # Missing dispersion_r!
                "distribution": {},
            },
        }
        res = simulate_match_scenarios(forecast_missing_r, n_simulations=500, seed=42)
        self.assertIsNone(res["summary"]["corners"]["model_expected_total"])
        corner_metrics = [m for m in res["metrics"] if "Korner" in m["category"]]
        for m in corner_metrics:
            self.assertIsNone(m["analytical_prob"])
            self.assertIsNone(m["simulated_prob"])

    def test_text_and_markdown_formatting(self):
        res = simulate_match_scenarios(self.mock_forecast, n_simulations=500, seed=42)
        txt = format_text_output(res)
        self.assertIn("EN OLASI 10 SKOR", txt)
        self.assertIn("MCSE", txt)
        self.assertIn("Bağımsızlık varsayımı", txt)

        md = format_markdown_output(res)
        self.assertIn("# Maç Senaryo İnceleme Raporu", md)
        self.assertIn("Model Analitik Olasılığı", md)
        self.assertIn("Simülasyon Frekansı", md)


if __name__ == "__main__":
    unittest.main()

