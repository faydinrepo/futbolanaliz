"""Rebuild the CC0 pilot match table from pinned OpenFootball source blobs.

Run: python scripts/build_pilot.py
Use --fetch-missing on a machine with access to api.github.com when raw files
are absent. The checked-in raw files let this run entirely offline.
"""

from __future__ import annotations

import argparse
import base64
import csv
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Mapping


ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "competition", "season", "date", "time", "home", "away",
    "ft_home", "ft_away", "ht_home", "ht_away", "stage",
    "source_id", "source_line", "score_basis",
]
MONTHS = {month: index for index, month in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1
)}
DATE_RE = re.compile(
    r"^\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Za-z]{3})\s+(\d{1,2})(?:\s+((?:19|20)\d{2}))?"
)
STAGE_RE = re.compile(r"^\s*▪\s*(.+)$")
CLUB_RE = re.compile(
    r"^\s*(?:(\d{1,2}:\d{2})\s+)?(.+?)\s+v\s+(.+?)\s+"
    r"(\d+)-(\d+)(?:\s+\((\d+)-(\d+)\))?(?:\s+.*)?$"
)
NATIONAL_RE = re.compile(r"^\s*(.+?)\s+(\d+)-(\d+)\s+(.+?)(?:\s+@.*)?$")


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


class RateLimitGate:
    """Keep a request reserve and wait for GitHub's reset before the next call."""

    def __init__(self, reserve_requests: int = 5) -> None:
        if reserve_requests < 0:
            raise ValueError("reserve_requests must be non-negative")
        self.reserve_requests = reserve_requests
        self.remaining: int | None = None
        self.reset_at: float | None = None

    def update(self, headers: Mapping[str, str]) -> None:
        remaining = headers.get("X-RateLimit-Remaining")
        reset = headers.get("X-RateLimit-Reset")
        if remaining is not None and reset is not None:
            self.remaining = int(remaining)
            self.reset_at = float(reset)

    def before_request(self) -> None:
        if self.remaining is None or self.reset_at is None:
            return
        if self.remaining > self.reserve_requests:
            return
        wait = max(0.0, self.reset_at - time.time() + 1.0)
        if wait:
            print(f"GitHub quota reserve reached ({self.remaining} left); waiting {wait:.0f}s for reset")
            time.sleep(wait)
        # The next response supplies the refreshed quota. Avoid sleeping twice.
        self.remaining = None
        self.reset_at = None


def rate_limit_wait_seconds(error: urllib.error.HTTPError, attempt: int) -> float | None:
    """Return a wait only for a 403/429 response that represents rate limiting."""
    if error.code not in (403, 429):
        return None
    retry_after = error.headers.get("Retry-After")
    remaining = error.headers.get("X-RateLimit-Remaining")
    reset = error.headers.get("X-RateLimit-Reset")
    body = error.read().decode("utf-8", errors="replace").lower()
    if error.code != 429 and not (retry_after or remaining == "0" or "rate limit" in body):
        return None

    if retry_after:
        try:
            return max(1.0, float(retry_after))
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(retry_after)
                return max(1.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError):
                pass
    if remaining == "0" and reset:
        try:
            return max(1.0, float(reset) - time.time() + 1.0)
        except ValueError:
            pass
    return float(min(30 * 2 ** (attempt - 1), 600))


