"""Regression checks for source-backed daily automation; no network or real reports."""
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import daily_match_autopilot as app

class DailyMatchAutopilotTest(unittest.TestCase):
    def test_missing_fixture_source_has_no_synthetic_fallback(self):
        with patch("batch_prematch_archive.load_fixtures", side_effect=ValueError("missing source")):
            with self.assertRaisesRegex(ValueError, "missing source"):
                app.get_daily_fixtures("2026-11-04")

    def test_past_prematch_rejected_before_archiving(self):
        with patch("batch_prematch_archive.batch_archive") as batch:
            with self.assertRaisesRegex(ValueError, "Past dates"):
                app.run_prematch_pipeline("2000-01-01")
            batch.assert_not_called()

    def test_blocked_forecasts_remain_explicit(self):
        summary = {"archived_baseline": 0, "already_archived_count": 0,
                   "skipped_fixtures_count": 1, "skipped_fixtures": [{"home": "A", "away": "B", "reason": "stale source"}]}
        with tempfile.TemporaryDirectory() as td, patch.object(app, "ROOT", Path(td)), patch("batch_prematch_archive.batch_archive", return_value=summary) as batch:
            day = datetime.now(app.ISTANBUL).date().isoformat()
            with self.assertRaisesRegex(ValueError, "blocked"):
                app.run_prematch_pipeline(day)
            self.assertFalse(batch.call_args.kwargs["include_research"])
            report = json.loads((Path(td) / "reports/autopilot" / day / "prematch/report.json").read_text())
            self.assertEqual(report["skipped_fixtures_count"], 1)

    def test_postmatch_filters_date_without_inventing_results(self):
        records = [{"file": str(i), "date": day, "status": "pending", "reason": "Awaiting an audited final result"}
                   for i, day in enumerate(("2026-11-04", "2026-11-05"))]
        fake = {"records": records, "limitations": [], "groups": [], "summary": {"forecasts": 999}}
        with tempfile.TemporaryDirectory() as td, patch.object(app, "ROOT", Path(td)), patch.object(app, "evaluate", return_value=fake), patch.object(app, "write_report") as writer:
            app.run_postmatch_pipeline("2026-11-04")
            report = writer.call_args.args[0]
            self.assertEqual(report["summary"]["forecasts"], 1)
            self.assertEqual(report["summary"]["counts"]["scored"], 0)
            self.assertTrue(all(v is None for v in report["summary"]["metrics"].values()))
            self.assertEqual(report["records"][0]["date"], "2026-11-04")

    def test_empty_archive_has_no_success_claim(self):
        with tempfile.TemporaryDirectory() as td, patch.object(app, "ROOT", Path(td)):
            (Path(td) / "data/prematch_forecasts").mkdir(parents=True)
            output = app.run_postmatch_pipeline("2026-11-04")
            report = json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["forecasts"], 0)
            self.assertIsNone(report["summary"]["metrics"]["accuracy"])

if __name__ == "__main__": unittest.main()
