"""Build five-season UEFA club research results from pinned CC0 OpenFootball files."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from build_pilot import FIELDS, ROOT, RateLimitGate, load_source, parse_text_source


OUT = ROOT / "data/uefa_history"
COMPETITIONS = {"cl": "UEFA Champions League", "el": "UEFA Europa League",
                "conf": "UEFA Conference League"}
PINNED = {
    "2021-22": {"cl": "195d2d7e9a27756bb14230159ea033aa2868f935",
                "el": "4cf11eaf7eb1dac805f9ee22225286ef78db99e4",
                "conf": "cdff9be169e608730127f798fd8eb121d4053f16"},
    "2022-23": {"cl": "54beca480faba79aefaa5802c73f759133cf78ec",
                "el": "9b8bdcec84b63a93ab0abb79ef03a89e0a27f57a",
                "conf": "e80a1a467b9027905fd6aee967664ef99ea567ab"},
    "2023-24": {"cl": "00457c1f46d9d9c4d7ebcd4c1a8f15fc3a1037fd",
                "el": "4348bb603d17623fc77a6949666360f4d34f3242",
                "conf": "cdf8bf64ea8c730a53a5d68101401705466c7b96"},
    "2024-25": {"cl": "f5f2516114bb4cc3de1b6fd8c58467cb0cd3362f",
                "el": "e607d44d6ec936be86894c76e367c259aba4b271",
                "conf": "91046c6d9f9b13401d40bfc756fd746a32a0a75f"},
    "2025-26": {"cl": "0b794b1f2f396c0fff29f910904fe27ff7b98c7a"},
}


def sources() -> list[dict]:
    entries = [(season, code, sha) for season, codes in PINNED.items()
               for code, sha in codes.items()]
    return [{"source_id": f"U{index:02d}", "competition": COMPETITIONS[code],
             "season": season,
             "source_url": f"https://github.com/openfootball/champions-league/blob/master/{season}/{code}.txt",
             "blob_sha": sha}
            for index, (season, code, sha) in enumerate(entries, 1)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-missing", action="store_true")
    parser.add_argument("--reserve-requests", type=int, default=10)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    old_sources = {row["source_id"]: row for row in existing["sources"]} if existing else {}
    gate = RateLimitGate(args.reserve_requests)
    all_rows = []
    manifest_sources = []
    for source in sources():
        content = load_source(source, OUT / "raw", args.fetch_missing, gate)
        rows = parse_text_source(source, content)
        if not rows or any(not row["date"] or not row["home"] or not row["away"] for row in rows):
            raise ValueError(f"Missing UEFA match fields: {source['source_id']}")
        counts = {"rows": len(rows), "scored": sum(bool(row["ft_home"]) for row in rows)}
        if source["source_id"] in old_sources:
            prior = old_sources[source["source_id"]]
            if any(prior[key] != value for key, value in {**source, **counts}.items()):
                raise ValueError(f"Pinned UEFA source changed: {source['source_id']}")
        manifest_sources.append({**source, **counts})
        all_rows.extend(rows)
        print(f"{source['season']} {source['competition']}: {counts['scored']}/{counts['rows']}", flush=True)
    manifest = {"licence": "CC0-1.0, openfootball/champions-league",
                "licence_url": "https://github.com/openfootball/champions-league/blob/master/LICENSE.md",
                "scope": "main competition files only; qualifying files excluded",
                "caveat": "2025-26 Europa League and Conference League main files absent from source",
                "sources": manifest_sources}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (OUT / "matches.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    coverage = defaultdict(lambda: {"rows": 0, "scored": 0})
    for row in all_rows:
        key = (row["competition"], row["season"])
        coverage[key]["rows"] += 1
        coverage[key]["scored"] += int(bool(row["ft_home"]))
    report = {"rows": len(all_rows), "scored": sum(bool(row["ft_home"]) for row in all_rows),
              "files": len(manifest_sources), "independent_score_checks": 0,
              "coverage": [{"competition": key[0], "season": key[1], **stats}
                           for key, stats in sorted(coverage.items())]}
    (OUT / "quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
