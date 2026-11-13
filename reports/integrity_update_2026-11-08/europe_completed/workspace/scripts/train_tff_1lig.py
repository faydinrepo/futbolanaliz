"""Train a separate TFF 1. Lig score model with chronological validation/test."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date

from audit_tff_1lig import OUT
from train_goal_model import ROOT, run, summarize


LEAGUE = "Türkiye 1. Lig"


def train_tff(source_folder=OUT, league: str = LEAGUE,
              artifact_prefix: str = "tff_1lig") -> dict:
    source = source_folder / "matches_verified.csv"
    report = json.loads((source_folder / "quality_report.json").read_text(encoding="utf-8"))
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    if source_hash != report["verified_csv_sha256"]:
        raise ValueError("TFF verified table has changed since audit")
    matches = []
    names = {}
    with source.open(encoding="utf-8", newline="") as file:
        for raw in csv.DictReader(file):
            if raw["prediction_eligible"] != "1":
                continue
            names[raw["home_id"]] = raw["home"]
            names[raw["away_id"]] = raw["away"]
            matches.append({"competition": league, "season": raw["season"],
                            "date": raw["date"], "match_date": date.fromisoformat(raw["date"]),
                            "home": raw["home_id"], "away": raw["away_id"],
                            "goals_home": int(raw["ft_home"]), "goals_away": int(raw["ft_away"]),
                            "source_id": f"tff-{raw['tff_match_id']}", "source_line": raw["source_url"]})
    matches.sort(key=lambda row: (row["match_date"], row["home"], row["away"]))
    candidates = []
    for prior in (5.0, 10.0, 20.0, 40.0):
        for half_life in (180.0, 365.0, 730.0):
            predictions, _ = run(matches, prior, half_life, (league,))
            for temperature in (0.85, 0.95, 1.0, 1.05, 1.15, 1.30):
                loss = summarize(predictions, "2024-25", temperature)["all"]["log_loss"]
                candidates.append((loss, prior, half_life, temperature))
    validation_loss, prior, half_life, temperature = min(candidates)
    predictions, leagues = run(matches, prior, half_life, (league,))
    output = ROOT / "data/model"
    output.mkdir(exist_ok=True)
    metrics = {"model": f"{artifact_prefix}_time_ordered_poisson_v1",
               "train_seasons": ["2021-22", "2022-23", "2023-24"],
               "validation_season": "2024-25", "test_season": "2025-26",
               "selected_on_validation": {"prior_goals": prior, "half_life_days": half_life,
                                          "temperature": temperature, "log_loss": validation_loss},
               "validation": summarize(predictions, "2024-25", temperature),
               "test": summarize(predictions, "2025-26", temperature),
               "source_quality_report": str((source_folder / "quality_report.json").relative_to(ROOT)),
               "limitations": ["Official TFF scores have no independent score cross-check in this corpus.",
                               "No-time and known post-earthquake withdrawal results are excluded.",
                               "Corners, injuries, lineups and xG are unavailable; no betting edge has been established."]}
    (output / f"{artifact_prefix}_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    artifact = {"model": metrics["model"], "league": league,
                "data_sha256": source_hash, "prior_goals": prior, "half_life_days": half_life,
                "temperature": temperature, "state": leagues[league].export(),
                "team_names": names, "test_matches": metrics["test"]["all"]["matches"],
                "test_log_loss": metrics["test"]["all"]["log_loss"],
                "test_baseline_log_loss": metrics["test"]["all"]["baseline_log_loss"]}
    (output / f"{artifact_prefix}_model.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / f"{artifact_prefix}_backtest.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(predictions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(predictions)
    result = {"selected": metrics["selected_on_validation"],
              "validation": metrics["validation"]["all"],
              "test": metrics["test"]["all"]}
    return result


def main() -> None:
    print(json.dumps(train_tff(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
