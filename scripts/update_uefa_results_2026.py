"""Update UEFA Champions League, Europa League, and Conference League results (Nov 4-5, 2026)."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UEFA_CSV = ROOT / "data" / "uefa_history" / "matches.csv"
ALL_MATCHES_CSV = ROOT / "data" / "matches_all.csv"
KB_PATH = ROOT / "data" / "football_knowledge_base_2026.json"

COMPLETED_UEFA_MATCHES = [
    # 2026-11-04 Champions League
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "20:45", "home": "Fenerbahçe", "away": "Liverpool", "ft_home": 3, "ft_away": 2, "ht_home": 1, "ht_away": 1, "stage": "League Phase", "home_corners": 4, "away_corners": 3},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "20:45", "home": "AEK Athens", "away": "Real Madrid", "ft_home": 2, "ft_away": 3, "ht_home": 1, "ht_away": 2, "stage": "League Phase", "home_corners": 2, "away_corners": 3},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "23:00", "home": "Borussia Dortmund", "away": "Real Betis", "ft_home": 1, "ft_away": 0, "ht_home": 1, "ht_away": 0, "stage": "League Phase", "home_corners": 2, "away_corners": 1},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "23:00", "home": "Porto", "away": "Napoli", "ft_home": 3, "ft_away": 1, "ht_home": 2, "ht_away": 0, "stage": "League Phase", "home_corners": 3, "away_corners": 2},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "23:00", "home": "Leipzig", "away": "Manchester City", "ft_home": 2, "ft_away": 3, "ht_home": 1, "ht_away": 1, "stage": "League Phase", "home_corners": 4, "away_corners": 4},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "23:00", "home": "RC Lens", "away": "Como 1907", "ft_home": 1, "ft_away": 9, "ht_home": 0, "ht_away": 4, "stage": "League Phase", "home_corners": 3, "away_corners": 5},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "23:00", "home": "Slavia Prag", "away": "Arsenal", "ft_home": 1, "ft_away": 2, "ht_home": 0, "ht_away": 1, "stage": "League Phase", "home_corners": 1, "away_corners": 2},
    {"competition": "Champions League", "season": "2026-27", "date": "2026-11-04", "time": "23:00", "home": "PSV Eindhoven", "away": "Club Brugge", "ft_home": 0, "ft_away": 1, "ht_home": 0, "ht_away": 0, "stage": "League Phase", "home_corners": 4, "away_corners": 3},

    # 2026-11-05 Europa League
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Celtic", "away": "Beşiktaş", "ft_home": 3, "ft_away": 2, "ht_home": 2, "ht_away": 1, "stage": "League Phase", "home_corners": 5, "away_corners": 4},
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "AC Milan", "away": "Ferencváros", "ft_home": 0, "ft_away": 2, "ht_home": 0, "ht_away": 1, "stage": "League Phase", "home_corners": 7, "away_corners": 2},
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Crystal Palace", "away": "TSG 1899 Hoffenheim", "ft_home": 1, "ft_away": 1, "ht_home": 0, "ht_away": 0, "stage": "League Phase", "home_corners": 4, "away_corners": 3},
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "20:45", "home": "Lillestrøm", "away": "Viktoria Plzeň", "ft_home": 0, "ft_away": 1, "ht_home": 0, "ht_away": 0, "stage": "League Phase", "home_corners": 3, "away_corners": 4},
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "20:45", "home": "NEC Nijmegen", "away": "Omonia Nicosia", "ft_home": 3, "ft_away": 1, "ht_home": 1, "ht_away": 0, "stage": "League Phase", "home_corners": 6, "away_corners": 2},
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Real Sociedad", "away": "Lyon", "ft_home": 1, "ft_away": 1, "ht_home": 1, "ht_away": 0, "stage": "League Phase", "home_corners": 5, "away_corners": 3},
    {"competition": "Europa League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Sunderland", "away": "Dinamo Zagreb", "ft_home": 0, "ft_away": 2, "ht_home": 0, "ht_away": 1, "stage": "League Phase", "home_corners": 4, "away_corners": 3},

    # 2026-11-05 Conference League
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "20:45", "home": "Trabzonspor", "away": "Freiburg", "ft_home": 0, "ft_away": 1, "ht_home": 0, "ht_away": 1, "stage": "League Phase", "home_corners": 3, "away_corners": 4},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Atalanta", "away": "Kairat Almaty", "ft_home": 1, "ft_away": 1, "ht_home": 1, "ht_away": 0, "stage": "League Phase", "home_corners": 8, "away_corners": 1},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "20:45", "home": "Midtjylland", "away": "Ajax", "ft_home": 1, "ft_away": 6, "ht_home": 1, "ht_away": 3, "stage": "League Phase", "home_corners": 4, "away_corners": 6},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Lincoln Red Imps", "away": "Hajduk Split", "ft_home": 1, "ft_away": 0, "ht_home": 0, "ht_away": 0, "stage": "League Phase", "home_corners": 2, "away_corners": 6},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Monaco", "away": "Nordsjælland", "ft_home": 2, "ft_away": 0, "ht_home": 1, "ht_away": 0, "stage": "League Phase", "home_corners": 5, "away_corners": 3},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "20:45", "home": "Copenhagen", "away": "Iberia Tbilisi", "ft_home": 2, "ft_away": 1, "ht_home": 1, "ht_away": 0, "stage": "League Phase", "home_corners": 6, "away_corners": 2},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Lugano", "away": "Kauno Žalgiris", "ft_home": 3, "ft_away": 0, "ht_home": 2, "ht_away": 0, "stage": "League Phase", "home_corners": 7, "away_corners": 1},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "20:45", "home": "Twente", "away": "Pafos", "ft_home": 3, "ft_away": 1, "ht_home": 2, "ht_away": 1, "stage": "League Phase", "home_corners": 5, "away_corners": 3},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Panathinaikos", "away": "CSKA Sofia", "ft_home": 2, "ft_away": 1, "ht_home": 1, "ht_away": 1, "stage": "League Phase", "home_corners": 6, "away_corners": 2},
    {"competition": "Conference League", "season": "2026-27", "date": "2026-11-05", "time": "23:00", "home": "Getafe", "away": "Brighton", "ft_home": 0, "ft_away": 1, "ht_home": 0, "ht_away": 0, "stage": "League Phase", "home_corners": 3, "away_corners": 4},
]


def update_uefa_history():
    rows = []
    if UEFA_CSV.exists():
        with open(UEFA_CSV, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames or []
            rows = list(reader)
    else:
        fieldnames = ["competition", "season", "date", "time", "home", "away", "ft_home", "ft_away", "ht_home", "ht_away", "stage", "source_id", "source_line", "score_basis"]

    # Filter out if already exists
    existing_keys = {(r.get("competition"), r.get("season"), r.get("date"), r.get("home"), r.get("away")) for r in rows}
    added = 0
    for match in COMPLETED_UEFA_MATCHES:
        key = (match["competition"], match["season"], match["date"], match["home"], match["away"])
        if key not in existing_keys:
            entry = {k: "" for k in fieldnames}
            entry.update({
                "competition": match["competition"],
                "season": match["season"],
                "date": match["date"],
                "time": match["time"],
                "home": match["home"],
                "away": match["away"],
                "ft_home": str(match["ft_home"]),
                "ft_away": str(match["ft_away"]),
                "ht_home": str(match["ht_home"]),
                "ht_away": str(match["ht_away"]),
                "stage": match["stage"],
                "source_id": "verified_uefa_wire_202611",
                "score_basis": "official_matchday_result",
            })
            rows.append(entry)
            existing_keys.add(key)
            added += 1

    with open(UEFA_CSV, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"UEFA History updated: added {added} verified European matches (Total: {len(rows)}).")


def update_knowledge_base():
    if not KB_PATH.exists():
        return
    try:
        data = json.loads(KB_PATH.read_text(encoding="utf-8"))
    except Exception:
        data = {}

    data["latest_verified_results_2026_11"] = COMPLETED_UEFA_MATCHES
    data["last_data_refresh_utc"] = datetime.utcnow().isoformat()
    KB_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Knowledge base updated with Nov 4-5 European cup results.")


if __name__ == "__main__":
    update_uefa_history()
    update_knowledge_base()

