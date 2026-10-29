"""Verify prequential learning, daily isolation and prospective snapshot guards."""

import hashlib
import json
import math
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adaptive_score_model import AdaptiveScoreMixture, RHO_GRID
from evaluate_goal_model import replay
from low_score_model import low_score_probabilities
from predict_adaptive_goal import save_snapshot, validate_prematch, valid_snapshots
from train_adaptive_score_model import enrich_mixture, replay_mixture
import train_adaptive_score_model as training


def match(day, home="A", away="B", gh=2, ga=1, season="2026-27"):
    return {"competition": "Test", "season": season, "date": day, "match_date": date.fromisoformat(day),
            "home": home, "away": away, "goals_home": gh, "goals_away": ga, "source_id": day, "source_line": "1"}


class AdaptiveScoreTest(unittest.TestCase):
    def test_cold_start_is_exactly_the_baseline_score_law(self):
        model = AdaptiveScoreMixture()
        forecast = model.forecast(date(2026, 8, 1), 1.5, 1.1, 0.85)
        probabilities, scores = low_score_probabilities(1.5, 1.1, 0.85, 0)
        self.assertEqual(forecast["scores"], scores)
        self.assertEqual(forecast["weights"][RHO_GRID.index(0)], 1)
        self.assertEqual(forecast["effective_games"], 0)
        for a, b in zip(forecast["probabilities"], probabilities):
            self.assertAlmostEqual(a, b)

    def test_probability_law_is_normalized_after_learning(self):
        model = AdaptiveScoreMixture()
        model.observe_day(date(2026, 8, 1), [[0.2] * len(RHO_GRID)])
        forecast = model.forecast(date(2026, 8, 2), 1.5, 1.1, 0.85)
        self.assertAlmostEqual(sum(forecast["weights"]), 1)
        self.assertAlmostEqual(sum(p for _, _, p in forecast["scores"]), 1)
        self.assertAlmostEqual(sum(forecast["probabilities"]), 1)
        self.assertAlmostEqual(forecast["probabilities"][1], sum(p for h, a, p in forecast["scores"] if h == a))

    def test_better_expert_gains_weight_but_sparse_evidence_is_shrunk(self):
        model = AdaptiveScoreMixture()
        likelihood = [0.1] * len(RHO_GRID)
        likelihood[0] = 0.9
        model.observe_day(date(2026, 8, 1), [likelihood])
        weights = model.weights(date(2026, 8, 2))
        self.assertGreater(weights[0], weights[1])
        self.assertGreater(weights[model.null_index], 0.96)

    def test_old_evidence_decays_and_returns_weight_to_the_baseline(self):
        model = AdaptiveScoreMixture()
        likelihood = [0.1] * len(RHO_GRID)
        likelihood[0] = 0.9
        model.observe_day(date(2026, 8, 1), [likelihood] * 20)
        evidence = list(model.evidence)
        first = model.weights(date(2026, 8, 2))[model.null_index]
        later = model.weights(date(2026, 10, 30))[model.null_index]
        self.assertAlmostEqual(model.effective_games, 10)
        for actual, original in zip(model.evidence, evidence):
            self.assertAlmostEqual(actual, original / 2)
        self.assertGreater(later, first)

    def test_same_day_queries_do_not_learn_or_decay_twice(self):
        model = AdaptiveScoreMixture()
        model.observe_day(date(2026, 8, 1), [[0.2] * len(RHO_GRID)])
        a = model.forecast(date(2026, 8, 8), 1.5, 1.1, 0.85)
        state = model.export()
        b = model.forecast(date(2026, 8, 8), 1.5, 1.1, 0.85)
        self.assertEqual(a, b)
        self.assertEqual(state, model.export())

    def test_observed_dates_cannot_be_forecast_or_observed_again(self):
        model = AdaptiveScoreMixture()
        day = date(2026, 8, 1)
        model.observe_day(day, [[0.2] * len(RHO_GRID)])
        with self.assertRaises(ValueError):
            model.forecast(day, 1.5, 1.1, 1)
        with self.assertRaises(ValueError):
            model.observe_day(day, [[0.2] * len(RHO_GRID)])
        with self.assertRaises(ValueError):
            model.forecast(day - timedelta(days=1), 1.5, 1.1, 1)

    def test_invalid_observations_do_not_mutate_state(self):
        model = AdaptiveScoreMixture()
        before = model.export()
        for rows in ([], [[0.1]], [[float("nan")] * len(RHO_GRID)], [[1.2] * len(RHO_GRID)]):
            with self.assertRaises(ValueError):
                model.observe_day(date(2026, 8, 1), rows)
            self.assertEqual(before, model.export())

    def test_invalid_forecast_does_not_advance_model_time(self):
        model = AdaptiveScoreMixture()
        before = model.export()
        with self.assertRaises(ValueError):
            model.forecast(date(2026, 8, 1), -1, 1.1, 1)
        self.assertEqual(before, model.export())

    def test_state_round_trip_preserves_the_next_prediction(self):
        model = AdaptiveScoreMixture()
        model.observe_day(date(2026, 8, 1), [[0.1, 0.2, 0.3, 0.4, 0.25, 0.2, 0.1]])
        restored = AdaptiveScoreMixture.restore(json.loads(json.dumps(model.export())))
        self.assertEqual(model.forecast(date(2026, 8, 8), 1.5, 1.1, 0.85),
                         restored.forecast(date(2026, 8, 8), 1.5, 1.1, 0.85))

    def test_corrupt_states_are_rejected(self):
        state = AdaptiveScoreMixture().export()
        for bad in ({**state, "effective_games": -1}, {**state, "evidence": [math.nan] * len(RHO_GRID)},
                    {**state, "rho_grid": [0]}, {**state, "observed_through": "2026-08-01"}):
            with self.assertRaises(ValueError):
                AdaptiveScoreMixture.restore(bad)

    def test_daily_results_cannot_change_their_own_or_same_day_weights(self):
        rows = [match("2026-08-01"), match("2026-08-01", "C", "D"), match("2026-08-08")]
        raw = replay(rows, 10, 180, "2026-27")
        a, model_a = replay_mixture(raw, 0.85)
        changed = [{**row, "goals_home": 0, "goals_away": 0, "outcome": 1} if row["home"] == "A" and
                   row["date"] == "2026-08-01" else row for row in raw]
        b, _ = replay_mixture(changed, 0.85)
        for first, second in zip(a[:2], b[:2]):
            self.assertEqual(first["probabilities"], second["probabilities"])
            self.assertEqual(first["expert_weights"], second["expert_weights"])
        self.assertNotEqual(a[-1]["expert_weights"], b[-1]["expert_weights"])
        reversed_rows, reversed_model = replay_mixture(list(reversed(raw)), 0.85)
        self.assertEqual(a, reversed_rows)
        self.assertEqual(model_a.export(), reversed_model.export())

    def test_current_outcomes_are_not_used_for_hyperparameter_selection(self):
        rows = [match("2024-08-01", season="2024-25"), match("2025-08-01", season="2025-26"),
                match("2026-08-01"), match("2026-08-08")]
        settings = {"prior_goals": 10, "half_life_days": 180, "temperature": 0.85}
        with patch.object(training, "select_parameters", return_value=settings) as selector:
            with patch.object(training, "select_rho", return_value=(-0.1, [])) as rho_selector:
                fold, result, _ = training.compare_fold(rows, "2026-27", date(2026, 8, 3), 10)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["effective_games_before_match"], 0)
        self.assertTrue(all(row["season"] <= "2025-26" for row in selector.call_args.args[0]))
        self.assertTrue(all(row["season"] == "2025-26" for row in rho_selector.call_args.args[0]))
        self.assertEqual(fold["test_through"], "2026-08-01")

    def test_mixture_metrics_and_markets_use_the_same_score_distribution(self):
        row = replay([match("2026-08-01")], 10, 180, "2026-27")[0]
        model = AdaptiveScoreMixture()
        model.observe_day(date(2026, 7, 1), [[0.1, 0.2, 0.3, 0.4, 0.25, 0.2, 0.1]])
        forecast = model.forecast(date(2026, 8, 1), row["expected_goals_home"], row["expected_goals_away"], 0.85)
        measured = enrich_mixture(row, 0.85, forecast)
        self.assertNotIn("rho", measured)
        self.assertAlmostEqual(measured["over_2_5"], sum(p for h, a, p in forecast["scores"] if h + a >= 3))
        observed = next(p for h, a, p in forecast["scores"] if h == 2 and a == 1)
        self.assertAlmostEqual(measured["score_log_loss"], -math.log(observed))

    def test_completed_and_started_fixtures_cannot_enter_prospective_archive(self):
        generated = datetime(2026, 10, 28, 12, tzinfo=timezone.utc)
        with self.assertRaisesRegex(ValueError, "Completed"):
            validate_prematch({"date": "2026-10-30", "ft_home": "0", "ft_away": "0"}, generated, None)
        with self.assertRaisesRegex(ValueError, "future"):
            validate_prematch({"date": "2026-10-28"}, generated, generated)
        with self.assertRaisesRegex(ValueError, "Same-day"):
            validate_prematch({"date": "2026-10-28"}, generated, None)
        validate_prematch({"date": "2026-10-30"}, generated, None)
        validate_prematch({"date": "2026-10-28"}, generated, generated + timedelta(hours=1))

    def test_archive_is_create_only_and_does_not_overwrite_a_snapshot(self):
        workspace = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=workspace) as folder:
            self.assertTrue(Path(folder).resolve().is_relative_to(workspace))
            with patch("predict_adaptive_goal.uuid.uuid4") as unique:
                unique.return_value.hex = "fixed-id"
                path = save_snapshot({"kind": "prospective_research_forecast", "example": "first"}, Path(folder))
                with self.assertRaises(FileExistsError):
                    save_snapshot({"example": "second"}, Path(folder))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["example"], "first")
            self.assertEqual(len(valid_snapshots(Path(folder))), 1)
            correction = save_snapshot({"kind": "forecast_invalidation", "forecast_path": path.name,
                "forecast_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}, Path(folder))
            self.assertEqual(valid_snapshots(Path(folder)), [])
            correction.write_text(json.dumps({"kind": "forecast_invalidation", "forecast_path": path.name,
                "forecast_sha256": "wrong"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalidation"):
                valid_snapshots(Path(folder))


if __name__ == "__main__":
    unittest.main()
