"""Source parser and chronological card-state checks."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_tff_events import DetailParser, parse_detail, validate_timeline
from train_tff_cards import RunningCards, poisson_at_least


class CardModelTest(unittest.TestCase):
    def test_starter_identity_is_extracted_from_official_detail_shape(self):
        parser = DetailParser()
        parser.feed('<a id="grdTakim1_rptKadrolar_ctl01_lnkOyuncu" '
                    'href="Default.aspx?pageId=30&amp;kisiId=123">PLAYER NAME</a>')
        self.assertEqual(parser.starters, [{"side": "home", "player_id": "123",
                                           "player": "PLAYER NAME"}])

    def test_detail_parser_distinguishes_empty_cards_from_missing_lineups(self):
        anchors = []
        for side in (1, 2):
            anchors.extend(f'<a id="grdTakim{side}_rptKadrolar_ctl{n:02d}_lnkOyuncu">P</a>'
                           for n in range(1, 12))
        anchors.append('<img id="grdTakim2_rptKartlar_ctl01_k" alt="Sarı Kart" />')
        anchors.append('<a id="grdTakim2_rptKartlar_ctl01_lblKart" '
                       'href="Default.aspx?kisiId=12">PLAYER</a>')
        summary, events = parse_detail("".join(anchors).encode("windows-1254"))
        self.assertEqual(summary["status"], "complete")
        self.assertEqual((summary["yellow_home"], summary["yellow_away"]), (0, 1))
        self.assertEqual(events[0]["player_id"], "12")
        missing, _ = parse_detail(b'<a id="grdTakim1_rptKadrolar_ctl01_lnkOyuncu">P</a>')
        self.assertEqual(missing["status"], "missing_lineups")
        self.assertEqual(missing["yellow_home"], "")

    def test_card_state_uses_only_prior_matches(self):
        model = RunningCards()
        initial = model.predict("home", "away")
        self.assertEqual(initial, (2.0, 2.0, 4.0))
        model.update({"date": "2026-01-01", "home_id": "home", "away_id": "away",
                      "yellow_home": "5", "yellow_away": "1"})
        next_home, next_away, _ = model.predict("home", "away")
        self.assertGreater(next_home, next_away)
        self.assertGreater(poisson_at_least(next_home + next_away, 5), 0)
        self.assertLess(poisson_at_least(next_home + next_away, 5), 1)

    def test_unpublished_timeline_cannot_become_zero_cards(self):
        summary = {"status": "complete", "goal_events_home": 0,
                   "goal_events_away": 0, "yellow_home": 0, "yellow_away": 0,
                   "red_home": 0, "red_away": 0}
        checked = validate_timeline(summary, 2, 0)
        self.assertEqual(checked["status"], "missing_event_timeline")
        self.assertEqual(checked["yellow_home"], "")
        self.assertEqual(summary["status"], "complete")
        own_goal = {**summary, "goal_events_home": 0, "goal_events_away": 3}
        self.assertEqual(validate_timeline(own_goal, 1, 2)["status"], "complete")


if __name__ == "__main__":
    unittest.main()
