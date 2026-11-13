"""Build full-season 2017/18 shot/corner tables from CC BY 4.0 Wyscout data.

Attribution: Pappalardo & Massucco (2019), Soccer match event dataset,
https://doi.org/10.6084/m9.figshare.c.4415000. No provider xG is claimed.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter

from train_goal_model import ROOT

OUT = ROOT / "data/wyscout"
LEAGUES = {"England": ("Premier League", 380), "France": ("Ligue 1", 380),
           "Germany": ("Bundesliga", 306), "Italy": ("Serie A", 380), "Spain": ("La Liga", 380)}


def iter_json_array(stream):
    """Decode a large JSON array incrementally, keeping at most a few MB in RAM."""
    decoder = json.JSONDecoder()
    buffer, offset, eof, opened = "", 0, False, False
    while True:
        while offset < len(buffer) and buffer[offset].isspace():
            offset += 1
        if not opened:
            if offset < len(buffer):
                if buffer[offset] != "[":
                    raise ValueError("Expected an event JSON array")
                opened, offset = True, offset + 1
            elif eof:
                raise ValueError("Empty JSON source")
        while opened and offset < len(buffer) and (buffer[offset].isspace() or buffer[offset] == ","):
            offset += 1
        if opened and offset < len(buffer) and buffer[offset] == "]":
            return
        if opened:
            try:
                value, end = decoder.raw_decode(buffer, offset)
            except json.JSONDecodeError:
                if eof:
                    raise
            else:
                offset = end
                yield value
                continue
        chunk = stream.read(1024 * 1024)
        if not chunk:
            eof = True
        buffer, offset = buffer[offset:] + chunk, 0


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    sources = json.loads((OUT / "sources.json").read_text(encoding="utf-8"))
    for source in sources["files"]:
        if hashlib.sha256((OUT / "raw" / source["file"]).read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Wyscout raw source changed: {source['file']}")
    teams = {str(t["wyId"]): re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), t["name"])
             for t in json.loads((OUT / "raw/teams.json").read_bytes())}
    metrics, shots, coverage = [], [], []
    with zipfile.ZipFile(OUT / "raw/matches.zip") as matches_zip, zipfile.ZipFile(OUT / "raw/events.zip") as events_zip:
        for country, (league, expected) in LEAGUES.items():
            matches = json.loads(matches_zip.read(f"matches_{country}.json"))
            if len(matches) != expected or len({m["wyId"] for m in matches}) != expected:
                raise ValueError(f"Incomplete Wyscout match list: {country}")
            index = {}
            for m in matches:
                sides = {t["side"]: (str(t["teamId"]), t["score"]) for t in m["teamsData"].values()}
                hid, hg = sides["home"]
                aid, ag = sides["away"]
                index[m["wyId"]] = {"competition": league, "season": "2017-18",
                    "date": m["dateutc"][:10], "match_id": str(m["wyId"]),
                    "home_id": hid, "away_id": aid, "home": teams[hid], "away": teams[aid],
                    "home_goals": hg, "away_goals": ag, "home_shots": 0, "away_shots": 0,
                    "home_corners": 0, "away_corners": 0, "home_event_goals": 0, "away_event_goals": 0,
                    "event_periods": set(), "event_count": 0}
            counter = Counter()
            with events_zip.open(f"events_{country}.json") as stream:
                for event in iter_json_array(io.TextIOWrapper(stream, encoding="utf-8")):
                    if event["matchId"] not in index:
                        raise ValueError("Event has no Wyscout match")
                    if event["matchPeriod"] not in ("1H", "2H"):
                        continue
                    row = index[event["matchId"]]
                    team = str(event["teamId"])
                    if team not in (row["home_id"], row["away_id"]):
                        raise ValueError("Unknown Wyscout event team")
                    side = "home" if team == row["home_id"] else "away"
                    row["event_count"] += 1
                    row["event_periods"].add(event["matchPeriod"])
                    counter["events"] += 1
                    tags = {t["id"] for t in event["tags"]}
                    is_shot = event["eventId"] == 10 or event["subEventName"] in ("Free kick shot", "Penalty")
                    if 102 in tags:
                        row[("away" if side == "home" else "home") + "_event_goals"] += 1
                    elif event["eventId"] != 9 and 101 in tags:
                        # Direct corner goals are tagged on the restart; goalkeeper
                        # save-attempt goal tags are the same goal and must not double it.
                        row[side + "_event_goals"] += 1
                    if event["subEventName"] == "Corner":
                        row[side + "_corners"] += 1
                        counter["corners"] += 1
                    if is_shot:
                        if not event["positions"]:
                            raise ValueError("Shot has no location")
                        location = event["positions"][0]
                        if not all(0 <= location[k] <= 100 for k in ("x", "y")):
                            raise ValueError("Invalid normalized shot location")
                        row[side + "_shots"] += 1
                        shots.append({"competition": league, "date": row["date"],
                                      "match_id": row["match_id"], "team_id": team,
                                      "shot_id": event["id"], "x": location["x"], "y": location["y"],
                                      "header": int(403 in tags), "penalty": int(event["subEventName"] == "Penalty"),
                                      "free_kick": int(event["subEventName"] == "Free kick shot"),
                                      "goal": int(101 in tags and 102 not in tags)})
                        counter["shots"] += 1
            statuses = Counter()
            for row in index.values():
                complete = (row.pop("event_periods") == {"1H", "2H"} and row["event_count"] > 500)
                consistent = all(row[side + "_goals"] == row[side + "_event_goals"] for side in ("home", "away"))
                row["coverage_status"] = "complete" if complete and consistent else "goal_timeline_mismatch" if complete else "partial_events"
                row["source"] = "Wyscout open data, CC BY 4.0"
                statuses[row["coverage_status"]] += 1
                metrics.append(row)
            coverage.append({"competition": league, "season": "2017-18", "fixtures": len(index),
                             "expected_fixtures": expected, "status": dict(statuses), **counter})
            print(json.dumps(coverage[-1]), flush=True)
    metrics.sort(key=lambda row: (row["date"], row["match_id"]))
    shots.sort(key=lambda row: (row["date"], row["shot_id"]))
    write_csv(OUT / "match_metrics.csv", metrics)
    write_csv(OUT / "shots.csv", shots)
    report = {"source": sources["attribution"], "licence": sources["licence"],
              "source_manifest_sha256": hashlib.sha256((OUT / "sources.json").read_bytes()).hexdigest(),
              "metrics_sha256": hashlib.sha256((OUT / "match_metrics.csv").read_bytes()).hexdigest(),
              "shots_sha256": hashlib.sha256((OUT / "shots.csv").read_bytes()).hexdigest(),
              "matches": len(metrics), "shots": len(shots), "coverage": coverage,
              "xg": "No provider xG; separate logistic model derives shot probabilities",
              "current_season_coverage": False}
    (OUT / "coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
