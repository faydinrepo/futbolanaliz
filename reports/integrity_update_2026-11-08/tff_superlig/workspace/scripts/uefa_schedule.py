"""Descriptive league, UEFA, cup and international-calendar context for TFF clubs."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
INTERNATIONAL_CALENDAR = ROOT / "data/validation/international_windows_2026.json"


def international_window_context(match_date: date) -> dict:
    calendar = json.loads(INTERNATIONAL_CALENDAR.read_text(encoding="utf-8"))
    if calendar["year"] != 2026 or calendar["fatigue_use"] != "calendar_context_only_without_player_minutes":
        raise ValueError("Unexpected international calendar scope")
    if match_date.year != 2026:
        return {"status": "unavailable", "reason": "International calendar covers 2026 only",
                "source_url": calendar["source_url"], "player_appearances_known": False}
    previous = [window for window in calendar["windows"]
                if date.fromisoformat(window["end"]) < match_date]
    current = [window for window in calendar["windows"]
               if date.fromisoformat(window["start"]) <= match_date <= date.fromisoformat(window["end"])]
    selected = current[-1] if current else previous[-1] if previous else None
    return {"status": "calendar_only", "source_url": calendar["source_url"],
            "window": selected,
            "days_since_window_end": ((match_date - date.fromisoformat(selected["end"])).days
                                      if selected and not current else None),
            "player_appearances_known": False}


def enrich_tff_schedule(home_id: str, away_id: str, match_date: date,
                        league_dates: dict[str, list[date]]) -> dict:
    aliases = json.loads((ROOT / "data/validation/uefa_tff_aliases_2026-27.json").read_text(
        encoding="utf-8"))["aliases"]
    source = ROOT / "data/uefa_current.csv"
    report_path = ROOT / "data/uefa_current_report.json"
    curated = ROOT / "data/uefa_curated.csv"
    curated_report = ROOT / "data/uefa_curated_report.json"
    if curated.exists() or curated_report.exists():
        if not curated.exists() or not curated_report.exists():
            raise ValueError("UEFA overlay is incomplete")
        overlay = json.loads(curated_report.read_text(encoding="utf-8"))
        if hashlib.sha256(source.read_bytes()).hexdigest() != overlay["base_sha256"]:
            raise ValueError("UEFA base changed; rebuild the source overlay")
        source, report_path = curated, curated_report
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != report["output_sha256"]:
        raise ValueError("UEFA fixture table differs from its pinned report")
    snapshot_date = date.fromisoformat(report["as_of_utc_date"])
    uefa_status = ("partial_current_season" if 0 <= (match_date - snapshot_date).days <= 7
                   else "unavailable")
    rows = []
    if uefa_status != "unavailable":
        with source.open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
    cup_path = ROOT / "data/tff_cup/matches_2026-27.csv"
    cup_manifest_path = ROOT / "data/tff_cup/manifest_2026-27.json"
    cup_rows = []
    cup_status = "unavailable"
    if cup_path.exists() and cup_manifest_path.exists():
        cup_manifest = json.loads(cup_manifest_path.read_text(encoding="utf-8"))
        if hashlib.sha256(cup_path.read_bytes()).hexdigest() != cup_manifest["csv_sha256"]:
            raise ValueError("TFF cup fixture table differs from its pinned manifest")
        cup_snapshot = date.fromisoformat(cup_manifest["retrieved_utc"][:10])
        if 0 <= (match_date - cup_snapshot).days <= 7:
            with cup_path.open(encoding="utf-8", newline="") as file:
                cup_rows = list(csv.DictReader(file))
            cup_status = "partial_current_season"
    result = {"status": ("partial_current_season" if rows or cup_rows else "unavailable"),
              "source_as_of": str(snapshot_date), "uefa_status": uefa_status,
              "source_sha256": report["output_sha256"], "licence": report.get("licence", "ODbL"),
              "source_note": "Limited cross-source additions; unqueried scores remain single-source; independent upstream origin unproven",
              "attribution_html": report.get("attribution_html"),
              "cup_status": cup_status,
              "cup_source_sha256": (cup_manifest["csv_sha256"] if cup_status != "unavailable" else None),
              "international_player_workload": (
                  "partial_turkey_minutes_in_separate_player_context"
                  if (ROOT / "data/national_workload/report.json").exists()
                  else "unavailable_without_player_appearances"),
              "international_calendar": international_window_context(match_date)}
    for side, team_id in (("home", home_id), ("away", away_id)):
        name = aliases.get(team_id)
        completed = list(league_dates.get(team_id, []))
        unresolved = []
        continental = []
        cups = []
        for row in rows if name else []:
            if name not in (row["home"], row["away"]):
                continue
            if not row["date_utc"] or not row["time_utc"]:
                continue
            played_at = datetime.fromisoformat(f"{row['date_utc']}T{row['time_utc']}").replace(
                tzinfo=timezone.utc).astimezone(ZoneInfo("Europe/Istanbul"))
            day = played_at.date()
            if day >= match_date:
                continue
            if row["status"] == "finished" and row["score_basis"] == "after_90_minutes":
                completed.append(day)
                continental.append({"date": str(day), "competition": row["competition"],
                                    "source_url": row["source_url"]})
            elif day >= match_date - timedelta(days=14):
                unresolved.append({"date": str(day), "competition": row["competition"],
                                   "status": row["status"]})
        for row in cup_rows:
            if team_id not in (row["home_id"], row["away_id"]):
                continue
            day = date.fromisoformat(row["date"])
            if day >= match_date:
                continue
            if row["status"] == "displayed_result":
                completed.append(day)
                cups.append({"date": str(day), "competition": "Türkiye Kupası",
                             "source_url": row["source_url"]})
            elif day >= match_date - timedelta(days=14):
                unresolved.append({"date": str(day), "competition": "Türkiye Kupası",
                                   "status": row["status"]})
        latest = max(completed) if completed else None
        recent = sum(0 < (match_date - day).days <= 14 for day in completed)
        uncertain = (bool(name and uefa_status == "unavailable")
                     or (any(date.fromisoformat(item["date"]) >= latest for item in unresolved)
                         if latest else bool(unresolved)))
        result[side] = {"status": "uncertain" if uncertain else "partial",
                        "uefa_alias_status": "mapped" if name else "unmapped",
                        "last_completed_match": str(latest) if latest else None,
                        "days_since_last_completed": (match_date - latest).days if latest and not uncertain else None,
                        "completed_matches_14d_min": recent,
                        "continental_matches_14d": [item for item in continental
                                                    if (match_date - date.fromisoformat(item["date"])).days <= 14],
                        "cup_matches_14d": [item for item in cups
                                            if (match_date - date.fromisoformat(item["date"])).days <= 14],
                        "unresolved_continental_fixtures_14d": [item for item in unresolved
                                                                   if item["competition"] != "Türkiye Kupası"],
                        "unresolved_cup_fixtures_14d": [item for item in unresolved
                                                         if item["competition"] == "Türkiye Kupası"]}
    return result
