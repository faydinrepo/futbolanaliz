"""Extract 2021/22–2026/27 Türkiye Kupası schedules from TFF's official pages.

This separately attributed table is for match workload, never goal training.
TFF's displayed cup score is not assumed to be a 90-minute result.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html.parser
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/tff_cup"
URL = "https://www.tff.org/default.aspx?pageID=598"
SEASON_URLS = {"2021-22": "https://www.tff.org/default.aspx?pageID=1578",
               "2022-23": "https://www.tff.org/default.aspx?pageID=1634",
               "2023-24": "https://www.tff.org/Default.aspx?pageId=1666",
               "2024-25": "https://www.tff.org/Default.aspx?pageId=1734",
               "2025-26": "https://www.tff.org/Default.aspx?pageId=1771",
               "2026-27": URL}
MONTHS = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5,
          "haziran": 6, "temmuz": 7, "ağustos": 8, "eylül": 9,
          "ekim": 10, "kasım": 11, "aralık": 12}
FIELDS = ["competition", "season", "date", "time", "home_id", "away_id",
          "home", "away", "ft_home", "ft_away", "status", "score_basis",
          "tff_match_id", "source_url"]


class CupParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.row = None
        self.capture = None

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == "tr":
            self.row = {"fields": {}, "ids": {}, "match_id": ""}
        if self.row is None:
            return
        identifier = props.get("id") or ""
        match = re.search(r"kupaMaclari_ctl\d+_lbl(Tarih|Takim1|Takim2|Skor)$", identifier)
        if match:
            self.capture = match.group(1)
            self.row["fields"][self.capture] = ""
            href = props.get("href") or ""
            club = re.search(r"kulupID=(\d+)", href, re.IGNORECASE)
            fixture = re.search(r"macId=(\d+)", href, re.IGNORECASE)
            if club:
                self.row["ids"][self.capture] = club.group(1)
            if fixture:
                self.row["match_id"] = fixture.group(1)

    def handle_data(self, data):
        if self.row is not None and self.capture:
            self.row["fields"][self.capture] += data

    def handle_endtag(self, tag):
        if tag in ("a", "span"):
            self.capture = None
        if tag == "tr" and self.row is not None:
            if self.row["fields"].get("Tarih"):
                self.rows.append(self.row)
            self.row = None
            self.capture = None


def parse(raw: bytes, season: str = "2026-27") -> list[dict]:
    parser = CupParser()
    parser.feed(raw.decode("windows-1254"))
    rows = []
    seen = set()
    for item in parser.rows:
        fields = {key: " ".join(value.split()) for key, value in item["fields"].items()}
        m = re.fullmatch(r"(\d{1,2})\s+(\S+)\s+(20\d{2})(?:\s+(\d\d:\d\d))?",
                         fields["Tarih"])
        numeric = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(20\d{2})(?:\s+(\d\d:\d\d))?",
                               fields["Tarih"]) if not m else None
        years = {int(season[:4]), int(season[:2] + season[-2:])}
        if not (m or numeric) or int((m or numeric).group(3)) not in years or (m and m.group(2).lower() not in MONTHS):
            raise ValueError(f"Unexpected cup date: {fields['Tarih']}")
        score = re.fullmatch(r"(\d+)\s*-\s*(\d+)", fields.get("Skor", ""))
        if not score and fields.get("Skor") not in ("-", ""):
            raise ValueError(f"Unexpected cup score: {fields.get('Skor')}")
        match_id = item["match_id"]
        if not match_id or match_id in seen or not fields.get("Takim1") or not fields.get("Takim2"):
            raise ValueError(f"Missing/duplicate cup fixture identity: {item}")
        seen.add(match_id)
        parsed = m or numeric
        month = MONTHS[m.group(2).lower()] if m else int(numeric.group(2))
        if not 1 <= month <= 12:
            raise ValueError(f"Unexpected cup month: {fields['Tarih']}")
        day = f"{parsed.group(3)}-{month:02d}-{int(parsed.group(1)):02d}"
        rows.append({"competition": "Türkiye Kupası", "season": season, "date": day,
                     "time": parsed.group(4) or "", "home_id": item["ids"].get("Takim1", ""),
                     "away_id": item["ids"].get("Takim2", ""),
                     "home": fields["Takim1"], "away": fields["Takim2"],
                     "ft_home": score.group(1) if score else "",
                     "ft_away": score.group(2) if score else "",
                     "status": "displayed_result" if score else "unresolved_or_future",
                     "score_basis": "tff_cup_display_90_unverified" if score else "",
                     "tff_match_id": match_id,
                     "source_url": f"https://www.tff.org/Default.aspx?pageID=29&macId={match_id}"})
    if len(rows) < 50:
        raise ValueError(f"Too few cup fixtures parsed: {len(rows)}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--season", choices=("all", *SEASON_URLS), default="2026-27")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    for season in (SEASON_URLS if args.season == "all" else (args.season,)):
        build_season(season, args.refresh)


def build_season(season: str, refresh: bool) -> None:
    raw_path = OUT / f"raw_{season}.html"
    manifest_path = OUT / f"manifest_{season}.json"
    if raw_path.exists() and not refresh:
        raw = raw_path.read_bytes()
        if not manifest_path.exists():
            raise ValueError(f"Cached cup HTML has no retrieval manifest: {season}; use --refresh")
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if hashlib.sha256(raw).hexdigest() != previous["raw_sha256"]:
            raise ValueError(f"Cached cup HTML differs from its manifest: {season}")
        retrieved_utc = previous["retrieved_utc"]
    else:
        request = urllib.request.Request(SEASON_URLS[season], headers={"User-Agent": "FootballResearch/0.1 (local personal analysis)"})
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
        retrieved_utc = datetime.now(timezone.utc).isoformat()
        if raw_path.exists() and raw != raw_path.read_bytes():
            old = raw_path.read_bytes()
            archive = OUT / "archive"
            archive.mkdir(exist_ok=True)
            (archive / f"raw_{season}_{hashlib.sha256(old).hexdigest()[:12]}.html").write_bytes(old)
    rows = parse(raw, season)
    raw_path.write_bytes(raw)
    csv_path = OUT / f"matches_{season}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = {"source_url": SEASON_URLS[season], "source_terms": "https://www.tff.org/Default.aspx?pageID=179",
              "use": "attributed personal/non-commercial research; do not republish raw HTML",
              "retrieved_utc": retrieved_utc,
              "raw_sha256": hashlib.sha256(raw).hexdigest(),
              "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
              "fixtures": len(rows), "displayed_results": sum(bool(x["ft_home"]) for x in rows),
              "missing_club_ids": sum(not x["home_id"] or not x["away_id"] for x in rows)}
    manifest_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"season": season, **report}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
