"""Market partitions and dated odds comparison invariants."""

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from market_odds import compare_odds, load_odds, market_probabilities
from train_goal_model import calibrated_score_probabilities


class MarketOddsTest(unittest.TestCase):
    def setUp(self):
        _, self.scores = calibrated_score_probabilities(1.6, 1.1, 0.9)

    def test_combo_partitions_and_marginals(self):
        result = market_probabilities(self.scores, "result")
        totals = market_probabilities(self.scores, "total_goals_2_5")
        btts = market_probabilities(self.scores, "both_teams_score")
        result_total = market_probabilities(self.scores, "result_and_total_goals_2_5")
        total_btts = market_probabilities(self.scores, "total_goals_2_5_and_btts")
        for market in (result, totals, btts, result_total, total_btts,
                       market_probabilities(self.scores, "result_and_btts"),
                       market_probabilities(self.scores, "team_goals_home_1_5")):
            self.assertAlmostEqual(sum(market.values()), 1.0, places=8)
        self.assertAlmostEqual(sum(p for selection, p in result_total.items()
                                   if selection.startswith("1_")), result["1"], places=8)
        self.assertAlmostEqual(sum(p for selection, p in total_btts.items()
                                   if selection.endswith("_yes")), btts["yes"], places=8)
        self.assertAlmostEqual(sum(p for selection, p in total_btts.items()
                                   if selection.startswith("over_")), totals["over"], places=8)

    def test_full_market_margin_and_partial_market(self):
        snapshot = {"source_url": "https://www.iddaa.com/program/futbol",
                    "captured_at": "2026-10-27T12:00:00+03:00",
                    "markets": {"total_goals_2_5": {"under": 1.8, "over": 1.8},
                                "result_and_btts": {"1_yes": 4.0}}}
        compared = compare_odds(self.scores, snapshot)["markets"]
        self.assertAlmostEqual(compared["total_goals_2_5"]["bookmaker_overround"],
                               2 / 1.8 - 1, places=4)
        self.assertAlmostEqual(compared["total_goals_2_5"]["selections"]["over"]
                               ["no_vig_market_probability"], 0.5, places=4)
        self.assertIsNone(compared["result_and_btts"]["bookmaker_overround"])
        self.assertIsNone(compared["result_and_btts"]["selections"]["1_yes"]
                          ["no_vig_market_probability"])

    def test_rejects_old_wrong_fixture_and_unknown_selection(self):
        now = datetime(2026, 10, 27, 12, tzinfo=timezone.utc)
        snapshot = {"league": "Süper Lig", "home": "A", "away": "B",
                    "date": "2026-10-28", "source_url": "https://www.iddaa.com/program/futbol",
                    "captured_at": (now - timedelta(hours=1)).isoformat(),
                    "markets": {"result": {"1": 2.0, "X": 3.0, "2": 4.0}}}
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "odds.json"
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            self.assertEqual(load_odds(path, "Süper Lig", "A", "B",
                                       date(2026, 10, 28), now=now)["markets"],
                             snapshot["markets"])
            with self.assertRaises(ValueError):
                load_odds(path, "Süper Lig", "B", "A", date(2026, 10, 28), now=now)
            snapshot["captured_at"] = (now - timedelta(hours=13)).isoformat()
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_odds(path, "Süper Lig", "A", "B", date(2026, 10, 28), now=now)
            snapshot["captured_at"] = now.isoformat()
            snapshot["markets"] = {"result": {"not_a_result": 2.0}}
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_odds(path, "Süper Lig", "A", "B", date(2026, 10, 28), now=now)


if __name__ == "__main__":
    unittest.main()
