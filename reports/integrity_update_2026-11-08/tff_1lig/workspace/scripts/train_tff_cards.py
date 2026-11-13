"""Backtest a separate time-ordered TFF yellow-card count model."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRIOR_GAMES = 20.0
LEAGUE_PRIOR_TEAM_GAMES = 40.0
LEAGUE_PRIOR_YELLOW = 2.0


def poisson_at_least(rate: float, threshold: int) -> float:
    return 1 - sum(math.exp(-rate) * rate ** k / math.factorial(k)
                   for k in range(threshold))


class RunningCards:
    def __init__(self) -> None:
        self.yellow = 0.0
        self.team_games = 0.0
        self.teams: dict[str, dict[str, float]] = {}
        self.last_date: date | None = None

    def league_rate(self) -> float:
        return ((LEAGUE_PRIOR_TEAM_GAMES * LEAGUE_PRIOR_YELLOW + self.yellow)
                / (LEAGUE_PRIOR_TEAM_GAMES + self.team_games))

    def predict(self, home_id: str, away_id: str) -> tuple[float, float, float]:
        league_rate = self.league_rate()
        rates = []
        for team_id in (home_id, away_id):
            team = self.teams.get(team_id, {"yellow": 0.0, "games": 0.0})
            rates.append((PRIOR_GAMES * league_rate + team["yellow"])
                         / (PRIOR_GAMES + team["games"]))
        return rates[0], rates[1], 2 * league_rate

    def update(self, row: dict) -> None:
        for side in ("home", "away"):
            team = self.teams.setdefault(row[f"{side}_id"], {"yellow": 0.0, "games": 0.0})
            value = int(row[f"yellow_{side}"])
            team["yellow"] += value
            team["games"] += 1
            self.yellow += value
            self.team_games += 1
        self.last_date = date.fromisoformat(row["date"])

    def export(self) -> dict:
        return {"last_date": str(self.last_date), "yellow": self.yellow,
                "team_games": self.team_games, "teams": self.teams}

    @classmethod
    def restore(cls, data: dict) -> "RunningCards":
        model = cls()
        model.last_date = date.fromisoformat(data["last_date"])
        model.yellow = data["yellow"]
        model.team_games = data["team_games"]
        model.teams = data["teams"]
        return model


def read_rows(slug: str, season: str) -> tuple[list[dict], str, dict]:
    folder = ROOT / "data" / slug
    path = folder / f"events_{season}.csv"
    report = json.loads((folder / f"events_{season}_report.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != report["match_csv_sha256"]:
        raise ValueError(f"Event table differs from its pinned report: {path}")
    if report["fixture_data_sha256"] != hashlib.sha256(
            (folder / "matches_verified.csv").read_bytes()).hexdigest():
        raise ValueError("TFF fixtures changed; rebuild event tables")
    with path.open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file)
                if row["status"] == "complete" and row["unknown_card_events"] == "0"]
    return rows, digest, report


def evaluate(rows: list[dict], model: RunningCards) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["date"]].append(row)
    observed = []
    for day in sorted(groups):
        day_predictions = []
        for row in groups[day]:
            home, away, baseline = model.predict(row["home_id"], row["away_id"])
            total = int(row["yellow_home"]) + int(row["yellow_away"])
            rate = home + away
            day_predictions.append({"total": total, "rate": rate, "baseline": baseline,
                                    "over_4_5": poisson_at_least(rate, 5),
                                    "baseline_over_4_5": poisson_at_least(baseline, 5)})
        observed.extend(day_predictions)
        for row in groups[day]:
            model.update(row)
    if not observed:
        raise ValueError("No complete card-labelled test matches")
    def loss(rate: float, count: int) -> float:
        return rate - count * math.log(rate) + math.lgamma(count + 1)
    n = len(observed)
    return {"matches": n,
            "poisson_log_loss": sum(loss(row["rate"], row["total"]) for row in observed) / n,
            "baseline_log_loss": sum(loss(row["baseline"], row["total"]) for row in observed) / n,
            "total_cards_mae": sum(abs(row["rate"] - row["total"]) for row in observed) / n,
            "baseline_total_cards_mae": sum(abs(row["baseline"] - row["total"]) for row in observed) / n,
            "over_4_5_brier": sum((row["over_4_5"] - int(row["total"] >= 5)) ** 2
                                  for row in observed) / n,
            "baseline_over_4_5_brier": sum((row["baseline_over_4_5"]
                                             - int(row["total"] >= 5)) ** 2
                                            for row in observed) / n}


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), default="superlig")
    args = parser.parse_args()
    slug = "tff_superlig" if args.competition == "superlig" else "tff_1lig"
    league = "Süper Lig" if args.competition == "superlig" else "Türkiye 1. Lig"
    historical, historical_hash, historical_report = read_rows(slug, "2025-26")
    current, current_hash, current_report = read_rows(slug, "2026-27")
    historical.sort(key=lambda row: (row["date"], row["tff_match_id"]))
    current.sort(key=lambda row: (row["date"], row["tff_match_id"]))
    # First two thirds of the previous season build team state. The final
    # third is held out and predicted day by day before its card labels update.
    split = len(historical) * 2 // 3
    split_day = historical[split]["date"]
    train = [row for row in historical if row["date"] < split_day]
    test = [row for row in historical if row["date"] >= split_day]
    if len(train) < 100 or len(test) < 50:
        raise ValueError("Too few complete card-labelled matches for a held-out test")
    model = RunningCards()
    evaluate(train, model)
    test_metrics = evaluate(test, model)
    evaluate(current, model)
    artifact = {"model": "tff_yellow_cards_poisson_v1", "league": league,
                "target": "TFF official yellow-card event entries in regular time",
                "train_period": f"{train[0]['date']} through {train[-1]['date']}",
                "test_period": f"{test[0]['date']} through {test[-1]['date']}",
                "test": test_metrics, "historical_event_sha256": historical_hash,
                "current_event_sha256": current_hash,
                "current_player_event_sha256": current_report["player_csv_sha256"],
                "historical_coverage": historical_report["status"],
                "current_coverage": current_report["status"],
                "state": model.export(),
                "limitations": ["No referee, lineup, derby, or player-card features",
                                "No market-odds edge established",
                                "Use only while current event source and score fixture are fresh"]}
    output = ROOT / "data/model" / f"{slug}_cards.json"
    output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "test": test_metrics,
                      "last_date": str(model.last_date)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
