"""Audit cached TFF detail pages against the pinned score/fixture table."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from build_tff_events import ROOT, parse_detail


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), default="superlig")
    parser.add_argument("--season", choices=("2025-26", "2026-27"), required=True)
    args = parser.parse_args()
    folder = ROOT / "data" / ("tff_superlig" if args.competition == "superlig" else "tff_1lig")
    with (folder / "matches_verified.csv").open(encoding="utf-8", newline="") as file:
        fixtures = {row["tff_match_id"]: row for row in csv.DictReader(file)
                    if row["season"] == args.season and row["ft_home"] and row["ft_away"]
                    and row["prediction_eligible"] == "1"}
    status, goal_check = Counter(), Counter()
    unknown, mismatch = [], []
    cached = folder / "raw" / "events"
    for match_id, row in fixtures.items():
        path = cached / f"{match_id}.html"
        if not path.exists():
            status["not_cached"] += 1
            continue
        parsed, _ = parse_detail(path.read_bytes())
        status[parsed["status"]] += 1
        if parsed["unknown_card_events"]:
            unknown.append(match_id)
        if parsed["status"] == "complete":
            equal = (parsed["goal_events_home"], parsed["goal_events_away"]) == (
                int(row["ft_home"]), int(row["ft_away"]))
            goal_check["equal" if equal else "mismatch"] += 1
            if not equal:
                mismatch.append(match_id)
    print(json.dumps({"fixtures": len(fixtures), "status": dict(status),
                      "goal_event_score_check": dict(goal_check),
                      "unknown_card_ids": unknown[:20], "goal_mismatch_ids": mismatch[:20]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
