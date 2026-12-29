"""Unit tests for the pre-registered İddaa blend evaluator (no network)."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evaluate_iddaa_blend as blend
from evaluate_prematch_forecasts import ISTANBUL


class _FakeAuditedResults:
    def __init__(self, rows_by_league: dict[str, list[dict]]):
        self.rows_by_league = rows_by_league

    def load(self, league: str) -> tuple[list[dict], dict]:
        allowed = "tff_display_regular_league" if league in ("Süper Lig", "Türkiye 1. Lig") else "league_regular_time"
        return self.rows_by_league.get(league, []), {"allowed_score_basis": allowed}


def _record(event_id: int, league: str, home: str, away: str, kickoff: datetime, captured: datetime,
            odds: dict, forecast: dict, fixture_date: str | None = None) -> dict:
    return {
        "event_id": event_id,
        "league": league,
        "home": home,
        "away": away,
        "date": str(kickoff.astimezone(ISTANBUL).date()),
        "kickoff": kickoff.isoformat(),
        "captured_at": captured.isoformat(),
        "markets": {"result": odds},
        "fixture": {"league": league, "date": fixture_date or str(kickoff.astimezone(ISTANBUL).date()),
                    "home": home, "away": away},
        "forecast": forecast,
    }


class EvaluateIddaaBlendTest(unittest.TestCase):
    def _write_run(self, folder: Path, name: str, records: list[dict]) -> None:
        (folder / name).write_text(json.dumps({"records": records}, ensure_ascii=False), encoding="utf-8")

    def test_blind_look_gate_blocks_metrics_before_threshold(self):
        ko = datetime(2026, 12, 26, 18, 0, tzinfo=ISTANBUL)
        rec = _record(
            1, "Premier League", "Arsenal FC", "Chelsea FC", ko, ko - timedelta(hours=12),
            {"1": 1.8, "X": 3.2, "2": 3.6},
            {"status": "ready", "forecast_generated_at": (ko - timedelta(hours=12)).isoformat(),
             "probabilities": {"home_win": 0.55, "draw": 0.25, "away_win": 0.20}},
        )
        audited = _FakeAuditedResults({"Premier League": [{
            "competition": "Premier League", "season": "2026-27", "date": "2026-12-26",
            "home": "Arsenal FC", "away": "Chelsea FC", "ft_home": "2", "ft_away": "0",
            "prediction_eligible": "1", "score_basis": "league_regular_time", "quality_flag": "",
        }]})
        with tempfile.TemporaryDirectory() as folder:
            self._write_run(Path(folder), "r1.json", [rec])
            report = blend.evaluate_blend(Path(folder), as_of=datetime(2026, 12, 29, 12, 0, tzinfo=ISTANBUL), results=audited)
        self.assertEqual(report["status"], "blinded_until_look_threshold")
        self.assertEqual(report["eligible_settled"], 1)
        self.assertEqual(report["remaining_for_first_look"], 519)
        self.assertIsNone(report["metrics"])
        self.assertIsNone(report["decision"])

    def test_filters_pairing_shin_geomean_and_final_look_unlock(self):
        ko1 = datetime(2027, 1, 2, 18, 0, tzinfo=ISTANBUL)
        ko2 = datetime(2027, 1, 3, 18, 0, tzinfo=ISTANBUL)
        ko3 = datetime(2027, 1, 4, 18, 0, tzinfo=ISTANBUL)
        ko4 = datetime(2027, 1, 5, 18, 0, tzinfo=ISTANBUL)
        ko5 = datetime(2027, 1, 6, 18, 0, tzinfo=ISTANBUL)

        # Match 1: two captures; provisional local date shifted by 1 day is allowed when audited date matches kickoff date.
        r1_early = _record(
            1, "Premier League", "Arsenal FC", "Chelsea FC", ko1, ko1 - timedelta(hours=36),
            {"1": 2.5, "X": 3.0, "2": 2.5},
            {"status": "ready", "forecast_generated_at": (ko1 - timedelta(hours=36)).isoformat(),
             "probabilities": {"home_win": 0.40, "draw": 0.30, "away_win": 0.30}},
            fixture_date="2027-01-01",
        )
        r1_late = _record(
            1, "Premier League", "Arsenal FC", "Chelsea FC", ko1, ko1 - timedelta(hours=4),
            {"1": 1.6, "X": 3.5, "2": 4.2},
            {"status": "ready", "forecast_generated_at": (ko1 - timedelta(hours=4)).isoformat(),
             "probabilities": {"home_win": 0.60, "draw": 0.22, "away_win": 0.18}},
            fixture_date="2027-01-01",
        )
        # Match 2: overround out of range (booksum > 1.35) -> excluded.
        r2 = _record(
            2, "Premier League", "Liverpool FC", "Everton FC", ko2, ko2 - timedelta(hours=6),
            {"1": 1.5, "X": 2.0, "2": 2.5},
            {"status": "ready", "forecast_generated_at": (ko2 - timedelta(hours=6)).isoformat(),
             "probabilities": {"home_win": 0.5, "draw": 0.25, "away_win": 0.25}},
        )
        # Match 3: valid odds, unavailable forecast -> excluded_missing_forecast with reason tracked.
        r3 = _record(
            3, "Premier League", "Chelsea FC", "Fulham FC", ko3, ko3 - timedelta(hours=6),
            {"1": 1.8, "X": 3.2, "2": 3.6},
            {"status": "unavailable", "reason": "stale"},
        )
        # Match 4: postponed -> excluded_postponed_or_ineligible.
        r4 = _record(
            4, "Premier League", "Brentford FC", "Hull City AFC", ko4, ko4 - timedelta(hours=6),
            {"1": 1.8, "X": 3.2, "2": 3.6},
            {"status": "ready", "forecast_generated_at": (ko4 - timedelta(hours=6)).isoformat(),
             "probabilities": {"home_win": 0.5, "draw": 0.25, "away_win": 0.25}},
        )
        # Match 5: audited played date differs from kickoff date -> excluded_date_changed_after_capture.
        r5 = _record(
            5, "Premier League", "Leeds United FC", "Sunderland AFC", ko5, ko5 - timedelta(hours=6),
            {"1": 1.8, "X": 3.2, "2": 3.6},
            {"status": "ready", "forecast_generated_at": (ko5 - timedelta(hours=6)).isoformat(),
             "probabilities": {"home_win": 0.5, "draw": 0.25, "away_win": 0.25}},
        )

        audited = _FakeAuditedResults({"Premier League": [
            {"competition": "Premier League", "season": "2026-27", "date": "2027-01-02",
             "home": "Arsenal FC", "away": "Chelsea FC", "ft_home": "2", "ft_away": "1",
             "prediction_eligible": "1", "score_basis": "league_regular_time", "quality_flag": ""},
            {"competition": "Premier League", "season": "2026-27", "date": "2027-01-03",
             "home": "Liverpool FC", "away": "Everton FC", "ft_home": "1", "ft_away": "0",
             "prediction_eligible": "1", "score_basis": "league_regular_time", "quality_flag": ""},
            {"competition": "Premier League", "season": "2026-27", "date": "2027-01-04",
             "home": "Chelsea FC", "away": "Fulham FC", "ft_home": "0", "ft_away": "0",
             "prediction_eligible": "1", "score_basis": "league_regular_time", "quality_flag": ""},
            {"competition": "Premier League", "season": "2026-27", "date": "2027-01-05",
             "home": "Brentford FC", "away": "Hull City AFC", "ft_home": "", "ft_away": "",
             "prediction_eligible": "0", "score_basis": "league_regular_time", "quality_flag": "postponed"},
            {"competition": "Premier League", "season": "2026-27", "date": "2027-01-08",
             "home": "Leeds United FC", "away": "Sunderland AFC", "ft_home": "1", "ft_away": "1",
             "prediction_eligible": "1", "score_basis": "league_regular_time", "quality_flag": ""},
        ]})

        with tempfile.TemporaryDirectory() as folder:
            self._write_run(Path(folder), "r1.json", [r1_early, r2, r3, r4, r5])
            self._write_run(Path(folder), "r2.json", [r1_late])
            report = blend.evaluate_blend(
                Path(folder),
                as_of=datetime(2027, 6, 30, 12, 0, tzinfo=ISTANBUL),
                results=audited,
            )

        self.assertEqual(report["status"], "evaluated")
        self.assertEqual(report["eligible_settled"], 1)
        self.assertEqual(report["counts"]["excluded_overround_out_of_range"], 1)
        self.assertEqual(report["counts"]["excluded_missing_forecast"], 1)
        self.assertEqual(report["counts"]["excluded_postponed_or_ineligible"], 1)
        self.assertEqual(report["counts"]["excluded_date_changed_after_capture"], 1)
        self.assertEqual(report["missing_forecast_reasons"], {"stale": 1})
        # Verify late capture (0.60 home prob) was used, not early (0.40).
        self.assertAlmostEqual(report["metrics"]["model_log_loss"], -math.log(0.60), places=9)
        self.assertEqual(report["metrics"]["bootstrap"]["ci_level"], 0.975)
        self.assertEqual(report["metrics"]["bootstrap"]["seed"], 42)
        self.assertEqual(report["decision"], "NOT_SUPPORTED")


if __name__ == "__main__":
    unittest.main()
