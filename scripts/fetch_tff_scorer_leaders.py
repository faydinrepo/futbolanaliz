"""Fetch current official TFF scorer leaderboards for Süper Lig and 1. Lig.

Writes data/tff_scorer_leaders_latest.csv and data/tff_scorer_leaders_latest.json
while preserving historical dated snapshots untouched.
"""

from __future__ import annotations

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
OUT_CSV = ROOT / "data/tff_scorer_leaders_latest.csv"
OUT_JSON = ROOT / "data/tff_scorer_leaders_latest.json"
SEASON = "2026-27"
SOURCE_URLS = {
    "Süper Lig": "https://www.tff.org/default.aspx?pageID=821",
    "Türkiye 1. Lig": "https://www.tff.org/default.aspx?pageID=822",
}
SCORER_ID = re.compile(r"rptGolKralligi_ctl(\d+)_(lblOyuncu|lblKulup|lblGolSayisi)")


class ScorerParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: dict[str, dict[str, str]] = {}
        self.current: tuple[str, str, list[str]] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in ("a", "span"):
            return
        element_id = dict(attrs).get("id") or ""
        matched = SCORER_ID.search(element_id)
        if matched:
            self.current = (matched.group(1), matched.group(2), [])

    def handle_data(self, data: str) -> None:
        if self.current is not None:
            self.current[2].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag not in ("a", "span") or self.current is None:
            return
        index, field, parts = self.current
        self.current = None
        text = " ".join("".join(parts).split())
        self.rows.setdefault(index, {})[field] = text


def parse_scorers(raw: bytes, league: str, url: str, as_of: str) -> list[dict]:
    parser = ScorerParser()
    parser.feed(raw.decode("windows-1254", errors="strict"))
    rows = []
    for index in sorted(parser.rows, key=lambda key: int(key)):
        item = parser.rows[index]
        player = item.get("lblOyuncu", "").strip()
        team = item.get("lblKulup", "").strip()
        goals_text = item.get("lblGolSayisi", "").strip()
        if not player or not team or not goals_text.isdigit():
            continue
        goals = int(goals_text)
        if goals <= 0:
            continue
        rows.append({
            "league": league,
            "season": SEASON,
            "as_of": as_of,
            "team": team,
            "player": player,
            "goals": goals,
            "source_url": url,
        })
    if len(rows) < 20:
        raise ValueError(f"Unexpectedly few scorer rows parsed for {league}: {len(rows)}")
    return rows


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
    raise RuntimeError("TFF scorer request retry limit reached")


def main() -> None:
    now = datetime.now(timezone.utc)
    as_of = now.date().isoformat()
    all_rows: list[dict] = []
    counts: dict[str, int] = {}
    for idx, (league, url) in enumerate(SOURCE_URLS.items()):
        if idx:
            time.sleep(1.05)
        parsed = parse_scorers(fetch(url), league, url, as_of)
        all_rows.extend(parsed)
        counts[league] = len(parsed)
    fields = ["league", "season", "as_of", "team", "player", "goals", "source_url"]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    manifest = {
        "snapshot_utc": now.isoformat().replace("+00:00", "Z"),
        "season": SEASON,
        "csv": OUT_CSV.name,
        "sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
        "source_urls": SOURCE_URLS,
        "rows_by_league": counts,
        "limitations": [
            "A leaderboard snapshot, not a complete player event or minutes dataset.",
            "Player availability and starting lineups are not verified.",
            "Candidates are ranked by current-season goals only; no scorer probabilities have been trained or backtested.",
            "TFF attribution and non-commercial research terms apply.",
        ],
    }
    OUT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"csv": str(OUT_CSV), "manifest": str(OUT_JSON), "rows_by_league": counts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
