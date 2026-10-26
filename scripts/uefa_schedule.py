"""Descriptive current-season UEFA workload for explicitly matched TFF clubs."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]


def enrich_tff_schedule(home_id: str, away_id: str, match_date: date,
                        league_dates: dict[str, list[date]]) -> dict:
    aliases = json.loads((ROOT / "data/validation/uefa_tff_aliases_2026-27.json").read_text(
        encoding="utf-8"))["aliases"]
    source = ROOT / "data/uefa_current.csv"
    report = json.loads((ROOT / "data/uefa_current_report.json").read_text(encoding="utf-8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != report["output_sha256"]:
        raise ValueError("UEFA fixture table differs from its pinned report")
    snapshot_date = date.fromisoformat(report["as_of_utc_date"])
    if not 0 <= (match_date - snapshot_date).days <= 7:
        return {"status": "unavailable", "reason": "UEFA fixture snapshot is stale or after match date"}
    with source.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    result = {"status": "partial_current_season", "source_as_of": str(snapshot_date),
              "source_sha256": report["output_sha256"], "licence": "ODbL",
              "source_note": "UEFA dates/results are single-source and not independently verified"}
    for side, team_id in (("home", home_id), ("away", away_id)):
        name = aliases.get(team_id)
        if not name:
            result[side] = {"status": "unmapped", "reason": "No verified UEFA alias for this TFF club"}
            continue
        completed = list(league_dates.get(team_id, []))
        unresolved = []
        continental = []
        for row in rows:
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
        latest = max(completed) if completed else None
        recent = sum(0 < (match_date - day).days <= 14 for day in completed)
        uncertain = any(date.fromisoformat(item["date"]) >= latest for item in unresolved) if latest else bool(unresolved)
        result[side] = {"status": "uncertain" if uncertain else "partial",
                        "last_completed_match": str(latest) if latest else None,
                        "days_since_last_completed": (match_date - latest).days if latest and not uncertain else None,
                        "completed_matches_14d_min": recent,
                        "continental_matches_14d": [item for item in continental
                                                    if (match_date - date.fromisoformat(item["date"])).days <= 14],
                        "unresolved_continental_fixtures_14d": unresolved}
    return result
