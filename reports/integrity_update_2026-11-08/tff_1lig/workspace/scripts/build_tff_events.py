"""Cache and audit TFF match details for non-commercial card research.

Run from the repository root. Public TFF pages are fetched at most once per
second; cached HTML is reused and stays under the ignored raw/ directory.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html.parser
import json
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DETAIL_ID = re.compile(r"grdTakim([12])_rpt(Kadrolar|Goller|Kartlar)_ctl(\d+)_(\w+)")
URL = "https://www.tff.org/Default.aspx?pageID=29&macId={}"


class DetailParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lineups = Counter()
        self.card_icons: dict[tuple[str, str], str] = {}
        self.events: list[dict] = []
        self.starters: list[dict] = []
        self.current: tuple[str, str, str, str, list[str]] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        props = dict(attrs)
        match = DETAIL_ID.search(props.get("id") or "")
        if not match:
            return
        side, section, index, field = match.groups()
        if tag == "img" and section == "Kartlar" and field == "k":
            self.card_icons[(side, index)] = props.get("alt") or props.get("src") or ""
        if tag == "a" and field in ("lnkOyuncu", "lblGol", "lblKart"):
            self.current = (side, section, index, props.get("href") or "", [])

    def handle_data(self, data: str) -> None:
        if self.current:
            self.current[4].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or not self.current:
            return
        side, section, index, href, parts = self.current
        self.current = None
        label = " ".join("".join(parts).split())
        if section == "Kadrolar":
            self.lineups[side] += 1
            player = re.search(r"kisiId=(\d+)", href, re.IGNORECASE)
            self.starters.append({"side": "home" if side == "1" else "away",
                                  "player_id": player.group(1) if player else "",
                                  "player": label})
            return
        if section == "Kartlar":
            icon = self.card_icons.get((side, index), "").lower()
            kind = "yellow" if "sari" in icon or "sarı" in icon else "red" if "kirmizi" in icon or "kırmızı" in icon else "unknown_card"
        else:
            kind = "goal"
            label = label.split(",", 1)[0]
        player = re.search(r"kisiId=(\d+)", href, re.IGNORECASE)
        self.events.append({"side": "home" if side == "1" else "away",
                            "type": kind, "player_id": player.group(1) if player else "",
                            "player": label})


def parse_detail(raw: bytes) -> tuple[dict, list[dict]]:
    parser = DetailParser()
    parser.feed(raw.decode("windows-1254"))
    counts = Counter((event["side"], event["type"]) for event in parser.events)
    complete = parser.lineups["1"] >= 11 and parser.lineups["2"] >= 11
    summary = {"status": "complete" if complete else "missing_lineups",
               "lineup_home": parser.lineups["1"], "lineup_away": parser.lineups["2"],
               "yellow_home": counts["home", "yellow"] if complete else "",
               "yellow_away": counts["away", "yellow"] if complete else "",
               "red_home": counts["home", "red"] if complete else "",
               "red_away": counts["away", "red"] if complete else "",
               "goal_events_home": counts["home", "goal"] if complete else "",
               "goal_events_away": counts["away", "goal"] if complete else "",
               "unknown_card_events": (counts["home", "unknown_card"]
                                       + counts["away", "unknown_card"])}
    if summary["unknown_card_events"]:
        summary["status"] = "unknown_card_icon"
    return summary, parser.events


def validate_timeline(summary: dict, ft_home: int, ft_away: int) -> dict:
    """Do not mistake a page with unpublished events for a zero-card match."""
    if (summary["status"] == "complete" and
            summary["goal_events_home"] + summary["goal_events_away"] != ft_home + ft_away):
        # An own goal can switch the side of an event, but not the total.
        summary = {**summary, "status": "missing_event_timeline"}
        for field in ("yellow_home", "yellow_away", "red_home", "red_away"):
            summary[field] = ""
    return summary


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (local personal analysis)"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except (urllib.error.HTTPError, urllib.error.URLError):
            if attempt == 3:
                raise
            time.sleep(min(5 * 2 ** attempt, 30))
    raise RuntimeError("TFF request retry limit reached")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=("superlig", "1lig"), default="superlig")
    parser.add_argument("--season", choices=("2025-26", "2026-27"), required=True)
    parser.add_argument("--max-matches", type=int, help="Smoke test on the first N scored fixtures")
    parser.add_argument("--refresh-incomplete", action="store_true",
                        help="Refetch incomplete cached details, archiving prior HTML by SHA-256")
    args = parser.parse_args()
    slug = "tff_superlig" if args.competition == "superlig" else "tff_1lig"
    source = ROOT / "data" / slug / "matches_verified.csv"
    with source.open(encoding="utf-8", newline="") as file:
        fixtures = [row for row in csv.DictReader(file)
                    if row["season"] == args.season and row["ft_home"] and row["ft_away"]
                    and row["time"] and row["prediction_eligible"] == "1"]
    fixtures.sort(key=lambda row: (row["date"], row["tff_match_id"]))
    if args.max_matches is not None:
        fixtures = fixtures[:args.max_matches]
    cache = source.parent / "raw" / "events"
    cache.mkdir(parents=True, exist_ok=True)
    rows, player_rows = [], []
    last_fetch = 0.0
    for index, fixture in enumerate(fixtures, 1):
        match_id = fixture["tff_match_id"]
        path = cache / f"{match_id}.html"
        url = URL.format(match_id)
        previous = path.read_bytes() if path.exists() else None
        refresh = False
        if previous is not None and args.refresh_incomplete:
            prior_summary, _ = parse_detail(previous)
            refresh = validate_timeline(prior_summary, int(fixture["ft_home"]),
                                        int(fixture["ft_away"]))["status"] != "complete"
        if previous is None or refresh:
            pause = 1.0 - (time.monotonic() - last_fetch)
            if pause > 0:
                time.sleep(pause)
            raw = fetch(url)
            last_fetch = time.monotonic()
            parse_detail(raw)  # Reject undecodable pages before replacing the cache.
            if previous is not None and previous != raw:
                history = cache / "history"
                history.mkdir(exist_ok=True)
                archived = history / f"{match_id}-{hashlib.sha256(previous).hexdigest()}.html"
                if archived.exists() and archived.read_bytes() != previous:
                    raise ValueError("TFF detail archive hash collision")
                archived.write_bytes(previous)
            path.write_bytes(raw)
        else:
            raw = path.read_bytes()
        summary, events = parse_detail(raw)
        summary = validate_timeline(summary, int(fixture["ft_home"]),
                                    int(fixture["ft_away"]))
        rows.append({"competition": fixture["competition"], "season": fixture["season"],
                     "date": fixture["date"], "tff_match_id": match_id,
                     "home_id": fixture["home_id"], "away_id": fixture["away_id"],
                     "home": fixture["home"], "away": fixture["away"],
                     "ft_home": fixture["ft_home"], "ft_away": fixture["ft_away"],
                     **summary, "source_url": url,
                     "source_sha256": hashlib.sha256(raw).hexdigest()})
        for event in events:
            player_rows.append({"tff_match_id": match_id, "date": fixture["date"], **event})
        if index % 25 == 0 or index == len(fixtures):
            print(f"{slug} {args.season}: {index}/{len(fixtures)} details", flush=True)
    stem = f"events_{args.season}"
    for name, data in ((f"{stem}.csv", rows), (f"{stem}_players.csv", player_rows)):
        if not data and name == f"{stem}.csv":
            continue
        fields = list(data[0]) if data else ["tff_match_id", "date", "side", "type", "player_id", "player"]
        with (source.parent / name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    report = {"created_utc": datetime.now(timezone.utc).isoformat(),
              "source": "TFF match detail, attributed non-commercial research",
              "fixture_data_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "fixtures": len(fixtures), "status": dict(Counter(row["status"] for row in rows)),
              "match_csv_sha256": hashlib.sha256((source.parent / f"{stem}.csv").read_bytes()).hexdigest(),
              "player_csv_sha256": hashlib.sha256((source.parent / f"{stem}_players.csv").read_bytes()).hexdigest()}
    (source.parent / f"{stem}_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["status"], ensure_ascii=False))


if __name__ == "__main__":
    main()
