"""Extend the licensed research event pool to the four already pinned match lists.

Separates regulation goals from displayed extra-time finals. Missing events are
never zero-filled. Raw pages and acquisition checkpoints support safe resumption.
"""
import argparse
import csv
import hashlib
import json
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from build_statsbomb_event_pilot import extract

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/validation/statsbomb"


def goal_counts(events, names, regulation=True):
    counts = dict.fromkeys(names, 0)
    for event in events:
        if event.get("period") not in ((1, 2) if regulation else (1, 2, 3, 4)):
            continue
        team = event.get("team", {}).get("name")
        kind = event.get("type", {}).get("name")
        if team not in names and (kind == "Own Goal Against" or
                kind == "Shot" and event.get("shot", {}).get("outcome", {}).get("name") == "Goal"):
            raise ValueError("Goal event has an unknown team")
        if kind == "Shot" and event.get("shot", {}).get("outcome", {}).get("name") == "Goal":
            counts[team] += 1
        elif kind == "Own Goal Against":
            counts[next(name for name in names if name != team)] += 1
    return counts


def verified_extract(events, match, url):
    ids = [e.get("id") for e in events]
    if not ids or None in ids or len(set(ids)) != len(ids):
        raise ValueError("Missing or duplicate event IDs")
    if not {1, 2}.issubset({e.get("period") for e in events if e.get("type", {}).get("name") == "Half End"}):
        raise ValueError("Regulation periods are incomplete")
    names = (match["home_team"]["home_team_name"], match["away_team"]["away_team_name"])
    starters = Counter(e.get("team", {}).get("name") for e in events if e.get("type", {}).get("name") == "Starting XI")
    if any(starters[name] != 1 for name in names):
        raise ValueError("Missing or duplicate starting lineups")
    displayed = goal_counts(events, names, False)
    if (displayed[names[0]], displayed[names[1]]) != (match["home_score"], match["away_score"]):
        raise ValueError("Event goals disagree with pinned displayed score")
    regular = goal_counts(events, names)
    row = extract(events, match, url)
    row.update(competition=match["competition"]["competition_name"],
               season=match["season"]["season_name"].replace("/20", "-"),
               home_goals=regular[names[0]], away_goals=regular[names[1]],
               home_display_final=match["home_score"], away_display_final=match["away_score"],
               goal_basis="events_periods_1_2", corner_basis="StatsBomb Corner-type passes in periods 1/2")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-missing", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    matches = []
    inputs = {}
    for entry in manifest["files"]:
        path = OUT / entry["local"]
        raw = path.read_bytes()
        if hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != entry["blob_sha"]:
            raise ValueError("Pinned match-list Git blob hash differs")
        loaded = json.loads(raw)
        if len(loaded) != entry["matches"]:
            raise ValueError("Pinned match-list count differs")
        matches.extend(loaded)
        inputs[entry["local"]] = hashlib.sha256(raw).hexdigest()
    if len({m["match_id"] for m in matches}) != len(matches):
        raise ValueError("Duplicate match across source lists")
    checkpoint = OUT / "event_corpus_sources.json"
    state = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() else {"files": {}}
    original = json.loads((OUT / "bundesliga_2023-24_event_pilot.json").read_text(encoding="utf-8"))
    known = {str(f["match_id"]): f for f in original["files"]}
    rows, rejected, missing = [], [], []
    for number, match in enumerate(sorted(matches, key=lambda m: m["match_id"]), 1):
        ident = str(match["match_id"])
        path = OUT / "events" / (ident+".json")
        url = f"https://raw.githubusercontent.com/hudl/open-data/master/data/events/{ident}.json"
        if not path.exists():
            if not args.fetch_missing:
                missing.append(ident)
                continue
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "FootballResearch/1.0"}), timeout=40).read()
            json.loads(raw)
            path.write_bytes(raw)
            state["files"][ident] = {"url": url, "sha256": hashlib.sha256(raw).hexdigest(),
                                    "retrieved_utc": datetime.now(timezone.utc).isoformat()}
            checkpoint.write_text(json.dumps(state, indent=2)+"\n", encoding="utf-8")
            time.sleep(1)
        raw = path.read_bytes()
        evidence = state["files"].get(ident) or known.get(ident)
        if not evidence or hashlib.sha256(raw).hexdigest() != evidence["sha256"]:
            raise ValueError(f"Unpinned or changed event file: {ident}")
        try:
            row = verified_extract(json.loads(raw), match, url)
            row["source_sha256"] = evidence["sha256"]
            rows.append(row)
        except ValueError as error:
            rejected.append({"match_id": ident, "reason": str(error)})
        if number % 10 == 0 or number == len(matches):
            print(f"{number}/{len(matches)} checked; eligible={len(rows)} rejected={len(rejected)}", flush=True)
    output = OUT / "event_corpus.csv"
    if not rows:
        raise ValueError("No verified event matches; preserve previous output")
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    counts = Counter((r["competition"], r["season"]) for r in rows)
    report = {"source": "StatsBomb Open Data", "terms_url": "https://github.com/hudl/open-data/blob/master/README.md",
              "attribution": "StatsBomb; published research also requires the StatsBomb logo",
              "source_lists_sha256": inputs, "requested": len(matches), "eligible": len(rows),
              "missing_event_ids": missing, "rejected": rejected,
              "coverage": [{"competition": k[0], "season": k[1], "matches": v} for k, v in sorted(counts.items())],
              "csv_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
              "active_in_current_score_model": False,
              "limitations": ["2022/2024 tournament history and selected 2023/24 Bundesliga; not current league coverage",
                              "Corner target is annotated corner passes; no equivalence to a bookmaker settlement rule assumed",
                              "Regulation goals are event-derived; shootouts and extra time are excluded"]}
    (OUT / "event_corpus_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("requested", "eligible", "missing_event_ids", "rejected")}, ensure_ascii=True))


if __name__ == "__main__":
    main()
