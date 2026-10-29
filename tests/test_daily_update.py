"""Exercise update transactions and failures without touching live data or the network."""

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

WORKSPACE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE / "scripts"))

import daily_update as update
from update_guard import generation_token, verify_generation


class DailyUpdateTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=WORKSPACE)
        self.base = Path(self.temporary.name).resolve()
        self.assertTrue(self.base.is_relative_to(WORKSPACE))
        self.root = self.base / "live"
        self.stage = self.base / "stage"
        self.job = self.base / "job"
        self.root.mkdir()

    def tearDown(self):
        self.temporary.cleanup()

    def save(self, root, relative, value):
        path = update.bounded(root, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        return path

    def table(self, group, records):
        path = update.source_path(self.root, group)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)

    def row(self, **changes):
        return {"competition": "Serie A", "season": "2026-27", "date": "2026-10-01",
                "home": "Home", "away": "Away", "ft_home": "", "ft_away": "", "round": "3",
                "quality_flag": "", **changes}

    def bundle(self):
        baseline = {}
        for name in ("data/matches_curated.csv", "data/model/goal_model.json"):
            path = self.save(self.root, name, "old:" + name)
            baseline[name] = update.digest(path)
            self.save(self.stage, name, "new:" + name)
        self.save(self.stage, "data/model/backtest_predictions.csv", "new backtest")
        self.save(self.stage, "data/model/tff_1lig_model.json", "unrelated")
        return baseline

    def component(self):
        self.save(self.stage, "data/input.csv", "source one")
        self.save(self.stage, "scripts/build.py", "builder one")
        self.save(self.stage, "data/model/example.json", '{"active_in_score_forecast": false}')
        return {"name": "example", "command": ["scripts/build.py"], "inputs": ["data/input.csv"],
                "code": ["build.py"], "outputs": ["data/model/example.json"]}

    def test_paths_cannot_escape_transaction_directories(self):
        for name in ("..", "../outside", str(self.base / "elsewhere"), "."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                update.bounded(self.root, name)

    def test_publish_changes_only_owned_outputs_and_changes_generation(self):
        baseline = self.bundle()
        before = generation_token(self.root)
        self.assertEqual(update.publish(self.root, self.stage, self.job, "europe", baseline), 3)
        self.assertEqual((self.root / "data/model/goal_model.json").read_text(), "new:data/model/goal_model.json")
        self.assertFalse((self.root / "data/model/tff_1lig_model.json").exists())
        self.assertFalse((self.root / "reports/daily_update/publishing.json").exists())
        self.assertEqual(update.read_json(self.job / "transaction.json")["status"], "committed")
        with self.assertRaisesRegex(ValueError, "generation changed"):
            verify_generation(self.root, before)

    def test_publication_failure_restores_old_files_and_removes_new_outputs(self):
        baseline = self.bundle()
        original_write = update.atomic_bytes
        failed = False

        def interrupted(path, data):
            nonlocal failed
            if path == self.root / "data/model/goal_model.json" and not failed:
                failed = True
                with self.assertRaisesRegex(ValueError, "being published"):
                    generation_token(self.root)
                raise OSError("simulated interrupted write")
            return original_write(path, data)

        with patch.object(update, "atomic_bytes", side_effect=interrupted), self.assertRaises(OSError):
            update.publish(self.root, self.stage, self.job, "europe", baseline)
        for relative, expected in baseline.items():
            self.assertEqual(update.digest(self.root / relative), expected)
        self.assertFalse((self.root / "data/model/backtest_predictions.csv").exists())
        self.assertEqual(update.read_json(self.job / "transaction.json")["status"], "rolled_back")
        self.assertEqual(generation_token(self.root), "unmanaged")

    def test_concurrent_input_edit_prevents_publication(self):
        baseline = self.bundle()
        self.save(self.root, "data/matches_curated.csv", "external edit")
        with self.assertRaisesRegex(ValueError, "Input changed"):
            update.publish(self.root, self.stage, self.job, "europe", baseline)
        self.assertEqual((self.root / "data/model/goal_model.json").read_text(), "old:data/model/goal_model.json")

    def interrupted(self):
        self.bundle()
        relative = "data/model/goal_model.json"
        backup = self.save(self.job / "backup", relative, "original model")
        target = self.save(self.root, relative, "partially published model")
        entry = {"path": relative, "old_sha256": update.digest(backup), "new_sha256": update.digest(target)}
        update.write_json(self.job / "transaction.json", {"status": "publishing", "files": [entry]})
        update.write_json(self.root / "reports/daily_update/publishing.json", {"job": str(self.job.resolve())})
        return relative

    def test_interrupted_publication_recovers_on_resume(self):
        relative = self.interrupted()
        update.recover_transaction(self.root, self.job)
        self.assertEqual((self.root / relative).read_text(), "original model")
        self.assertEqual(update.read_json(self.job / "transaction.json")["status"], "rolled_back")
        self.assertEqual(generation_token(self.root), "unmanaged")

    def test_recovery_refuses_to_overwrite_an_external_edit(self):
        relative = self.interrupted()
        self.save(self.root, relative, "external change")
        with self.assertRaisesRegex(ValueError, "Concurrent edit"):
            update.recover_transaction(self.root, self.job)
        self.assertEqual((self.root / relative).read_text(), "external change")
        with self.assertRaises(ValueError):
            generation_token(self.root)

    def test_corrupted_backup_is_rejected_before_recovery_writes(self):
        relative = self.interrupted()
        self.save(self.job / "backup", relative, "broken backup")
        with self.assertRaisesRegex(ValueError, "Backup hash"):
            update.recover_transaction(self.root, self.job)
        self.assertEqual((self.root / relative).read_text(), "partially published model")

    def test_committed_resume_keeps_published_files_and_does_not_rebuild(self):
        baseline = self.bundle()
        update.publish(self.root, self.stage, self.job, "europe", baseline)
        update.write_json(self.job / "job.json", {"through": "2026-10-27", "offline": True,
                          "components": {}, "rebuilt": ["goals"], "refresh": {"checked": 0}})
        # Crash after commit but before marker cleanup.
        update.write_json(self.root / "reports/daily_update/publishing.json", {"job": str(self.job.resolve())})
        with patch.object(update, "verify_bundle", return_value={"source_sha256": "verified"}), \
                patch.object(update, "seed_workspace") as seed, patch.object(update, "execute") as execute:
            result = update.update_group(self.root, "europe", date(2026, 10, 27), True, False, self.job, {})
        self.assertEqual(result["status"], "updated")
        self.assertEqual(result["published_files"], 3)
        seed.assert_not_called()
        execute.assert_not_called()
        generation_token(self.root)

    def test_fingerprints_detect_input_code_and_output_changes(self):
        spec = self.component()
        stamp = {"fingerprint": update.fingerprint(self.stage, spec),
                 "outputs": {name: update.digest(self.stage / name) for name in spec["outputs"]}}
        self.assertTrue(update.current_stamp(self.stage, spec, stamp))
        for name in ("data/input.csv", "scripts/build.py", "data/model/example.json"):
            with self.subTest(name=name):
                path = self.stage / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                self.assertFalse(update.current_stamp(self.stage, spec, stamp))
                path.write_bytes(original)

    def test_refresh_never_promotes_inactive_research_and_unchanged_builder_is_skipped(self):
        spec = self.component()
        state = {"components": {}}

        def builder(*args):
            self.save(self.stage, spec["outputs"][0], '{"active_in_score_forecast": true}')

        with patch.object(update, "execute", side_effect=builder) as execute:
            self.assertTrue(update.component_update(self.stage, spec, {}, self.job, state, False))
            self.assertFalse(update.component_update(self.stage, spec, {}, self.job, state, False))
        self.assertEqual(execute.call_count, 1)
        result = update.read_json(self.stage / spec["outputs"][0])
        self.assertIs(result["active_in_score_forecast"], False)
        self.assertIs(result["activation_withheld_by_daily_update"], True)

    def test_missing_results_preserves_zero_scores_and_detects_partial_scores(self):
        records = [self.row(), self.row(ft_home="0", ft_away="0"), self.row(ft_home="1"),
                   self.row(quality_flag="postponed"), self.row(date="2026-10-03"), self.row(season="2025-26")]
        self.table("europe", records)
        self.assertEqual(len(update.missing_results(self.root, "europe", date(2026, 10, 2))), 2)

    def test_europe_network_failure_does_not_drop_other_accepted_results(self):
        self.table("europe", [self.row(), self.row(home="Other")])
        answer = {**self.row(home="Other"), "status": "accepted"}
        with patch("fetch_thesportsdb_scores.fetch", side_effect=[OSError("unavailable"), answer]) as fetch, \
                patch.object(update.time, "sleep"), patch.object(update, "execute") as execute:
            result = update.refresh_europe(self.root, date(2026, 10, 2), False, self.job, {})
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(result["new_results"], 1)
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(update.read_json(self.root / "data/validation/thesportsdb/rolling_results.json")["results"], [answer])
        execute.assert_called_once()

    def test_offline_refresh_uses_cached_accepted_results_without_network(self):
        self.table("europe", [self.row(), self.row(home="Other")])
        update.write_json(self.root / "data/validation/thesportsdb/rolling_results.json",
                          {"results": [{**self.row(), "status": "accepted"}]})
        with patch("fetch_thesportsdb_scores.fetch") as fetch, patch.object(update, "execute") as execute:
            result = update.refresh_europe(self.root, date(2026, 10, 2), True, self.job, {})
        fetch.assert_not_called()
        execute.assert_called_once()
        self.assertEqual(result["new_results"], 0)

    def test_tff_only_refreshes_due_rounds_and_then_audits(self):
        self.table("tff_1lig", [self.row(competition="Türkiye 1. Lig", round="7"),
                   self.row(competition="Türkiye 1. Lig", round="2", quality_flag="postponed"),
                   self.row(competition="Türkiye 1. Lig", round="8", date="2026-10-04")])
        with patch.object(update, "execute") as execute:
            result = update.refresh_tff(self.root, "tff_1lig", date(2026, 10, 2), False, self.job)
        self.assertEqual(result["rounds_to_check"], [7])
        self.assertEqual(execute.call_count, 2)
        self.assertEqual(execute.call_args_list[0].args[1][-2:], ["--refresh-round", "7"])
        self.assertEqual(execute.call_args_list[1].args[1], ["scripts/audit_tff_1lig.py"])
        with patch.object(update, "execute") as execute:
            update.refresh_tff(self.root, "tff_1lig", date(2026, 10, 2), True, self.job)
        execute.assert_not_called()

    def test_group_failure_still_processes_other_groups_and_settlement(self):
        def group_result(root, group, *args):
            if group == "europe":
                raise OSError("source unavailable")
            return {"status": "unchanged", "components": {}}

        with patch.object(update, "ROOT", self.root), patch.object(sys, "argv", ["daily_update.py", "--through", "2026-01-01"]), \
                patch.object(update, "update_group", side_effect=group_result) as groups, \
                patch.object(update, "league_status", side_effect=lambda root, group, result, through: [{"league": group, **result}]), \
                patch.object(update, "update_markets", return_value={"status": "unchanged", "stamp": {}}), \
                patch.object(update, "evaluate", return_value={"summary": {"counts": {"data_error": 0}}}) as settle, \
                patch.object(update, "write_settlement"), contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit) as raised:
            update.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertEqual(groups.call_count, 3)
        settle.assert_called_once()
        report = update.read_json(self.root / "reports/daily_update/report.json")
        self.assertEqual(report["groups"]["europe"]["status"], "failed")
        self.assertEqual(report["settlement"]["status"], "completed")
        self.assertFalse((self.root / "reports/daily_update/update.lock").exists())

    def test_unreadable_state_does_not_leave_an_unresumable_lock(self):
        self.save(self.root, "reports/daily_update/state.json", "broken json")
        with patch.object(update, "ROOT", self.root), patch.object(sys, "argv", ["daily_update.py", "--through", "2026-01-01"]), \
                self.assertRaises(json.JSONDecodeError):
            update.main()
        self.assertFalse((self.root / "reports/daily_update/update.lock").exists())
        self.assertEqual(len(list((self.root / "reports/daily_update/runs").glob("*/run.json"))), 1)

    def test_process_liveness_queries_do_not_interrupt_the_process(self):
        self.assertTrue(update.process_alive(os.getpid()))
        with self.assertRaises(ValueError):
            update.process_alive(0)

    def test_generation_guard_detects_an_active_publication(self):
        token = generation_token(self.root)
        update.write_json(self.root / "reports/daily_update/publishing.json", {"job": "test"})
        with self.assertRaisesRegex(ValueError, "being published"):
            verify_generation(self.root, token)


if __name__ == "__main__":
    unittest.main()
