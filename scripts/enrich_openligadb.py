"""Cross-check OpenLigaDB scores and build a separately licensed table.

The CC0 warehouse stays unchanged. Each ODbL snapshot is pinned by SHA256.
Unmatched fixtures, inconsistent finish flags, and conflicting scores halt the build.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

from ligue1_updates import apply_updates
from thesportsdb_updates import apply_updates as apply_thesportsdb_updates, apply_rolling_updates
from official_result_updates import apply_updates as apply_official_updates


ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data/matches_all.csv"
CURATED = ROOT / "data/matches_curated.csv"
SOURCE_DIR = ROOT / "data/validation/openligadb"
REPORT = SOURCE_DIR / "enrichment_report.json"
CROSSCHECK = SOURCE_DIR / "score_crosscheck.csv"
SOURCES = {"Bundesliga": ("bl1", 306), "La Liga": ("la1", 380),
           "Premier League": ("pl", 380)}
OFFICIAL_RESOLUTIONS = {
    ("Premier League", 86558): {
        "score": ("2", "2"),
        "url": "https://www.premierleague.com/en/match/2645225/bournemouth-vs-brentford/highlights",
    },
    ("Premier League", 86559): {
        "score": ("1", "2"),
        "url": "https://www.premierleague.com/en/match/2645226/aston-villa-vs-nottingham-forest/highlights",
    },
}
ALIASES = {
    "Bundesliga": {"tsghoffenheim": "tsg1899hoffenheim"},
    "La Liga": {
        "atleticomadrid": "clubatleticodemadrid",
        "celtavigo": "rcceltadevigo",
        "deportivoacoruna": "rcdeportivolacoruna",
        "espanyolbarcelona": "rcdespanyoldebarcelona",
        "fcgetafe": "getafecf",
        "fcmalaga": "malagacf",
        "fcsevilla": "sevillafc",
        "fcvalencia": "valenciacf",
        "fcvillareal": "villarrealcf",
        "racingsantander": "realracingclubdesantander",
        "rayovallecano": "rayovallecanodemadrid",
        "realbetis": "realbetisbalompie",
        "realmadrid": "realmadridcf",
        "realsociedad": "realsociedaddefutbol",
    },
    "Premier League": {
        "astonvilla": "astonvillafc",
        "brightonhovealbion": "brightonhovealbionfc",
        "coventrycity": "coventrycityfc",
        "fcarsenal": "arsenalfc",
        "fcliverpool": "liverpoolfc",
        "hullcity": "hullcityafc",
        "ipswichtown": "ipswichtownfc",
        "leedsunited": "leedsunitedfc",
        "manchestercity": "manchestercityfc",
        "nottinghamforest": "nottinghamforestfc",
        "sunderland": "sunderlandafc",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", ascii_name)


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def check_source(competition: str, league: str, expected: int, rows: list[dict]) -> tuple[list[dict], dict]:
    source = SOURCE_DIR / f"{league}_2026.json"
    manifest = json.loads((SOURCE_DIR / f"{league}_2026.manifest.json").read_text(encoding="utf-8"))
    if sha256(source) != manifest["sha256"]:
        raise ValueError(f"OpenLigaDB raw hash mismatch: {source}")
    matches = json.loads(source.read_bytes())
    if len(matches) != manifest["matches"] or len(matches) != expected:
        raise ValueError(f"Unexpected {competition} fixture count")
    current = [row for row in rows if row["competition"] == competition and row["season"] == "2026-27"]
    if len(current) != expected:
        raise ValueError(f"Unexpected OpenFootball {competition} fixture count")
    names = {normalize(name): name for row in current for name in (row["home"], row["away"])}
    if len(names) != len({name for row in current for name in (row["home"], row["away"])}):
        raise ValueError(f"Ambiguous normalized team names: {competition}")
    def canonical(name: str) -> str:
        key = ALIASES[competition].get(normalize(name), normalize(name))
        if key not in names:
            raise ValueError(f"Unmapped {competition} team: {name} ({key})")
        return names[key]
    index = {(row["home"], row["away"]): row for row in current}
    if len(index) != expected:
        raise ValueError(f"Duplicate home/away pairing in {competition}")
    checks = []
    seen = set()
    for match in matches:
        api_date = date.fromisoformat(match["matchDateTimeUTC"][:10]).isoformat()
        home, away = canonical(match["team1"]["teamName"]), canonical(match["team2"]["teamName"])
        key = (home, away)
        if key not in index or key in seen:
            raise ValueError(f"Unmatched/duplicate fixture: {competition} {match['matchID']} {key}")
        seen.add(key)
        row = index[key]
        offset = (date.fromisoformat(row["date"]) - date.fromisoformat(api_date)).days
        finals = [result for result in match["matchResults"]
                  if result.get("resultTypeKind") == "After90Minutes"]
        if match["matchIsFinished"]:
            if abs(offset) > 60:
                raise ValueError(f"Finished fixture date conflict: {competition} {match['matchID']}")
            existing = (row["ft_home"], row["ft_away"])
            official = OFFICIAL_RESOLUTIONS.get((competition, match["matchID"]))
            unique_finals = {(str(result["pointsTeam1"]), str(result["pointsTeam2"]))
                             for result in finals}
            if len(finals) != 1:
                if (not official or tuple(official["score"]) not in unique_finals
                        or existing != tuple(official["score"])):
                    raise ValueError(f"Ambiguous final results: {competition} {match['matchID']}")
                goals = tuple(official["score"])
                status = "openligadb_internal_conflict_official_confirms_openfootball"
            else:
                goals = next(iter(unique_finals))
            if len(finals) == 1 and existing != ("", "") and existing != goals:
                if not official or tuple(existing) != tuple(official["score"]):
                    raise ValueError(f"Unresolved score conflict: {competition} {match['matchID']} {existing} vs {goals}")
                status = "openligadb_conflict_official_confirms_openfootball"
            elif len(finals) == 1:
                status = "verified" if existing != ("", "") else "filled_from_openligadb"
        else:
            if finals or row["ft_home"]:
                raise ValueError(f"Finish-state conflict: {competition} {match['matchID']}")
            goals = ("", "")
            status = "pending"
        checks.append({"competition": competition, "league": league, "match_id": match["matchID"],
                       "openligadb_date": api_date, "openfootball_date": row["date"],
                       "date_offset_days": offset, "home": home, "away": away,
                       "openfootball_home": row["ft_home"], "openfootball_away": row["ft_away"],
                       "openligadb_home": goals[0], "openligadb_away": goals[1],
                       "openligadb_reported_scores": json.dumps(
                           [[result["pointsTeam1"], result["pointsTeam2"]] for result in finals]),
                       "status": status,
                       "official_source_url": (official["url"] if match["matchIsFinished"] and
                                               status in ("openligadb_conflict_official_confirms_openfootball",
                                                          "openligadb_internal_conflict_official_confirms_openfootball")
                                               else "")})
    if len(seen) != expected:
        raise ValueError(f"Not all {competition} fixtures were matched")
    return checks, manifest


def main() -> None:
    rows = read_rows(WAREHOUSE)
    checks = []
    manifests = {}
    for competition, (league, expected) in SOURCES.items():
        result, manifest = check_source(competition, league, expected, rows)
        checks.extend(result)
        manifests[competition] = manifest
    by_key = {(item["competition"], item["home"], item["away"]): item for item in checks}
    for row in rows:
        row["source_date"] = row["date"]
        row["fixture_date_origin"] = "OpenFootball"
        row["score_origin"] = "OpenFootball" if row["ft_home"] else ""
        row["score_licence"] = "CC0" if row["ft_home"] else ""
        key = (row["competition"], row["home"], row["away"])
        if row["season"] != "2026-27" or key not in by_key:
            continue
        check = by_key[key]
        if check["status"] == "verified":
            row["verification"] = "verified"
            row["score_origin"] = "OpenFootball+OpenLigaDB"
            row["score_licence"] = "CC0+ODbL"
        elif check["status"] in ("openligadb_conflict_official_confirms_openfootball",
                                 "openligadb_internal_conflict_official_confirms_openfootball"):
            row["verification"] = "official_confirms_openfootball"
        elif check["status"] == "filled_from_openligadb":
            row["ft_home"] = str(check["openligadb_home"])
            row["ft_away"] = str(check["openligadb_away"])
            row["score_basis"] = "league_regular_time"
            row["prediction_eligible"] = "1"
            row["score_origin"] = "OpenLigaDB"
            row["score_licence"] = "ODbL"
        if (check["status"] == "pending" and check["date_offset_days"]
                or check["status"] != "pending" and abs(check["date_offset_days"]) > 1):
            row["date"] = check["openligadb_date"]
            row["fixture_date_origin"] = "OpenLigaDB"
    ligue1_overlay = apply_updates(rows)
    thesportsdb_overlay = apply_thesportsdb_updates(rows)
    rolling_overlay = apply_rolling_updates(rows)
    official_overlay = apply_official_updates(rows)
    with CURATED.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with CROSSCHECK.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(checks[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(checks)
    by_comp = {}
    for competition in SOURCES:
        subset = [item for item in checks if item["competition"] == competition]
        counts = Counter(item["status"] for item in subset)
        by_comp[competition] = {"fixtures_matched": len(subset), "scores_verified": counts["verified"],
                                "officially_resolved_source_conflicts": (counts["openligadb_conflict_official_confirms_openfootball"]
                                                                          + counts["openligadb_internal_conflict_official_confirms_openfootball"]),
                                "scores_filled": counts["filled_from_openligadb"],
                                "pending": counts["pending"],
                                "future_date_corrections": sum(item["status"] == "pending"
                                                               and item["date_offset_days"] != 0 for item in subset),
                                "finished_date_corrections": sum(item["status"] != "pending"
                                                                 and abs(item["date_offset_days"]) > 1
                                                                 for item in subset),
                                "source_sha256": manifests[competition]["sha256"]}
    as_of = max(manifest["retrieved_utc"][:10] for manifest in manifests.values())
    report = {"ligue1_overlay": ligue1_overlay,
              "thesportsdb_overlay": thesportsdb_overlay,
              "rolling_overlay": rolling_overlay,
              "official_overlay": official_overlay,
              "sources": {competition: {"source_url": manifest["source_url"],
                                        "retrieved_utc": manifest["retrieved_utc"],
                                        "licence": "ODbL"}
                          for competition, manifest in manifests.items()},
              "warehouse_sha256": sha256(WAREHOUSE), "curated_sha256": sha256(CURATED),
              "crosscheck_sha256": sha256(CROSSCHECK),
              "by_competition": by_comp,
              "curated_fixtures": len(rows),
              "curated_scored": sum(bool(row["ft_home"]) for row in rows),
              "curated_prediction_eligible": sum(row["prediction_eligible"] == "1" for row in rows),
              "curated_cross_source_agreement": sum(row["verification"] == "verified" for row in rows),
              "current_dated_on_or_before_as_of_without_scores": sum(
                  row["season"] == "2026-27" and row["date"] <= as_of and not row["ft_home"]
                  for row in rows),
              "score_conflicts": sum(item["status"] in (
                                         "openligadb_conflict_official_confirms_openfootball",
                                         "openligadb_internal_conflict_official_confirms_openfootball")
                                     for item in checks),
              "unresolved_score_conflicts": 0,
              "note": "ODbL-enriched local research table; attribution/share-alike obligations apply to redistribution. OpenLigaDB community scores may share upstream sources with OpenFootball; cross-source agreement does not establish independent origin."}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
