"""Unit tests for market odds recording, no-vig margin evaluation, and report invariants."""

import json
import math
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dashboard import load_market_odds_summary
from evaluate_market_odds import (
    evaluate_odds_archive,
    find_matching_forecast,
    format_markdown_report,
    load_forecast_index,
)
from market_odds import compare_odds, is_model_derived, load_odds, market_probabilities
from record_market_odds import (
    create_odds_snapshot,
    fixture_slug,
    price_market_with_margin,
    save_odds_snapshot,
)


class MarketOddsEvaluationTest(unittest.TestCase):
    def setUp(self):
        # 3x3 simple test score distribution
        self.mock_scores = [
            [0, 0, 0.20], [1, 0, 0.25], [0, 1, 0.15],
            [1, 1, 0.20], [2, 0, 0.10], [0, 2, 0.10],
        ]
        self.temp_dir = tempfile.TemporaryDirectory(dir=ROOT / "scratch" if (ROOT / "scratch").exists() else None)
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_fixture_slug_generation(self):
        slug = fixture_slug("Premier League", "Arsenal FC", "Chelsea FC", "2026-10-31")
        self.assertEqual(slug, "premier_league_2026-10-31_arsenal_fc_vs_chelsea_fc")

    def test_price_market_with_margin_invariants(self):
        fair_probs = {"1": 0.45, "X": 0.30, "2": 0.25}
        target_margin = 0.10  # 10% target overround
        odds = price_market_with_margin(fair_probs, target_margin)

        # Check all decimal odds are > 1
        for sel, dec in odds.items():
            self.assertGreater(dec, 1.0)

        # Implied probabilities sum to approx 1.10
        implied_sum = sum(1.0 / dec for dec in odds.values())
        self.assertAlmostEqual(implied_sum, 1.10, delta=0.03)

    def test_compare_odds_no_vig_normalization(self):
        snapshot = {
            "source_url": "https://www.iddaa.com/program/futbol",
            "captured_at": "2026-10-30T12:00:00+03:00",
            "markets": {
                "result": {"1": 2.20, "X": 3.20, "2": 3.40},
                "total_goals_2_5": {"under": 1.75, "over": 2.05},
            },
        }
        res = compare_odds(self.mock_scores, snapshot)
        self.assertIn("result", res["markets"])
        self.assertIn("total_goals_2_5", res["markets"])

        m1 = res["markets"]["result"]
        self.assertTrue(m1["complete_market"])
        self.assertGreater(m1["bookmaker_overround"], 0.0)

        # Invariant: No-vig fair probabilities MUST sum to exactly 1.0
        no_vig_sum = sum(vals["no_vig_market_probability"] for vals in m1["selections"].values())
        self.assertAlmostEqual(no_vig_sum, 1.0, places=4)

        # Invariant: Expected return per unit == model_p * decimal_odds - 1.0
        for sel, vals in m1["selections"].items():
            expected = vals["model_probability"] * vals["decimal_odds"] - 1.0
            self.assertAlmostEqual(vals["model_expected_return_per_unit"], round(expected, 4), places=4)

    def test_load_odds_allow_historical_flag(self):
        # Odds captured 2 days ago
        now = datetime(2026, 10, 30, 12, tzinfo=timezone.utc)
        captured = (now - timedelta(days=2)).isoformat()
        odds_data = {
            "league": "Premier League",
            "home": "Arsenal",
            "away": "Chelsea",
            "date": "2026-10-31",
            "source_url": "https://www.iddaa.com/program/futbol",
            "captured_at": captured,
            "markets": {"result": {"1": 2.0, "X": 3.0, "2": 3.5}},
        }
        file_path = self.temp_path / "hist_odds.json"
        file_path.write_text(json.dumps(odds_data), encoding="utf-8")

        # Without allow_historical -> raises ValueError (older than 12h)
        with self.assertRaises(ValueError):
            load_odds(file_path, "Premier League", "Arsenal", "Chelsea", date(2026, 10, 31), now=now, allow_historical=False)

        # With allow_historical -> loads successfully
        loaded = load_odds(file_path, "Premier League", "Arsenal", "Chelsea", date(2026, 10, 31), now=now, allow_historical=True)
        self.assertEqual(loaded["league"], "Premier League")

    def test_end_to_end_evaluation_pipeline(self):
        odds_dir = self.temp_path / "odds"
        forecasts_dir = self.temp_path / "forecasts"
        odds_dir.mkdir()
        forecasts_dir.mkdir()

        # Write a mock prematch forecast
        f_data = {
            "kind": "prospective_research_forecast",
            "model": "test_model_v1",
            "league": "Premier League",
            "home": "Team A",
            "away": "Team B",
            "date": "2026-10-31",
            "generated_at": "2026-10-30T10:00:00+03:00",
            "scores": self.mock_scores,
        }
        (forecasts_dir / "f1.json").write_text(json.dumps(f_data), encoding="utf-8")

        # Write matching mock odds
        o_data = {
            "league": "Premier League",
            "home": "Team A",
            "away": "Team B",
            "date": "2026-10-31",
            "source_url": "https://www.iddaa.com/program/futbol",
            "captured_at": "2026-10-30T11:00:00+03:00",
            "markets": {
                "result": {"1": 2.10, "X": 3.20, "2": 3.40},
                "total_goals_2_5": {"under": 1.70, "over": 2.10},
            },
        }
        (odds_dir / "o1.json").write_text(json.dumps(o_data), encoding="utf-8")

        # Evaluate
        report = evaluate_odds_archive(odds_dir, forecasts_dir, preferred_model="test_model_v1")
        self.assertEqual(report["total_odds_files"], 1)
        self.assertEqual(report["matched_fixtures"], 1)
        self.assertEqual(len(report["missing_forecasts"]), 0)
        self.assertIn("Premier League", report["league_summary"])
        self.assertIn("result", report["overround_summary_by_market"])

        # Format markdown
        md = format_markdown_report(report)
        self.assertIn("Piyasa Oranları ve Model Karşılaştırma Raporu", md)
        self.assertIn("Premier League", md)
        self.assertIn("Team A - Team B", md)


