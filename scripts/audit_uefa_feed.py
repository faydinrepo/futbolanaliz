import sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import live_odds_scraper

def canonical_name(s: str) -> str:
    s = s.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))

events = live_odds_scraper.fetch_iddaa_events()
print(f"Total events in Iddaa: {len(events)}")

uefa_teams_raw = [
    "türkiye", "fransa", "belçika", "italya", "almanya", "hollanda", 
    "yunanistan", "sırbistan", "ispanya", "ingiltere", "hırvatistan", "çekya",
    "portekiz", "danimarka", "norveç", "galler", "isviçre", "iskoçya",
    "avusturya", "irlanda", "polonya", "isveç", "romanya", "bosna hersek",
    "kuzey makedonya", "slovenya", "macaristan", "ukrayna", "gürcistan",
    "kosova", "kuzey irlanda", "moldova", "kazakistan", "slovakya", "faroe adaları"
]
uefa_teams = {canonical_name(t) for t in uefa_teams_raw}

matched = []
for ev in events:
    if ev.get("sid") != 1:
        continue
    hn = str(ev.get("hn", "")).strip()
    an = str(ev.get("an", "")).strip()
    cn = str(ev.get("cn", "")).strip()
    d = ev.get("d")
    dt = datetime.fromtimestamp(d, tz=ZoneInfo("Europe/Istanbul")) if d else ""
    
    hn_c = canonical_name(hn)
    an_c = canonical_name(an)
    
    is_uefa = any(t in hn_c for t in uefa_teams) and any(t in an_c for t in uefa_teams)
    if is_uefa:
        matched.append({
            "id": ev.get("i"),
            "home": hn,
            "away": an,
            "comp": cn,
            "datetime": str(dt),
            "has_parens": "(" in hn or "(" in an
        })

print(f"\nTotal matched events: {len(matched)}")
for m in matched:
    parens_flag = "PARENS" if m["has_parens"] else "CLEAN"
    print(f"{m['datetime'][:16]} | {m['home']:25s} vs {m['away']:25s} | Comp: {m['comp']:20s} | {parens_flag}")
