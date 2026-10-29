"""Incomplete source refresh preserves previous evidence and completed caches."""
import contextlib
import csv
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_tff_events as builder

class RefreshTest(unittest.TestCase):
    def test_refresh_archives_and_reuses_complete_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root / "data/tff_superlig"
            cache = folder / "raw/events"
            cache.mkdir(parents=True)
            old = b"<html>not published</html>"
            page = cache / "123.html"
            page.write_bytes(old)
            row = dict(season="2026-27", ft_home="0", ft_away="0", time="20:00",
                       prediction_eligible="1", date="2026-10-26", tff_match_id="123",
                       competition="Super", home_id="1", away_id="2", home="A", away="B")
            with (folder / "matches_verified.csv").open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(row))
                writer.writeheader()
                writer.writerow(row)
            complete = "".join(f'<a id="grdTakim{s}_rptKadrolar_ctl{n:02d}_lnkOyuncu">P</a>'
                               for s in (1,2) for n in range(1,12)).encode()
            args = ["builder", "--season", "2026-27", "--refresh-incomplete"]
            with patch.object(builder, "ROOT", root), patch.object(sys, "argv", args), contextlib.redirect_stdout(io.StringIO()):
                with patch.object(builder, "fetch", side_effect=RuntimeError("network failed")):
                    with self.assertRaises(RuntimeError):
                        builder.main()
                self.assertEqual(page.read_bytes(), old)
                with patch.object(builder, "fetch", return_value=complete) as fetch:
                    builder.main()
                    fetch.assert_called_once()
                archived = cache / "history" / f"123-{hashlib.sha256(old).hexdigest()}.html"
                self.assertEqual(archived.read_bytes(), old)
                with patch.object(builder, "fetch") as fetch:
                    builder.main()
                    fetch.assert_not_called()
                self.assertEqual(page.read_bytes(), complete)

if __name__ == "__main__":
    unittest.main()
