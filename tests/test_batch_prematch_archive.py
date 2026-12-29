"""Unit tests for batch pre-match archiving."""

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
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from batch_prematch_archive import (
    get_existing_archive_keys,
    is_already_archived,
    load_fixtures,
)
import batch_prematch_archive as batch


class BatchPrematchArchiveTest(unittest.TestCase):
    def snapshot(self):
        now = datetime.now(ZoneInfo("Europe/Istanbul"))
        day = now.date() + timedelta(days=1)
        fixture = {"competition": "Süper Lig", "date": str(day), "home": "Home", "away": "Away", "tff_match_id": "123"}
        return {"kind": "prospective_research_forecast", "model": "test_model", "model_sha256": "test",
                "league": fixture["competition"], **{key: fixture[key] for key in ("date", "home", "away")},
                "fixture": fixture, "generated_at": (now - timedelta(minutes=1)).isoformat(),
                "scores": [[0, 0, 0.3], [1, 0, 0.4], [0, 1, 0.3]],
                "probabilities": {"home_win": 0.4, "draw": 0.3, "away_win": 0.3}}

    def test_invalidated_and_invalid_records_do_not_block_replacement(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            snapshot = self.snapshot()
            original = root / "original.json"
            original.write_text(json.dumps(snapshot))
            self.assertTrue(get_existing_archive_keys(root))
            (root / "invalidation.json").write_text(json.dumps({"kind": "forecast_invalidation",
                "forecast_path": original.name, "forecast_sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
                "recorded_at": datetime.now(ZoneInfo("Europe/Istanbul")).isoformat()}))
            (root / "invalid.json").write_text(json.dumps({**snapshot, "scores": []}))
            self.assertFalse(get_existing_archive_keys(root))

    def test_rescheduled_tff_fixture_is_not_an_existing_forecast(self):
        snapshot = self.snapshot()
        fix = snapshot["fixture"]
        keys = batch.archive_keys(fix, snapshot["model"])
        self.assertFalse(is_already_archived({**fix, "date": "2099-01-01"}, snapshot["model"], keys))

    def test_batch_repeated_run_does_not_add_records(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            snapshot = self.snapshot()
            fixture = snapshot["fixture"]
            day = date.fromisoformat(fixture["date"])

            def save(*args):
                path = root / "forecast.json"
                path.write_text(json.dumps(snapshot))
                return path

            with patch.object(batch, "ROOT", root), patch.object(batch, "load_fixtures", return_value=[fixture]), \
                 patch.object(batch, "run_baseline", return_value={"model": "test_model", "corners": {}}), \
                 patch.object(batch, "archive_forecast", side_effect=save) as archive:
                first = batch.batch_archive(day, day, include_research=False, archive_dir=root)
                second = batch.batch_archive(day, day, include_research=False, archive_dir=root)
            self.assertEqual(first["archived_baseline"], 1)
            self.assertEqual(second["archived_baseline"], 0)
            self.assertEqual(second["already_archived_count"], 1)
            self.assertEqual(archive.call_count, 1)

    def test_dry_run_plans_without_writes_and_exposes_research_errors(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            fixture = self.snapshot()["fixture"]
            day = date.fromisoformat(fixture["date"])
            with patch.object(batch, "ROOT", root), patch.object(batch, "load_fixtures", return_value=[fixture, fixture]), \
                 patch.object(batch, "run_baseline", return_value={"model": "test_model", "corners": {}}), \
                 patch.object(batch, "run_adaptive", return_value={"status": "unavailable", "reason": "stale source"}), \
                 patch.object(batch, "run_joint", side_effect=ValueError("broken model")), \
                 patch.object(batch, "archive_forecast") as archive:
                result = batch.batch_archive(day, day, dry_run=True, archive_dir=root / "archive")
            archive.assert_not_called()
            self.assertEqual(result["planned_baseline"], 1)
            self.assertEqual(result["archived_baseline"], 0)
            self.assertEqual(result["research_errors_count"], 2)
            self.assertEqual(len(result["research_outcomes"]), 6)
            self.assertEqual(result["planned_ensemble"], 0)
            self.assertFalse((root / "archive").exists())
            result["research_errors_count"] = 0
            with patch.object(sys, "argv", ["batch_prematch_archive.py", "--dry-run"]), \
                 patch.object(batch, "batch_archive", return_value=result), \
                 patch.object(batch, "write_reports") as report, redirect_stdout(io.StringIO()):
                batch.main()
            report.assert_not_called()

    def test_archive_failure_is_counted_and_reported(self):
        fixture = self.snapshot()["fixture"]
        day = date.fromisoformat(fixture["date"])
        with patch.object(batch, "load_fixtures", return_value=[fixture]), \
             patch.object(batch, "get_existing_archive_keys", return_value=set()), \
             patch.object(batch, "run_baseline", return_value={"model": "test_model", "corners": {}}), \
             patch.object(batch, "archive_forecast", side_effect=ValueError("kickoff passed")):
            result = batch.batch_archive(day, day, include_research=False)
        self.assertEqual(result["skipped_fixtures_count"], 1)
        self.assertEqual(result["by_league"]["Süper Lig"]["skipped"], 1)
        self.assertIn("kickoff passed", result["skipped_fixtures"][0]["reason"])

    def test_load_fixtures_filters_by_date_and_league(self):
        rows = [dict(competition="Süper Lig", season="2026-27", date="2026-11-07",
                     home="Home", away="Away", ft_home="", ft_away="")]
        rows.extend([{**rows[0], **change} for change in (
            {"competition": "Premier League"}, {"season": "2025-26"},
            {"date": "2026-11-05"}, {"date": "2026-11-09"},
            {"ft_home": "0", "ft_away": "0"})])
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "fixtures.csv"
            with source.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with patch.object(batch, "SOURCES", (source,)):
                fixtures = load_fixtures(date(2026, 11, 6), date(2026, 11, 8), league_filter="Süper Lig")
        self.assertEqual(fixtures, rows[:1])
        for f in fixtures:
            self.assertEqual(f["competition"], "Süper Lig")
            self.assertTrue(date(2026, 11, 6) <= date.fromisoformat(f["date"]) <= date(2026, 11, 8))

    def test_is_already_archived_by_tff_and_names(self):
        existing = {
            ("tff", "Süper Lig", "2026-10-30", "317870", "test_model"),
            ("names", "Süper Lig", "2026-10-30", "Team A", "Team B", "test_model"),
        }
        # Matches by TFF ID
        self.assertTrue(is_already_archived({"tff_match_id": "317870", "competition": "Süper Lig", "date": "2026-10-30", "home": "X", "away": "Y"}, "test_model", existing))
        # Matches by names
        self.assertTrue(is_already_archived({"competition": "Süper Lig", "date": "2026-10-30", "home": "Team A", "away": "Team B"}, "test_model", existing))
        # Not matches
        self.assertFalse(is_already_archived({"competition": "Süper Lig", "date": "2026-10-30", "home": "Team C", "away": "Team D"}, "test_model", existing))
        self.assertFalse(is_already_archived({"tff_match_id": "999999", "competition": "Süper Lig", "date": "2026-10-30", "home": "Team C", "away": "Team D"}, "test_model", existing))

    def test_batch_archives_ensemble_when_research_models_ready(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            fixture = self.snapshot()["fixture"]
            day = date.fromisoformat(fixture["date"])
            ad_cand = {"status": "ready", "model": "ad_model", "raw_scores": [[1, 0, 0.5], [0, 1, 0.5]]}
            jt_cand = {"status": "ready", "model": "jt_model", "raw_scores": [[1, 0, 0.4], [0, 1, 0.6]]}
            ens_cand = {"status": "ready", "model": "blended_ensemble_score_mixture_joint_v1", "raw_scores": [[1, 0, 0.45], [0, 1, 0.55]]}

            with patch.object(batch, "ROOT", root), patch.object(batch, "load_fixtures", return_value=[fixture]), \
                 patch.object(batch, "run_baseline", return_value={"model": "base_model", "corners": {}}), \
                 patch.object(batch, "run_adaptive", return_value=ad_cand), \
                 patch.object(batch, "run_joint", return_value=jt_cand), \
                 patch.object(batch, "run_ensemble", return_value=ens_cand), \
                 patch.object(batch, "archive_forecast", return_value=root / "fc.json"):
                result = batch.batch_archive(day, day, archive_dir=root / "archive")
            self.assertEqual(result["archived_baseline"], 1)
            self.assertEqual(result["archived_adaptive"], 1)
            self.assertEqual(result["archived_joint"], 1)
            self.assertEqual(result["archived_ensemble"], 1)
            self.assertEqual(result["research_errors_count"], 0)

    def test_load_fixtures_excludes_postponed_and_supports_root_override(self):
        rows = [
            dict(competition="Süper Lig", season="2026-27", date="2026-12-30", home="A", away="B", ft_home="", ft_away="", quality_flag=""),
            dict(competition="Süper Lig", season="2026-27", date="2026-12-30", home="C", away="D", ft_home="", ft_away="", quality_flag="postponed"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for rel in ("data/matches_curated.csv", "data/tff_superlig/matches_verified.csv", "data/tff_1lig/matches_verified.csv"):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                    writer.writeheader()
                    if rel == "data/tff_superlig/matches_verified.csv":
                        writer.writerows(rows)
            found = load_fixtures(date(2026, 12, 29), date(2027, 1, 1), root=root)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["home"], "A")

    def test_cli_defaults_to_rolling_window_from_today(self):
        today = datetime.now(ZoneInfo("Europe/Istanbul")).date()
        summary = {
            "generated_at": datetime.now(ZoneInfo("Europe/Istanbul")).isoformat(),
            "dry_run": True, "date_range": {"start": str(today), "end": str(today + timedelta(days=3))},
            "total_fixtures_scanned": 0, "archived_baseline": 0, "archived_adaptive": 0, "archived_joint": 0, "archived_ensemble": 0,
            "planned_baseline": 0, "planned_adaptive": 0, "planned_joint": 0, "planned_ensemble": 0,
            "already_archived_count": 0, "skipped_fixtures_count": 0, "research_errors_count": 0,
            "by_league": {}, "archived_records": [], "skipped_fixtures": [], "research_outcomes": [],
        }
        with patch.object(sys, "argv", ["batch_prematch_archive.py", "--dry-run"]), \
                patch.object(batch, "batch_archive", return_value=summary) as mocked, \
                redirect_stdout(io.StringIO()):
            batch.main()
        self.assertEqual(mocked.call_args.kwargs["start_date"], today)
        self.assertEqual(mocked.call_args.kwargs["end_date"], today + timedelta(days=3))


if __name__ == "__main__":
    unittest.main()

