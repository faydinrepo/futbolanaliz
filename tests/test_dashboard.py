"""Unit tests for Forecast Performance and Data Quality Dashboard (scripts/dashboard.py)."""

import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

WORKSPACE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE / "scripts"))

import dashboard

ISTANBUL = ZoneInfo("Europe/Istanbul")


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=WORKSPACE)
        self.root = Path(self.temporary.name).resolve()
        self.archive_dir = self.root / "archive"
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir = self.root / "output"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.temporary.cleanup()

    def test_classify_model_family(self):
        self.assertEqual(dashboard.classify_model_family("time_ordered_shrunk_poisson_v1"), "baseline")
        self.assertEqual(dashboard.classify_model_family("tff_superlig_time_ordered_poisson_v1"), "baseline")
        self.assertEqual(dashboard.classify_model_family("tff_1lig_time_ordered_poisson_v1"), "baseline")
        self.assertEqual(dashboard.classify_model_family("daily_shrunk_score_mixture_v1"), "adaptive")
        self.assertEqual(dashboard.classify_model_family("joint_regularized_poisson_laplace_selected_v1"), "joint_selected")
        self.assertEqual(dashboard.classify_model_family("joint_regularized_poisson_laplace_v1"), "joint_raw")
        self.assertEqual(dashboard.classify_model_family("blended_ensemble_score_mixture_joint_v1"), "ensemble")
        self.assertEqual(dashboard.classify_model_family("unknown_model_v1"), "baseline")

    def test_audit_fixture_unannounced(self):
        fixture = {
            "competition": "Premier League",
            "date": "2026-10-31",
            "time": "15:00",
            "home": "Arsenal FC",
            "away": "Chelsea FC",
        }
        res = dashboard.audit_fixture(fixture, root=WORKSPACE)
        self.assertEqual(res["league"], "Premier League")
        self.assertEqual(res["lineup"]["status"], "UNANNOUNCED")
        self.assertEqual(res["xg"]["status"], "NOT_AVAILABLE")
        self.assertEqual(res["corners"]["status"], "EMPIRICALLY_CALIBRATED")
        self.assertEqual(res["corners"]["badge"], "Kalibre Negatif Binom")
        self.assertGreater(res["corners"]["expected_total"], 5.0)
        self.assertTrue(any("Resmî ilk 11" in c for c in res["caveats"]))
        self.assertTrue(any("xG akışı" in c for c in res["caveats"]))

    def test_audit_fixture_confirmed_tff_lineup(self):
        fixture = {
            "competition": "Süper Lig",
            "date": "2026-10-31",
            "time": "19:00",
            "home": "Galatasaray",
            "away": "Fenerbahçe",
            "tff_match_id": "99999",
        }
        tff_lineups = {"tff_superlig": {"99999"}}
        res = dashboard.audit_fixture(fixture, root=WORKSPACE, tff_lineup_matches=tff_lineups)
        self.assertEqual(res["lineup"]["status"], "CONFIRMED_OFFICIAL")
        self.assertEqual(res["lineup"]["badge"], "Resmî 11 Açıklandı")

    def test_audit_fixture_provider_xg(self):
        fixture = {
            "competition": "Serie A",
            "date": "2026-10-28",
            "home": "Parma Calcio 1913",
            "away": "Udinese Calcio",
        }
        free_stats = {
            ("Serie A", "2026-10-28", "Parma Calcio 1913", "Udinese Calcio"): {
                "expected_goals": "1",
                "home_xg": "1.20",
                "away_xg": "1.43",
            }
        }
        res = dashboard.audit_fixture(fixture, root=WORKSPACE, free_event_stats=free_stats)
        self.assertEqual(res["xg"]["status"], "EVENT_XG_PROVIDER")
        self.assertIn("1.20", res["xg"]["detail"])

    def test_load_validation_benchmarks(self):
        benchmarks = dashboard.load_validation_benchmarks(root=WORKSPACE)
        self.assertIn("Premier League", benchmarks["by_league"])
        self.assertIn("Süper Lig", benchmarks["by_league"])
        pl = benchmarks["by_league"]["Premier League"]
        self.assertIn("baseline", pl)
        self.assertIn("adaptive", pl)
        self.assertIn("joint_selected", pl)
        expected_pl_ll = json.loads(
            (WORKSPACE / "reports/model_evaluation/premier_league.json").read_text(encoding="utf-8")
        )["metrics"]["log_loss"]
        self.assertGreater(pl["baseline"]["matches"], 500)
        self.assertAlmostEqual(pl["baseline"]["log_loss"], expected_pl_ll, places=6)
        self.assertGreater(pl["baseline"]["log_loss"], 0.90)
        self.assertLess(pl["baseline"]["log_loss"], 1.05)
        self.assertIn("baseline", benchmarks["overall"])
        self.assertGreater(benchmarks["overall"]["baseline"]["matches"], 9000)

    def test_analyze_performance(self):
        eval_report = {
            "summary": {
                "forecasts": 3,
                "counts": {"pending": 2, "scored": 1, "excluded": 0, "postponed": 0, "data_error": 0},
                "metrics": {"result_log_loss": 0.5, "accuracy": 1.0},
            },
            "records": [
                {
                    "model": "time_ordered_shrunk_poisson_v1",
                    "league": "Premier League",
                    "status": "pending",
                    "horizon": "future_date_only",
                },
                {
                    "model": "daily_shrunk_score_mixture_v1",
                    "league": "Premier League",
                    "status": "pending",
                    "horizon": "future_date_only",
                },
                {
                    "model": "time_ordered_shrunk_poisson_v1",
                    "league": "Premier League",
                    "status": "scored",
                    "horizon": "future_date_only",
                    "metrics": {
                        "result_log_loss": 0.45,
                        "result_brier": 0.20,
                        "accuracy": 1.0,
                    },
                },
            ],
        }
        benchmarks = {"overall": {"baseline": {"log_loss": 0.99}}, "by_league": {"Premier League": {}}}
        res = dashboard.analyze_performance(eval_report, benchmarks)
        self.assertEqual(res["summary"]["counts"]["pending"], 2)
        self.assertEqual(res["summary"]["counts"]["scored"], 1)
        base_mod = res["model_families"]["baseline"]
        self.assertEqual(base_mod["counts"]["pending"], 1)
        self.assertEqual(base_mod["counts"]["scored"], 1)
        self.assertIsNotNone(base_mod["live_prospective_metrics"])
        self.assertEqual(base_mod["live_prospective_metrics"]["accuracy"], 1.0)

    def test_build_data_quality_matrix(self):
        fixtures = [
            {
                "league": "Premier League",
                "lineup": {"status": "UNANNOUNCED"},
            },
            {
                "league": "Premier League",
                "lineup": {"status": "CONFIRMED_OFFICIAL"},
            },
        ]
        matrix = dashboard.build_data_quality_matrix(fixtures, league_freshness={})
        self.assertEqual(len(matrix), 8)
        pl_row = next(r for r in matrix if r["league"] == "Premier League")
        self.assertEqual(pl_row["fixture_count"], 2)
        self.assertEqual(pl_row["lineup_readiness_pct"], 50.0)

    def test_compute_reliability_bins(self):
        records = [
            {
                "status": "scored",
                "metrics": {},
                "probabilities": {"home_win": 0.75, "draw": 0.15, "away_win": 0.10},
                "goals_home": 2,
                "goals_away": 0,
                "over_2_5": 0.60,
                "btts": 0.40,
            },
            {
                "status": "scored",
                "metrics": {},
                "probabilities": {"home_win": 0.30, "draw": 0.40, "away_win": 0.30},
                "goals_home": 1,
                "goals_away": 1,
                "over_2_5": 0.20,
                "btts": 0.80,
            },
        ]
        bins_dict = dashboard.compute_reliability_bins(records)
        self.assertIn("home", bins_dict)
        self.assertIn("draw", bins_dict)
        self.assertIn("over_2_5", bins_dict)
        self.assertEqual(bins_dict["home"]["total_matches"], 2)
        self.assertIsNotNone(bins_dict["home"]["ece"])

    def test_generate_dashboard_end_to_end(self):
        fixtures = [{"competition": "Premier League", "date": "2026-11-08",
                     "season": "2026-27", "home": "Arsenal FC", "away": "Chelsea FC"},
                    {"competition": "Süper Lig", "date": "2026-11-08",
                     "season": "2026-27", "home": "Beşiktaş", "away": "Gençlerbirliği"}]
        with patch("batch_prematch_archive.load_fixtures", return_value=fixtures):
            out = dashboard.generate_dashboard(
                root=WORKSPACE,
                archive_dir=WORKSPACE / "data/prematch_forecasts",
                output_dir=self.output_dir,
                generate_plots=False,
            )
        self.assertGreaterEqual(out["pending"] + out["scored"], 248)
        self.assertEqual(out["quality_fixtures"], 2)

        # Check generated files
        self.assertTrue((self.output_dir / "dashboard.json").exists())
        self.assertTrue((self.output_dir / "dashboard.md").exists())
        self.assertTrue((self.output_dir / "dashboard.html").exists())

        # Validate JSON content
        parsed = json.loads((self.output_dir / "dashboard.json").read_text(encoding="utf-8"))
        counts = parsed["performance"]["summary"]["counts"]
        self.assertEqual(counts["pending"], out["pending"])
        self.assertEqual(counts["scored"], out["scored"])
        self.assertEqual(counts["data_error"], 0)
        self.assertEqual(len(parsed["data_quality"]["fixtures"]), 2)
        self.assertEqual(len(parsed["data_quality"]["league_matrix"]), 8)

        # Validate Markdown content
        md_text = (self.output_dir / "dashboard.md").read_text(encoding="utf-8")
        self.assertIn("# Tahmin Performansı ve Veri Kalitesi Paneli", md_text)
        self.assertIn("Süper Lig", md_text)
        self.assertIn("Premier League", md_text)

        # Validate HTML content
        html_text = (self.output_dir / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("<title>Tahmin Performansı ve Veri Kalitesi Paneli</title>", html_text)
        self.assertIn("tailwindcss.min.js", html_text)
        self.assertIn("tab-performance", html_text)
        self.assertIn("tab-quality", html_text)
        self.assertIn("tab-calibration", html_text)
        self.assertIn("tab-fixtures", html_text)
        self.assertIn("sonuçlandı /", html_text)
        self.assertIn("live_calibration", parsed)

    def test_freshness_lag_days_and_europe_lineup_protocol(self):
        as_of = datetime(2026, 12, 29, 12, 0, tzinfo=ISTANBUL)
        freshness = dashboard.get_league_latest_match_dates(root=WORKSPACE, as_of=as_of)
        self.assertIn("lag_days", freshness["Premier League"])
        self.assertEqual(
            freshness["Premier League"]["lag_days"],
            (as_of.date() - date.fromisoformat(freshness["Premier League"]["latest_date"])).days,
        )
        self.assertNotEqual(
            freshness["Premier League"]["lag_days"],
            freshness["Ligue 1"]["lag_days"],
        )
        matrix = dashboard.build_data_quality_matrix([], freshness, as_of=as_of)
        for lg in ("La Liga", "Bundesliga", "Serie A", "Ligue 1"):
            row = next(r for r in matrix if r["league"] == lg)
            self.assertNotIn("TFF resmî esame listesi teyitli", row["lineup_summary"])
            self.assertEqual(row["freshness_lag_days"], freshness[lg]["lag_days"])


if __name__ == "__main__":
    unittest.main()

