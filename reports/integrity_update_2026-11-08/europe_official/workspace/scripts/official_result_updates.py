"""Apply manually reviewed official results with immutable source evidence.

The optional ledger retains the source HTML, its hash and exact fixture identity.
It supplements the existing upstream overlays without changing their attribution.
"""
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
LEDGER = Path("data/validation/official_results.json")
HOSTS = {
    "Bundesliga": {"datencenter.dfb.de", "www.bundesliga.com"},
    "La Liga": {"www.laliga.com"},
    "Premier League": {"www.premierleague.com"},
    "Championship": {"www.efl.com"},
    "Serie A": {"www.legaseriea.it", "en.legaseriea.it", "www.torinofc.it", "www.asroma.com"},
    "Ligue 1": {"ligue1.com", "www.ligue1.com", "www.psg.fr"},
}


def apply_updates(rows: list[dict]) -> dict:
    path = ROOT / LEDGER
    if not path.exists():
        return {"results": 0}
    raw = path.read_bytes()
    ledger = json.loads(raw)
    sources = ledger["sources"]
    index = {}
    for row in rows:
        identity = tuple(row[k] for k in ("competition", "season", "date", "home", "away"))
        if identity in index:
            raise ValueError("Duplicate fixture identity in official overlay target")
        index[identity] = row
    seen = set()
    updates = []
    for item in ledger["results"]:
        identity = tuple(item[k] for k in ("competition", "season", "date", "home", "away"))
        if identity in seen or identity not in index:
            raise ValueError("Official result is duplicated or has no exact fixture identity")
        seen.add(identity)
        source = sources[item["source_sha256"]]
        url = urlparse(source["url"])
        html = source["html"]
        if (url.scheme != "https" or url.hostname not in HOSTS.get(item["competition"], set())
                or hashlib.sha256(html.encode("utf-8")).hexdigest() != item["source_sha256"]
                or item.get("review_status") != "reviewed_official_result"):
            raise ValueError("Official result lacks reviewed, hash-pinned official source evidence")
        retrieved = datetime.fromisoformat(source["retrieved_at"])
        if retrieved.tzinfo is None or retrieved > datetime.now(timezone.utc):
            raise ValueError("Invalid official source retrieval timestamp")
        if date.fromisoformat(item["date"]) >= retrieved.date():
            raise ValueError("Only completed earlier dates may be filled from the official ledger")
        goals = (item["ft_home"], item["ft_away"])
        if not all(isinstance(g, str) and g.isdecimal() for g in goals):
            raise ValueError("Official scores must be nonnegative integer strings")
        row = index[identity]
        existing = (row["ft_home"], row["ft_away"])
        if existing not in (("", ""), goals):
            raise ValueError("Official score conflicts with an existing result")
        updates.append((row, item, source))
    # Validate the entire ledger before mutating any row.
    for row, item, source in updates:
        row.update(ft_home=item["ft_home"], ft_away=item["ft_away"],
                   score_basis="league_regular_time", prediction_eligible="1",
                   score_origin=source["url"], score_licence="official_source_terms",
                   verification="reviewed_official_single_source")
    return {"results": len(updates), "ledger_sha256": hashlib.sha256(raw).hexdigest()}
