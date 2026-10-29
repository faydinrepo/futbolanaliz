"""Guard chronology and sourced availability scenarios."""

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from match_context import match_context
from match_environment import load_environment
from team_news import availability_scenario, load_team_news
from train_match_context import ResidualHistory, features, update_histories
from train_schedule_context import schedule_features
from uefa_schedule import enrich_tff_schedule
import uefa_schedule


class MatchContextTest(unittest.TestCase):
    def test_schedule_skips_same_day_and_counts_prior_14_days(self):
        day = date(2026, 10, 26)
        result = schedule_features({"A": [date(2026, 10, 17), day],
                                    "B": [date(2026, 10, 20)]}, "A", "B", day)
        self.assertEqual(result["home_rest_days"], 9)
        self.assertEqual(result["away_rest_days"], 6)
        self.assertEqual(result["home_league_matches_14d"], 1)

    def test_explicit_uefa_aliases_add_completed_matches(self):
        day = date(2026, 10, 26)
        # Historical assertions must not depend on today's downloaded snapshot.
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary:
            root = Path(temporary)
            (root / "data/validation").mkdir(parents=True)
            (root / "data/validation/uefa_tff_aliases_2026-27.json").write_text(
                json.dumps({"aliases": {"3604": "Club A", "3592": "Club B"}}))
            rows = [{"home": team, "away": "Other", "date_utc": played,
                     "time_utc": "19:00", "status": "finished", "score_basis": "after_90_minutes",
                     "competition": "UEFA Champions League", "source_url": "https://example.org/api"}
                    for team, played in (("Club A", "2026-10-21"), ("Club B", "2026-10-20"))]
            source = root / "data/uefa_current.csv"
            with source.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader(); writer.writerows(rows)
            (root / "data/uefa_current_report.json").write_text(json.dumps({
                "as_of_utc_date": "2026-10-25", "output_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}))
            with patch.object(uefa_schedule, "ROOT", root), patch.object(
                    uefa_schedule, "international_window_context", return_value={}):
                result = enrich_tff_schedule("3604", "3592", day,
                                             {"3604": [date(2026, 10, 17)],
                                              "3592": [date(2026, 10, 17)]})
        self.assertEqual(result["home"]["days_since_last_completed"], 5)
        self.assertEqual(result["away"]["days_since_last_completed"], 6)

    def test_head_to_head_uses_only_previous_matches(self):
        venue, h2h = ResidualHistory(365), ResidualHistory(365)
        row = {"match_date": date(2026, 1, 1), "home": "A", "away": "B",
               "goals_home": 3, "goals_away": 0}
        self.assertEqual(features(venue, h2h, row), (0.0, 0.0, 0.0, 0.0))
        update_histories(venue, h2h, row, 1.0, 1.0)
        later = {**row, "match_date": date(2026, 1, 8)}
        self.assertGreater(features(venue, h2h, later)[2], 0)

    def test_report_ignores_same_day_results(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "matches.csv"
            rows = [
                {"competition": "L", "date": "2026-01-01", "prediction_eligible": "1",
                 "home": "A", "away": "B", "ft_home": "2", "ft_away": "1"},
                {"competition": "L", "date": "2026-01-02", "prediction_eligible": "1",
                 "home": "A", "away": "B", "ft_home": "7", "ft_away": "0"},
            ]
            with path.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            result = match_context(path, "L", "A", "B", date(2026, 1, 2),
                                   False, hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(result["home_last_8_home"]["goals_for"], 2)
            self.assertEqual(len(result["head_to_head_last_5"]), 1)


class TeamNewsTest(unittest.TestCase):
    def test_weather_valid_time_must_match_kickoff(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "environment.json"
            now = datetime.now(timezone.utc) - timedelta(hours=1)
            kickoff = now + timedelta(days=1)
            match_date = kickoff.astimezone(ZoneInfo("Europe/Istanbul")).date()
            data = {"league": "L", "date": str(match_date),
                    "home": "A", "away": "B", "as_of": now.isoformat(),
                    "weather": {"source_url": "https://example.org/forecast",
                                "source_observed_at": now.isoformat(),
                                "valid_at": kickoff.isoformat(),
                                "coordinate_source_url": "https://example.org/stadium",
                                "latitude": 41.0, "longitude": 29.0,
                                "temperature_c": 16, "precipitation_mm": 0,
                                "wind_kmh": 12, "relative_humidity_pct": 60}}
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_environment(path, "L", "A", "B", match_date, kickoff)["status"],
                             "source_bound_observation")
            data["weather"]["valid_at"] = (kickoff + timedelta(hours=4)).isoformat()
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_environment(path, "L", "A", "B", match_date, kickoff)

    def test_source_timing_and_scenario(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "news.json"
            now = datetime.now(timezone.utc) - timedelta(hours=1)
            match_date = now.date() + timedelta(days=1)
            data = {"league": "L", "date": str(match_date), "home": "A", "away": "B",
                    "as_of": now.isoformat(), "entries": [{
                        "team": "A", "player": "Striker", "status": "injured",
                        "source_url": "https://example.org/team-news",
                        "source_published_at": (now - timedelta(hours=1)).isoformat(),
                        "attack_impact_pct": -10,
                        "impact_basis": "Analyst scenario based on replacement assumption"}]}
            path.write_text(json.dumps(data), encoding="utf-8")
            news = load_team_news(path, "L", "A", "B", match_date)
            scenario = availability_scenario(1.5, 1.0, 1.0, news["impacts"])
            self.assertEqual(scenario["expected_goals"]["home"], 1.35)
            data["entries"][0]["source_published_at"] = (now + timedelta(hours=1)).isoformat()
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_team_news(path, "L", "A", "B", match_date)

    def test_team_news_rejects_duplicate_tff_player_id(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "news.json"
            now = datetime.now(timezone.utc) - timedelta(hours=1)
            match_date = now.date() + timedelta(days=1)
            entries = [{"team": "A", "player": name, "player_id": "123",
                        "status": "injured", "source_url": "https://example.org/club-news",
                        "source_published_at": now.isoformat()}
                       for name in ("Player One", "Player Two")]
            path.write_text(json.dumps({"league": "L", "date": str(match_date),
                                        "home": "A", "away": "B", "as_of": now.isoformat(),
                                        "entries": entries}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_team_news(path, "L", "A", "B", match_date)


if __name__ == "__main__":
    unittest.main()
