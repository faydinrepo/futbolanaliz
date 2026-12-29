"""Validate the pinned xGTables/Understat manifest and optional local CSV copies."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from content_hash import matches_pin

DEFAULT_MANIFEST = ROOT / "data/validation/xgtables/manifest.json"
EXPECTED_LEAGUES = ("epl", "la-liga", "serie-a", "bundesliga", "ligue-1")
EXPECTED_SEASONS = ("2022", "2023", "2024", "2025")
EXPECTED_FILES = ("fixtures.csv", "shots.csv")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _expected_fixture_count(league: str, season_label: str) -> int:
    if league == "bundesliga":
        return 306
    if league == "ligue-1" and season_label != "2022-23":
        return 306
    return 380


def verify_manifest(manifest_path: Path = DEFAULT_MANIFEST, require_files: bool = False) -> dict:
    """Validate manifest schema, URLs, audit counts, and any present local CSV hashes."""
    if not manifest_path.exists():
        return {"status": "failed", "errors": [f"Manifest not found: {manifest_path}"],
                "entries": 0, "present": 0, "verified": 0, "mismatched": []}

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    files = data.get("files") or []
    audit = data.get("audit") or []

    expected_keys = {
        (lg, yr, fn)
        for lg in EXPECTED_LEAGUES
        for yr in EXPECTED_SEASONS
        for fn in EXPECTED_FILES
    }
    seen_keys: set[tuple[str, str, str]] = set()
    present = 0
    verified = 0
    mismatched: list[str] = []
    base_dir = manifest_path.parent

    for entry in files:
        key = (entry.get("league", ""), str(entry.get("season", "")), entry.get("file", ""))
        if key in seen_keys:
            errors.append(f"Duplicate manifest entry: {key}")
        seen_keys.add(key)
        expected_url = f"https://www.xgtables.io/history/{key[0]}/{key[1]}/{key[2]}"
        if entry.get("url") != expected_url:
            errors.append(f"Unexpected URL for {key}: {entry.get('url')}")
        digest = str(entry.get("sha256", ""))
        if not SHA256_RE.match(digest):
            errors.append(f"Invalid SHA-256 format for {key}: {digest}")
            continue
        local_path = base_dir / key[0] / key[1] / key[2]
        if local_path.exists():
            present += 1
            if matches_pin(local_path.read_bytes(), digest):
                verified += 1
            else:
                mismatched.append(f"{key[0]}/{key[1]}/{key[2]}")

    if seen_keys != expected_keys:
        missing = sorted(expected_keys - seen_keys)
        extra = sorted(seen_keys - expected_keys)
        if missing:
            errors.append(f"Missing manifest entries: {missing[:5]}")
        if extra:
            errors.append(f"Unexpected manifest entries: {extra[:5]}")

    if len(audit) != 20:
        errors.append(f"Expected 20 audit entries, found {len(audit)}")
    else:
        for item in audit:
            expected_n = _expected_fixture_count(item.get("league", ""), item.get("season", ""))
            if item.get("fixtures") != expected_n:
                errors.append(f"Unexpected fixture count for {item.get('league')} {item.get('season')}: {item.get('fixtures')}")
            if not isinstance(item.get("shots"), int) or item["shots"] <= 0:
                errors.append(f"Invalid shot count for {item.get('league')} {item.get('season')}: {item.get('shots')}")

    if mismatched:
        errors.append(f"SHA-256 mismatch on local CSVs: {mismatched}")
    if 0 < present < len(expected_keys):
        errors.append(f"Partial local CSV set present ({present}/{len(expected_keys)})")
    if require_files and present == 0:
        errors.append("Local xGTables CSVs are absent and --require-files was specified")

    if errors:
        status = "failed"
    elif present == len(expected_keys):
        status = "all_local_files_verified"
    else:
        status = "manifest_valid_local_csvs_absent"

    return {
        "status": status,
        "manifest": str(manifest_path),
        "entries": len(files),
        "audit_entries": len(audit),
        "present": present,
        "verified": verified,
        "mismatched": mismatched,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--require-files", action="store_true")
    args = parser.parse_args()
    report = verify_manifest(args.manifest, require_files=args.require_files)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
