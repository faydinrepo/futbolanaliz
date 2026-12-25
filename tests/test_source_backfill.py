"""Regression checks for workload chronology safeguards."""

import sys
import unittest
import json
import tempfile
from io import BytesIO
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from uefa_schedule import enrich_tff_schedule
from fetch_football_data_org import has_regular_result
from fetch_thesportsdb_scores import fetch, fetch_moved
from thesportsdb_updates import apply_rolling_updates
from fixture_kickoffs import verified_kickoff


class SourceBackfillTest(unittest.TestCase):
    def test_kickoff_rejects_old_started_or_mismatched_events(self):
        now = datetime(2026, 10, 28, 10, tzinfo=timezone.utc)
        row = {"competition": "Serie A", "season": "2026-27", "date": "2026-10-28",
               "home": "AC Milan", "away": "Bologna FC 1909"}
        item = {**row, "status": "not_final", "strStatus": "NS", "idLeague": "4332",
                "strLeague": "Italian Serie A", "strSeason": "2026-2027",
                "dateEvent": row["date"], "strHomeTeam": "AC Milan", "strAwayTeam": "Bologna",
                "strTimestamp": "2026-10-28T17:30:00", "strTime": "17:30:00",
                "retrieved_utc": now.isoformat(), "idEvent": "2482219", "api_url": "test"}
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            folder = Path(directory)
            path = folder / "kickoffs_2026-10-28.json"
            def save():
                path.write_text(json.dumps({"terms_url": "https://www.thesportsdb.com/docs_terms_of_use.php",
                                            "results": [item]}), encoding="utf-8")
            with patch("fixture_kickoffs.FOLDER", folder):
                save()
                self.assertEqual(verified_kickoff(row, now)["kickoff_utc"], "2026-10-28T17:30:00+00:00")
                self.assertIsNone(verified_kickoff(row, now + timedelta(days=2)))
                item["strStatus"] = "1H"
                save()
                self.assertIsNone(verified_kickoff(row, now))
                item["strStatus"] = "NS"
                item["strAwayTeam"] = "Juventus"
                save()
                with self.assertRaises(ValueError):
                    verified_kickoff(row, now)

    def test_public_api_requires_final_status_and_exact_fixture_identity(self):
        row = {"competition": "Championship", "season": "2026-27", "date": "2026-10-09",
               "home": "West Ham United FC", "away": "Queens Park Rangers FC"}
        event = {"idEvent": "2501347", "idLeague": "4329", "strLeague": "English League Championship",
                 "strSeason": "2026-2027", "dateEvent": "2026-10-09",
                 "strHomeTeam": "West Ham United", "strAwayTeam": "Queens Park Rangers",
                 "intHomeScore": "1", "intAwayScore": "1", "strStatus": "FT"}
        def result(item):
            with patch("fetch_thesportsdb_scores.urllib.request.urlopen",
                       return_value=BytesIO(json.dumps({"event": [item]}).encode())):
                return fetch(row)["status"]
        self.assertEqual(result(event), "accepted")
        self.assertEqual(result({**event, "strStatus": "NS"}), "not_final")
        self.assertEqual(result({**event, "dateEvent": "2026-10-10"}), "identity_mismatch")
        self.assertEqual(result({**event, "strAwayTeam": "Norwich City"}), "identity_mismatch")

    def test_rolling_result_requires_exact_score_and_identity(self):
        row = {"competition": "Championship", "season": "2026-27", "date": "2026-10-09",
               "home": "West Ham United FC", "away": "Queens Park Rangers FC",
               "ft_home": "", "ft_away": "", "score_basis": "", "prediction_eligible": "0",
               "score_origin": "", "score_licence": "", "verification": ""}
        event = {"competition": row["competition"], "season": row["season"], "date": row["date"],
                 "home": row["home"], "away": row["away"], "status": "accepted",
                 "idLeague": "4329", "strLeague": "English League Championship",
                 "strSeason": "2026-2027", "dateEvent": "2026-10-09",
                 "strHomeTeam": "West Ham United", "strAwayTeam": "Queens Park Rangers",
                 "intHomeScore": "1", "intAwayScore": "1", "strStatus": "FT"}
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path = Path(directory) / "rolling.json"
            with patch("thesportsdb_updates.ROLLING", path):
                snapshot = {"terms_url": "https://www.thesportsdb.com/docs_terms_of_use.php",
                            "results": [event]}
                path.write_text(json.dumps(snapshot), encoding="utf-8")
                self.assertEqual(apply_rolling_updates([row])["scores_added"], 1)
                self.assertEqual((row["ft_home"], row["ft_away"]), ("1", "1"))
                event["intAwayScore"] = "2"
                path.write_text(json.dumps(snapshot), encoding="utf-8")
                with self.assertRaises(ValueError):
                    apply_rolling_updates([row])

    def test_undated_lookup_accepts_only_the_same_finished_fixture_within_three_days(self):
        row = {"competition": "Serie A", "season": "2026-27", "date": "2026-12-20",
               "home": "AS Roma", "away": "Juventus FC"}
        event = {"idEvent": "1", "idLeague": "4332", "strLeague": "Italian Serie A", "strSeason": "2026-2027",
                 "dateEvent": "2026-12-19", "strHomeTeam": "Roma", "strAwayTeam": "Juventus",
                 "intHomeScore": "0", "intAwayScore": "3", "strStatus": "FT"}
        def result(*events, through=date(2026, 12, 24)):
            with patch("fetch_thesportsdb_scores.urllib.request.urlopen",
                       return_value=BytesIO(json.dumps({"event": list(events)}).encode())) as opened:
                answer = fetch_moved(row, through)
            self.assertNotIn("&d=", opened.call_args.args[0].full_url)
            return answer
        moved = result(event)
        self.assertEqual((moved["status"], moved["date"], moved["dateEvent"], moved["date_shift_days"]),
                         ("accepted_moved", "2026-12-20", "2026-12-19", -1))
        self.assertEqual(result({**event, "dateEvent": "2026-12-20"})["status"], "accepted")
        self.assertEqual(result({**event, "dateEvent": "2026-12-23"})["status"], "accepted_moved")
        self.assertEqual(result({**event, "dateEvent": "2026-12-24"})["status"], "date_shift_too_large")
        self.assertEqual(result({**event, "dateEvent": "2026-12-22"}, through=date(2026, 12, 21))["status"], "not_final")
        self.assertEqual(result({**event, "strStatus": "NS"})["status"], "not_final")
        # The return fixture, a cup tie and another season are different matches.
        self.assertEqual(result({**event, "strHomeTeam": "Juventus", "strAwayTeam": "Roma"})["status"], "no_event")
        self.assertEqual(result({**event, "idLeague": "4506", "strLeague": "Coppa Italia"})["status"], "no_event")
        self.assertEqual(result({**event, "strSeason": "2025-2026"})["status"], "no_event")
        self.assertEqual(result(event, {**event, "idLeague": "4506", "strLeague": "Coppa Italia"})["status"],
                         "accepted_moved")
        self.assertEqual(result(event, event)["status"], "ambiguous_response")

    def test_moved_result_corrects_the_date_and_keeps_the_original(self):
        def row():
            return {"competition": "Serie A", "season": "2026-27", "date": "2026-12-20", "source_date": "2026-12-20",
                    "home": "AS Roma", "away": "Juventus FC", "ft_home": "", "ft_away": "",
                    "fixture_date_origin": "OpenFootball"}
        event = {"competition": "Serie A", "season": "2026-27", "date": "2026-12-20", "home": "AS Roma",
                 "away": "Juventus FC", "status": "accepted_moved", "idLeague": "4332", "strLeague": "Italian Serie A",
                 "strSeason": "2026-2027", "dateEvent": "2026-12-19", "strHomeTeam": "Roma",
                 "strAwayTeam": "Juventus", "intHomeScore": "0", "intAwayScore": "3", "strStatus": "FT",
                 "retrieved_utc": "2026-12-25T08:00:00+00:00"}
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path = Path(directory) / "rolling.json"
            def apply(item, target):
                path.write_text(json.dumps({"terms_url": "https://www.thesportsdb.com/docs_terms_of_use.php",
                                            "results": [item]}), encoding="utf-8")
                with patch("thesportsdb_updates.ROLLING", path):
                    return apply_rolling_updates([target])
            target = row()
            report = apply(event, target)
            self.assertEqual((report["scores_added"], report["dates_moved"], report["unresolved"]), (1, 1, 0))
            self.assertEqual((target["date"], target["source_date"], target["fixture_date_origin"]),
                             ("2026-12-19", "2026-12-20", "TheSportsDB"))
            self.assertEqual((target["ft_home"], target["ft_away"]), ("0", "3"))
            for change in ({"dateEvent": "2026-12-24"}, {"dateEvent": "2026-12-20"}, {"status": "accepted"},
                           {"strAwayTeam": "Lazio"}, {"retrieved_utc": "2026-12-18T08:00:00+00:00"}):
                with self.assertRaises(ValueError, msg=str(change)):
                    apply({**event, **change}, row())
            ignored = row()
            self.assertEqual(apply({**event, "status": "date_shift_too_large"}, ignored)["scores_added"], 0)
            self.assertEqual((ignored["date"], ignored["ft_home"]), ("2026-12-20", ""))

    def test_only_finished_regular_api_score_is_usable(self):
        base = {"score": {"duration": "REGULAR", "fullTime": {"home": 0, "away": 0}}}
        self.assertFalse(has_regular_result({**base, "status": "SCHEDULED"}))
        self.assertFalse(has_regular_result({**base, "status": "SUSPENDED"}))
        self.assertTrue(has_regular_result({**base, "status": "FINISHED"}))
        self.assertFalse(has_regular_result({"status": "FINISHED", "score": None}))

    def test_cup_workload_and_international_window_stay_descriptive(self):
        result = enrich_tff_schedule("3672", "3604", date(2026, 10, 30),
                                     {"3672": [date(2026, 10, 24)],
                                      "3604": [date(2026, 10, 24)]})
        self.assertEqual(result["cup_status"], "partial_current_season")
        self.assertEqual(result["home"]["last_completed_match"], "2026-10-27")
        self.assertEqual(len(result["home"]["cup_matches_14d"]), 1)
        self.assertFalse(result["international_calendar"]["player_appearances_known"])


if __name__ == "__main__":
    unittest.main()
