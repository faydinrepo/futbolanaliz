"""Unit tests for daily match autopilot."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from daily_match_autopilot import get_daily_fixtures, is_marquee_fixture, run_postmatch_pipeline, run_prematch_pipeline


class DailyMatchAutopilotTest(unittest.TestCase):
    def test_is_marquee_fixture_detection(self):
        self.assertTrue(is_marquee_fixture("Galatasaray", "Konyaspor", "Süper Lig"))
        self.assertTrue(is_marquee_fixture("Arsenal", "Chelsea", "Premier League"))
        self.assertTrue(is_marquee_fixture("Club Brugge", "Aston Villa", "Champions League"))
        self.assertFalse(is_marquee_fixture("Pendikspor", "Ümraniyespor", "Türkiye 1. Lig"))

    def test_get_daily_fixtures(self):
        fixtures = get_daily_fixtures("2026-11-04")
        self.assertGreater(len(fixtures), 0)
        self.assertEqual(fixtures[0]["date"], "2026-11-04")

    def test_run_prematch_and_postmatch_pipeline(self):
        pre_report = run_prematch_pipeline("2026-11-04")
        self.assertTrue(pre_report.exists())
        self.assertIn("Günün Büyük Maçları Otomatik Tahmin Bülteni", pre_report.read_text(encoding="utf-8"))

        post_report = run_postmatch_pipeline("2026-11-04")
        self.assertTrue(post_report.exists())
        self.assertIn("Hata Kök Neden Analizi", post_report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

