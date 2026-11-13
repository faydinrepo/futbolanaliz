"""Combine the pinned open sources and publish explicit data quality flags."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LEAGUES_WITH_BACKTEST = {"Premier League", "Championship", "La Liga",
                         "Bundesliga", "Serie A", "Ligue 1"}
CHAMPIONSHIP_REGULAR_STAGE = re.compile(r"^(?:Regular, )?Matchday (?:[1-9]|[1-3][0-9]|4[0-6])$")


def rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def verify_blob(path: Path, expected: str) -> None:
    data = path.read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != expected:
        raise ValueError(f"Raw source hash mismatch: {path}")


def main() -> None:
    manifests = [
        (ROOT / "data/pilot_manifest.json", ROOT / "data/raw"),
        (ROOT / "data/backfill/manifest.json", ROOT / "data/backfill/raw"),
        (ROOT / "data/current/manifest.json", ROOT / "data/current/raw"),
    ]
    source_count = 0
    for manifest_path, folder in manifests:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for source in manifest["sources"]:
            suffix = ".json" if source["source_url"].endswith(".json") else ".txt"
            verify_blob(folder / f"{source['source_id']}{suffix}", source["blob_sha"])
            source_count += 1
    current_as_of = json.loads((ROOT / "data/current/manifest.json").read_text(
        encoding="utf-8"))["created_utc"][:10]
    sb_manifest = json.loads((ROOT / "data/validation/statsbomb/manifest.json").read_text(encoding="utf-8"))
    for source in sb_manifest["files"]:
        verify_blob(ROOT / "data/validation/statsbomb" / source["local"], source["blob_sha"])

    checks = rows(ROOT / "data/validation/score_crosscheck.csv")
    check_index = {(row["openfootball_source_id"], row["openfootball_source_line"]): row
                   for row in checks if row["openfootball_source_id"]}
    source_rows = (rows(ROOT / "data/backfill/matches.csv")
                   + rows(ROOT / "data/pilot_matches.csv")
                   + rows(ROOT / "data/current/matches.csv"))
    seen = set()
    output = []
    coverage = defaultdict(lambda: {"fixtures": 0, "scored": 0, "cross_checked": 0,
                                   "prediction_eligible": 0})
    for row in source_rows:
        key = (row["competition"], row["season"], row["date"], row["home"], row["away"])
        if key in seen:
            raise ValueError(f"Duplicate canonical fixture: {key}")
        seen.add(key)
        date.fromisoformat(row["date"])
        scored = bool(row["ft_home"] or row["ft_away"])
        if bool(row["ft_home"]) != bool(row["ft_away"]):
            raise ValueError(f"Only one team score is present: {key}")
        if scored and (int(row["ft_home"]) < 0 or int(row["ft_away"]) < 0):
            raise ValueError(f"Negative goal count: {key}")
        check = check_index.get((row["source_id"], row["source_line"]))
        verification = check["status"] if check else "single_source"
        if verification in ("score_conflict", "ambiguous", "unmatched"):
            raise ValueError(f"Unresolved independent-source conflict: {key}")
        regular_season = (row["competition"] != "Championship"
                          or bool(CHAMPIONSHIP_REGULAR_STAGE.fullmatch(row["stage"])))
        eligible = (scored and row["competition"] in LEAGUES_WITH_BACKTEST
                    and row["score_basis"] == "league_regular_time"
                    and regular_season)
        row = {**row, "verification": verification,
               "prediction_eligible": int(eligible), "corners_available": 0}
        output.append(row)
        stats = coverage[(row["competition"], row["season"])]
        stats["fixtures"] += 1
        stats["scored"] += int(scored)
        stats["cross_checked"] += int(verification == "verified")
        stats["prediction_eligible"] += int(eligible)

    warehouse = ROOT / "data/matches_all.csv"
    with warehouse.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    report = {"fixtures": len(output), "scored": sum(bool(row["ft_home"]) for row in output),
              "openfootball_raw_files_verified": source_count,
              "statsbomb_raw_files_verified": len(sb_manifest["files"]),
              "independently_score_verified": sum(row["verification"] == "verified" for row in output),
              "independent_score_conflicts": sum(row["verification"] == "score_conflict" for row in output),
              "corner_rows": sum(int(row["corners_available"]) for row in output),
              "prediction_eligible_rows": sum(int(row["prediction_eligible"]) for row in output),
              "current_snapshot_as_of": current_as_of,
              "current_snapshot": [
                  {"competition": league,
                   "latest_scored_date": max(row["date"] for row in output
                                             if row["competition"] == league and row["season"] == "2026-27"
                                             and row["ft_home"]),
                   "past_fixtures_without_scores": sum(row["competition"] == league
                                                       and row["season"] == "2026-27"
                                                       and row["date"] <= current_as_of
                                                       and not row["ft_home"] for row in output)}
                  for league in sorted(LEAGUES_WITH_BACKTEST)],
              "coverage": [{"competition": key[0], "season": key[1], **stats}
                           for key, stats in sorted(coverage.items())],
              "interpretation": "Independent score checks cover selected matches only; other scores remain single-source."}
    (ROOT / "data/quality_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "coverage"}, indent=2))


if __name__ == "__main__":
    main()
