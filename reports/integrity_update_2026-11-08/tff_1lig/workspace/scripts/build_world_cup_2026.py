"""Build an ODbL 2026 World Cup table with explicit source disagreements and score basis."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from build_pilot import ROOT


RAW = ROOT / "data/validation/openligadb"
OUT = ROOT / "data/world_cup_2026"
OFFICIAL_RESOLUTIONS = {
    ("Norwegen", "Frankreich"): (1, 4,
        "https://www.fifa.com/fr/tournaments/mens/worldcup/canadamexicousa2026/articles/calendrier-resultats-france-coupe-du-monde-2026"),
    ("Neuseeland", "Belgien"): (1, 5,
        "https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/new-zealand-belgium-match-report-highlights"),
}
FIELDS = ["competition", "season", "stage", "date_utc", "time_utc", "home", "away",
          "ft90_home", "ft90_away", "display_home", "display_away", "score_basis",
          "source_agreement", "source_conflict", "secondary_home", "secondary_away",
          "fifa_source_url", "primary_match_id", "primary_source_url", "secondary_source_url",
          "licence"]


def load(league: str) -> list[dict]:
    path = RAW / f"{league}_2026.json"
    manifest = json.loads((RAW / f"{league}_2026.manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError(f"OpenLigaDB snapshot hash changed: {league}")
    matches = json.loads(path.read_text(encoding="utf-8"))
    if len(matches) != manifest["matches"]:
        raise ValueError(f"OpenLigaDB match count changed: {league}")
    return matches


def name(value: str) -> str:
    return value.replace(" und ", "-").replace("Saudi Arabien", "Saudi-Arabien")


def key(match: dict) -> tuple[str, str, str]:
    return (name(match["team1"]["teamName"]), name(match["team2"]["teamName"]),
            match["matchDateTimeUTC"])


def result(match: dict, label: str) -> tuple[int, int] | None:
    rows = [row for row in match["matchResults"]
            if row["resultName"] == label or row["resultTypeKind"] == label]
    if len(rows) > 1:
        raise ValueError(f"Ambiguous {label} result: {match['matchID']}")
    return (int(rows[0]["pointsTeam1"]), int(rows[0]["pointsTeam2"])) if rows else None


def main() -> None:
    primary = load("wm26")
    secondary = load("wm2026")
    if len(primary) != 104 or len(secondary) != 72:
        raise ValueError("World Cup source coverage has changed; inspect before rebuilding")
    secondary_index = {key(row): row for row in secondary}
    if len(secondary_index) != len(secondary):
        raise ValueError("Duplicate secondary World Cup fixture")
    used_secondary = set()
    output = []
    conflicts = []
    for match in primary:
        match_key = key(match)
        stage = match["group"]["groupName"]
        is_group = stage.startswith("Gruppenphase")
        display = result(match, "Endergebnis")
        if not display or not match["matchIsFinished"]:
            raise ValueError(f"Primary match has no unique final result: {match['matchID']}")
        secondary_match = secondary_index.get(match_key)
        if is_group != bool(secondary_match):
            raise ValueError(f"Group-stage fixture mismatch: {match_key}")
        ninety = result(match, "After90Minutes")
        basis = "display_only_unverified_90"
        agreement = "single_source"
        conflict = ""
        other_score = None
        fifa_url = ""
        if secondary_match:
            used_secondary.add(match_key)
            other_score = result(secondary_match, "After90Minutes")
            if not other_score:
                raise ValueError(f"Secondary group match lacks 90-minute score: {match_key}")
            if display == other_score:
                ninety = display
                basis = "after_90_minutes_cross_dataset"
                agreement = "score_agrees"
            else:
                resolution = OFFICIAL_RESOLUTIONS.get(match_key[:2])
                if resolution and display == resolution[:2]:
                    ninety = display
                    basis = "after_90_minutes_fifa_verified"
                    agreement = "fifa_confirms_primary"
                    fifa_url = resolution[2]
                else:
                    ninety = None
                    basis = "quarantined_conflict"
                    agreement = "unresolved"
                conflict = "primary_vs_secondary"
                conflicts.append({"primary_match_id": match["matchID"], "teams": list(match_key[:2]),
                                  "primary": list(display), "secondary": list(other_score),
                                  "resolution": agreement, "fifa_source_url": fifa_url})
        elif ninety:
            basis = "after_90_minutes_single_source"
        timestamp = match["matchDateTimeUTC"].removesuffix("Z")
        output.append({"competition": "FIFA World Cup", "season": "2026", "stage": stage,
                       "date_utc": timestamp[:10], "time_utc": timestamp[11:16],
                       "home": match_key[0], "away": match_key[1],
                       "ft90_home": ninety[0] if ninety else "",
                       "ft90_away": ninety[1] if ninety else "",
                       "display_home": display[0], "display_away": display[1],
                       "score_basis": basis, "source_agreement": agreement,
                       "source_conflict": conflict,
                       "secondary_home": other_score[0] if other_score else "",
                       "secondary_away": other_score[1] if other_score else "",
                       "fifa_source_url": fifa_url,
                       "primary_match_id": match["matchID"],
                       "primary_source_url": "https://api.openligadb.de/getmatchdata/wm26/2026",
                       "secondary_source_url": ("https://api.openligadb.de/getmatchdata/wm2026/2026"
                                                if secondary_match else ""),
                       "licence": "ODbL"})
    if used_secondary != set(secondary_index):
        raise ValueError("Not all secondary group matches were matched")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "matches.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    report = {"source_licence": "ODbL", "primary_matches": len(primary),
              "secondary_group_matches": len(secondary),
              "matches_csv_sha256": hashlib.sha256((OUT / "matches.csv").read_bytes()).hexdigest(),
              "ninety_minute_scores": sum(row["ft90_home"] != "" for row in output),
              "display_only_scores": sum(row["ft90_home"] == "" for row in output),
              "score_basis_counts": dict(Counter(row["score_basis"] for row in output)),
              "cross_dataset_caveat": "Both community datasets are on OpenLigaDB and may share upstream data; agreement is not independent corroboration",
              "conflicts": conflicts,
              "source_manifests": ["data/validation/openligadb/wm26_2026.manifest.json",
                                   "data/validation/openligadb/wm2026_2026.manifest.json"]}
    (OUT / "quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
