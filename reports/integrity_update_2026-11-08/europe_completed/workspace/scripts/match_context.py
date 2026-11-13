"""Timestamp-safe descriptive match history for forecast reports."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date
from pathlib import Path

from train_schedule_context import LEAGUE_SLUG, schedule_features
from uefa_schedule import enrich_tff_schedule
from national_workload import national_player_context


ROOT = Path(__file__).resolve().parents[1]


def summarize_games(rows: list[dict], team: str) -> dict:
    wins = draws = losses = goals_for = goals_against = 0
    for row in rows:
        home = row["home"] == team
        own = row["ft_home"] if home else row["ft_away"]
        other = row["ft_away"] if home else row["ft_home"]
        goals_for += own
        goals_against += other
        wins += own > other
        draws += own == other
        losses += own < other
    return {"matches": len(rows), "wins": wins, "draws": draws, "losses": losses,
            "goals_for": goals_for, "goals_against": goals_against}


def match_context(source: Path, league: str, home: str, away: str,
                  match_date: date, is_tff: bool, source_sha256: str) -> dict:
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_sha256:
        raise ValueError("Match history source differs from the score model")
    with source.open(encoding="utf-8", newline="") as file:
        history = []
        for row in csv.DictReader(file):
            if (row["competition"] != league or row["date"] >= str(match_date)
                    or row["prediction_eligible"] != "1"):
                continue
            history.append({"date": row["date"],
                            "home": row["home_id"] if is_tff else row["home"],
                            "away": row["away_id"] if is_tff else row["away"],
                            "home_name": row["home"], "away_name": row["away"],
                            "ft_home": int(row["ft_home"]), "ft_away": int(row["ft_away"])})
    history.sort(key=lambda row: row["date"], reverse=True)
    home_games = [row for row in history if row["home"] == home][:8]
    away_games = [row for row in history if row["away"] == away][:8]
    meetings = [row for row in history
                if {row["home"], row["away"]} == {home, away}][:5]
    direct = [{"date": row["date"], "home": row["home_name"],
               "away": row["away_name"], "score": f"{row['ft_home']}-{row['ft_away']}"}
              for row in meetings]
    output = {"home_last_8_home": summarize_games(home_games, home),
              "away_last_8_away": summarize_games(away_games, away),
              "head_to_head_last_5": direct,
              "psychological_effect": "unmeasured",
              "scope_note": "Historical descriptions; no causal derby or psychology coefficient"}
    schedule_path = (ROOT / "data/model" / f"{LEAGUE_SLUG[league]}_schedule.json"
                     if league in LEAGUE_SLUG else None)
    if schedule_path and schedule_path.exists():
        schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
        if schedule["source_data_sha256"] != source_sha256:
            raise ValueError("Schedule experiment and score source versions differ")
        team_dates: dict[str, list[date]] = {}
        for row in history:
            day = date.fromisoformat(row["date"])
            for team in (row["home"], row["away"]):
                team_dates.setdefault(team, []).append(day)
        for days in team_dates.values():
            days.sort()
        output["schedule"] = {
            **schedule_features(team_dates, home, away, match_date),
            "coverage": schedule["coverage"],
            "active_in_score_forecast": schedule["active_in_score_forecast"],
            "test_matches": schedule["test_schedule"]["matches"],
            "baseline_log_loss": round(schedule["test_baseline"]["one_x_two_log_loss"], 4),
            "schedule_log_loss": round(schedule["test_schedule"]["one_x_two_log_loss"], 4)}
        if is_tff:
            output["all_competition_schedule"] = enrich_tff_schedule(
                home, away, match_date, team_dates)
            output["national_player_workload"] = national_player_context(
                LEAGUE_SLUG[league], home, away, match_date)
            multi_path = ROOT / "data/model" / f"{LEAGUE_SLUG[league]}_multi_comp_schedule.json"
            if multi_path.exists():
                multi = json.loads(multi_path.read_text(encoding="utf-8"))
                if multi["source_data_sha256"] != source_sha256:
                    raise ValueError("Multi-competition schedule test and score source versions differ")
                output["multi_comp_schedule_test"] = {
                    "active_in_score_forecast": multi["active_in_score_forecast"],
                    "test_matches": multi["test_schedule"]["matches"],
                    "baseline_log_loss": round(multi["test_baseline"]["one_x_two_log_loss"], 4),
                    "schedule_log_loss": round(multi["test_schedule"]["one_x_two_log_loss"], 4),
                    "limitations": multi["limitations"]}
    if is_tff:
        slug = "tff_superlig" if league == "Süper Lig" else "tff_1lig"
        path = ROOT / "data/model" / f"{slug}_context.json"
        if path.exists():
            experiment = json.loads(path.read_text(encoding="utf-8"))
            if experiment["score_data_sha256"] != source_sha256:
                raise ValueError("Match context experiment and source versions differ")
            output["tested_adjustment"] = {
                "active_in_score_forecast": experiment["active_in_score_forecast"],
                "baseline_test_log_loss": round(experiment["test_baseline"]["one_x_two_log_loss"], 4),
                "context_test_log_loss": round(experiment["test_context"]["one_x_two_log_loss"], 4),
                "test_matches": experiment["test_context"]["matches"]}
        lineup_path = ROOT / "data/model" / f"{slug}_lineup_impact.json"
        if lineup_path.exists():
            experiment = json.loads(lineup_path.read_text(encoding="utf-8"))
            if experiment["score_data_sha256"] != source_sha256:
                raise ValueError("Lineup experiment and score source versions differ")
            folder = ROOT / "data" / slug
            for season, digest in experiment["lineup_hashes"].items():
                if hashlib.sha256((folder / f"lineups_{season}.csv").read_bytes()).hexdigest() != digest:
                    raise ValueError("Lineup experiment and lineup sources differ")
            output["official_lineup_test"] = {
                "active_in_score_forecast": experiment["active_in_score_forecast"],
                "selected_weight": experiment["selected_on_2025_26_validation"]["weight"],
                "test_matches": experiment["test_2026_27_lineup"]["matches"],
                "baseline_log_loss": round(experiment["test_2026_27_baseline"]["one_x_two_log_loss"], 4),
                "lineup_log_loss": round(experiment["test_2026_27_lineup"]["one_x_two_log_loss"], 4)}
        player_path = ROOT / "data/model" / f"{slug}_player_context.json"
        if player_path.exists():
            experiment = json.loads(player_path.read_text(encoding="utf-8"))
            if experiment["score_data_sha256"] != source_sha256:
                raise ValueError("Player experiment and score source versions differ")
            for season, digest in experiment["lineup_hashes"].items():
                if hashlib.sha256((ROOT / "data" / slug / f"lineups_{season}.csv").read_bytes()).hexdigest() != digest:
                    raise ValueError("Player experiment and official lineup data differ")
            output["player_context_test"] = {
                "active_in_score_forecast": experiment["active_in_score_forecast"],
                "selected_weight": experiment["selected_on_2025_26_validation"]["weight"],
                "test_matches": experiment["test_2026_27_player"]["matches"],
                "baseline_log_loss": round(experiment["test_2026_27_baseline"]["one_x_two_log_loss"], 4),
                "player_log_loss": round(experiment["test_2026_27_player"]["one_x_two_log_loss"], 4)}
    return output
