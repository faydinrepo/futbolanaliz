"""Fetch TFF's public 1. Lig weekly fixture pages for personal research.

TFF permits attributed, non-commercial use of site information; the raw HTML
is cached locally and should not be republished. Requests are paced at one per
second. Existing files are reused so interrupted downloads resume safely.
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
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/tff_1lig"
SEASONS = {"2021-22": (1580, 38), "2022-23": (1629, 38),
           "2023-24": (1649, 34), "2024-25": (1731, 38),
           "2025-26": (1772, 38), "2026-27": (142, 38)}
SUPER_OUT = ROOT / "data/tff_superlig"
SUPER_SEASONS = {"2021-22": (1576, 38), "2022-23": (1628, 38),
                 "2023-24": (1648, 38), "2024-25": (1730, 38),
                 "2025-26": (1768, 34), "2026-27": (198, 34)}
FIELDS = ["competition", "season", "round", "date", "time", "home_id", "away_id",
          "home", "away", "ft_home", "ft_away", "score_basis", "tff_match_id", "source_url"]
SCORE = re.compile(r"^(\d+)\s*-\s*(\d+)$")


class WeekParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[dict] = []
        self.current: dict | None = None
        self.cell: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        props = dict(attrs)
        if tag == "tr" and "haftaninMaclariTr" in (props.get("class") or "").split():
            self.current = {"cells": {}, "match_id": "", "clubs": {}}
        elif self.current is not None and tag == "td":
            classes = (props.get("class") or "").split()
            self.cell = next((name for name in ("haftaninMaclariTarih", "haftaninMaclariEv",
                                                 "haftaninMaclariSkor", "haftaninMaclariDeplasman")
                              if name in classes), None)
            if self.cell:
                self.current["cells"][self.cell] = ""
        elif self.current is not None and tag == "a":
            href = props.get("href") or ""
            match = re.search(r"macId=(\d+)", href, re.IGNORECASE)
            if match:
                self.current["match_id"] = match.group(1)
            club = re.search(r"kulupID=(\d+)", href, re.IGNORECASE)
            if club and self.cell:
                self.current["clubs"][self.cell] = club.group(1)

    def handle_data(self, data: str) -> None:
        if self.current is not None and self.cell:
            self.current["cells"][self.cell] += data

    def handle_endtag(self, tag: str) -> None:
        if self.current is None:
            return
        if tag == "td":
            self.cell = None
        elif tag == "tr":
            self.rows.append(self.current)
            self.current = None
            self.cell = None


def parse_week(raw: bytes, season: str, week: int, url: str,
               competition: str = "Türkiye 1. Lig") -> list[dict]:
    parser = WeekParser()
    parser.feed(raw.decode("windows-1254", errors="strict"))
    output = []
    seen: dict[str, dict] = {}
    for entry in parser.rows:
        cells = {key: " ".join(value.split()) for key, value in entry["cells"].items()}
        date_time = cells.get("haftaninMaclariTarih", "")
        match = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{2}:\d{2}))?", date_time)
        if not match or not entry["match_id"]:
            raise ValueError(f"Missing date/time or TFF match ID: {season} round {week} {cells}")
        score_text = cells.get("haftaninMaclariSkor", "")
        score = SCORE.fullmatch(score_text)
        if not score and score_text not in ("-", ""):
            raise ValueError(f"Unrecognized TFF score: {season} round {week} {score_text}")
        home = cells.get("haftaninMaclariEv", "")
        away = cells.get("haftaninMaclariDeplasman", "")
        if not home or not away:
            raise ValueError(f"Missing TFF team: {season} round {week} {cells}")
        row = {"competition": competition, "season": season, "round": week,
                       "date": f"{int(match.group(3)):04d}-{int(match.group(2)):02d}-{int(match.group(1)):02d}",
                       "time": match.group(4) or "",
                       "home_id": entry["clubs"].get("haftaninMaclariEv", ""),
                       "away_id": entry["clubs"].get("haftaninMaclariDeplasman", ""),
                       "home": home, "away": away,
                       "ft_home": score.group(1) if score else "",
                       "ft_away": score.group(2) if score else "",
                       "score_basis": ("tff_display_no_kickoff_time" if not match.group(4)
                                       else "tff_display_regular_league") if score else "",
                       "tff_match_id": entry["match_id"], "source_url": url}
        prior = seen.get(entry["match_id"])
        if prior is not None:
            if prior != row:
                raise ValueError(f"Conflicting duplicate TFF match ID: {season} round {week} {entry['match_id']}")
            continue
        seen[entry["match_id"]] = row
        output.append(row)
    if not 7 <= len(output) <= 11:
        raise ValueError(f"Unexpected TFF weekly match count: {season} week {week}: {len(output)}")
    return output


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (local personal analysis)"})
    for attempt in range(1, 5):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise
            wait = float(error.headers.get("Retry-After") or min(10 * 2 ** (attempt - 1), 60))
            time.sleep(max(1.0, wait))
        except urllib.error.URLError:
            if attempt == 4:
                raise
            time.sleep(min(5 * 2 ** (attempt - 1), 30))
    raise RuntimeError("TFF source retry limit reached")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=["1lig", "superlig"], default="1lig")
    parser.add_argument("--season", choices=[*SEASONS, "all"], default="all")
    parser.add_argument("--max-round", type=int, default=None,
                        help="Limit rounds for a source-format smoke test")
    parser.add_argument("--refresh-round", type=int, default=None,
                        help="Refetch one changed round, preserving the previous HTML by hash")
    args = parser.parse_args()
    if args.refresh_round is not None and args.season == "all":
        parser.error("--refresh-round requires a single season")
    season_map = SUPER_SEASONS if args.competition == "superlig" else SEASONS
    output = SUPER_OUT if args.competition == "superlig" else OUT
    competition = "Süper Lig" if args.competition == "superlig" else "Türkiye 1. Lig"
    seasons = [args.season] if args.season != "all" else list(season_map)
    output.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        page_id, rounds = season_map[season]
        if args.max_round is not None:
            rounds = min(rounds, args.max_round)
        folder = output / "raw" / season
        folder.mkdir(parents=True, exist_ok=True)
        all_rows = []
        sources = []
        for week in range(1, rounds + 1):
            url = f"https://www.tff.org/Default.aspx?pageID={page_id}&hafta={week}"
            path = folder / f"week{week:02d}.html"
            if path.exists() and week != args.refresh_round:
                raw = path.read_bytes()
                retrieved = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
            else:
                raw = fetch(url)
                retrieved = datetime.now(timezone.utc).isoformat()
                parse_week(raw, season, week, url, competition)
                if path.exists() and path.read_bytes() != raw:
                    old = path.read_bytes()
                    history = folder / "history"
                    history.mkdir(exist_ok=True)
                    (history / f"week{week:02d}-{hashlib.sha256(old).hexdigest()[:16]}.html").write_bytes(old)
                path.write_bytes(raw)
                time.sleep(1.05)
            week_rows = parse_week(raw, season, week, url, competition)
            all_rows.extend(week_rows)
            sources.append({"round": week, "url": url, "sha256": hashlib.sha256(raw).hexdigest(),
                            "retrieved_utc": retrieved, "matches": len(week_rows),
                            "scored": sum(bool(row["ft_home"]) for row in week_rows)})
            print(f"{season} round {week}/{rounds}: {len(week_rows)} fixtures", flush=True)
        ids = [row["tff_match_id"] for row in all_rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate TFF match IDs in {season}")
        with (output / f"matches_{season}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(all_rows)
        manifest = {"season": season, "competition": competition, "source": "TFF official",
                    "source_terms": "https://www.tff.org/Default.aspx?pageID=179",
                    "use": "attributed personal/non-commercial research; no raw HTML redistribution",
                    "rounds": rounds, "fixtures": len(all_rows),
                    "scored": sum(bool(row["ft_home"]) for row in all_rows), "sources": sources}
        (output / f"manifest_{season}.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{season}: {manifest['fixtures']} fixtures, {manifest['scored']} scored")


if __name__ == "__main__":
    main()