class ModelDerivedOddsTest(unittest.TestCase):
    """Prices computed from our own forecast must never count as bookmaker odds."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        self.addCleanup(self.temp_dir.cleanup)
        self.odds = {
            "league": "Premier League", "home": "Team A", "away": "Team B", "date": "2026-10-31",
            "source_url": "https://www.iddaa.com/program/futbol",
            "captured_at": "2026-10-30T11:00:00+03:00",
            "markets": {"result": {"1": 2.10, "X": 3.20, "2": 3.40}},
        }

    def test_archived_prices_are_labelled_or_carry_a_provider_event(self):
        for path in (ROOT / "data/market_odds").glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(is_model_derived(data) or data.get("event_id"), path.name)

    def test_loader_rejects_model_derived_prices(self):
        path = self.temp_path / "odds.json"
        args = (path, "Premier League", "Team A", "Team B", date(2026, 10, 31))
        path.write_text(json.dumps(self.odds), encoding="utf-8")
        load_odds(*args, allow_historical=True)
        path.write_text(json.dumps({**self.odds, "provenance": "model_derived"}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not bookmaker odds"):
            load_odds(*args, allow_historical=True)

    def test_evaluation_excludes_model_derived_prices(self):
        odds_dir, forecasts_dir = self.temp_path / "odds", self.temp_path / "forecasts"
        odds_dir.mkdir()
        forecasts_dir.mkdir()
        (odds_dir / "o1.json").write_text(
            json.dumps({**self.odds, "provenance": "model_derived"}), encoding="utf-8")
        report = evaluate_odds_archive(odds_dir, forecasts_dir)
        self.assertEqual((report["matched_fixtures"], report["excluded_model_derived"]), (0, 1))
        self.assertEqual(report["overround_summary_by_market"], {})

    def test_dashboard_only_shows_bookmaker_reports(self):
        report = self.temp_path / "reports/market_odds/odds_comparison_report.json"
        report.parent.mkdir(parents=True)
        for provenance, shown in (("bookmaker", True), ("model_derived", False), (None, False)):
            report.write_text(json.dumps({"odds_provenance": provenance, "matched_fixtures": 1}), encoding="utf-8")
            self.assertEqual(load_market_odds_summary(self.temp_path) is not None, shown, provenance)

    def test_bulk_archive_command_is_disabled(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/record_market_odds.py"), "--archive-all-prematch",
             "--out-dir", str(self.temp_path / "out")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2)
        self.assertIn("disabled", result.stderr)
        self.assertFalse((self.temp_path / "out").exists())


if __name__ == "__main__":
    unittest.main()

