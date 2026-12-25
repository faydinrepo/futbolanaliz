"""Evidence gate, line-ending-proof pins, club identity and negative-EV regressions."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import comprehensive_iddaa_engine as engine
import dashboard
import institutional_value_model as value
from compound_bet_filter import validate_single_bet_safety
from content_hash import matches_pin
from dynamic_team_ratings import team_key, teams_match
from evaluate_prematch_forecasts import read_archive


def summary(ci_high: float, prospective: float | None = None) -> dict:
    result = {"paired_615": {"v1_vs_shin_ll": {"delta": 0.0, "ci_low": -0.02, "ci_high": ci_high, "n": 615}}}
    if prospective is not None:
        result["prospective_replication"] = {"ci_high": prospective}
    return result


class EvidenceGateTest(unittest.TestCase):
    def gate(self, payload) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "summary.json"
            path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
            return value.load_edge_evidence(path)

    def test_committed_evaluation_blocks_stakes(self):
        evidence = value.load_edge_evidence()
        self.assertFalse(evidence["stake_allowed"])
        self.assertGreater(evidence["ci_high"], 0)

    def test_rule_needs_retrospective_and_prospective_support(self):
        self.assertFalse(self.gate(summary(0.01, -0.01))["stake_allowed"])
        self.assertFalse(self.gate(summary(-0.01))["stake_allowed"])
        self.assertFalse(self.gate(summary(-0.01, 0.0))["stake_allowed"])
        self.assertTrue(self.gate(summary(-0.01, -0.001))["stake_allowed"])

    def test_missing_or_broken_evidence_fails_closed(self):
        self.assertFalse(value.load_edge_evidence(ROOT / "does-not-exist.json")["stake_allowed"])
        for payload in ("not json", "[]", {}, summary(float("nan"), -0.1)):
            self.assertFalse(self.gate(payload)["stake_allowed"])

    def test_unverified_edge_is_reported_without_a_stake(self):
        audit = value.evaluate_market_selection("1", odds=2.20, model_prob=0.54, fair_market_prob=0.46)
        self.assertEqual(audit["verdict"], "UNVERIFIED_EDGE")
        self.assertEqual(audit["quarter_kelly_stake_pct"], 0.0)
        self.assertNotIn("DEĞERLİ BAHİS", audit["verdict_badge"])


class PinnedHashTest(unittest.TestCase):
    def test_only_line_endings_may_differ(self):
        lf, crlf = b"a,b\n1,2\n", b"a,b\r\n1,2\r\n"
        for pinned in (lf, crlf):
            digest = hashlib.sha256(pinned).hexdigest()
            self.assertTrue(matches_pin(lf, digest))
            self.assertTrue(matches_pin(crlf, digest))
            self.assertFalse(matches_pin(b"a,b\n1,3\n", digest))
        self.assertFalse(matches_pin(lf, None))

    def test_binary_content_is_compared_exactly(self):
        digest = hashlib.sha256(b"\0\r\n").hexdigest()
        self.assertTrue(matches_pin(b"\0\r\n", digest))
        self.assertFalse(matches_pin(b"\0\n", digest))

    def test_invalidation_survives_a_git_checkout(self):
        forecast = json.dumps({"kind": "prospective_research_forecast", "date": "2026-11-10",
                               "generated_at": "2026-11-08T12:00:00+03:00"}, indent=2).encode()
        for pinned in (forecast, forecast.replace(b"\n", b"\r\n")):
            with tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "f.json").write_bytes(forecast)
                (Path(folder) / "i.json").write_text(json.dumps({
                    "kind": "forecast_invalidation", "forecast_path": "f.json",
                    "forecast_sha256": hashlib.sha256(pinned).hexdigest(),
                    "recorded_at": "2026-11-09T12:00:00+03:00"}), encoding="utf-8")
                forecasts, _ = read_archive(Path(folder), datetime.fromisoformat("2026-11-20T00:00:00+03:00"))
                self.assertTrue(forecasts[0]["invalidated"])


class ClubIdentityTest(unittest.TestCase):
    def test_every_club_in_the_fixture_tables_has_an_identity(self):
        names = set()
        for path in ("data/matches_curated.csv", "data/tff_superlig/matches_verified.csv",
                     "data/tff_1lig/matches_verified.csv"):
            with (ROOT / path).open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    names.update((row["home"], row["away"]))
        self.assertEqual([name for name in names if not team_key(name)], [])

    def test_athletic_club_matches_only_itself(self):
        self.assertTrue(teams_match("Athletic Club", "Athletic Club (ESP)"))
        self.assertTrue(teams_match("Athletic Club", "Athletic Bilbao"))
        for other in ("Wigan Athletic", "Charlton Athletic FC", "Club Atlético de Madrid", "Club Brugge"):
            self.assertFalse(teams_match("Athletic Club", other))


class NegativeValueTest(unittest.TestCase):
    def test_negative_ev_leg_is_never_approved(self):
        scores = [(1, 0, 0.5), (0, 0, 0.3), (0, 1, 0.2)]
        losing = validate_single_bet_safety(scores, "result", "2", 3.0)
        self.assertLess(losing["ev_pct"], 0)
        self.assertFalse(losing["approved"])
        self.assertTrue(validate_single_bet_safety(scores, "result", "1", 2.10)["approved"])

    def test_likely_but_negative_ev_pick_is_not_tagged_banko(self):
        grid = np.zeros((3, 3))
        grid[1, 0], grid[0, 1] = 0.75, 0.25
        tags = lambda price: {p["market_key"]: p["tag"] for p in engine.extract_betting_markets(grid, {"1": price})["value_picks"]}
        self.assertEqual(tags(1.30)["1"], "TUZAK")
        self.assertEqual(tags(1.35)["1"], "BANKO")


class DashboardTruthTest(unittest.TestCase):
    def test_window_and_counts_come_from_data(self):
        as_of = datetime.fromisoformat("2026-12-04T12:00:00+03:00")
        fixture = {"competition": "Premier League", "date": "2026-12-05", "season": "2026-27",
                   "home": "Arsenal FC", "away": "Chelsea FC"}
        with tempfile.TemporaryDirectory() as folder, \
                patch("batch_prematch_archive.load_fixtures", return_value=[fixture]) as load:
            out = dashboard.generate_dashboard(output_dir=Path(folder), generate_plots=False, as_of=as_of)
            markdown = (Path(folder) / "dashboard.md").read_text(encoding="utf-8")
            html = (Path(folder) / "dashboard.html").read_text(encoding="utf-8")
        self.assertEqual([str(day) for day in load.call_args.args], ["2026-12-04", "2026-12-07"])
        self.assertIn("1 Oynanmamış Fikstür (04.12.2026 – 07.12.2026)", markdown)
        self.assertIn(f">{out['pending']} Bekleyen</span>", html)
        self.assertIn("Fikstürler (1)", html)


if __name__ == "__main__":
    unittest.main()
