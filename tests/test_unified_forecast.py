"""Unit tests for unified pre-match forecasting (Phase 3)."""

from __future__ import annotations

import sys
import csv
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from unified_forecast import (
    archive_forecast,
    format_markdown_output,
    format_text_output,
    validate_prematch_kickoff,
)
import unified_forecast
from adaptive_score_model import AdaptiveScoreMixture
from evaluate_prematch_forecasts import AuditedResults, evaluate, season_for, validate_forecast
from train_goal_model import calibrated_score_probabilities

ISTANBUL = ZoneInfo("Europe/Istanbul")


class UnifiedForecastTest(unittest.TestCase):
    def test_baseline_retains_exact_distribution_from_forecast_process(self):
        expected = {"score_distribution": [[0, 0, 0.123456789]], "expected_goals": {"home": 1.053, "away": 1.642}}
        with patch.object(unified_forecast.subprocess, "run", return_value=SimpleNamespace(
                returncode=0, stdout=json.dumps(expected))) as process:
            result = unified_forecast.run_baseline("Süper Lig", "Home", "Away", date(2026, 10, 30))
        self.assertEqual(result, expected)
        self.assertIn("--include-distribution", process.call_args.args[0])

    def archive_inputs(self, root):
        day = datetime.now(ISTANBUL).date() + timedelta(days=1)
        fixture = {"competition": "Süper Lig", "season": season_for(day), "date": str(day),
                   "time": "20:00", "home": "Home", "away": "Away", "home_id": "1", "away_id": "2",
                   "tff_match_id": "123", "ft_home": "", "ft_away": "", "prediction_eligible": "1",
                   "score_basis": "tff_display_regular_league", "quality_flag": ""}
        source = root / "data/tff_superlig/matches_verified.csv"
        source.parent.mkdir(parents=True)
        with source.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(fixture))
            writer.writeheader()
            writer.writerow(fixture)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        (source.parent / "quality_report.json").write_text(json.dumps({"verified_csv_sha256": digest}))
        artifact = {"model": "test_baseline", "temperature": 1.1}
        model = root / "model.json"
        model.write_text(json.dumps(artifact))
        _, scores = calibrated_score_probabilities(1.05321, 1.64213, 1.1)
        return {"league": "Süper Lig", "home": "Home", "away": "Away", "date": str(day),
                "fixture": fixture, "score_distribution": scores, "pending_prior_fixtures": 0,
                "latest_result": str(day - timedelta(days=2)), "corners": {},
                "scheduled_kickoff": f"{day}T20:00:00+03:00", "model_provenance": {
                    "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(), "model_path": "model.json",
                    "model_snapshot": artifact, "source": {"path": "data/tff_superlig/matches_verified.csv", "sha256": digest},
                    "model_code_sha256": {}, "model_source_code": {}}}

    def test_research_latest_result_precedes_prediction_state_advance(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            baseline = self.archive_inputs(root)
            day = date.fromisoformat(baseline["date"])

            class State:
                last_date = day - timedelta(days=2)
                teams = {"1": {}, "2": {}}

                def predict(self, row):
                    self.last_date = row["match_date"]
                    return None, None, 1.05321, 1.64213

            artifact = {"league": baseline["league"], "research_only": True, "as_of": str(day - timedelta(days=1)),
                        "source": baseline["model_provenance"]["source"], "code_sha256": {}, "state": {},
                        "mixture": AdaptiveScoreMixture().export(), "temperature": 1.1, "model": "test_adaptive"}
            directory = root / "reports/adaptive_score_model"
            directory.mkdir(parents=True)
            (directory / "tff_superlig_model.json").write_text(json.dumps(artifact))
            with patch.object(unified_forecast, "ROOT", root), \
                 patch.object(unified_forecast, "restore_state", return_value=State()):
                adaptive = unified_forecast.run_adaptive(baseline["league"], "Home", "Away", day, baseline)
                self.assertEqual(adaptive["latest_result"], str(day - timedelta(days=2)))
                archive_forecast(baseline, adaptive, "adaptive", {}, "unmanaged", root / "archive")

    def test_research_rejects_wrong_league_and_future_cutoff(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            directory = root / "reports/adaptive_score_model"
            directory.mkdir(parents=True)
            for extra in ({"league": "Serie A", "as_of": "2026-10-28"},
                          {"league": "Süper Lig", "as_of": "2099-10-28"}):
                (directory / "tff_superlig_model.json").write_text(json.dumps({"research_only": True, **extra}))
                with self.subTest(extra=extra), patch.object(unified_forecast, "ROOT", root), self.assertRaises(ValueError):
                    unified_forecast.run_adaptive("Süper Lig", "Home", "Away", date(2026, 10, 30), {})

    def test_all_archive_models_are_accepted_by_real_evaluator(self):
        for selected in ("baseline", "adaptive", "joint", "ensemble"):
            with self.subTest(model=selected), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
                root = Path(temporary)
                baseline = self.archive_inputs(root)
                provenance = baseline["model_provenance"]
                artifact = {**provenance["model_snapshot"], "model": "test_adaptive",
                            "source": provenance["source"], "code_sha256": {}}
                model_path = root / "adaptive.json"
                model_path.write_text(json.dumps(artifact))
                adaptive = {"status": "ready", "artifact": artifact, "fixture": baseline["fixture"],
                            "raw_scores": baseline["score_distribution"], "model_path": "adaptive.json",
                            "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
                            "latest_result": baseline["latest_result"], "mixture_observed_through": baseline["latest_result"],
                            "goal_rate_inputs": {"home": 1.05321, "away": 1.64213}, "weights": [], "effective_games": 1,
                            "scope_note": "Raw research projection", "ensemble_weights": {"adaptive": 0.5, "joint": 0.5},
                            "probabilities": {"home_win": 0.1234}, "over_2_5": 0.5, "btts": 0.5}
                with patch.object(unified_forecast, "ROOT", root):
                    path = archive_forecast(baseline, adaptive, selected, {}, "unmanaged", root / "archive")
                snapshot = json.loads(path.read_text(encoding="utf-8"))
                now = datetime.now(ISTANBUL)
                validate_forecast(snapshot, now)
                report = evaluate(path.parent, now, AuditedResults(root))
                self.assertEqual(report["summary"]["counts"]["pending"], 1)
                self.assertEqual(report["summary"]["counts"]["data_error"], 0)
                self.assertEqual(snapshot["scores"], [list(cell) for cell in baseline["score_distribution"]])
                if selected != "baseline":
                    self.assertEqual(snapshot["model_sha256"], adaptive["model_sha256"])
                if selected == "adaptive":
                    self.assertEqual(snapshot["goal_rate_inputs"]["home"], 1.05321)
                if selected == "ensemble":
                    self.assertEqual(snapshot["ensemble_weights"]["adaptive"], 0.5)

    def test_archive_rejects_changed_source_or_generation_without_writing(self):
        for changed in ("source", "generation", "kickoff", "model"):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
                root = Path(temporary)
                baseline = self.archive_inputs(root)
                if changed == "source":
                    (root / baseline["model_provenance"]["source"]["path"]).write_text("changed")
                elif changed == "model":
                    (root / "model.json").write_text("changed")
                elif changed == "generation":
                    directory = root / "reports/daily_update"
                    directory.mkdir(parents=True)
                    (directory / "generation.json").write_text("changed")
                else:
                    baseline["scheduled_kickoff"] = (datetime.now(ISTANBUL) - timedelta(seconds=1)).isoformat()
                with patch.object(unified_forecast, "ROOT", root), self.assertRaises(ValueError):
                    archive_forecast(baseline, None, "baseline", {}, "unmanaged", root / "archive")
                self.assertFalse((root / "archive").exists())

    def test_cli_archives_baseline_and_reports_unavailable_adaptive(self):
        class Output(io.StringIO):
            def reconfigure(self, **kwargs):
                pass

        for options in (("--model", "baseline"), ("--model", "all")):
            with self.subTest(options=options), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
                root = Path(temporary)
                baseline = self.archive_inputs(root)
                output = Output()
                argv = ["unified_forecast.py", "--league", baseline["league"], "--home", "Home",
                        "--away", "Away", "--date", baseline["date"], "--archive", "--format", "json", *options]
                with patch.object(unified_forecast, "ROOT", root), patch.object(sys, "argv", argv), \
                     patch.object(unified_forecast, "run_baseline", return_value=baseline), \
                     patch.object(unified_forecast, "run_adaptive", return_value={"status": "unavailable", "reason": "stale"}), \
                     redirect_stdout(output):
                    unified_forecast.main()
                result = json.loads(output.getvalue())
                self.assertEqual(result["archived_model"], "baseline")
                self.assertTrue(Path(result["archived_path"]).exists())

    def test_explicit_unavailable_adaptive_archive_fails_without_writing(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            baseline = self.archive_inputs(root)
            with patch.object(unified_forecast, "ROOT", root), self.assertRaises(ValueError):
                archive_forecast(baseline, {"status": "unavailable"}, "adaptive", {}, "unmanaged", root / "archive")
            self.assertFalse((root / "archive").exists())

    def test_prematch_validation_rejects_zero_score_and_inactive_fixture(self):
        now = datetime(2026, 10, 29, 12, 0, tzinfo=ISTANBUL)
        for extra in ({"ft_home": 0, "ft_away": 0}, {"quality_flag": "postponed"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                validate_prematch_kickoff({"date": "2026-10-30", **extra}, now, None)

    def test_prematch_validation_rejects_completed(self):
        fixture = {"ft_home": "2", "ft_away": "1", "date": "2026-10-30"}
        now = datetime(2026, 10, 29, 12, 0, tzinfo=ISTANBUL)
        with self.assertRaises(ValueError):
            validate_prematch_kickoff(fixture, now, None)

    def test_prematch_validation_rejects_past_kickoff(self):
        fixture = {"ft_home": "", "ft_away": "", "date": "2026-10-30"}
        now = datetime(2026, 10, 30, 20, 30, tzinfo=ISTANBUL)
        kickoff = datetime(2026, 10, 30, 20, 0, tzinfo=ISTANBUL)
        with self.assertRaises(ValueError):
            validate_prematch_kickoff(fixture, now, kickoff)

    def test_prematch_validation_accepts_future(self):
        fixture = {"ft_home": "", "ft_away": "", "date": "2026-10-30"}
        now = datetime(2026, 10, 29, 12, 0, tzinfo=ISTANBUL)
        kickoff = datetime(2026, 10, 30, 20, 0, tzinfo=ISTANBUL)
        # Should not raise
        validate_prematch_kickoff(fixture, now, kickoff)

    def test_format_text_includes_corners_and_scores(self):
        dummy_output = {
            "league": "Süper Lig",
            "home": "HomeTeam",
            "away": "AwayTeam",
            "date": "2026-10-30",
            "baseline": {
                "model": "test_model",
                "expected_goals": {"home": 1.5, "away": 1.0},
                "probabilities": {"home_win": 0.45, "draw": 0.25, "away_win": 0.30},
                "total_goals": {"over_2_5": 0.55},
                "both_teams_score": 0.50,
                "top_scores": [{"home": 1, "away": 0, "probability": 0.12}],
            },
            "corners": {
                "status": "statistical_context",
                "summary_text": "Korner (istatistiki): beklenen 5.0 + 4.5 = 9.5 (~10 korner); 9,5 üst %49.0.",
                "scope_note": "İstatistiki referanstır.",
                "expected_corners": {"home": 5.0, "away": 4.5, "total": 9.5, "rounded_estimate": 10},
                "total_corners": {"over_8_5": 0.60, "over_9_5": 0.49, "over_10_5": 0.35},
            },
        }
        text = format_text_output(dummy_output)
        self.assertIn("SKOR VE MAÇ SONUCU", text)
        self.assertIn("KORNER İSTATİSTİKİ BEKLENTİSİ", text)
        self.assertIn("~10 korner", text)

    def test_format_markdown_includes_sections(self):
        dummy_output = {
            "league": "Süper Lig",
            "home": "HomeTeam",
            "away": "AwayTeam",
            "date": "2026-10-30",
            "baseline": {
                "model": "test_model",
                "expected_goals": {"home": 1.5, "away": 1.0},
                "probabilities": {"home_win": 0.45, "draw": 0.25, "away_win": 0.30},
                "total_goals": {"over_2_5": 0.55},
                "both_teams_score": 0.50,
                "top_scores": [{"home": 1, "away": 0, "probability": 0.12}],
            },
            "corners": {
                "status": "statistical_context",
                "scope_note": "İstatistiki referanstır.",
                "expected_corners": {"home": 5.0, "away": 4.5, "total": 9.5, "rounded_estimate": 10},
                "total_corners": {"over_8_5": 0.60, "over_9_5": 0.49, "over_10_5": 0.35},
            },
        }
        md = format_markdown_output(dummy_output)
        self.assertIn("# Süper Lig — HomeTeam vs AwayTeam", md)
        self.assertIn("Korner İstatistiki Beklentisi", md)
        self.assertIn("**~10**", md)

    def test_joint_selection_mixture_applies_blend_and_temperature(self):
        class MockJointModel:
            latest_training_result = date(2026, 10, 25)
            teams = {"Home": 0, "Away": 1}

            def forecast(self, h, a, day, uncertainty=False):
                import numpy as np
                matrix = np.zeros((13, 13))
                matrix[1, 0] = 0.6  # home win
                matrix[1, 1] = 0.2  # draw
                matrix[0, 1] = 0.2  # away win
                return {"matrix": matrix, "expected_goals": [1.2, 0.8]}

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            day = date(2026, 10, 30)
            baseline = {
                "league": "Bundesliga", "home": "Home", "away": "Away", "date": str(day),
                "probabilities": {"home_win": 0.40, "draw": 0.30, "away_win": 0.30},
                "score_distribution": [[1, 0, 0.40], [1, 1, 0.30], [0, 1, 0.30]],
                "latest_result": "2026-10-25"
            }
            # Fixture in csv
            source_dir = root / "data"
            source_dir.mkdir(parents=True)
            source_csv = source_dir / "matches_curated.csv"
            source_csv.write_text("competition,season,date,home,away,home_id,away_id\nBundesliga,2026-27,2026-10-30,Home,Away,Home,Away\n", encoding="utf-8")
            source_digest = hashlib.sha256(source_csv.read_bytes()).hexdigest()

            artifact = {
                "league": "Bundesliga", "research_only": True, "as_of": "2026-10-28",
                "model": "joint_regularized_poisson_laplace_v1",
                "source": {"path": "data/matches_curated.csv", "sha256": source_digest},
                "code_sha256": {},
                "selected": {"half_life_days": 730.0, "team_precision": 5.0, "uncertainty": False,
                             "temperature": 0.85, "blend": 0.50},
                "state": {}
            }
            joint_dir = root / "reports/joint_goal_model"
            joint_dir.mkdir(parents=True)
            (joint_dir / "bundesliga_model.json").write_text(json.dumps(artifact), encoding="utf-8")

            with patch.object(unified_forecast, "ROOT", root), \
                 patch.object(unified_forecast.JointGoalModel, "restore", return_value=MockJointModel()):
                # 1. Selected mode
                res_selected = unified_forecast.run_joint("Bundesliga", "Home", "Away", day, baseline, apply_selection=True)
                self.assertEqual(res_selected["status"], "ready")
                self.assertEqual(res_selected["model"], "joint_regularized_poisson_laplace_selected_v1")
                self.assertTrue(res_selected["selection_applied"])
                self.assertAlmostEqual(sum(res_selected["probabilities"].values()), 1.0, places=4)
                # 2. Raw mode
                res_raw = unified_forecast.run_joint("Bundesliga", "Home", "Away", day, baseline, apply_selection=False)
                self.assertEqual(res_raw["status"], "ready")
                self.assertEqual(res_raw["model"], "joint_regularized_poisson_laplace_v1")
                self.assertFalse(res_raw["selection_applied"])

    def test_run_baseline_forwards_team_news_flag(self):
        expected = {"league": "Süper Lig", "team_news": {"status": "provided", "entries": []}}
        with patch.object(unified_forecast.subprocess, "run", return_value=SimpleNamespace(
                returncode=0, stdout=json.dumps(expected))) as process:
            res = unified_forecast.run_baseline("Süper Lig", "Home", "Away", date(2026, 10, 30), team_news=Path("news.json"))
        self.assertEqual(res, expected)
        cmd = process.call_args.args[0]
        self.assertIn("--team-news", cmd)
        self.assertIn("news.json", cmd)

    def test_format_text_includes_team_news_when_provided(self):
        dummy_output = {
            "league": "Süper Lig",
            "home": "HomeTeam",
            "away": "AwayTeam",
            "date": "2026-10-30",
            "baseline": {
                "model": "test_model",
                "expected_goals": {"home": 1.5, "away": 1.0},
                "probabilities": {"home_win": 0.45, "draw": 0.25, "away_win": 0.30},
                "total_goals": {"over_2_5": 0.55},
                "both_teams_score": 0.50,
                "top_scores": [{"home": 1, "away": 0, "probability": 0.12}],
                "team_news": {
                    "status": "provided",
                    "entries": [{"team": "HomeTeam", "player": "Key Striker", "status": "injured", "source_url": "https://example.com/source"}],
                    "scenario": {"expected_goals": {"home": 1.25, "away": 1.0}}
                }
            },
            "corners": {},
        }
        text = format_text_output(dummy_output)
        self.assertIn("[4] KADRO VE EKSİK OYUNCU HABERLERİ", text)
        self.assertIn("Key Striker: injured", text)
        md = format_markdown_output(dummy_output)
        self.assertIn("## 4. Kadro ve Eksik Oyuncu Haberleri", md)
        self.assertIn("Key Striker", md)

    def test_research_models_allow_verified_scheduled_break_gap(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            day = date(2027, 1, 15)
            source_dir = root / "data/tff_superlig"
            source_dir.mkdir(parents=True)
            source_csv = source_dir / "matches_verified.csv"
            source_csv.write_text(
                "competition,season,date,home,away,home_id,away_id\n"
                "Süper Lig,2026-27,2027-01-15,Home,Away,1,2\n", encoding="utf-8")
            digest = hashlib.sha256(source_csv.read_bytes()).hexdigest()

            class AdState:
                last_date = date(2026, 12, 1)
                teams = {"1": {}, "2": {}}

                def predict(self, row):
                    return None, None, 1.4, 1.1

            class JtState:
                latest_training_result = date(2026, 11, 15)
                teams = {"1": {}, "2": {}}

                def forecast(self, h, a, d, uncertainty=False):
                    import numpy as np
                    mat = np.zeros((13, 13))
                    mat[1, 0], mat[1, 1], mat[0, 1] = 0.5, 0.25, 0.25
                    return {"matrix": mat, "expected_goals": [1.4, 1.1]}

            ad_dir = root / "reports/adaptive_score_model"
            ad_dir.mkdir(parents=True)
            (ad_dir / "tff_superlig_model.json").write_text(json.dumps({
                "league": "Süper Lig", "research_only": True, "as_of": "2026-12-29",
                "source": {"path": "data/tff_superlig/matches_verified.csv", "sha256": digest},
                "code_sha256": {}, "state": {}, "mixture": AdaptiveScoreMixture().export(),
                "temperature": 1.0, "model": "daily_shrunk_score_mixture_v1",
            }), encoding="utf-8")
            jt_dir = root / "reports/joint_goal_model"
            jt_dir.mkdir(parents=True)
            (jt_dir / "tff_superlig_model.json").write_text(json.dumps({
                "league": "Süper Lig", "research_only": True, "as_of": "2026-12-29",
                "source": {"path": "data/tff_superlig/matches_verified.csv", "sha256": digest},
                "code_sha256": {}, "state": {}, "model": "joint_regularized_poisson_laplace_v1",
                "selected": {"half_life_days": 365.0, "team_precision": 15.0, "uncertainty": False, "temperature": 1.0, "blend": 0.5},
            }), encoding="utf-8")
            base = {"latest_result": "2026-12-01", "score_distribution": [[1, 0, 0.5], [1, 1, 0.25], [0, 1, 0.25]]}
            with patch.object(unified_forecast, "ROOT", root), \
                 patch.object(unified_forecast, "restore_state", return_value=AdState()), \
                 patch.object(unified_forecast.JointGoalModel, "restore", return_value=JtState()):
                self.assertEqual(unified_forecast.run_adaptive("Süper Lig", "Home", "Away", day, base)["status"], "unavailable")
                self.assertEqual(unified_forecast.run_joint("Süper Lig", "Home", "Away", day, base)["status"], "unavailable")
                brk_base = {**base, "scheduled_break": True}
                self.assertEqual(unified_forecast.run_adaptive("Süper Lig", "Home", "Away", day, brk_base)["status"], "ready")
                self.assertEqual(unified_forecast.run_joint("Süper Lig", "Home", "Away", day, brk_base)["status"], "ready")


if __name__ == "__main__":
    unittest.main()

