"""Fixture identity, temporal leakage and durable write regression checks."""
import copy
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dynamic_team_ratings as ratings
import institutional_value_model as bulletin
import live_odds_scraper as odds
import match_live_context as context
import record_market_odds as recording
import official_result_updates as official


class IntegrityRegressions(unittest.TestCase):
    def snapshot(self):
        now = datetime.now(timezone.utc)
        kickoff = now + timedelta(hours=2)
        snap = dict(league="Premier League", home="Manchester City", away="Arsenal",
                    date=str(kickoff.astimezone(odds.ISTANBUL).date()),
                    kickoff=kickoff.isoformat(), captured_at=now.isoformat(),
                    event_id=123, source_url="https://sportsbookv2.iddaa.com/sportsbook/event/123",
                    markets={"result": {"1": 2.0, "X": 3.0, "2": 4.0}})
        snap["source_fixture"] = {k: snap[k] for k in
            ("league", "home", "away", "date", "kickoff", "event_id")}
        return snap

    def test_city_collision_and_age_groups(self):
        for name in ("City", "Hull City", "Coventry City", "Manchester United", "Manchester City U21"):
            self.assertFalse(odds.teams_match("Manchester City", name))
        self.assertTrue(odds.teams_match("Manchester City FC", "Man City"))

    def test_stadium_aliases_agree_but_generic_tokens_do_not_match(self):
        self.assertEqual(context.find_stadium_info("Borussia Dortmund")["stadium"], "Signal Iduna Park")
        for name in ("BANDIRMA SPOR", "MARDİN 1969 SPOR", "Hull City", "Unknown Club"):
            self.assertIsNone(context.find_stadium_info(name))
        with patch.object(context, "STADIUM_REGISTRY", {
            "dortmund": {"stadium": "A"}, "borussia dortmund": {"stadium": "B"}}):
            self.assertIsNone(context.find_stadium_info("Borussia Dortmund"))

    def test_unknown_stadium_keeps_weather_and_surface_unknown(self):
        with patch.object(context, "fetch_live_weather") as fetch:
            result = context.get_match_live_context("Unknown Club", "Other Club", datetime.now(timezone.utc))
        fetch.assert_not_called()
        self.assertEqual(result["venue"]["surface"], "unknown")
        self.assertEqual(result["weather"]["weather_key"], "unknown")

    def test_bulletin_does_not_call_missing_odds_no_value(self):
        result = dict(fixture="A vs B", competition="Premier League", status="unavailable",
                      reason="No validated model", audited_markets={}, value_opportunities=[], trap_warnings=[])
        with tempfile.TemporaryDirectory() as folder, patch.object(bulletin, "ROOT", Path(folder)), \
                patch.object(bulletin, "analyze_fixture_institutional", return_value=result):
            path = Path(folder) / "data/fixtures_2026-11-08.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"fixtures": [{"home": "A", "away": "B"}]}), encoding="utf-8")
            report = bulletin.run_institutional_bulletin("2026-11-08").read_text(encoding="utf-8")
        self.assertIn("Piyasa karşılaştırması yapılamadı", report)
        self.assertIn("0 maçta piyasa karşılaştırması", report)
        self.assertNotIn("fırsat tespit edilemedi", report)
        self.assertNotIn("%8-12", report)

    def test_date_cutoff_and_cross_source_deduplication(self):
        rows = pd.DataFrame([
            dict(date="2026-11-01", home="Man City", away="Arsenal", ft_home=2, ft_away=1),
            dict(date="2026-11-07", home="Manchester City", away="Chelsea", ft_home=9, ft_away=0),
            dict(date="2026-11-08", home="Manchester City", away="Fulham", ft_home=8, ft_away=0),
        ])
        repo = object.__new__(ratings.TeamDatasetRepository)
        repo.cur_df = pd.concat([rows, rows], ignore_index=True)
        repo.uefa_df = rows.copy()
        repo.all_df = rows.copy()
        with patch.object(ratings.TeamDatasetRepository, "get_instance", return_value=repo):
            result = ratings.get_team_dynamic_profile("Manchester City", date(2026, 11, 7))
        self.assertEqual(result["sample_sizes"]["total_observed"], 1)
        self.assertEqual(result["overall"]["attack_rate"], 2)

    def test_unknown_team_result_market_does_not_raise(self):
        eligible, reason = ratings.validate_cross_league_market(
            "Unknown Example Club", "Other Unknown Club", "Premier League", "result", "1")
        self.assertFalse(eligible)
        self.assertIn("uncalibrated_generic_prior", reason)

    def test_invalid_snapshot_preserves_both_saved_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            snap = self.snapshot()
            odds.save_odds_snapshots([snap], root)
            before = {p: p.read_bytes() for p in root.rglob("*.json")}
            for mutation in ("price", "event", "date", "stale", "kickoff"):
                bad = copy.deepcopy(snap)
                if mutation == "price": bad["markets"]["result"]["1"] = float("nan")
                if mutation == "event": bad["source_fixture"]["event_id"] = 456
                if mutation == "date": bad["source_fixture"]["date"] = "2020-01-01"
                if mutation == "stale": bad["captured_at"] = (datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
                if mutation == "kickoff": bad["source_fixture"]["kickoff"] = datetime.now(timezone.utc).isoformat()
                with self.assertRaises(ValueError): odds.save_odds_snapshots([bad], root)
                self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*.json")})

    def test_replace_failure_preserves_existing_latest(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            snap = self.snapshot()
            path = odds.save_odds_snapshots([snap], root)[0]
            original = path.read_bytes()
            with patch.object(odds.os, "replace", side_effect=OSError("disk failure")):
                with self.assertRaises(OSError): odds.save_odds_snapshots([snap], root)
            self.assertEqual(original, path.read_bytes())
            self.assertFalse(list(root.rglob("*.tmp")))

    def test_manual_odds_writer_validates_before_replacing(self):
        with tempfile.TemporaryDirectory() as folder:
            snap = self.snapshot()
            path = recording.save_odds_snapshot(snap, Path(folder))
            original = path.read_bytes()
            snap["markets"]["result"]["1"] = 0.0
            with self.assertRaises(ValueError): recording.save_odds_snapshot(snap, Path(folder))
            self.assertEqual(path.read_bytes(), original)

    def test_missing_weather_is_unknown(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(context, "WEATHER_CACHE_DIR", Path(folder)), patch.object(context.urllib.request, "urlopen", side_effect=OSError("offline")):
            weather = context.fetch_live_weather(1, 2, datetime.now(timezone.utc))
        self.assertIsNone(weather["temperature_c"])
        self.assertEqual(weather["weather_key"], "unknown")

    def test_model_rejection_is_visible_and_has_no_bets(self):
        fixture = dict(home="Manchester City", away="Arsenal", competition="Premier League")
        pinned = {**fixture, "date": "2026-11-09"}
        with patch.object(bulletin.csv, "DictReader", return_value=[pinned]), patch.object(bulletin, "run_baseline", side_effect=ValueError("missing prior scores")):
            result = bulletin.analyze_fixture_institutional(fixture, date(2026, 11, 9))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("missing prior scores", result["reason"])
        self.assertEqual(result["value_opportunities"], [])

    def test_bulletin_uses_exact_trained_distribution(self):
        kickoff = datetime.now(timezone.utc) + timedelta(hours=2)
        day = kickoff.astimezone(odds.ISTANBUL).date()
        fixture = dict(home="Man City", away="Arsenal", competition="Premier League")
        pinned = {**fixture, "home": "Manchester City FC", "date": str(day)}
        scores = [(0, 0, .1), (1, 0, .6), (0, 1, .3)]
        forecast = dict(fixture=pinned, scheduled_kickoff=kickoff.isoformat(),
                        score_distribution=scores, expected_goals={"home": .6, "away": .3}, model="trained")
        ctx = {"weather": {"weather_key": "unknown"}, "weather_badge": "Unknown",
               "venue": {"surface": "natural_grass", "stadium": "Unknown"}}
        snapshot = {"markets": {"result": {"1": 2.1, "X": 3.2, "2": 3.1}}, "source_url": "test"}
        with patch.object(bulletin.csv, "DictReader", return_value=[pinned]), patch.object(bulletin, "run_baseline", return_value=forecast) as baseline, patch.object(bulletin, "get_match_live_context", return_value=ctx), patch.object(bulletin, "find_odds_snapshot", return_value=snapshot), patch.object(bulletin, "generate_game_state_calibrated_scores", side_effect=AssertionError("heuristic bypass")):
            result = bulletin.analyze_fixture_institutional(fixture, day)
        baseline.assert_called_once_with("Premier League", "Manchester City FC", "Arsenal", day)
        self.assertEqual(result["expected_goals"]["basis"], "trained")
        self.assertEqual(result["audited_markets"]["result"]["selections"]["1"]["model_probability"], .6)

    def test_official_overlay_rejects_tampering_and_conflicts_before_mutation(self):
        import hashlib
        html = "Reviewed official fixture evidence"
        sha = hashlib.sha256(html.encode()).hexdigest()
        row = dict(competition="Bundesliga", season="2026-27", date="2026-11-07",
                   home="VfB Stuttgart", away="SV Werder Bremen", ft_home="", ft_away="")
        item = {**row, "ft_home": "1", "ft_away": "0", "source_sha256": sha,
                "review_status": "reviewed_official_result"}
        ledger = {"sources": {sha: {"url": "https://datencenter.dfb.de/datencenter/bundesliga/2026-2027/9",
                                    "html": html, "retrieved_at": datetime.now(timezone.utc).isoformat()}},
                  "results": [item]}
        with tempfile.TemporaryDirectory() as folder, patch.object(official, "ROOT", Path(folder)):
            path = Path(folder) / official.LEDGER
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(ledger), encoding="utf-8")
            output = copy.deepcopy(row)
            self.assertEqual(official.apply_updates([output])["results"], 1)
            self.assertEqual(output["ft_home"], "1")
            conflict = {**row, "ft_home": "2", "ft_away": "0"}
            with self.assertRaises(ValueError): official.apply_updates([conflict])
            self.assertEqual(conflict["ft_home"], "2")
            ledger["sources"][sha]["html"] = "Tampered"
            path.write_text(json.dumps(ledger), encoding="utf-8")
            original = copy.deepcopy(row)
            with self.assertRaises(ValueError): official.apply_updates([original])
            self.assertEqual(original, row)

    def test_official_date_correction_is_reviewed_atomic_and_idempotent(self):
        import hashlib
        evidence = "Reviewed official match date and result"
        sha = hashlib.sha256(evidence.encode()).hexdigest()
        row = dict(competition="Ligue 1", season="2026-27", date="2026-10-31",
                   home="Nice", away="Rennes", ft_home="", ft_away="")
        item = {**row, "date": "2026-10-30", "original_date": "2026-10-31",
                "ft_home": "5", "ft_away": "2", "source_sha256": sha,
                "review_status": "reviewed_official_result"}
        ledger = {"sources": {sha: {"url": "https://www.staderennais.com/calendrier",
                                    "html": evidence, "retrieved_at": datetime.now(timezone.utc).isoformat()}},
                  "results": [item]}
        with tempfile.TemporaryDirectory() as folder, patch.object(official, "ROOT", Path(folder)):
            path = Path(folder) / official.LEDGER
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(ledger), encoding="utf-8")
            original = copy.deepcopy(row)
            with self.assertRaises(ValueError): official.apply_updates([row])
            self.assertEqual(row, original)
            item["date_review_status"] = "reviewed_official_fixture_date"
            path.write_text(json.dumps(ledger), encoding="utf-8")
            collision = [copy.deepcopy(row), {**row, "date": "2026-10-30"}]
            before = copy.deepcopy(collision)
            with self.assertRaises(ValueError): official.apply_updates(collision)
            self.assertEqual(collision, before)
            self.assertEqual(official.apply_updates([row])["results"], 1)
            self.assertEqual(row["date"], "2026-10-30")
            self.assertEqual(row["source_date"], "2026-10-31")
            self.assertEqual(row["ft_home"], "5")
            once = copy.deepcopy(row)
            official.apply_updates([row])
            self.assertEqual(row, once)

    def test_weather_uses_kickoff_hour_and_ignores_old_current_cache(self):
        target = datetime(2026, 11, 9, 18, 30, tzinfo=timezone.utc)
        payload = {"hourly": {"time": ["2026-11-09T17:00", "2026-11-09T18:00"],
                             "temperature_2m": [99, 7], "precipitation": [0, 4],
                             "wind_speed_10m": [0, 25], "relative_humidity_2m": [0, 80]}}
        import io
        with tempfile.TemporaryDirectory() as folder, patch.object(context, "WEATHER_CACHE_DIR", Path(folder)), patch.object(context.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(payload).encode())) as fetch:
            cache = Path(folder) / "openmeteo_1.00_2.00_2026110918.json"
            cache.write_text(json.dumps({"temperature_c": 15}), encoding="utf-8")
            weather = context.fetch_live_weather(1, 2, target)
        self.assertEqual(weather["temperature_c"], 7)
        self.assertEqual(weather["weather_key"], "rain")
        self.assertIn("hourly=", fetch.call_args.args[0].full_url)

    def test_scraper_rejects_wrong_league_day_time_and_event(self):
        snap = self.snapshot()
        kickoff = datetime.fromisoformat(snap["kickoff"])
        event = dict(i=123, hn=snap["home"], an=snap["away"], sid=1, ci=43, d=kickoff.timestamp())
        competitions = {"43": {"n": "İngiltere Premier Lig", "si": "1"}}
        fixture = dict(competition=snap["league"], home=snap["home"], away=snap["away"],
                       date=snap["date"], kickoff=snap["kickoff"], event_id=123)
        for field, value in (("competition", "Championship"), ("date", "2020-01-01"),
                             ("kickoff", (kickoff+timedelta(hours=1)).isoformat()), ("event_id", 999)):
            wrong = {**fixture, field: value}
            with patch.object(odds, "fetch_iddaa_competitions", return_value=competitions), patch.object(odds, "fetch_iddaa_events", return_value=[event]), patch.object(odds, "fetch_iddaa_event_detail") as detail:
                self.assertEqual(odds.scrape_live_odds([wrong]), [])
                detail.assert_not_called()

    def test_scraper_requires_index_detail_agreement_and_can_save(self):
        snap = self.snapshot()
        event = dict(i=123, hn=snap["home"], an=snap["away"], sid=1, ci=43,
                     d=datetime.fromisoformat(snap["kickoff"]).timestamp())
        competitions = {"43": {"n": "İngiltere Premier Lig", "si": "1"}}
        fixture = dict(competition=snap["league"], home=snap["home"], away=snap["away"],
                       date=snap["date"], kickoff=snap["kickoff"])
        detail = {**event, "m": [{"st": 1, "o": [{"n": "1", "odd": 2}, {"n": "0", "odd": 3}, {"n": "2", "odd": 4}]}]}
        with patch.object(odds, "fetch_iddaa_competitions", return_value=competitions), patch.object(odds, "fetch_iddaa_events", return_value=[event]), patch.object(odds, "fetch_iddaa_event_detail", return_value=detail):
            snapshots = odds.scrape_live_odds([fixture])
        self.assertEqual(len(snapshots), 1)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(len(odds.save_odds_snapshots(snapshots, Path(folder))), 1)
        detail["an"] = "Chelsea"
        with patch.object(odds, "fetch_iddaa_competitions", return_value=competitions), patch.object(odds, "fetch_iddaa_events", return_value=[event]), patch.object(odds, "fetch_iddaa_event_detail", return_value=detail):
            self.assertEqual(odds.scrape_live_odds([fixture]), [])


if __name__ == "__main__":
    unittest.main()
