import json
from pathlib import Path

ROOT = Path("data/market_odds/national_snapshots")
folders = ["2026-11-13_13h30", "2026-11-13_21h58", "2026-11-13_22h15", "2026-11-13_22h40"]

all_fixtures = set()
folder_fixtures = {f: set() for f in folders}

for f in folders:
    p = ROOT / f
    if p.exists():
        for fp in p.glob("*.json"):
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
                h = d.get("home")
                a = d.get("away")
                dt = d.get("date")
                key = f"{dt} | {h} vs {a}"
                all_fixtures.add(key)
                folder_fixtures[f].add(key)
            except Exception:
                pass

print("=== MEVCUT SNAPSHOT KAPSAM TABLOSU ===")
header = f"{'Fikstür':45s} | " + " | ".join([f[-5:] for f in folders])
print(header)
print("-" * 75)

for fix in sorted(all_fixtures):
    cols = ["  VAR " if fix in folder_fixtures[f] else "  YOK " for f in folders]
    print(f"{fix[:45]:45s} | " + " | ".join(cols))