def fetch_github_blob(url: str, gate: RateLimitGate, max_attempts: int = 6) -> bytes:
    for attempt in range(1, max_attempts + 1):
        gate.before_request()
        request = urllib.request.Request(url, headers={"User-Agent": "openfootball-pilot/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
                gate.update(response.headers)
            if payload.get("encoding") != "base64":
                raise ValueError(f"Unexpected GitHub encoding: {url}")
            return base64.b64decode(payload["content"])
        except urllib.error.HTTPError as error:
            wait = rate_limit_wait_seconds(error, attempt)
            if wait is None or attempt == max_attempts:
                raise
            print(f"GitHub rate limit; waiting {wait:.0f}s before attempt {attempt + 1}/{max_attempts}")
            time.sleep(wait)
            gate.remaining = None
            gate.reset_at = None
    raise RuntimeError("GitHub fetch attempts exhausted")


def load_source(source: dict, raw_dir: Path, fetch_missing: bool, gate: RateLimitGate) -> str:
    ext = ".json" if source["source_url"].endswith(".json") else ".txt"
    path = raw_dir / f"{source['source_id']}{ext}"
    if not path.exists() and fetch_missing:
        match = re.match(r"https://github\.com/([^/]+/[^/]+)/blob/master/", source["source_url"])
        if not match:
            raise ValueError(f"Unexpected source URL: {source['source_url']}")
        url = f"https://api.github.com/repos/{match.group(1)}/git/blobs/{source['blob_sha']}"
        data = fetch_github_blob(url, gate)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}; use --fetch-missing where GitHub is reachable")
    data = path.read_bytes()
    if git_blob_sha(data) != source["blob_sha"]:
        raise ValueError(f"Source hash mismatch: {path}")
    return data.decode("utf-8")


def record(source: dict, date: str, time: str, home: str, away: str,
           ft_home: object, ft_away: object, ht_home: object, ht_away: object,
           stage: str, line: int, score_basis: str) -> dict:
    return dict(zip(FIELDS, [
        source["competition"], source["season"], date, time, home, away,
        ft_home, ft_away, ht_home, ht_away, stage, source["source_id"], line, score_basis,
    ]))


def parse_json_source(source: dict, content: str) -> list[dict]:
    matches = json.loads(content)["matches"]
    rows = []
    for line, match in enumerate(matches, 1):
        score = match.get("score")
        full = score if isinstance(score, list) else (score or {}).get("ft")
        half = None if isinstance(score, list) else (score or {}).get("ht")
        rows.append(record(
            source, match.get("date", ""), match.get("time", ""),
            match.get("team1", ""), match.get("team2", ""),
            full[0] if full else "", full[1] if full else "",
            half[0] if half else "", half[1] if half else "",
            match.get("round", ""), line, "league_regular_time",
        ))
    return rows


def parse_text_source(source: dict, content: str) -> list[dict]:
    national = "/internationals/" in source["source_url"]
    year = int(re.search(r"(?:19|20)\d{2}", source["source_url"].split("/blob/master/")[1]).group())
    previous_month, current_date, current_time, stage = 0, "", "", ""
    rows = []
    for line_number, line in enumerate(content.splitlines(), 1):
        date_match = DATE_RE.match(line)
        if date_match:
            month = MONTHS[date_match.group(1)]
            explicit_year = date_match.group(3)
            if explicit_year:
                year = int(explicit_year)
            elif previous_month >= 10 and month <= 3:
                year += 1
            previous_month = month
            current_date = f"{year:04d}-{month:02d}-{int(date_match.group(2)):02d}"
            current_time = ""
            continue
        stage_match = STAGE_RE.match(line)
        if stage_match:
            stage = stage_match.group(1).strip()
            continue
        if national:
            match = NATIONAL_RE.match(line)
            if match:
                rows.append(record(source, current_date, "", match.group(1).strip(),
                                   match.group(4).strip(), match.group(2), match.group(3),
                                   "", "", stage, line_number, "source_display_unverified"))
        else:
            match = CLUB_RE.match(line)
            if match:
                if match.group(1):
                    current_time = match.group(1)
                basis = "league_regular_time"
                if source["competition"] != "Türkiye 1. Lig" or "Playoffs" in stage:
                    basis = "source_display_unverified"
                rows.append(record(source, current_date, current_time,
                                   match.group(2).strip(), match.group(3).strip(),
                                   match.group(4), match.group(5),
                                   match.group(6) or "", match.group(7) or "",
                                   stage, line_number, basis))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/pilot_manifest.json")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--output", type=Path, default=ROOT / "data/pilot_matches.csv")
    parser.add_argument("--fetch-missing", action="store_true")
    parser.add_argument("--reserve-requests", type=int, default=5,
                        help="Pause before the next GitHub request when remaining quota is at or below this value")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    all_rows = []
    gate = RateLimitGate(args.reserve_requests)
    for source in manifest["sources"]:
        content = load_source(source, args.raw_dir, args.fetch_missing, gate)
        rows = parse_json_source(source, content) if source["source_url"].endswith(".json") else parse_text_source(source, content)
        if len(rows) != source["rows"] or sum(bool(row["ft_home"] != "") for row in rows) != source["scored"]:
            raise ValueError(f"Source count mismatch: {source['source_id']}")
        if any(not row["date"] or not row["home"] or not row["away"] for row in rows):
            raise ValueError(f"Missing required match fields: {source['source_id']}")
        all_rows.extend(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"{len(all_rows)} rows written to {args.output}")


if __name__ == "__main__":
    main()
