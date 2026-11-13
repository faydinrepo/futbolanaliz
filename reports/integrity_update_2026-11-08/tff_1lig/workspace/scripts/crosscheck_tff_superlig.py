"""Compare TFF Süper Lig results with the separately collected OpenFootball table."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher

from build_pilot import ROOT
from fetch_tff_1lig import SUPER_OUT


SEASONS = {"2024-25": ROOT / "data/backfill/matches.csv",
           "2025-26": ROOT / "data/pilot_matches.csv"}


def rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def norm(value: str) -> str:
    value = value.casefold().replace("ı", "i")
    value = "".join(ch for ch in unicodedata.normalize("NFKD", value)
                    if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value)


def similarity(open_name: str, tff_name: str) -> float:
    short = norm(open_name).removesuffix("sk").removesuffix("fk")
    full = norm(tff_name).removesuffix("as")
    if short.startswith("istanbulbasaksehir"):
        short = short.removeprefix("istanbul")
    if len(short) >= 7 and full.endswith(short):
        return 1.0
    if len(short) >= 7 and short in full:
        return 0.95
    return SequenceMatcher(None, norm(open_name), norm(tff_name)).ratio()


def mapping(tff_rows: list[dict], open_rows: list[dict]) -> tuple[dict, list[dict]]:
    aliases = defaultdict(set)
    for row in tff_rows:
        aliases[row["home_id"]].add(row["home"])
        aliases[row["away_id"]].add(row["away"])
    names = {row[side] for row in open_rows for side in ("home", "away")}
    assigned = {}
    details = []
    for name in sorted(names):
        candidates = sorted(
            ((max(similarity(name, alias) for alias in club_names), club_id)
             for club_id, club_names in aliases.items()), reverse=True)
        best, club_id = candidates[0]
        margin = best - candidates[1][0]
        if best < 0.47 or margin < 0.07:
            raise ValueError(f"Ambiguous club alias: {name!r}, candidates={candidates[:3]}")
        if club_id in assigned.values():
            raise ValueError(f"Two OpenFootball names map to TFF club ID {club_id}")
        assigned[name] = club_id
        details.append({"openfootball_name": name, "tff_club_id": club_id,
                        "similarity": round(best, 3), "margin": round(margin, 3)})
    return assigned, details


def main() -> None:
    report = {"method": "season-specific fuzzy team alias, then unique home-away club IDs",
              "independence_caveat": "OpenFootball upstream provenance may overlap TFF; this is cross-dataset agreement, not proven independent origin",
              "seasons": []}
    checks = []
    for season, open_path in SEASONS.items():
        tff_path = SUPER_OUT / f"matches_{season}.csv"
        tff = rows(tff_path)
        original = [row for row in rows(open_path)
                    if row["competition"] == "Süper Lig" and row["season"] == season]
        club_map, aliases = mapping(tff, original)
        index = {(row["home_id"], row["away_id"]): row for row in tff}
        if len(index) != len(tff):
            raise ValueError(f"Duplicate TFF home-away fixture: {season}")
        counts = defaultdict(int)
        score_conflicts = []
        date_conflicts = []
        for row in original:
            tff_row = index.get((club_map[row["home"]], club_map[row["away"]]))
            if not tff_row:
                raise ValueError(f"OpenFootball fixture absent from TFF: {season} {row['home']} {row['away']}")
            if not row["ft_home"]:
                status = "openfootball_score_missing"
            elif not tff_row["ft_home"]:
                status = "tff_score_missing"
            elif (row["ft_home"], row["ft_away"]) != (tff_row["ft_home"], tff_row["ft_away"]):
                status = "score_conflict"
                score_conflicts.append({"match_id": tff_row["tff_match_id"],
                                        "openfootball_score": [row["ft_home"], row["ft_away"]],
                                        "tff_score": [tff_row["ft_home"], tff_row["ft_away"]]})
            else:
                status = "score_agrees"
            counts[status] += 1
            if row["date"] != tff_row["date"]:
                date_conflicts.append({"match_id": tff_row["tff_match_id"],
                                       "openfootball_date": row["date"], "tff_date": tff_row["date"]})
            checks.append({"season": season, "tff_match_id": tff_row["tff_match_id"],
                           "openfootball_source_id": row["source_id"],
                           "openfootball_source_line": row["source_line"],
                           "openfootball_date": row["date"], "tff_date": tff_row["date"],
                           "status": status})
        report["seasons"].append({"season": season, "tff_fixtures": len(tff),
                                  "openfootball_fixtures": len(original),
                                  "counts": dict(counts), "score_conflicts": score_conflicts,
                                  "date_conflicts": date_conflicts, "aliases": aliases,
                                  "tff_csv_sha256": hashlib.sha256(tff_path.read_bytes()).hexdigest(),
                                  "openfootball_csv_sha256": hashlib.sha256(open_path.read_bytes()).hexdigest()})
    output = SUPER_OUT / "crosscheck.csv"
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(checks[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(checks)
    (SUPER_OUT / "crosscheck_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{key: season[key] for key in ("season", "tff_fixtures",
                                                "openfootball_fixtures", "counts")}
                      for season in report["seasons"]], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
