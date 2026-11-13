"""Save a versioned OpenLigaDB Bundesliga season response for local research.

Usage: python scripts/fetch_openligadb.py --league bl1 --season 2026
The provider publishes the data under ODbL. Keep it separate from CC0 raw data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIN_FIXTURES = {"bl1": 300, "la1": 300, "ucl": 100,
                "uel2026": 100, "uecl2026": 100, "nla": 40,
                "wm26": 100, "wm2026": 70, "pl": 380}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=sorted(MIN_FIXTURES), default="bl1")
    parser.add_argument("--season", type=int, default=2026)
    args = parser.parse_args()
    if not 2000 <= args.season <= 2100:
        parser.error("season must be a four-digit start year")
    url = f"https://api.openligadb.de/getmatchdata/{args.league}/{args.season}"
    request = urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (local analysis)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read()
    matches = json.loads(raw)
    if not isinstance(matches, list) or len(matches) < MIN_FIXTURES[args.league]:
        raise ValueError("Unexpected OpenLigaDB response or incomplete fixture list")
    output = ROOT / "data/validation/openligadb"
    output.mkdir(parents=True, exist_ok=True)
    snapshot = output / f"{args.league}_{args.season}.json"
    manifest = output / f"{args.league}_{args.season}.manifest.json"
    digest = hashlib.sha256(raw).hexdigest()
    if snapshot.exists():
        previous = snapshot.read_bytes()
        previous_sha = hashlib.sha256(previous).hexdigest()
        if previous_sha != digest:
            archive = output / "archive"
            archive.mkdir(parents=True, exist_ok=True)
            (archive / f"{args.league}_{args.season}_{previous_sha[:12]}.json").write_bytes(previous)
            if manifest.exists():
                (archive / f"{args.league}_{args.season}_{previous_sha[:12]}.manifest.json").write_bytes(
                    manifest.read_bytes())
    info = {"retrieved_utc": datetime.now(timezone.utc).isoformat(), "source_url": url,
            "provider": "OpenLigaDB", "league": args.league, "season": args.season,
            "licence": "ODbL", "sha256": digest,
            "matches": len(matches),
            "finished": sum(bool(match.get("matchIsFinished")) for match in matches)}
    # Replace active files only after the preceding version has been archived.
    temporary_snapshot = snapshot.with_suffix(".json.tmp")
    temporary_manifest = manifest.with_suffix(".json.tmp")
    temporary_snapshot.write_bytes(raw)
    temporary_manifest.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")
    temporary_snapshot.replace(snapshot)
    temporary_manifest.replace(manifest)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
