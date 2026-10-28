"""Verify the 26 prior Ligue 1 score updates against permitted API results."""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from fetch_thesportsdb_scores import ROOT, fetch


SOURCE = ROOT / "data/validation/ligue1_updates_2026-10-26.json"
OUTPUT = ROOT / "data/validation/thesportsdb/ligue1_2026-10-26.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry-unresolved", action="store_true")
    args = parser.parse_args()
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    expected = [{"competition": "Ligue 1", "season": "2026-27", "date": day,
                 "home": home, "away": away, "expected_home": home_goals,
                 "expected_away": away_goals}
                for home, away, day, home_goals, away_goals in source["results"]]
    if len(expected) != 26:
        raise ValueError("Expected exactly 26 prior Ligue 1 scores")
    state = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"results": []}
    if args.retry_unresolved:
        state["results"] = [item for item in state["results"] if item["status"] == "accepted"]
        OUTPUT.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    done = {(item["date"], item["home"], item["away"]) for item in state["results"]}
    for index, row in enumerate(expected, 1):
        if (row["date"], row["home"], row["away"]) in done:
            continue
        result = fetch(row)
        result["expected_home"] = row["expected_home"]
        result["expected_away"] = row["expected_away"]
        if result["status"] == "accepted" and (str(result["intHomeScore"]), str(result["intAwayScore"])) != (row["expected_home"], row["expected_away"]):
            result["status"] = "score_conflict"
        state["results"].append(result)
        OUTPUT.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{index}/26 {result['status']} {row['home']} - {row['away']}", flush=True)
        time.sleep(5)
    print(dict(Counter(item["status"] for item in state["results"])), flush=True)


if __name__ == "__main__":
    main()
