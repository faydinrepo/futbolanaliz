"""Unit tests for live match context pipeline (weather, pitch, referee, lineups)."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from match_live_context import (
    evaluate_squad_lineup_stage,
    find_stadium_info,
    get_match_live_context,
    get_referee_profile,
)

ISTANBUL = ZoneInfo("Europe/Istanbul")


class MatchLiveContextTest(unittest.TestCase):
    def test_find_stadium_info(self):
        gs = find_stadium_info("Galatasaray")
        self.assertIsNotNone(gs)
        self.assertIn("RAMS Park", gs["stadium"])
        self.assertEqual(gs["surface"], "natural_grass")

        bodo = find_stadium_info("Bodø/Glimt")
        self.assertIsNotNone(bodo)
        self.assertEqual(bodo["surface"], "artificial_turf")
        self.assertTrue(bodo["turf_brake"])

        dortmund = find_stadium_info("Borussia Dortmund")
        self.assertIsNotNone(dortmund)
        self.assertIn("Signal Iduna Park", dortmund["stadium"])

    def test_referee_profile_calibration(self):
        # Unsourced hardcoded samples cannot establish verification
        meler = get_referee_profile("Halil Umut Meler")
        self.assertFalse(meler["is_calibrated"])
        self.assertEqual(meler["status"], "uncalibrated_sparse_sample")
        self.assertEqual(meler["card_rate_modifier"], 1.0)

        marciniak = get_referee_profile("Szymon Marciniak")
        self.assertFalse(marciniak["is_calibrated"])

        # Uncalibrated / unknown referee must remain strictly neutral (1.0)
        unknown = get_referee_profile("John Doe (New Referee)")
        self.assertFalse(unknown["is_calibrated"])
        self.assertEqual(unknown["card_rate_modifier"], 1.0)
        self.assertEqual(unknown["foul_tempo_modifier"], 1.0)

    def test_squad_lineup_t1h_protocol(self):
        now = datetime.now(ISTANBUL)
        
        # Match 3 hours away -> pending official XI
        future_match = now + timedelta(hours=3)
        res_future = evaluate_squad_lineup_stage("Arsenal", "Chelsea", future_match, current_time=now)
        self.assertFalse(res_future["is_confirmed"])
        self.assertEqual(res_future["stage"], "pending_official_xi")
        self.assertIn("Kadro Bekleniyor", res_future["stage_description"])

        # Match 30 minutes away still requires official evidence
        imminent_match = now + timedelta(minutes=30)
        res_imminent = evaluate_squad_lineup_stage("Arsenal", "Chelsea", imminent_match, current_time=now)
        self.assertFalse(res_imminent["is_confirmed"])
        self.assertEqual(res_imminent["stage"], "awaiting_official_evidence")

    def test_get_match_live_context_synthesis(self):
        match_time = datetime.now(ISTANBUL) + timedelta(minutes=45)
        weather = {"status": "weather_unavailable", "weather_key": "unknown"}
        with patch("match_live_context.fetch_live_weather", return_value=weather):
            ctx = get_match_live_context("Real Madrid", "Barcelona", match_time, referee_name="Clement Turpin")
        
        self.assertEqual(ctx["home"], "Real Madrid")
        self.assertIn("Santiago Bernabéu", ctx["venue"]["stadium"])
        self.assertIn("weather", ctx)
        self.assertFalse(ctx["referee"]["is_calibrated"])
        self.assertFalse(ctx["lineup_status"]["is_confirmed"])
        self.assertGreater(len(ctx["epistemic_tags"]), 2)


if __name__ == "__main__":
    unittest.main()

