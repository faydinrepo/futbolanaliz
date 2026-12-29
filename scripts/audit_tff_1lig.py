"""Verify cached TFF pages and build a conservative, labelled 1. Lig table."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fetch_tff_1lig import FIELDS, OUT, SEASONS, parse_week


OUTPUT_FIELDS = FIELDS + ["quality_flag", "prediction_eligible"]


def audit(output_dir: Path = OUT, seasons: dict = SEASONS,
          competition: str = "Türkiye 1. Lig", as_of: date | None = None) -> dict:
    as_of = as_of or datetime.now(ZoneInfo("Europe/Istanbul")).date()
    all_rows = []
    coverage = []
    excluded = Counter()
    postponed = set()
    resolved_postponed = set()
    status_path = output_dir / "status_report.json"
    if status_path.exists():
        status = json.loads(status_path.read_text(encoding="utf-8"))
        match_id = status["match_id"]
        detail = (output_dir / "raw" / "detail" / f"{match_id}.html").read_bytes()
        if hashlib.sha256(detail).hexdigest() != status["sha256"]:
            raise ValueError("TFF match-detail status hash changed")
        if status["status"] != "postponed" or "(ERTELENDİ)" not in detail.decode("windows-1254"):
            raise ValueError("TFF match-detail postponement is not verified")
        postponed.add((status["season"], match_id))
    for season, (_, expected_rounds) in seasons.items():
        manifest_path = output_dir / f"manifest_{season}.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["competition"] != competition:
            raise ValueError(f"Wrong competition in TFF manifest: {season}")
        if manifest["rounds"] != expected_rounds or len(manifest["sources"]) != expected_rounds:
            raise ValueError(f"Incomplete TFF manifest: {season}")
        rebuilt = []
        for source in manifest["sources"]:
            week = source["round"]
            raw = (output_dir / "raw" / season / f"week{week:02d}.html").read_bytes()
            if hashlib.sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError(f"Source hash changed: {season} week {week}")
            rows = parse_week(raw, season, week, source["url"], competition)
            if len(rows) != source["matches"] or sum(bool(row["ft_home"]) for row in rows) != source["scored"]:
                raise ValueError(f"Manifest count changed: {season} week {week}")
            rebuilt.extend(rows)
        with (output_dir / f"matches_{season}.csv").open(encoding="utf-8", newline="") as file:
            stored = list(csv.DictReader(file))
        if [{key: str(row[key]) for key in FIELDS} for row in rebuilt] != stored:
            raise ValueError(f"Parsed table differs from pinned HTML: {season}")
        if len(rebuilt) != manifest["fixtures"] or sum(bool(row["ft_home"]) for row in rebuilt) != manifest["scored"]:
            raise ValueError(f"Season count differs from manifest: {season}")
        seen_ids = set()
        teams_in_round = defaultdict(set)
        fixtures = set()
        for row in rebuilt:
            match_id = row["tff_match_id"]
            if match_id in seen_ids:
                raise ValueError(f"Duplicate match ID: {season} {match_id}")
            seen_ids.add(match_id)
            day = date.fromisoformat(row["date"])
            year = int(season[:4])
            if not date(year, 7, 1) <= day <= date(year + 1, 6, 30):
                raise ValueError(f"Date outside season: {season} {match_id}")
            home_id, away_id = row["home_id"], row["away_id"]
            if not home_id or not away_id or home_id == away_id:
                raise ValueError(f"Missing or identical club IDs: {season} {match_id}")
            round_no = int(row["round"])
            if home_id in teams_in_round[round_no] or away_id in teams_in_round[round_no]:
                raise ValueError(f"Club occurs twice in round: {season} {round_no} {match_id}")
            teams_in_round[round_no].update((home_id, away_id))
            fixture = (home_id, away_id)
            if fixture in fixtures:
                raise ValueError(f"Repeated home-away pairing: {season} {fixture}")
            fixtures.add(fixture)
            if bool(row["ft_home"]) != bool(row["ft_away"]):
                raise ValueError(f"Half-present score: {season} {match_id}")
            if row["ft_home"] and (int(row["ft_home"]) > 15 or int(row["ft_away"]) > 15):
                raise ValueError(f"Extreme score needs manual review: {season} {match_id}")
            if row["ft_home"] and day > as_of:
                raise ValueError(f"Future result: {season} {match_id}")
            reason = ""
            if (season, match_id) in postponed:
                if not row["ft_home"]:
                    reason = "postponed"
                elif not row["time"]:
                    reason = "no_kickoff_time_possible_award"
                elif day > as_of:
                    reason = "future_fixture"
                else:
                    resolved_postponed.add((season, match_id))
            elif not row["ft_home"]:
                reason = "unscored"
            elif not row["time"]:
                reason = "no_kickoff_time_possible_award"
            # TFF confirmed these teams withdrew following the February 2023 earthquake.
            # Even a displayed 3-0 is an administrative result, not goal-scoring evidence.
            elif (season == "2022-23" and day >= date(2023, 2, 6)
                  and any(("ADANASPOR" in name.upper() or "MALATYASPOR" in name.upper())
                          if competition == "Türkiye 1. Lig" else
                          ("HATAYSPOR" in name.upper() or "GAZİANTEP" in name.upper())
                          for name in (row["home"], row["away"]))):
                reason = "post_earthquake_withdrawal"
            elif day > as_of:
                reason = "future_fixture"
            labelled = {**row, "quality_flag": reason, "prediction_eligible": "0" if reason else "1"}
            all_rows.append(labelled)
            if reason:
                excluded[reason] += 1
        coverage.append({"season": season, "rounds": expected_rounds, "fixtures": len(rebuilt),
                         "scored": sum(bool(row["ft_home"]) for row in rebuilt),
                         "prediction_eligible": sum(row["season"] == season and row["prediction_eligible"] == "1"
                                                    for row in all_rows),
                         "no_kickoff_time": sum(not row["time"] for row in rebuilt),
                         "unique_clubs": len(set().union(*teams_in_round.values()))})
    present_pairs = {(row["season"], row["tff_match_id"]) for row in all_rows}
    present_seasons = {row["season"] for row in all_rows}
    for p_season, p_match_id in postponed - present_pairs:
        if p_season not in present_seasons:
            raise ValueError("Pinned postponed match season is absent from the weekly fixture table")
        resolved_postponed.add((p_season, p_match_id))
    with (output_dir / "matches_verified.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    report = {"as_of": str(as_of), "competition": competition,
              "source": "TFF official weekly fixture pages",
              "source_terms": "https://www.tff.org/Default.aspx?pageID=179",
              "license_note": "Attribution required; personal non-commercial use only; raw HTML not redistributed",
              "independent_score_checks": 0,
              "quality_policy": "Hashes, parser reconstruction, IDs, rounds, pairings, dates and score shape checked; verified postponed, no-time and known 2022-23 withdrawal fixtures excluded from modelling",
              "fixtures": len(all_rows), "scored": sum(bool(row["ft_home"]) for row in all_rows),
              "prediction_eligible": sum(row["prediction_eligible"] == "1" for row in all_rows),
              "officially_postponed": sum(row["quality_flag"] == "postponed" for row in all_rows),
              "excluded": dict(sorted(excluded.items())), "coverage": coverage,
              "verified_csv_sha256": hashlib.sha256((output_dir / "matches_verified.csv").read_bytes()).hexdigest()}
    if resolved_postponed:
        report["resolved_postponements"] = [
            {"season": s, "original_match_id": mid} for s, mid in sorted(resolved_postponed)
        ]
    (output_dir / "quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
