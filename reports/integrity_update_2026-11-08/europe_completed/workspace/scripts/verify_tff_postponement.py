"""Pin the official detail-page evidence for a postponed TFF fixture."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone

from fetch_tff_1lig import OUT


MATCH_ID = "318185"
URL = f"https://www.tff.org/Default.aspx?pageID=29&macId={MATCH_ID}"


def main() -> None:
    raw_path = OUT / "raw" / "detail" / f"{MATCH_ID}.html"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(URL, headers={"User-Agent": "FootballResearch/0.1 (local personal analysis)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read()
    text = raw.decode("windows-1254", errors="strict")
    if not re.search(r"\(ERTELENDİ\)", text, re.IGNORECASE):
        raise ValueError("TFF detail page no longer marks this match as postponed")
    if raw_path.exists() and raw_path.read_bytes() != raw:
        old = raw_path.read_bytes()
        history = raw_path.parent / "history"
        history.mkdir(exist_ok=True)
        (history / f"{MATCH_ID}-{hashlib.sha256(old).hexdigest()[:16]}.html").write_bytes(old)
    raw_path.write_bytes(raw)
    report = {"match_id": MATCH_ID, "season": "2026-27", "status": "postponed",
              "source_url": URL, "sha256": hashlib.sha256(raw).hexdigest(),
              "retrieved_utc": datetime.now(timezone.utc).isoformat()}
    (OUT / "status_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
