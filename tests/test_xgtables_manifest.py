"""Unit tests for scripts/verify_xgtables_manifest.py."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_xgtables_manifest as verifier


def _synthetic_manifest(base: Path, file_bytes_map: dict[tuple[str, str, str], bytes]) -> Path:
    files = []
    audit = []
    for lg in verifier.EXPECTED_LEAGUES:
        for yr in verifier.EXPECTED_SEASONS:
            season_label = f"{yr}-{str(int(yr) + 1)[-2:]}"
            for fn in verifier.EXPECTED_FILES:
                content = file_bytes_map[(lg, yr, fn)]
                files.append({
                    "league": lg,
                    "season": yr,
                    "file": fn,
                    "url": f"https://www.xgtables.io/history/{lg}/{yr}/{fn}",
                    "sha256": hashlib.sha256(content).hexdigest(),
                })
            audit.append({
                "league": lg,
                "season": season_label,
                "fixtures": verifier._expected_fixture_count(lg, season_label),
                "shots": 8000,
                "totals_unreliable": 0,
                "missing_xg": 0,
                "notes_count": 0,
            })
    manifest_path = base / "manifest.json"
    manifest_path.write_text(json.dumps({"files": files, "audit": audit}, indent=2), encoding="utf-8")
    return manifest_path


class VerifyXgtablesManifestTest(unittest.TestCase):
    def test_real_repository_manifest_is_valid(self):
        report = verifier.verify_manifest()
        self.assertIn(report["status"], ("all_local_files_verified", "manifest_valid_local_csvs_absent"))
        self.assertEqual(report["entries"], 40)
        self.assertEqual(report["audit_entries"], 20)
        self.assertEqual(report["errors"], [])

    def test_absent_partial_crlf_and_tampered_cases(self):
        payloads = {
            (lg, yr, fn): b"a,b\n1,2\n"
            for lg in verifier.EXPECTED_LEAGUES
            for yr in verifier.EXPECTED_SEASONS
            for fn in verifier.EXPECTED_FILES
        }
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            manifest = _synthetic_manifest(base, payloads)

            # 1) All absent: valid by default, failed with --require-files
            self.assertEqual(verifier.verify_manifest(manifest)["status"], "manifest_valid_local_csvs_absent")
            self.assertEqual(verifier.verify_manifest(manifest, require_files=True)["status"], "failed")

            # 2) Partial set: failed
            one = base / "epl/2022/fixtures.csv"
            one.parent.mkdir(parents=True, exist_ok=True)
            one.write_bytes(b"a,b\n1,2\n")
            self.assertEqual(verifier.verify_manifest(manifest)["status"], "failed")

            # 3) All 40 present (one with CRLF line ending): verified
            for (lg, yr, fn), content in payloads.items():
                target = base / lg / yr / fn
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content.replace(b"\n", b"\r\n") if (lg, yr, fn) == ("epl", "2022", "fixtures.csv") else content)
            ok = verifier.verify_manifest(manifest, require_files=True)
            self.assertEqual(ok["status"], "all_local_files_verified")
            self.assertEqual(ok["verified"], 40)

            # 4) Tampered CSV: failed
            one.write_bytes(b"a,b\n1,999\n")
            bad = verifier.verify_manifest(manifest, require_files=True)
            self.assertEqual(bad["status"], "failed")
            self.assertIn("epl/2022/fixtures.csv", bad["mismatched"])


if __name__ == "__main__":
    unittest.main()
