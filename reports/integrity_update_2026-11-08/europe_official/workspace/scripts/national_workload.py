"""Source-bound national minutes joined to TFF clubs by stable player ID."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import date

from train_goal_model import ROOT

FOLDER = ROOT / "data/national_workload"


def load_minutes():
    report = json.loads((FOLDER / "report.json").read_text(encoding="utf-8"))
    path = FOLDER / "player_minutes.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != report["csv_sha256"]:
        raise ValueError("National player minutes differ from the source report")
    by_player = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            row["played_on"] = date.fromisoformat(row["date"])
            row["minutes"] = int(row["minutes"])
            by_player[row["player_id"]].append(row)
    return by_player, report


def player_load(player_id, day, by_player, window):
    return sum(row["minutes"] for row in by_player.get(player_id, [])
               if 0 < (day - row["played_on"]).days <= window)


def national_player_context(slug, home_id, away_id, match_date):
    if not (FOLDER / "report.json").exists():
        return {"status": "unavailable", "reason": "National player minutes not built"}
    by_player, report = load_minutes()
    snapshot = date.fromisoformat(report["index_snapshot_utc"][:10])
    if not 0 <= (match_date - snapshot).days <= 7:
        return {"status": "unavailable", "reason": "National archive snapshot is outside the seven-day reporting window"}
    folder = ROOT / "data" / slug
    source = folder / "lineups_2026-27.csv"
    lineup_report = json.loads((folder / "lineups_2026-27_report.json").read_text(encoding="utf-8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != lineup_report["lineup_csv_sha256"]:
        raise ValueError("Club lineups differ from their source report")
    with source.open(encoding="utf-8", newline="") as handle:
        lineups = [r for r in csv.DictReader(handle) if r["date"] < str(match_date)]
    output = {"status": "partial_observed_player_workload", "national_teams": report["national_teams"],
              "archive_through": report["through"], "archive_snapshot_utc": report["index_snapshot_utc"],
              "national_source_sha256": report["csv_sha256"],
              "lineup_source_sha256": lineup_report["lineup_csv_sha256"],
              "lineup_basis": "latest recorded club starting XI; future lineup is not inferred",
              "active_in_score_forecast": False, "limitations": report["limitations"]}
    experiment_path = ROOT / "data/model" / f"{slug}_national_workload.json"
    if experiment_path.exists():
        experiment = json.loads(experiment_path.read_text(encoding="utf-8"))
        if (experiment["national_minutes_sha256"] != report["csv_sha256"] or
                experiment["lineup_hashes"]["2026-27"] != lineup_report["lineup_csv_sha256"] or
                experiment["score_data_sha256"] != hashlib.sha256((folder / "matches_verified.csv").read_bytes()).hexdigest()):
            raise ValueError("National workload experiment and its sources differ")
        output["experiment"] = {key: experiment[key] for key in
                                ("selected_weight", "test_baseline", "test_workload", "active_in_score_forecast")}
    for side, team_id in (("home", home_id), ("away", away_id)):
        candidates = [r for r in lineups if r["team_id"] == team_id]
        if not candidates:
            output[side] = {"status": "no_sourced_club_lineup"}
            continue
        latest = max(r["date"] for r in candidates)
        squad = [r for r in candidates if r["date"] == latest]
        if len(squad) != 11 or len({r["player_id"] for r in squad}) != 11:
            raise ValueError("Latest club XI does not have 11 distinct players")
        observed = []
        for player in squad:
            player_id = player["player_id"]
            if player_id not in by_player:
                continue
            prior = [r for r in by_player[player_id] if r["played_on"] < match_date and r["minutes"] > 0]
            observed.append({"player_id": player_id, "player": player["player"],
                             "national_minutes_14d": player_load(player_id, match_date, by_player, 14),
                             "national_minutes_28d": player_load(player_id, match_date, by_player, 28),
                             "last_national_appearance": max(r["date"] for r in prior) if prior else None})
        output[side] = {"lineup_date": latest, "lineup_match_id": squad[0]["tff_match_id"],
                        "observed_players": observed, "players_without_national_coverage": 11 - len(observed),
                        "observed_minutes_14d": sum(r["national_minutes_14d"] for r in observed),
                        "observed_minutes_28d": sum(r["national_minutes_28d"] for r in observed)}
    return output
