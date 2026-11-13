"""Fetch licensed 2026/27 Championship and Serie A matches with a user API key.

Set FOOTBALL_DATA_API_KEY locally; never place the token in this repository.
The response is kept as a local research snapshot. This command does not merge
scores into the model: team and result reconciliation must pass first.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/validation/football_data_org"
COMPETITIONS = {"ELC": ("Championship", 552), "SA": ("Serie A", 380)}


def has_regular_result(match: dict) -> bool:
    score = match.get("score") or {}
    full = score.get("fullTime") or {}
    return (match.get("status") == "FINISHED" and score.get("duration") == "REGULAR"
            and full.get("home") is not None and full.get("away") is not None)


def fetch(code: str, token: str) -> dict:
    league, expected = COMPETITIONS[code]
    url = f"https://api.football-data.org/v4/competitions/{code}/matches?season=2026"
    request = urllib.request.Request(url, headers={
        "X-Auth-Token": token, "User-Agent": "FootballResearch/0.1 (local research)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read()
    payload = json.loads(raw)
    matches = payload.get("matches")
    if not isinstance(matches, list) or len(matches) != expected:
        raise ValueError(f"Unexpected {league} fixture count; expected {expected}")
    if len({match["id"] for match in matches}) != expected:
        raise ValueError(f"Duplicate {league} API match ID")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{code}_2026.json"
    if path.exists() and path.read_bytes() != raw:
        archive = OUT / "archive"
        archive.mkdir(exist_ok=True)
        old = path.read_bytes()
        (archive / f"{code}_2026_{hashlib.sha256(old).hexdigest()[:12]}.json").write_bytes(old)
    path.write_bytes(raw)
    report = {"provider": "football-data.org", "competition": league, "code": code,
              "season": "2026-27", "source_url": url,
              "terms_url": "https://www.football-data.org/about",
              "attribution": "Football data provided by the Football-Data.org API",
              "retrieved_utc": datetime.now(timezone.utc).isoformat(),
              "sha256": hashlib.sha256(raw).hexdigest(), "matches": len(matches),
              "finished_regular": sum(has_regular_result(match) for match in matches),
              "model_merge_status": "pending_team_date_score_reconciliation"}
    (OUT / f"{code}_2026.manifest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", choices=["ELC", "SA", "all"], default="all")
    args = parser.parse_args()
    token = os.environ.get("FOOTBALL_DATA_API_KEY", "").strip()
    if not token:
        parser.error("Set the FOOTBALL_DATA_API_KEY environment variable locally")
    for code in COMPETITIONS if args.competition == "all" else [args.competition]:
        print(json.dumps(fetch(code, token), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
