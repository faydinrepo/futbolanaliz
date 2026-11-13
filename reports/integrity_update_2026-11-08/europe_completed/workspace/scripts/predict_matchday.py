"""Print readable research forecasts for every supported fixture on a date."""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
SOURCES = (ROOT / "data/matches_curated.csv",
           ROOT / "data/tff_superlig/matches_verified.csv",
           ROOT / "data/tff_1lig/matches_verified.csv")
LEAGUES = {"Premier League", "Championship", "La Liga", "Bundesliga",
           "Serie A", "Ligue 1", "Süper Lig", "Türkiye 1. Lig"}


def fixtures_on(day: date) -> list[dict]:
    rows = []
    for source in SOURCES:
        with source.open(encoding="utf-8", newline="") as file:
            rows.extend(row for row in csv.DictReader(file)
                        if row["date"] == str(day) and row["season"] == "2026-27"
                        and row["competition"] in LEAGUES and not row["ft_home"])
    return sorted(rows, key=lambda row: (row.get("time", ""), row["competition"], row["home"]))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat,
                        default=datetime.now(ZoneInfo("Europe/Istanbul")).date())
    parser.add_argument("--league", help="Limit the report to one supported league")
    args = parser.parse_args()
    fixtures = [row for row in fixtures_on(args.date)
                if not args.league or row["competition"] == args.league]
    if not fixtures:
        print(f"{args.date}: kaynaklarda açık maç bulunamadı.")
        return
    for row in fixtures:
        command = [sys.executable, str(ROOT / "scripts/predict_goal.py"),
                   "--league", row["competition"], "--home", row["home"],
                   "--away", row["away"], "--date", str(args.date), "--format", "text"]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        print(f"\n{'=' * 72}")
        if result.returncode:
            reason = result.stderr.strip().split("error: ")[-1]
            print(f"{row['home']} - {row['away']}: tahmin atlandı — {reason}")
        else:
            print(result.stdout.strip())


if __name__ == "__main__":
    main()
