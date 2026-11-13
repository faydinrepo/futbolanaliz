"""Unit tests for live_odds_scraper.py."""

import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from live_odds_scraper import (
    normalize_team_name,
    parse_iddaa_markets,
    parse_mackolik_match,
    save_odds_snapshots,
    teams_match,
)
from market_odds import load_odds

ISTANBUL = ZoneInfo("Europe/Istanbul")


class LiveOddsScraperTest(unittest.TestCase):
    def test_normalize_team_name(self):
        self.assertEqual(normalize_team_name("Fenerbahçe SK"), "fenerbahce")
        self.assertEqual(normalize_team_name("Borussia Dortmund"), "borussia dortmund")
        self.assertEqual(normalize_team_name("RB Leipzig"), "rb leipzig")
        self.assertEqual(normalize_team_name("RC Lens"), "lens")
        self.assertEqual(normalize_team_name("Como 1907"), "como")

    def test_teams_match(self):
        self.assertTrue(teams_match("Fenerbahçe", "Fenerbahçe Istanbul"))
        self.assertTrue(teams_match("Borussia Dortmund", "B. Dortmund"))
        self.assertTrue(teams_match("Leipzig", "RB Leipzig"))
        self.assertTrue(teams_match("Manchester City", "Man City"))
        self.assertTrue(teams_match("Real Betis", "Real Betis Balompie"))
        self.assertTrue(teams_match("AEK Athens", "AEK Atina"))
        self.assertTrue(teams_match("Slavia Prag", "SK Slavia Prague"))
        self.assertFalse(teams_match("Fenerbahçe", "Galatasaray"))

    def test_parse_iddaa_markets(self):
        raw_markets = [
            # 1X2
            {"st": 1, "sov": None, "o": [{"n": "1", "odd": 1.50}, {"n": "0", "odd": 4.00}, {"n": "2", "odd": 6.50}]},
            # Total goals 2.5
            {"st": 101, "sov": "2.5", "o": [{"n": "Alt", "odd": 2.10}, {"n": "Üst", "odd": 1.65}]},
            # Total goals 1.5 with locked odd 1.0 (should be excluded)
            {"st": 101, "sov": "1.5", "o": [{"n": "Alt", "odd": 8.00}, {"n": "Üst", "odd": 1.00}]},
            # BTTS
            {"st": 89, "sov": None, "o": [{"n": "Var", "odd": 1.70}, {"n": "Yok", "odd": 2.05}]},
            # Corners
            {"st": 48, "sov": "9.5", "o": [{"n": "Alt", "odd": 1.80}, {"n": "Üst", "odd": 1.90}]},
        ]
        markets, corners = parse_iddaa_markets(raw_markets)
        self.assertIn("result", markets)
        self.assertEqual(markets["result"], {"1": 1.50, "X": 4.00, "2": 6.50})
        self.assertIn("total_goals_2_5", markets)
        self.assertEqual(markets["total_goals_2_5"], {"under": 2.10, "over": 1.65})
        self.assertNotIn("total_goals_1_5", markets)  # locked odd excluded
        self.assertIn("both_teams_score", markets)
        self.assertEqual(markets["both_teams_score"], {"yes": 1.70, "no": 2.05})
        self.assertIn("9.5", corners)
        self.assertEqual(corners["9.5"], {"under": 1.80, "over": 1.90})

    def test_parse_mackolik_match(self):
        # Sample Mackolik livedata row
        row = [None] * 38
        row[18] = "1.75"
        row[19] = "3.40"
        row[20] = "3.80"
        row[21] = "1.85"  # under 2.5
        row[22] = "1.65"  # over 2.5
        markets, _ = parse_mackolik_match(row)
        self.assertEqual(markets["result"], {"1": 1.75, "X": 3.40, "2": 3.80})
        self.assertEqual(markets["total_goals_2_5"], {"under": 1.85, "over": 1.65})

    def test_save_and_validate_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            snapshot = {
                "league": "Champions League",
                "home": "Test Home",
                "away": "Test Away",
                "date": "2026-11-04",
                "kickoff": "2026-11-04T21:00:00+03:00",
                "source_url": "https://www.iddaa.com/program/futbol",
                "captured_at": "2026-11-04T19:00:00+03:00",
                "lead_time_bucket": "live",
                "markets": {
                    "result": {"1": 2.10, "X": 3.20, "2": 3.10},
                    "total_goals_2_5": {"under": 1.90, "over": 1.80},
                },
                "corners": {"9.5": {"under": 1.85, "over": 1.85}},
            }
            now = datetime.now(ISTANBUL)
            kickoff = now + timedelta(hours=2)
            snapshot.update(date=str(kickoff.date()), kickoff=kickoff.isoformat(),
                            captured_at=now.isoformat(), event_id=123)
            snapshot["source_fixture"] = {k: snapshot[k] for k in
                ("league", "home", "away", "date", "kickoff", "event_id")}
            saved = save_odds_snapshots([snapshot], tmp_path)
            self.assertEqual(len(saved), 1)
            loaded = load_odds(
                saved[0],
                "Champions League",
                "Test Home",
                "Test Away",
                kickoff.date(),
                kickoff=kickoff,
                now=now,
                allow_historical=True,
            )
            self.assertIn("result", loaded["markets"])


if __name__ == "__main__":
    unittest.main()

