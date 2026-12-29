"""Unit tests for log_iddaa_odds.py. No test uses the network."""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import log_iddaa_odds as logger

COMPETITIONS = {"43": {"i": 43, "n": "İngiltere Premier Lig", "si": "1"},
                "99": {"i": 99, "n": "UEFA Şampiyonlar Ligi", "si": "1"}}
MARKETS = [{"st": 1, "o": [{"n": "1", "odd": 1.80}, {"n": "0", "odd": 3.20}, {"n": "2", "odd": 3.60}]}]


def raw_event(kickoff, home="Tottenham ", away="Bournemouth", number=7, competition=43):
    return {"i": number, "hn": home, "an": away, "sid": 1, "ci": competition, "d": int(kickoff.timestamp())}


class LogIddaaOddsTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(logger.ISTANBUL)
        self.kickoff = (self.now + timedelta(hours=24)).replace(minute=0, second=0, microsecond=0)
        self.fixture = {"league": "Premier League", "date": str(self.kickoff.date()),
                        "home": "Tottenham Hotspur FC", "away": "AFC Bournemouth"}

    def collect(self, detail=None, forecast=None, fixtures=None, events=None):
        raw = raw_event(self.kickoff)
        with (mock.patch.object(logger, "fetch_iddaa_competitions", return_value=COMPETITIONS),
              mock.patch.object(logger, "fetch_iddaa_events", return_value=events or [raw]),
              mock.patch.object(logger, "fetch_iddaa_event_detail", return_value=detail or {**raw, "m": MARKETS}),
              mock.patch.object(logger, "load_fixtures", return_value=[self.fixture] if fixtures is None else fixtures),
              mock.patch.object(logger, "model_forecast", return_value=forecast or {"status": "ready"})):
            return logger.collect(48, pause=0)

    def test_short_provider_names_match_full_local_names(self):
        for provider, local in (("Tottenham ", "Tottenham Hotspur FC"), ("West Bromwich", "West Bromwich Albion FC"),
                                ("Inter", "FC Internazionale Milano"), ("PSG", "Paris Saint-Germain FC"),
                                ("Lyon", "Olympique Lyonnais"), ("Karagümrük", "MISIRLICOMTR FATİH KARAGÜMRÜK A.Ş.")):
            self.assertTrue(logger.same_club(provider, local), provider)

    def test_different_clubs_do_not_match(self):
        for provider, local in (("Manchester City", "Manchester United FC"), ("Milan", "FC Internazionale Milano"),
                                ("Paris Saint Germain", "Paris FC"), ("Sheffield Wednesday", "Sheffield United FC")):
            self.assertFalse(logger.same_club(provider, local), provider)

    def test_fixture_needs_both_clubs_league_and_date(self):
        event = {"league": "Premier League", "date": self.fixture["date"], "home": "Tottenham", "away": "Bournemouth"}
        self.assertEqual(logger.match_fixture(event, [self.fixture]), self.fixture)
        self.assertIsNone(logger.match_fixture({**event, "away": "Chelsea"}, [self.fixture]))
        self.assertIsNone(logger.match_fixture({**event, "league": "Championship"}, [self.fixture]))
        for days, expected in ((-3, self.fixture), (2, self.fixture), (4, None)):
            moved = str(self.kickoff.date() + timedelta(days=days))
            self.assertEqual(logger.match_fixture({**event, "date": moved}, [self.fixture]), expected)
        self.assertIsNone(logger.match_fixture(event, [self.fixture, dict(self.fixture)]))

    def test_only_modelled_leagues_that_have_not_started_are_selected(self):
        events = [raw_event(self.now - timedelta(hours=1), number=1), raw_event(self.kickoff, number=2),
                  raw_event(self.now + timedelta(hours=80), number=3), raw_event(self.kickoff, number=4, competition=99)]
        chosen = logger.upcoming_events(events, COMPETITIONS, self.now, 48)
        self.assertEqual([event["event_id"] for event in chosen], [2])

    def test_record_keeps_real_price_identity_and_margin(self):
        record = self.collect()["records"][0]
        self.assertEqual(record["markets"]["result"], {"1": 1.80, "X": 3.20, "2": 3.60})
        self.assertAlmostEqual(record["result_margin"], 1 / 1.8 + 1 / 3.2 + 1 / 3.6 - 1, places=4)
        self.assertEqual(record["fixture"], self.fixture)
        self.assertEqual(record["source_url"], "https://sportsbookv2.iddaa.com/sportsbook/event/7")
        self.assertLess(datetime.fromisoformat(record["captured_at"]), datetime.fromisoformat(record["kickoff"]))

    def test_price_is_kept_when_fixture_or_forecast_is_missing(self):
        unmatched = self.collect(fixtures=[])["records"][0]
        self.assertIsNone(unmatched["fixture"])
        self.assertEqual(unmatched["forecast"]["status"], "unavailable")
        refused = self.collect(forecast={"status": "unavailable", "reason": "stale"})["records"][0]
        self.assertEqual(refused["forecast"]["reason"], "stale")

    def test_bad_event_is_reported_not_stored(self):
        other = {**raw_event(self.kickoff, home="Arsenal"), "m": MARKETS}
        for detail in (other, {**raw_event(self.kickoff), "m": MARKETS[:0]}):
            result = self.collect(detail=detail)
            self.assertEqual(result["records"], [])
            self.assertEqual(len(result["errors"]), 1)

    def test_started_match_is_rejected(self):
        event = logger.source_fixture(raw_event(self.kickoff), COMPETITIONS)
        with self.assertRaises(ValueError):
            logger.price_record(event, {"m": MARKETS}, self.kickoff + timedelta(minutes=1))

    def test_refused_forecast_gives_the_reason(self):
        failed = mock.Mock(returncode=2, stderr="usage: x\npredict_goal.py: error: 3 fixtures have no scores\n")
        with mock.patch.object(logger.subprocess, "run", return_value=failed):
            self.assertEqual(logger.model_forecast(self.fixture),
                             {"status": "unavailable", "reason": "predict_goal.py: error: 3 fixtures have no scores"})

    def test_runs_are_never_overwritten_and_matches_are_counted_once(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            run = {"started_at": self.now.isoformat(), "status": "completed", **self.collect()}
            logger.write_run(run, folder)
            with self.assertRaises(FileExistsError):
                logger.write_run(run, folder)
            logger.write_run({**run, "started_at": (self.now + timedelta(days=1)).isoformat()}, folder)
            counts = logger.status(folder)
            self.assertEqual((counts["runs"], counts["matches_with_price"],
                              counts["matches_with_price_and_forecast"]), (2, 1, 1))
            self.assertEqual(counts["unmatched"], [])

    def test_failed_update_or_connection_still_leaves_a_run_file(self):
        with tempfile.TemporaryDirectory() as name:
            with (mock.patch.object(logger, "LOG_DIR", Path(name)),
                  mock.patch.object(logger, "update_data", side_effect=RuntimeError("no update")),
                  mock.patch.object(logger, "collect", side_effect=OSError("no connection")),
                  mock.patch.object(sys, "argv", ["log_iddaa_odds.py", "--update"]),
                  mock.patch.object(sys, "stdout", None)):
                self.assertEqual(logger.main(), 1)
            run = json.loads(next(Path(name).glob("*.json")).read_text(encoding="utf-8"))
            self.assertEqual((run["status"], run["update"]["status"]), ("failed", "failed"))
            self.assertIn("no connection", run["errors"][0]["error"])

    def test_run_without_a_single_price_is_not_reported_as_completed(self):
        rejected = {"provider_events": 1, "records": [], "errors": [{"event": "x", "error": "identity"}]}
        for result, code in ((rejected, 1), ({**rejected, "errors": []}, 0)):
            with tempfile.TemporaryDirectory() as name:
                with (mock.patch.object(logger, "LOG_DIR", Path(name)),
                      mock.patch.object(logger, "collect", return_value=result),
                      mock.patch.object(sys, "argv", ["log_iddaa_odds.py"]),
                      mock.patch.object(sys, "stdout", None)):
                    self.assertEqual(logger.main(), code)

    def test_index_is_the_pre_match_list(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"data": {"events": []}}'
        with mock.patch("live_odds_scraper.urllib.request.urlopen", return_value=response) as opened:
            logger.fetch_iddaa_events()
        self.assertIn("type=0", opened.call_args.args[0].full_url)

    def test_interrupted_update_is_finished_first(self):
        with tempfile.TemporaryDirectory() as name:
            lock = Path(name) / "reports/daily_update/update.lock"
            lock.parent.mkdir(parents=True)
            lock.write_text(json.dumps({"pid": 1, "run_id": "a" * 32}), encoding="utf-8")
            done = mock.Mock(returncode=0, stderr="")
            with (mock.patch.object(logger, "ROOT", Path(name)),
                  mock.patch("daily_update.process_alive", return_value=False),
                  mock.patch.object(logger.subprocess, "run", return_value=done) as run):
                self.assertEqual(logger.update_data(), {"status": "completed", "exit_codes": [0, 0]})
            self.assertEqual(run.call_args_list[0].args[0][-2:], ["--resume", "a" * 32])
            with (mock.patch.object(logger, "ROOT", Path(name)),
                  mock.patch("daily_update.process_alive", return_value=True)):
                self.assertEqual(logger.update_data()["status"], "skipped")

    def test_winter_break_and_tff_aliases_and_non_collisions(self):
        for provider, local in (
            ("Vanspor", "ARTI DEĞER VAN SPOR FUTBOL KULÜBÜ"),
            ("Bandırmaspor", "BANDIRMA SPOR"),
            ("Atl. Madrid", "Club Atlético de Madrid"),
            ("Ath. Bilbao", "Athletic Club"),
            ("Dep. Alaves", "Deportivo Alavés"),
            ("M. Gladbach", "Borussia Mönchengladbach"),
            ("Wolves", "Wolverhampton Wanderers FC"),
            ("WBA", "West Bromwich Albion FC"),
            ("QPR", "Queens Park Rangers FC"),
            ("Barcelona", "FC Barcelona"),
            ("Paris FC", "Paris FC"),
        ):
            self.assertTrue(logger.same_club(provider, local), f"{provider} != {local}")
        self.assertFalse(logger.same_club("Barcelona", "RCD Espanyol de Barcelona"))
        self.assertFalse(logger.same_club("Paris FC", "Paris Saint-Germain FC"))

    def test_club_matching_works_without_pandas(self):
        import subprocess
        code = (
            "import sys; sys.modules['pandas'] = None; "
            f"sys.path.insert(0, {str(Path(__file__).resolve().parents[1] / 'scripts')!r}); "
            "import dynamic_team_ratings, log_iddaa_odds; "
            "assert dynamic_team_ratings.teams_match('Wolves', 'Wolverhampton Wanderers FC'); "
            "assert log_iddaa_odds.same_club('Atl. Madrid', 'Club Atlético de Madrid')"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
