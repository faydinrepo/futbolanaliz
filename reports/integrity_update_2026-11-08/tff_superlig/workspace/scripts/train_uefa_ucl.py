"""Backtest UCL group/league-phase 90-minute scores without knockout contamination."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date

from build_pilot import ROOT
from train_goal_model import run, summarize


SOURCE = ROOT / "data/uefa_history/matches.csv"
LEAGUE = "UEFA Champions League"


def main() -> None:
    matches = []
    with SOURCE.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["competition"] != LEAGUE:
                continue
            if not row["stage"].startswith(("Group", "Gruppe", "League,")):
                continue
            if not row["ft_home"] or not row["ft_away"]:
                continue
            matches.append({"competition": LEAGUE, "season": row["season"],
                            "date": row["date"], "match_date": date.fromisoformat(row["date"]),
                            "home": row["home"], "away": row["away"],
                            "goals_home": int(row["ft_home"]), "goals_away": int(row["ft_away"]),
                            "source_id": row["source_id"], "source_line": row["source_line"]})
    matches.sort(key=lambda row: (row["match_date"], row["home"], row["away"]))
    candidates = []
    for prior in (5.0, 10.0, 20.0, 40.0):
        for half_life in (180.0, 365.0, 730.0):
            predictions, _ = run(matches, prior, half_life, (LEAGUE,))
            for temperature in (0.85, 0.95, 1.0, 1.05, 1.15, 1.30):
                loss = summarize(predictions, "2024-25", temperature)["all"]["log_loss"]
                candidates.append((loss, prior, half_life, temperature))
    validation_loss, prior, half_life, temperature = min(candidates)
    predictions, leagues = run(matches, prior, half_life, (LEAGUE,))
    metrics = {"model": "ucl_group_league_phase_poisson_v1",
               "training_seasons": ["2021-22", "2022-23", "2023-24"],
               "validation_season": "2024-25", "test_season": "2025-26",
               "selected_on_validation": {"prior_goals": prior, "half_life_days": half_life,
                                          "temperature": temperature, "log_loss": validation_loss},
               "validation": summarize(predictions, "2024-25", temperature),
               "test": summarize(predictions, "2025-26", temperature),
               "rows_by_season": {season: sum(row["season"] == season for row in matches)
                                  for season in sorted({row["season"] for row in matches})},
               "limitations": ["Group/league phase only; knockout and advancement are excluded.",
                               "OpenFootball is a single score origin here; current 2026-27 scores are not independently verified.",
                               "Club aliases, lineup, injury, corner and xG features are absent."]}
    output = ROOT / "data/model"
    output.mkdir(exist_ok=True)
    (output / "ucl_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    artifact = {"model": metrics["model"], "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                "prior_goals": prior, "half_life_days": half_life, "temperature": temperature,
                "state": leagues[LEAGUE].export(),
                "research_only": True,
                "reason": "Current 2026-27 UCL scores are single-source and have not been independently checked"}
    (output / "ucl_model_research.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "ucl_backtest.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(predictions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(predictions)
    print(json.dumps({"rows_by_season": metrics["rows_by_season"],
                      "selected": metrics["selected_on_validation"],
                      "test": metrics["test"]["all"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
