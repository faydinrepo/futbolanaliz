"""Chronology, minute conservation and event forecast regression checks."""

import csv
import io
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_national_workload import parse_minutes
from build_wyscout_events import iter_json_array
from national_workload import player_load
from predict_event_research import replay


class EventWorkloadTest(unittest.TestCase):
    def national_page(self, incoming_minute=60):
        def node(section, index, field, text, tag="a"):
            href = f' href="?kisiId={index}"' if tag == "a" else ""
            return f'<{tag} id="grdTakim1_rpt{section}_ctl{index:02d}_{field}"{href}>{text}</{tag}>'
        html = "".join(node("Kadrolar", p, "lnkOyuncu", f"PLAYER {p} ( CLUB )") for p in range(1, 12))
        html += node("Yedekler", 12, "lnkOyuncu", "PLAYER 12 ( CLUB )")
        html += node("Yedekler", 13, "lnkOyuncu", "UNUSED ( CLUB )")
        html += node("Cikanlar", 2, "lblCikan", "PLAYER 2") + node("Cikanlar", 2, "oc", "60.dk", "span")
        html += node("Girenler", 12, "lblGiren", "PLAYER 12") + node("Girenler", 12, "og", f"{incoming_minute}.dk", "span")
        html += '<img id="grdTakim1_rptKartlar_ctl01_k" alt="Red Card">'
        html += node("Kartlar", 1, "lblKart", "PLAYER 1") + node("Kartlar", 1, "d", "80.dk", "span")
        return html.encode("windows-1254")

    def test_substitution_red_card_and_unused_bench_preserve_player_minutes(self):
        fixture = {"turkey_side": "1", "match_id": "123", "date": "2026-10-05"}
        rows = parse_minutes(self.national_page(), fixture)
        players = {r["player_id"]: r["minutes"] for r in rows}
        self.assertEqual((players["1"], players["2"], players["12"], players["13"]), (80, 60, 30, 0))
        self.assertEqual(sum(players.values()), 980)
        with self.assertRaises(ValueError):
            parse_minutes(self.national_page(incoming_minute=61), fixture)

    def test_player_load_uses_only_earlier_dates_and_exact_window(self):
        history = {"1": [{"played_on": date(2026, 10, 1), "minutes": 90},
                         {"played_on": date(2026, 10, 15), "minutes": 60},
                         {"played_on": date(2026, 10, 16), "minutes": 30}]}
        self.assertEqual(player_load("1", date(2026, 10, 15), history, 14), 90)
        self.assertEqual(player_load("1", date(2026, 10, 16), history, 14), 60)
        self.assertEqual(player_load("uncovered", date(2026, 10, 16), history, 14), 0)

    def test_streaming_event_decoder_handles_nested_and_split_objects(self):
        rows = [{"name": "shot, \"goal\"", "tags": [{"id": 101}]}, {"x": "é"}]
        class TinyStream(io.StringIO):
            def read(self, count=-1):
                return super().read(min(count, 7) if count >= 0 else count)
        self.assertEqual(list(iter_json_array(TinyStream(json.dumps(rows)))), rows)
        with self.assertRaises(json.JSONDecodeError):
            list(iter_json_array(TinyStream('[{"x":')))

    def test_historical_replay_matches_heldout_forecast_without_own_result(self):
        output = replay("2499990")
        with (ROOT / "data/wyscout/event_backtest.csv").open(encoding="utf-8", newline="") as f:
            row = next(r for r in csv.DictReader(f) if r["home"] == "Arsenal" and r["date"] == "2018-03-01")
        self.assertLess(output["last_history_date"], output["date"])
        self.assertAlmostEqual(output["expected_goals"]["home"], float(row["home_expected_goals"]), places=5)
        self.assertAlmostEqual(output["corners"]["expected_away"], float(row["away_expected_corners"]), places=5)
        probabilities = list(output["corners"]["total_over"].values())
        self.assertTrue(all(0 <= p <= 1 for p in probabilities))
        self.assertEqual(probabilities, sorted(probabilities, reverse=True))


if __name__ == "__main__":
    unittest.main()
