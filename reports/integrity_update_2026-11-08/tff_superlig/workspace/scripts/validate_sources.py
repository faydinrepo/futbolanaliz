"""Cross-check selected OpenFootball matches against independent StatsBomb open data.

This checks displayed scores only. It does not establish a 90-minute result
for knockout matches or validate every fixture in the full data pool.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    ("FIFA World Cup", "2022", "SB01.json", "43/106"),
    ("Copa América", "2024", "SB02.json", "223/282"),
    ("UEFA EURO", "2024", "SB03.json", "55/282"),
    ("Bundesliga", "2023-24", "SB04.json", "9/281"),
]


def normalize(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", plain).strip()


def similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, normalize(left), normalize(right)).ratio()


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def main() -> None:
    rows = read_csv(ROOT / "data/pilot_matches.csv") + read_csv(ROOT / "data/backfill/matches.csv")
    checks = []
    for competition, season, filename, source_key in SOURCES:
        local = [row for row in rows if row["competition"] == competition
                 and row["season"] == season and row["ft_home"]]
        source = json.loads((ROOT / "data/validation/statsbomb" / filename).read_text(encoding="utf-8"))
        used = set()
        for match in source:
            sb_date = date.fromisoformat(match["match_date"])
            home = match["home_team"]["home_team_name"]
            away = match["away_team"]["away_team_name"]
            choices = []
            for row in local:
                row_id = (row["source_id"], row["source_line"])
                if row_id in used or abs((date.fromisoformat(row["date"]) - sb_date).days) > 1:
                    continue
                direct = (similarity(home, row["home"]) + similarity(away, row["away"])) / 2
                reverse = (similarity(home, row["away"]) + similarity(away, row["home"])) / 2
                choices.append((max(direct, reverse), reverse > direct, row))
            choices.sort(key=lambda item: item[0], reverse=True)
            if not choices or choices[0][0] < 0.65:
                checks.append({"competition": competition, "season": season,
                               "statsbomb_id": match["match_id"], "statsbomb_date": str(sb_date),
                               "openfootball_date": "", "home": home, "away": away,
                               "similarity": "", "match_margin": "", "swapped": "", "score_equal": "",
                               "status": "unmatched", "statsbomb_source": source_key,
                               "openfootball_source_id": "", "openfootball_source_line": ""})
                continue
            score_similarity, swapped, row = choices[0]
            margin = score_similarity - choices[1][0] if len(choices) > 1 else 1.0
            row_id = (row["source_id"], row["source_line"])
            used.add(row_id)
            open_score = ((int(row["ft_away"]), int(row["ft_home"])) if swapped
                          else (int(row["ft_home"]), int(row["ft_away"])))
            same_score = open_score == (match["home_score"], match["away_score"])
            checks.append({"competition": competition, "season": season,
                           "statsbomb_id": match["match_id"], "statsbomb_date": str(sb_date),
                           "openfootball_date": row["date"], "home": home, "away": away,
                           "similarity": f"{score_similarity:.3f}",
                           "match_margin": f"{margin:.3f}", "swapped": int(swapped),
                           "score_equal": int(same_score),
                           "status": ("ambiguous" if margin < 0.08 else
                                      "verified" if same_score else "score_conflict"),
                           "statsbomb_source": source_key,
                           "openfootball_source_id": row["source_id"],
                           "openfootball_source_line": row["source_line"]})

    output = ROOT / "data/validation/score_crosscheck.csv"
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(checks[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(checks)
    status = {key: sum(row["status"] == key for row in checks)
              for key in ("verified", "score_conflict", "ambiguous", "unmatched")}
    print(f"{len(checks)} checks: {status}; output: {output}")


if __name__ == "__main__":
    main()
