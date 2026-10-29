import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_statsbomb_corpus import verified_extract, goal_counts


def event(ident, kind, team="A", period=1, **extra):
    return {"id": ident, "type": {"name": kind}, "team": {"name": team}, "period": period, **extra}


class EventCorpusTest(unittest.TestCase):
    def setUp(self):
        self.match = {"match_id": 1, "match_date": "2024-07-01", "home_team": {"home_team_name": "A"},
                      "away_team": {"away_team_name": "B"}, "home_score": 1, "away_score": 0,
                      "competition": {"competition_name": "Example Cup"}, "season": {"season_name": "2024"}}
        self.events = [event("xiA", "Starting XI"), event("xiB", "Starting XI", "B"),
                       event("h1", "Half End"), event("h2", "Half End", period=2)]

    def test_extra_time_and_shootout_are_not_regulation(self):
        events = self.events + [event("corner", "Pass", **{"pass": {"type": {"name": "Corner"}}}),
            event("regshot", "Shot", shot={"outcome": {"name": "Saved"}, "statsbomb_xg": 0.2}),
            event("extra", "Shot", period=3, shot={"outcome": {"name": "Goal"}, "statsbomb_xg": 0.5}),
            event("shootout", "Shot", "B", 5, shot={"outcome": {"name": "Goal"}, "statsbomb_xg": 0.8})]
        row = verified_extract(events, self.match, "https://example.org/events/1.json")
        self.assertEqual((row["home_goals"], row["away_goals"]), (0, 0))
        self.assertEqual(row["home_display_final"], 1)
        self.assertEqual((row["home_shots"], row["home_xg"], row["home_corners"]), (1, "0.2000", 1))

    def test_own_goal_is_not_double_counted(self):
        events = self.events + [event("against", "Own Goal Against", "B"), event("for", "Own Goal For")]
        self.assertEqual(goal_counts(events, ("A", "B")), {"A": 1, "B": 0})
        self.assertEqual(verified_extract(events, self.match, "https://example.org")["home_goals"], 1)

    def test_incomplete_or_duplicate_events_are_rejected(self):
        wrong = [dict(e, period=3) if e["id"] == "h2" else e for e in self.events]
        for rows in (wrong, [], self.events + [self.events[0]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                verified_extract(rows, self.match, "https://example.org")

    def test_event_score_disagreement_is_rejected(self):
        with self.assertRaises(ValueError):
            verified_extract(self.events, self.match, "https://example.org")
