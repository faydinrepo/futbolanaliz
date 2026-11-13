"""Build separately licensed 2026/27 UEFA league-phase fixture tables.

OpenLigaDB is a community source under ODbL. These cup scores are not part of
the domestic Poisson model and have not received independent score checks.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/validation/openligadb"
SOURCES = {
    "ucl": ("UEFA Champions League", 144),
    "uel2026": ("UEFA Europa League", 144),
    "uecl2026": ("UEFA Conference League", 108),
}
FIELDS = ["competition", "season", "stage", "date_utc", "time_utc", "home", "away",
          "ft_home", "ft_away", "score_basis", "status", "source_match_id", "source_url", "licence"]


def main() -> None:
    rows = []
    anomalies = []
    sources = {}
    seen_ids = set()
    for league, (competition, expected) in SOURCES.items():
        raw = FOLDER / f"{league}_2026.json"
        manifest = json.loads((FOLDER / f"{league}_2026.manifest.json").read_text(encoding="utf-8"))
        if hashlib.sha256(raw.read_bytes()).hexdigest() != manifest["sha256"]:
            raise ValueError(f"OpenLigaDB hash mismatch: {raw}")
        matches = json.loads(raw.read_bytes())
        if len(matches) != expected or len(matches) != manifest["matches"]:
            raise ValueError(f"Unexpected fixture count: {competition}")
        for match in matches:
            match_id = match["matchID"]
            if match_id in seen_ids:
                raise ValueError(f"Duplicate OpenLigaDB match ID: {match_id}")
            seen_ids.add(match_id)
            final = [item for item in match["matchResults"]
                     if item.get("resultTypeKind") == "After90Minutes"]
            if match["matchIsFinished"] and len(final) == 1:
                status = "finished"
            elif match["matchIsFinished"] and not final:
                status = "missing_final"
            elif match["matchIsFinished"]:
                scores = {(item["pointsTeam1"], item["pointsTeam2"]) for item in final}
                status = "duplicate_final" if len(scores) == 1 else "score_conflict"
            elif final:
                status = "finish_state_conflict"
            else:
                status = "scheduled"
            if status not in ("finished", "scheduled"):
                anomalies.append({"competition": competition, "match_id": match_id, "status": status,
                                  "reported_finals": [[item["pointsTeam1"], item["pointsTeam2"]]
                                                      for item in final]})
            kickoff = match["matchDateTimeUTC"]
            rows.append({"competition": competition, "season": "2026-27",
                         "stage": match["group"]["groupName"],
                         "date_utc": kickoff[:10], "time_utc": kickoff[11:16],
                         "home": match["team1"]["teamName"], "away": match["team2"]["teamName"],
                         "ft_home": str(final[0]["pointsTeam1"]) if status == "finished" else "",
                         "ft_away": str(final[0]["pointsTeam2"]) if status == "finished" else "",
                         "score_basis": "after_90_minutes" if status == "finished" else "",
                         "status": status,
                         "source_match_id": match_id, "source_url": manifest["source_url"],
                         "licence": "ODbL"})
        sources[competition] = {"source_url": manifest["source_url"],
                                "sha256": manifest["sha256"],
                                "retrieved_utc": manifest["retrieved_utc"]}
    output = ROOT / "data/uefa_current.csv"
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    as_of = max(source["retrieved_utc"][:10] for source in sources.values())
    coverage = []
    for competition in (value[0] for value in SOURCES.values()):
        subset = [row for row in rows if row["competition"] == competition]
        counts = Counter(row["status"] for row in subset)
        coverage.append({"competition": competition, "fixtures": len(subset),
                         "finished": counts["finished"], "scheduled": counts["scheduled"],
                         "dated_on_or_before_as_of_without_score": sum(
                             row["date_utc"] <= as_of and row["status"] != "finished"
                             for row in subset)})
    report = {"as_of_utc_date": as_of, "licence": "ODbL", "source_files": sources,
              "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
              "fixtures": len(rows), "finished": sum(row["status"] == "finished" for row in rows),
              "anomalies": anomalies,
              "coverage": coverage,
              "limitations": ["Community-entered scores are not independently verified in this snapshot.",
                              "Only current league-phase fixture lists were returned; knockout rounds are absent.",
                              "Not used in the six-domestic-league goal model."]}
    (ROOT / "data/uefa_current_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
