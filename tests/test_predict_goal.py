"""Consistency checks for views derived from the calibrated score distribution."""

import sys
import unittest
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from predict_goal import (apply_validated_player_forecast, comprehensive_details,
                          is_scheduled_break, prior_fixture_gaps, scorer_candidates)
from fixture_kickoffs import verified_odds_log_kickoff, verified_provider_kickoff
from player_context import player_lineup_scenario
from train_goal_model import calibrated_score_probabilities


class ComprehensivePredictionTest(unittest.TestCase):
    def test_future_intervening_fixtures_are_pending_not_missing_results(self):
        fixtures = [
            {"date": "2026-10-26", "ft_home": "2"},
            {"date": "2026-10-28", "ft_home": ""},
            {"date": "2026-10-30", "ft_home": ""},
            {"date": "2026-10-31", "ft_home": ""},
            {"date": "2026-11-02", "ft_home": ""},
        ]
        self.assertEqual(prior_fixture_gaps(
            fixtures, date(2026, 10, 31), date(2026, 10, 28)), (0, 2, 0))
        self.assertEqual(prior_fixture_gaps(
            fixtures, date(2026, 10, 31), date(2026, 10, 31)), (2, 0, 0))

    def test_overdue_gaps_still_block_and_postponements_stay_separate(self):
        fixtures = [
            {"date": "2026-10-25", "ft_home": ""},
            {"date": "2026-10-26", "ft_home": "", "quality_flag": "postponed"},
            {"date": "2026-10-30", "ft_home": ""},
        ]
        self.assertEqual(prior_fixture_gaps(
            fixtures, date(2026, 10, 31), date(2026, 10, 28)), (1, 1, 1))

    def test_player_adjustment_requires_validated_experiment_and_complete_ids(self):
        entries = ([{"team": "Home", "player": f"H{number}",
                     "player_id": str(number), "status": "confirmed_starter",
                     "source_url": "https://www.tff.org/Default.aspx?pageID=29&macId=1"}
                    for number in range(1, 12)]
                   + [{"team": "Away", "player": f"A{number}",
                       "player_id": str(number + 20), "status": "confirmed_starter",
                       "source_url": "https://www.tff.org/Default.aspx?pageID=29&macId=1"}
                      for number in range(1, 12)])
        news = {"entries": entries, "source_html_sha256": "a" * 64}
        experiment = {
            "active_in_score_forecast": False,
            "selected_on_2025_26_validation": {"weight": 0.5},
            "test_2026_27_baseline": {"matches": 50},
            "test_2026_27_player": {"matches": 50},
            "player_history": {
                "100": {str(number): [12, 4.0, 0.0] for number in range(1, 12)},
                "200": {str(number + 20): [12, 0.0, 0.0] for number in range(1, 12)}},
            "team_reference": {"100": [0.0, 0.0, 1], "200": [0.0, 0.0, 1]}}
        withheld = player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                           1.5, 1.1, 1.0)
        self.assertEqual(withheld["status"], "not_validated")
        self.assertNotIn("probabilities", withheld)
        experiment["active_in_score_forecast"] = True
        calculated = player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                             1.5, 1.1, 1.0)
        self.assertTrue(calculated["apply_to_main_forecast"])
        self.assertGreater(calculated["expected_goals"]["home"], 1.5)
        self.assertGreater(calculated["probabilities"]["home_win"], 0.45)
        news["source_html_sha256"] = None
        self.assertEqual(player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                                1.5, 1.1, 1.0)["status"],
                         "unverified_confirmed_source")
        news["source_html_sha256"] = "a" * 64
        news["entries"][0]["status"] = "expected_starter"
        self.assertEqual(player_lineup_scenario(news, experiment, "Home", "Away", "100", "200",
                                                1.5, 1.1, 1.0)["status"], "invalid_lineup")

    def test_player_adjustment_rebuilds_all_score_markets(self):
        output = {"expected_goals": {"home": 1.4, "away": 1.0},
                  "probabilities": {"home_win": 0.45, "draw": 0.25, "away_win": 0.30},
                  "both_teams_score": 0.50,
                  "comprehensive": {"provenance": {"source": "test"}}}
        metrics = {"test_season": "2025-26", "matches": 50, "log_loss": 1.0,
                   "baseline_log_loss": 1.1, "over_2_5_brier": 0.24,
                   "both_teams_score_brier": 0.25}
        apply_validated_player_forecast(output, 1.7, 1.0, 1.0, metrics)
        self.assertEqual(output["baseline_without_player_context"]["probabilities"]["home_win"], 0.45)
        self.assertAlmostEqual(sum(output["probabilities"].values()), 1.0, delta=0.00015)
        self.assertAlmostEqual(output["both_teams_score"],
                               sum(output["comprehensive"]["result_and_both_teams_score"][result]["yes"]
                                   for result in ("home_win", "draw", "away_win")), delta=0.0002)

    def test_probability_partitions_share_one_distribution(self):
        outcomes, scores = calibrated_score_probabilities(1.8, 1.4, 0.85)
        details = comprehensive_details(scores, {
            "test_season": "2025-26", "matches": 100,
            "log_loss": 1.0, "baseline_log_loss": 1.1,
            "over_2_5_brier": 0.24, "both_teams_score_brier": 0.25})

        for partition in (details["team_goals"]["home"]["exact"],
                          details["team_goals"]["away"]["exact"],
                          details["exact_total_goals"], details["winning_margin"]):
            self.assertAlmostEqual(sum(partition.values()), 1.0, delta=0.0004)

        joint = details["result_and_both_teams_score"]
        for name, probability in zip(("home_win", "draw", "away_win"), outcomes):
            self.assertAlmostEqual(sum(joint[name].values()), probability, delta=0.00015)
        self.assertAlmostEqual(sum(joint[name]["yes"] for name in joint),
                               sum(p for home, away, p in scores if home and away),
                               delta=0.00015)

    def test_scorer_candidates_are_source_bound_and_expire(self):
        current = scorer_candidates("Süper Lig", "GALATASARAY A.Ş.",
                                    "FENERBAHÇE A.Ş.", date(2026, 10, 26))
        self.assertEqual(current["status"], "candidate_ranking")
        self.assertEqual(current["home"][0]["player"], "VICTOR JAMES OSIMHEN")
        self.assertEqual(current["away"][0]["season_goals"], 7)
        self.assertEqual(scorer_candidates("Süper Lig", "GALATASARAY A.Ş.",
                                           "FENERBAHÇE A.Ş.", date(2026, 11, 3))["status"],
                         "unavailable")
        self.assertEqual(scorer_candidates("Bundesliga", "A", "B", date(2026, 10, 26))["status"],
                         "unavailable")

    def test_scheduled_break_allows_calendar_gap_but_blocks_missing_or_far_future(self):
        fixtures = [
            {"date": "2026-12-13", "ft_home": "1", "home": "A", "away": "B"},
            {"date": "2027-01-02", "ft_home": "", "home": "C", "away": "D"},
            {"date": "2027-01-09", "ft_home": "", "home": "E", "away": "F"},
            {"date": "2027-05-22", "ft_home": "", "home": "G", "away": "H"},
        ]
        # Clean winter break return round (20 days after last result) is allowed.
        self.assertTrue(is_scheduled_break(
            fixtures, fixtures[1], date(2026, 12, 13), date(2027, 1, 2), date(2026, 12, 29), 0))
        # Overdue missing prior result still blocks.
        self.assertFalse(is_scheduled_break(
            fixtures, fixtures[1], date(2026, 12, 13), date(2027, 1, 2), date(2026, 12, 29), 1))
        # Far-future round (>14 days after first unplayed) still blocks.
        self.assertFalse(is_scheduled_break(
            fixtures, fixtures[3], date(2026, 12, 13), date(2027, 5, 22), date(2026, 12, 29), 0))

    def test_prior_fixture_gaps_ignores_shifted_target_itself(self):
        shifted = {"date": "2026-12-28", "ft_home": "", "home": "A", "away": "B"}
        other = {"date": "2026-12-27", "ft_home": "", "home": "C", "away": "D"}
        self.assertEqual(prior_fixture_gaps([shifted], date(2026, 12, 30), date(2026, 12, 29), target=shifted), (0, 0, 0))
        self.assertEqual(prior_fixture_gaps([shifted, other], date(2026, 12, 30), date(2026, 12, 29), target=shifted), (1, 0, 0))

    def test_verified_provider_kickoff_and_odds_log_lookup(self):
        import json
        import tempfile
        from datetime import datetime, timedelta, timezone

        now = datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)
        kickoff = now + timedelta(hours=6)
        row = {"competition": "Premier League", "date": "2026-12-29",
               "home": "Everton FC", "away": "Manchester City FC"}
        snap = {
            "league": "Premier League", "home": "Everton", "away": "Manchester City",
            "date": "2026-12-29", "kickoff": kickoff.isoformat(),
            "captured_at": (now - timedelta(minutes=10)).isoformat(),
            "event_id": 98765,
            "source_url": "https://sportsbookv2.iddaa.com/sportsbook/event/98765",
            "source_fixture": {
                "event_id": 98765, "home": "Everton", "away": "Manchester City",
                "league": "Premier League", "date": "2026-12-29", "kickoff": kickoff.isoformat(),
            },
            "markets": {"result": {"1": 4.2, "X": 3.7, "2": 1.5}},
        }
        ev = verified_provider_kickoff(snap, row, now=now)
        self.assertEqual(ev["kickoff_utc"], kickoff.isoformat())
        self.assertEqual(ev["event_id"], "98765")

        # Reject model_derived, stale (>12h), wrong club, and captured-after-kickoff snapshots.
        for bad in (
            {**snap, "provenance": "model_derived"},
            {**snap, "captured_at": (now - timedelta(hours=13)).isoformat()},
            {**snap, "home": "Liverpool", "source_fixture": {**snap["source_fixture"], "home": "Liverpool"}},
            {**snap, "kickoff": (now - timedelta(minutes=1)).isoformat(),
             "captured_at": now.isoformat(),
             "source_fixture": {**snap["source_fixture"], "kickoff": (now - timedelta(minutes=1)).isoformat()}},
        ):
            with self.assertRaises(ValueError):
                verified_provider_kickoff(bad, row, now=now)

        with tempfile.TemporaryDirectory() as folder:
            run_path = Path(folder) / "2026-12-29_095000.json"
            run_path.write_text(json.dumps({
                "started_at": (now - timedelta(minutes=10)).isoformat(),
                "records": [snap],
            }), encoding="utf-8")
            found = verified_odds_log_kickoff(row, now=now, log_dir=Path(folder))
            self.assertIsNotNone(found)
            self.assertEqual(found["event_id"], "98765")
            self.assertIsNone(verified_odds_log_kickoff(row, now=kickoff + timedelta(minutes=1), log_dir=Path(folder)))

    def test_predict_goal_cli_accepts_future_kickoff_evidence_and_rejects_past(self):
        import json
        import subprocess
        import tempfile
        from datetime import datetime, timedelta, timezone

        script = Path(__file__).resolve().parents[1] / "scripts/predict_goal.py"
        now = datetime.now(timezone.utc)
        today_str = str(now.astimezone().date())
        # Use a future fixture from matches_curated.csv (never depends on clock passing a specific match).
        import csv
        curated = Path(__file__).resolve().parents[1] / "data/matches_curated.csv"
        with curated.open(encoding="utf-8", newline="") as handle:
            row = next(r for r in csv.DictReader(handle)
                       if r["competition"] == "Premier League" and r["season"] == "2026-27"
                       and not r["ft_home"] and r["date"] > today_str)
        target_day = date.fromisoformat(row["date"])
        future_ko = datetime(target_day.year, target_day.month, target_day.day, 20, 0, tzinfo=timezone.utc)
        past_ko = now - timedelta(minutes=5)
        with tempfile.TemporaryDirectory() as folder:
            ev_path = Path(folder) / "ev.json"
            snap = {
                "league": row["competition"], "home": row["home"], "away": row["away"],
                "date": row["date"], "kickoff": future_ko.isoformat(),
                "captured_at": (now - timedelta(minutes=2)).isoformat(),
                "event_id": 111222,
                "source_url": "https://sportsbookv2.iddaa.com/sportsbook/event/111222",
                "source_fixture": {
                    "event_id": 111222, "home": row["home"], "away": row["away"],
                    "league": row["competition"], "date": row["date"], "kickoff": future_ko.isoformat(),
                },
                "markets": {"result": {"1": 2.0, "X": 3.4, "2": 3.1}},
            }
            ev_path.write_text(json.dumps(snap), encoding="utf-8")
            ok = subprocess.run(
                [sys.executable, str(script), "--league", row["competition"], "--home", row["home"],
                 "--away", row["away"], "--date", row["date"], "--kickoff-evidence", str(ev_path)],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            payload = json.loads(ok.stdout)
            self.assertEqual(payload["kickoff_verification"]["event_id"], "111222")

            bad_snap = {**snap, "kickoff": past_ko.isoformat(),
                        "captured_at": (now - timedelta(minutes=10)).isoformat(),
                        "source_fixture": {**snap["source_fixture"], "kickoff": past_ko.isoformat()}}
            ev_path.write_text(json.dumps(bad_snap), encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(script), "--league", row["competition"], "--home", row["home"],
                 "--away", row["away"], "--date", row["date"], "--kickoff-evidence", str(ev_path)],
                capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(bad.returncode, 0)

    def test_scorer_candidates_prefers_latest_manifest_and_honors_break_window(self):
        import csv
        import hashlib
        import json
        import tempfile
        from unittest.mock import patch
        import predict_goal as pg

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            rows = [
                {"league": "Süper Lig", "season": "2026-27", "as_of": "2026-12-29",
                 "team": "GALATASARAY A.Ş.", "player": "NEW LEADER", "goals": "14", "source_url": "https://www.tff.org/default.aspx?pageID=821"},
                {"league": "Süper Lig", "season": "2026-27", "as_of": "2026-12-29",
                 "team": "FENERBAHÇE A.Ş.", "player": "AWAY LEADER", "goals": "11", "source_url": "https://www.tff.org/default.aspx?pageID=821"},
            ]
            csv_path = base / "tff_scorer_leaders_latest.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            manifest = base / "tff_scorer_leaders_latest.json"
            manifest.write_text(json.dumps({
                "snapshot_utc": "2026-12-29T10:00:00Z", "season": "2026-27",
                "csv": csv_path.name, "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                "source_urls": {"Süper Lig": "https://www.tff.org/default.aspx?pageID=821"},
            }), encoding="utf-8")
            with patch.object(pg, "LATEST_SCORER_MANIFEST", manifest):
                # Historical date still selects 2026-10-26 snapshot.
                hist = pg.scorer_candidates("Süper Lig", "GALATASARAY A.Ş.", "FENERBAHÇE A.Ş.", date(2026, 10, 26))
                self.assertEqual(hist["home"][0]["player"], "VICTOR JAMES OSIMHEN")
                # Gap >7 days without break is unavailable; with scheduled break it succeeds.
                self.assertEqual(pg.scorer_candidates("Süper Lig", "GALATASARAY A.Ş.", "FENERBAHÇE A.Ş.", date(2027, 1, 15))["status"], "unavailable")
                brk = pg.scorer_candidates("Süper Lig", "GALATASARAY A.Ş.", "FENERBAHÇE A.Ş.", date(2027, 1, 15), on_scheduled_break=True)
                self.assertEqual(brk["status"], "candidate_ranking")
                self.assertEqual(brk["home"][0]["player"], "NEW LEADER")


if __name__ == "__main__":
    unittest.main()
