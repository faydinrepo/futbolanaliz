"""Unit tests for scheduled_odds_tracker.py."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from scheduled_odds_tracker import (
    calculate_odds_movement,
    determine_active_cadence_bucket,
    parse_kickoff,
    record_audit_entry,
)

ISTANBUL = ZoneInfo("Europe/Istanbul")


class ScheduledOddsTrackerTest(unittest.TestCase):
    def test_determine_active_cadence_bucket(self):
        kickoff = datetime(2026, 11, 4, 21, 0, tzinfo=ISTANBUL)

        # T-24h window (e.g. 24h prior)
        t_24h = kickoff - timedelta(hours=24)
        self.assertEqual(determine_active_cadence_bucket(kickoff, t_24h), "24h")

        # T-4h window (e.g. 4h prior)
        t_4h = kickoff - timedelta(hours=4)
        self.assertEqual(determine_active_cadence_bucket(kickoff, t_4h), "4h")

        # T-1h window (e.g. 1h prior)
        t_1h = kickoff - timedelta(hours=1)
        self.assertEqual(determine_active_cadence_bucket(kickoff, t_1h), "1h")

        # Outside windows (e.g. 10 hours prior, or 10 minutes prior)
        t_10h = kickoff - timedelta(hours=10)
        self.assertIsNone(determine_active_cadence_bucket(kickoff, t_10h))

        t_10m = kickoff - timedelta(minutes=10)
        self.assertIsNone(determine_active_cadence_bucket(kickoff, t_10m))

    def test_parse_kickoff(self):
        fix1 = {"kickoff": "2026-11-04T20:45:00+03:00"}
        self.assertEqual(parse_kickoff(fix1), datetime(2026, 11, 4, 20, 45, tzinfo=ISTANBUL))

        fix2 = {"date": "2026-11-04", "time": "23:00"}
        self.assertEqual(parse_kickoff(fix2), datetime(2026, 11, 4, 23, 0, tzinfo=ISTANBUL))

    def test_calculate_odds_movement(self):
        prev = {
            "markets": {
                "result": {"1": 2.10, "X": 3.20, "2": 3.10},
                "total_goals_2_5": {"under": 1.90, "over": 1.80},
            }
        }
        curr = {
            "markets": {
                "result": {"1": 2.25, "X": 3.15, "2": 3.00},
                "total_goals_2_5": {"under": 1.90, "over": 1.85},
            }
        }
        movement = calculate_odds_movement(prev, curr)
        self.assertEqual(movement["status"], "line_movement_recorded")
        drift = movement["drift"]
        self.assertEqual(drift["result.1"]["drift"], 0.15)
        self.assertEqual(drift["result.X"]["drift"], -0.05)
        self.assertEqual(drift["result.2"]["drift"], -0.10)
        self.assertEqual(drift["total_goals_2_5.over"]["drift"], 0.05)

    def test_record_audit_entry(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            audit_file = Path(tmp_dir) / "test_audit.jsonl"
            import scheduled_odds_tracker
            orig_path = scheduled_odds_tracker.AUDIT_LOG_PATH
            try:
                scheduled_odds_tracker.AUDIT_LOG_PATH = audit_file
                fix = {"competition": "Champions League", "home": "A", "away": "B", "date": "2026-11-04"}
                entry = record_audit_entry(
                    fixture=fix,
                    bucket="1h",
                    captured_at="2026-11-04T19:45:00+03:00",
                    snapshot_path=Path("snapshot.json"),
                    snapshot_data={"markets": {"result": {}}},
                    movement={"status": "initial_snapshot"},
                )
                self.assertTrue(audit_file.exists())
                saved_lines = audit_file.read_text(encoding="utf-8").strip().splitlines()
                self.assertEqual(len(saved_lines), 1)
                saved_obj = json.loads(saved_lines[0])
                self.assertEqual(saved_obj["lead_time_bucket"], "1h")
                self.assertEqual(saved_obj["home"], "A")
            finally:
                scheduled_odds_tracker.AUDIT_LOG_PATH = orig_path


if __name__ == "__main__":
    unittest.main()

