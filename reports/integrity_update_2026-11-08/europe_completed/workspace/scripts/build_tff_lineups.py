"""Extract official starting elevens from cached TFF match-detail pages."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from build_tff_events import DetailParser, ROOT


def build(slug: str, season: str) -> dict:
    folder = ROOT / "data" / slug
    events = folder / f"events_{season}.csv"
    report = json.loads((folder / f"events_{season}_report.json").read_text(encoding="utf-8"))
    if hashlib.sha256(events.read_bytes()).hexdigest() != report["match_csv_sha256"]:
        raise ValueError("Event table differs from its pinned source report")
    with events.open(encoding="utf-8", newline="") as file:
        matches = list(csv.DictReader(file))
    rows, coverage = [], Counter()
    for match in matches:
        if match["status"] != "complete":
            coverage[match["status"]] += 1
            continue
        path = folder / "raw/events" / f"{match['tff_match_id']}.html"
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != match["source_sha256"]:
            raise ValueError(f"Cached match detail differs from pinned hash: {path}")
        parser = DetailParser()
        parser.feed(raw.decode("windows-1254"))
        sides = {side: [item for item in parser.starters if item["side"] == side]
                 for side in ("home", "away")}
        if any(len(items) != 11 or any(not item["player_id"] for item in items)
               for items in sides.values()):
            coverage["invalid_starters"] += 1
            continue
        coverage["complete"] += 1
        for side in ("home", "away"):
            for item in sides[side]:
                rows.append({"tff_match_id": match["tff_match_id"],
                             "date": match["date"],
                             "team_id": match[f"{side}_id"], **item})
    output = folder / f"lineups_{season}.csv"
    with output.open("w", encoding="utf-8", newline="") as file:
        fields = ["tff_match_id", "date", "team_id", "side", "player_id", "player"]
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    result = {"season": season, "competition": slug, "matches": len(matches),
              "coverage": dict(coverage), "starter_rows": len(rows),
              "event_csv_sha256": report["match_csv_sha256"],
              "lineup_csv_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
              "source": "TFF match details, attributed non-commercial research"}
    (folder / f"lineups_{season}_report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), required=True)
    parser.add_argument("--season", choices=("2025-26", "2026-27"), required=True)
    args = parser.parse_args()
    slug = "tff_superlig" if args.competition == "superlig" else "tff_1lig"
    print(json.dumps(build(slug, args.season), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
