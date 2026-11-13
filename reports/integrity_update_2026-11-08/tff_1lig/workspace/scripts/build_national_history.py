"""Add the missing 2021-23 international tournaments from pinned CC0 sources."""

from __future__ import annotations

import argparse
import csv
import json

from build_pilot import FIELDS, ROOT, RateLimitGate, load_source, parse_text_source


OUT = ROOT / "data/national_history"
PINNED = [
    ("UEFA Nations League", "2022", "uefa_nations_league/2022_uefa_nations_league.txt",
     "528e13882f11d25ab797a19085be17788fae31f5"),
    ("UEFA Nations League", "2023", "uefa_nations_league/2023_uefa_nations_league.txt",
     "ef20de3152e267a293fb10804c42d566414d7c5d"),
    ("Copa América", "2021", "copa_america/2021_copa_america.txt",
     "4bab41b79e28b4f18ce5fb0ce2ceea88b4770704"),
    ("UEFA EURO", "2021", "uefa_euro/2021_uefa_euro.txt",
     "61ada27553f502fd7013b4a9687bf54892ae130d"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-missing", action="store_true")
    parser.add_argument("--reserve-requests", type=int, default=10)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    old = {entry["source_id"]: entry for entry in existing["sources"]} if existing else {}
    gate = RateLimitGate(args.reserve_requests)
    manifest_sources = []
    all_rows = []
    for index, (competition, season, path, sha) in enumerate(PINNED, 1):
        source = {"source_id": f"N{index:02d}", "competition": competition, "season": season,
                  "source_url": f"https://github.com/openfootball/internationals/blob/master/{path}",
                  "blob_sha": sha}
        text = load_source(source, OUT / "raw", args.fetch_missing, gate)
        rows = parse_text_source(source, text)
        if not rows or any(not row["date"] or not row["home"] or not row["away"] for row in rows):
            raise ValueError(f"Missing national match fields: {source['source_id']}")
        counts = {"rows": len(rows), "scored": sum(bool(row["ft_home"]) for row in rows)}
        if source["source_id"] in old and any(old[source["source_id"]][key] != value
                                           for key, value in {**source, **counts}.items()):
            raise ValueError(f"Pinned national source changed: {source['source_id']}")
        manifest_sources.append({**source, **counts})
        all_rows.extend(rows)
        print(f"{competition} {season}: {counts['scored']}/{counts['rows']}", flush=True)
    manifest = {"licence": "CC0-1.0, openfootball/internationals",
                "licence_url": "https://github.com/openfootball/internationals/blob/master/LICENSE.md",
                "scope": "missing 2021-23 tournament files; 2022 World Cup and 2024 tournaments are in pilot",
                "excluded_source": {"competition": "FIFA World Cup", "season": "2026",
                                    "source_url": "https://github.com/openfootball/internationals/blob/master/fifa_world_cup/2026_fifa_world_cup.txt",
                                    "blob_sha": "38f172542db41a7be46b54d8cccdd25781dcadb7",
                                    "reason": "Fixture-only stale file, zero results; not imported as played matches"},
                "sources": manifest_sources}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (OUT / "matches.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    report = {"files": len(manifest_sources), "rows": len(all_rows),
              "scored": sum(bool(row["ft_home"]) for row in all_rows),
              "independent_score_checks": 0,
              "world_cup_2026_gap": "OpenFootball file has fixtures but zero scores as of 2026-10-26",
              "coverage": [{"competition": s["competition"], "season": s["season"],
                           "rows": s["rows"], "scored": s["scored"]} for s in manifest_sources]}
    (OUT / "quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
