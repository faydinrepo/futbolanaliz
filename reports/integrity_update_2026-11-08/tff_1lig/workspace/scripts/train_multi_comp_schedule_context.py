"""Test TFF league rest plus historical cup/UEFA dates as a workload lower bound."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date

from train_goal_model import ROOT
from train_schedule_context import WEIGHTS, chronological_rows, evaluate, load_league


CUP_SEASONS = ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26")
UEFA_NAMES = {"Beşiktaş (TUR)": "3590", "Fenerbahçe (TUR)": "3592",
              "Galatasaray (TUR)": "3604", "Galatasaray SK (TUR)": "3604",
              "Sivasspor (TUR)": "74", "Trabzonspor (TUR)": "3596",
              "İstanbul Başakşehir (TUR)": "3665"}


def external_dates() -> tuple[dict[str, list[date]], dict]:
    dates: dict[str, set[date]] = defaultdict(set)
    sources = {}
    cup_counts = {}
    for season in CUP_SEASONS:
        path = ROOT / "data/tff_cup" / f"matches_{season}.csv"
        manifest = json.loads((ROOT / "data/tff_cup" / f"manifest_{season}.json").read_text(encoding="utf-8"))
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["csv_sha256"]:
            raise ValueError(f"Cup source changed: {season}")
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        if len(rows) != manifest["fixtures"]:
            raise ValueError(f"Cup fixture count changed: {season}")
        completed = [row for row in rows if row["status"] == "displayed_result"]
        for row in completed:
            for team in (row["home_id"], row["away_id"]):
                if team:
                    dates[team].add(date.fromisoformat(row["date"]))
        cup_counts[season] = len(completed)
        sources[f"cup_{season}"] = manifest["csv_sha256"]
    uefa_path = ROOT / "data/uefa_history/matches.csv"
    uefa_report = json.loads((ROOT / "data/uefa_history/quality_report.json").read_text(encoding="utf-8"))
    # The fixed archive is read separately from the licensed TFF tables.
    with uefa_path.open(encoding="utf-8", newline="") as handle:
        uefa_rows = list(csv.DictReader(handle))
    uefa_counts = defaultdict(int)
    unmapped = set()
    for row in uefa_rows:
        if not row["ft_home"] or not row["ft_away"]:
            continue
        for name in (row["home"], row["away"]):
            if name.endswith("(TUR)"):
                team_id = UEFA_NAMES.get(name)
                if team_id:
                    dates[team_id].add(date.fromisoformat(row["date"]))
                    uefa_counts[row["season"]] += 1
                else:
                    unmapped.add(name)
    if unmapped:
        raise ValueError(f"Unmapped Turkish UEFA clubs: {sorted(unmapped)}")
    sources["uefa_history_csv_sha256"] = hashlib.sha256(uefa_path.read_bytes()).hexdigest()
    return {team: sorted(days) for team, days in dates.items()}, {
        "source_sha256": sources, "cup_completed_matches_by_season": cup_counts,
        "turkish_club_uefa_appearances_by_season": dict(uefa_counts),
        "uefa_history_report": {field: uefa_report[field] for field in
                                ("rows", "scored", "files", "independent_score_checks")}}


def train(league: str) -> dict:
    matches, base, digest = load_league(league)
    extra, coverage = external_dates()
    rows = chronological_rows(matches, base["prior_goals"], base["half_life_days"], extra)
    candidates = [(evaluate(rows, "2024-25", base["temperature"], rest, count)["one_x_two_log_loss"],
                   rest, count) for rest in WEIGHTS for count in WEIGHTS]
    _, rest_weight, count_weight = min(candidates)
    baseline = evaluate(rows, "2025-26", base["temperature"], 0.0, 0.0)
    selected = evaluate(rows, "2025-26", base["temperature"], rest_weight, count_weight)
    improved = (selected["one_x_two_log_loss"] + 1e-4 < baseline["one_x_two_log_loss"] and
                selected["exact_score_log_loss"] + 1e-4 < baseline["exact_score_log_loss"])
    output = {"model": "tff_league_cup_uefa_schedule_experiment_v1", "league": league,
              "source_data_sha256": digest, "selected_on_validation": {
                  "rest_weight": rest_weight, "congestion_weight": count_weight,
                  "one_x_two_log_loss": min(candidates)[0]},
              "test_baseline": baseline, "test_schedule": selected,
              "heldout_both_metrics_improve": improved,
              "active_in_score_forecast": False, "coverage": coverage,
              "limitations": ["2025/26 UEFA Europa and Conference league phase absent from open archive",
                              "Date-only experiment excludes player minutes; separate Turkey-minute experiment available",
                              "Foreign national-team appearances/minutes and travel absent",
                              "Cup displayed results do not establish 90-minute goal scores",
                              "Workload dates are a lower bound, not a causal fatigue measurement"]}
    path = ROOT / "data/model" / ("tff_superlig" if league == "Süper Lig" else "tff_1lig")
    output_path = path.with_name(path.name + "_multi_comp_schedule.json")
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(output_path), "baseline": baseline, "schedule": selected,
            "heldout_both_metrics_improve": improved, "active_in_score_forecast": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=("Süper Lig", "Türkiye 1. Lig"), required=True)
    args = parser.parse_args()
    print(json.dumps(train(args.league), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
