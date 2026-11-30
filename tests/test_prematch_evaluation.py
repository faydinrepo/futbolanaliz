"""Settlement invariants using isolated fixtures, never simulated real records."""

import copy
import csv
import hashlib
import json
import math
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evaluate_prematch_forecasts as evaluation

WORKSPACE = Path(__file__).resolve().parents[1]
AFTER = datetime.fromisoformat("2026-10-02T12:00:00+03:00")
BEFORE = datetime.fromisoformat("2026-09-30T12:00:00+03:00")


def fixture():
    return {"competition": "Süper Lig", "season": "2026-27", "date": "2026-10-01", "time": "20:00",
            "home": "Home", "away": "Away", "home_id": "10", "away_id": "20", "tff_match_id": "123",
            "ft_home": "0", "ft_away": "0", "prediction_eligible": "1", "quality_flag": "",
            "score_basis": "tff_display_regular_league", "source_url": "https://example.test/123"}


def forecast():
    return {"kind": "prospective_research_forecast", "model": "example", "model_sha256": "a" * 64,
            "league": "Süper Lig", "season": "2026-27", "home": "Home", "away": "Away", "date": "2026-10-01",
            "fixture": evaluation.fixture_identity(fixture()), "generated_at": "2026-09-29T12:00:00+03:00",
            "kickoff": "2026-10-01T20:00:00+03:00", "latest_result": "2026-09-28",
            "scores": [[0, 0, 0.25], [1, 0, 0.25], [0, 1, 0.25], [1, 1, 0.25]],
            "probabilities": {"home_win": 0.25, "draw": 0.5, "away_win": 0.25}, "over_2_5": 0, "btts": 0.25}


class Results:
    def __init__(self, rows=None):
        self.rows = [fixture()] if rows is None else rows

    def load(self, league):
        return self.rows, {"path": "test.csv", "sha256": "source-hash", "audit_sha256": "audit-hash",
                           "allowed_score_basis": "tff_display_regular_league"}


class PrematchEvaluationTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=WORKSPACE)
        self.root = Path(self.temporary.name).resolve()
        self.assertTrue(self.root.is_relative_to(WORKSPACE))
        self.archive = self.root / "archive"
        self.archive.mkdir()

    def tearDown(self):
        self.temporary.cleanup()

    def save(self, name, value):
        path = self.archive / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def evaluate(self, rows=None, as_of=AFTER):
        return evaluation.evaluate(self.archive, as_of, Results(rows))

    def test_zero_zero_is_a_real_scored_result_with_correct_losses(self):
        path = self.save("one.json", forecast())
        before = path.read_bytes()
        report = self.evaluate()
        self.assertEqual(report["summary"]["counts"]["scored"], 1)
        measured = report["summary"]["metrics"]
        self.assertAlmostEqual(measured["result_log_loss"], -math.log(0.5))
        self.assertAlmostEqual(measured["score_log_loss"], -math.log(0.25))
        self.assertAlmostEqual(measured["result_brier"], 0.375)
        self.assertEqual(measured["over_2_5_brier"], 0)
        self.assertEqual(measured["btts_brier"], 0.0625)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(report["records"][0]["result_source"]["sha256"], "source-hash")

    def test_unplayed_match_is_pending_and_metrics_are_missing(self):
        self.save("one.json", forecast())
        row = {**fixture(), "ft_home": "", "ft_away": "", "prediction_eligible": "0"}
        report = self.evaluate([row], BEFORE)
        self.assertEqual(report["summary"]["counts"]["pending"], 1)
        self.assertTrue(all(value is None for value in report["summary"]["metrics"].values()))
        self.assertEqual(report["groups"][0]["horizon"], "48h_plus")

    def test_started_but_unscored_fixture_waits_for_final_result(self):
        self.save("one.json", forecast())
        report = self.evaluate([{**fixture(), "ft_home": "", "ft_away": ""}])
        self.assertEqual(report["records"][0]["reason"], "Awaiting an audited final result")

    def test_postponement_is_separate_from_missing_result(self):
        self.save("one.json", forecast())
        report = self.evaluate([{**fixture(), "ft_home": "", "ft_away": "", "quality_flag": "postponed"}])
        self.assertEqual(report["summary"]["counts"]["postponed"], 1)
        self.assertEqual(report["summary"]["counts"]["pending"], 0)

    def test_cancelled_extra_time_and_awarded_results_are_excluded(self):
        self.save("one.json", forecast())
        for row in ({**fixture(), "quality_flag": "cancelled"},
                    {**fixture(), "score_basis": "after_extra_time"},
                    {**fixture(), "prediction_eligible": "0", "quality_flag": "awarded"}):
            report = self.evaluate([row])
            self.assertEqual(report["summary"]["counts"]["excluded"], 1)
            self.assertIsNone(report["summary"]["metrics"]["result_log_loss"])

    def test_invalidation_is_verified_and_applied_before_forecast_validation(self):
        invalid = {**forecast(), "scores": []}
        path = self.save("one.json", invalid)
        self.save("void.json", {"kind": "forecast_invalidation", "forecast_path": path.name,
                               "recorded_at": "2026-09-29T13:00:00+03:00",
                               "forecast_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        report = self.evaluate()
        self.assertEqual(report["summary"]["counts"]["excluded"], 1)
        self.assertEqual(report["summary"]["counts"]["data_error"], 0)

    def test_wrong_invalidation_hash_aborts_without_a_false_report(self):
        self.save("one.json", forecast())
        self.save("void.json", {"kind": "forecast_invalidation", "forecast_path": "one.json", "forecast_sha256": "wrong"})
        with self.assertRaisesRegex(ValueError, "Invalidation"):
            self.evaluate()

    def test_late_invalidation_cannot_remove_a_prediction_after_its_outcome(self):
        path = self.save("one.json", forecast())
        self.save("void.json", {"kind": "forecast_invalidation", "forecast_path": path.name,
            "forecast_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "recorded_at": "2026-10-02T10:00:00+03:00"})
        report = self.evaluate()
        self.assertEqual(report["summary"]["counts"]["scored"], 1)
        self.assertEqual(len(report["archive"]["ignored_invalidation_records"]), 1)

    def test_invalidation_without_time_cannot_silently_hide_a_forecast(self):
        path = self.save("one.json", forecast())
        self.save("void.json", {"kind": "forecast_invalidation", "forecast_path": path.name,
            "forecast_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        with self.assertRaisesRegex(ValueError, "recorded_at"):
            self.evaluate()

    def test_invalidation_after_cutoff_is_not_applied_retroactively(self):
        path = self.save("one.json", forecast())
        self.save("void.json", {"kind": "forecast_invalidation", "forecast_path": path.name,
            "forecast_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "recorded_at": "2026-10-01T12:00:00+03:00"})
        row = {**fixture(), "ft_home": "", "ft_away": ""}
        report = self.evaluate([row], BEFORE)
        self.assertEqual(report["summary"]["counts"]["pending"], 1)
        self.assertEqual(report["archive"]["ignored_invalidation_records"][0]["reason"], "After evaluation cutoff")

    def test_duplicate_policy_does_not_choose_the_better_posthoc_prediction(self):
        self.save("first.json", forecast())
        later = {**forecast(), "generated_at": "2026-09-29T13:00:00+03:00", "model_sha256": "b" * 64,
                 "scores": [[0, 0, 0.9], [1, 0, 0.05], [0, 1, 0.05]],
                 "probabilities": {"home_win": 0.05, "draw": 0.9, "away_win": 0.05}, "btts": 0}
        self.save("later.json", later)
        report = self.evaluate()
        self.assertEqual(report["summary"]["counts"]["scored"], 1)
        self.assertEqual(report["summary"]["counts"]["excluded"], 1)
        self.assertAlmostEqual(report["summary"]["metrics"]["result_log_loss"], -math.log(0.5))
        self.assertEqual(len(report["groups"]), 1)

    def test_different_lead_time_buckets_are_kept_separate(self):
        self.save("early.json", forecast())
        self.save("late.json", {**forecast(), "generated_at": "2026-10-01T18:00:00+03:00", "latest_result": "2026-09-30"})
        report = self.evaluate()
        self.assertEqual(report["summary"]["counts"]["scored"], 2)
        self.assertEqual({group["horizon"] for group in report["groups"]}, {"48h_plus", "under_6h"})

    def test_legacy_names_are_exact_not_fuzzy_and_ambiguous_matches_are_rejected(self):
        value = forecast()
        value.pop("fixture")
        self.save("legacy.json", value)
        report = self.evaluate()
        self.assertIn("legacy_exact", report["records"][0]["identity_basis"])
        report = self.evaluate([{**fixture(), "home": "Home II"}])
        self.assertEqual(report["summary"]["counts"]["data_error"], 1)
        report = self.evaluate([fixture(), copy.deepcopy(fixture())])
        self.assertIn("Ambiguous", report["records"][0]["reason"])

    def test_legacy_rescheduled_within_week_is_excluded_and_wrong_team_is_error(self):
        value = {**forecast(), "league": "Ligue 1"}
        value.pop("fixture")
        self.save("legacy_rescheduled.json", value)
        rescheduled_row = {**fixture(), "competition": "Ligue 1", "date": "2026-10-02", "score_basis": "league_regular_time"}
        rescheduled_row.pop("tff_match_id")
        report = self.evaluate([rescheduled_row])
        self.assertEqual(report["summary"]["counts"]["excluded"], 1)
        self.assertEqual(report["summary"]["counts"]["data_error"], 0)
        self.assertIn("Rescheduled", report["records"][0]["reason"])
        wrong_team_row = {**rescheduled_row, "home": "Home II"}
        report = self.evaluate([wrong_team_row])
        self.assertEqual(report["summary"]["counts"]["data_error"], 1)

    def test_stable_ids_support_renames_but_never_swapped_teams(self):
        self.save("one.json", forecast())
        report = self.evaluate([{**fixture(), "home": "New Home Name"}])
        self.assertEqual(report["summary"]["counts"]["scored"], 1)
        report = self.evaluate([{**fixture(), "home_id": "20", "away_id": "10"}])
        self.assertEqual(report["summary"]["counts"]["data_error"], 1)

    def test_rescheduled_date_is_excluded_and_advanced_kickoff_cannot_create_a_prematch_record(self):
        self.save("one.json", forecast())
        report = self.evaluate([{**fixture(), "date": "2026-10-03"}])
        self.assertEqual(report["summary"]["counts"]["excluded"], 1)
        report = self.evaluate([{**fixture(), "time": "10:00"}])
        self.assertEqual(report["summary"]["counts"]["scored"], 1)  # Still recorded two days before kickoff.
        value = forecast()
        value["generated_at"], value["latest_result"] = "2026-10-01T12:00:00+03:00", "2026-09-30"
        self.save("one.json", value)
        report = self.evaluate([{**fixture(), "time": "10:00"}])
        self.assertEqual(report["summary"]["counts"]["excluded"], 1)

    def test_malformed_score_distribution_and_inconsistent_markets_are_errors(self):
        for update in ({"scores": [[0, 0, 0.5]]}, {"scores": [[0, 0, 0.5], [0, 0, 0.5]]},
                       {"scores": [[0, 0, math.nan]]}, {"probabilities": {"home_win": 1, "draw": 0, "away_win": 0}},
                       {"over_2_5": 0.5}):
            self.save("one.json", {**forecast(), **update})
            report = self.evaluate()
            self.assertEqual(report["summary"]["counts"]["data_error"], 1)

    def test_after_kickoff_forecast_and_future_training_data_are_not_scored(self):
        for update in ({"generated_at": "2026-10-01T20:00:00+03:00"},
                       {"generated_at": "2026-09-29T12:00:00"}, {"latest_result": "2026-10-01"}):
            self.save("one.json", {**forecast(), **update})
            self.assertEqual(self.evaluate()["summary"]["counts"]["data_error"], 1)

    def test_future_scores_and_half_filled_scores_are_errors(self):
        self.save("one.json", forecast())
        self.assertEqual(self.evaluate(as_of=BEFORE)["summary"]["counts"]["data_error"], 1)
        self.assertEqual(self.evaluate([{**fixture(), "ft_away": ""}])["summary"]["counts"]["data_error"], 1)

    def test_evaluation_cutoff_excludes_forecasts_not_yet_created(self):
        self.save("one.json", forecast())
        report = self.evaluate(as_of=datetime.fromisoformat("2026-09-28T12:00:00+03:00"))
        self.assertEqual(report["summary"]["counts"]["excluded"], 1)
        self.assertEqual(report["summary"]["counts"]["scored"], 0)

    def test_result_audit_hash_is_checked(self):
        folder = self.root / "data/tff_superlig"
        folder.mkdir(parents=True)
        source = folder / "matches_verified.csv"
        row = fixture()
        with source.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        audit = folder / "quality_report.json"
        audit.write_text(json.dumps({"verified_csv_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}), encoding="utf-8")
        self.assertEqual(len(evaluation.AuditedResults(self.root).load("Süper Lig")[0]), 1)
        source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "differs from its audit"):
            evaluation.AuditedResults(self.root).load("Süper Lig")

    def test_reports_are_repeatable_without_mutating_archive(self):
        path = self.save("one.json", forecast())
        before = path.read_bytes()
        first, second = self.evaluate(), self.evaluate()
        self.assertEqual(first["summary"], second["summary"])
        self.assertEqual(first["groups"], second["groups"])
        output = self.root / "report"
        evaluation.write_report(second, output)
        saved = json.loads((output / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["evaluation_id"], second["evaluation_id"])
        with (output / "records.csv").open(encoding="utf-8", newline="") as file:
            self.assertEqual(next(csv.DictReader(file))["evaluation_id"], second["evaluation_id"])
        self.assertEqual(path.read_bytes(), before)

    def test_empty_archive_and_out_of_support_score_are_explicit(self):
        self.assertTrue(all(value is None for value in self.evaluate()["summary"]["metrics"].values()))
        self.save("one.json", forecast())
        report = self.evaluate([{**fixture(), "ft_home": "9", "ft_away": "8"}])
        result = report["records"][0]["metrics"]
        self.assertTrue(result["score_outside_support"])
        self.assertAlmostEqual(result["score_log_loss"], -math.log(1e-12))


if __name__ == "__main__":
    unittest.main()
