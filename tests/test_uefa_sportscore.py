import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_uefa_sportscore import validated_score


class UefaSourceTest(unittest.TestCase):
    def setUp(self):
        self.target = {"competition": "UEFA Conference League", "date_utc": "2026-10-22"}
        self.match = {"home": "Club A", "away": "Club B", "competition": "UEFA Europa Conference League",
                      "time": "2026-10-22T16:45:00+00:00", "status": "finished", "home_score": "0", "away_score": "0"}

    def check(self, match):
        return validated_score(match, self.target, ["Club A", "Club B"], "2026-10-29T10:00:00+00:00")

    def test_zero_score_is_valid(self):
        self.assertEqual(self.check(self.match), (("0", "0"), "16:45"))

    def test_wrong_teams_date_or_competition_rejected(self):
        for field, value in (("home", "Club B"), ("away", "Club A"),
                             ("time", "2026-10-23T16:45:00+00:00"), ("competition", "UEFA Europa League"),
                             ("status", "upcoming")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check({**self.match, field: value})

    def test_incomplete_negative_boolean_score_rejected(self):
        for value in (None, "", -1, True, 2.5, "99"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.check({**self.match, "home_score": value})

    def test_timezone_and_future_result_rejected(self):
        for value in ("2026-10-22T16:45:00", "2026-11-22T16:45:00+00:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.check({**self.match, "time": value})
