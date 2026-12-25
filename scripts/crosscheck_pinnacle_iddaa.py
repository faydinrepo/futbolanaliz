"""Cross-check Pinnacle Closing odds from tipsaudit against local Iddaa market_odds snapshots."""

import csv
import json
import sys
from pathlib import Path

from market_odds import is_model_derived

local_odds = {}
for p in Path("data/market_odds").glob("*.json"):
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if is_model_derived(d):
            continue
        h = d["home"].strip().lower()
        a = d["away"].strip().lower()
        dt = d["date"]
        m = d.get("markets", {}).get("result", {})
        if m:
            local_odds[(dt, h, a)] = m
    except Exception:
        pass

print(f"Yüklü yerel İddaa maç sayısı: {len(local_odds)}")

if not local_odds:
    sys.exit("Gerçek İddaa kaydı yok (modelden türetilmiş kayıtlar hariç tutulur).")

tips_path = Path("data/validation/tipsaudit_predictions_all.csv")
matched = []

with open(tips_path, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        dt = r["kickoff_utc"][:10]
        th = r["home"].strip().lower()
        ta = r["away"].strip().lower()
        
        for (ldt, lh, la), lodds in local_odds.items():
            if ldt == dt:
                # Basic token matching
                h_match = any(tok in lh for tok in th.split()) or any(tok in th for tok in lh.split())
                a_match = any(tok in la for tok in ta.split()) or any(tok in ta for tok in la.split())
                if h_match and a_match:
                    matched.append((r, lodds, f"{r['home']} vs {r['away']} ({dt})"))
                    break

print(f"İki kaynak arasında birebir eşleşen maç sayısı: {len(matched)}\n")
print(f"{'Maç ve Tarih':42s} | {'Pinnacle Kapanış (1-X-2)':24s} | {'İddaa (1-X-2)':18s} | {'Pin Marj':8s} | {'İddaa Marj':10s}")
print("-" * 115)

for r, lodds, label in matched[:25]:
    try:
        ph, pd, pa = float(r["pin_close_home"]), float(r["pin_close_draw"]), float(r["pin_close_away"])
        ih, id_, ia = float(lodds["1"]), float(lodds["X"]), float(lodds["2"])
        p_vig = (1.0/ph + 1.0/pd + 1.0/pa - 1.0) * 100
        i_vig = (1.0/ih + 1.0/id_ + 1.0/ia - 1.0) * 100
        pin_str = f"{ph:.2f} / {pd:.2f} / {pa:.2f}"
        idd_str = f"{ih:.2f} / {id_:.2f} / {ia:.2f}"
        print(f"{label[:42]:42s} | {pin_str:24s} | {idd_str:18s} | +%{p_vig:5.2f}  | +%{i_vig:5.2f}")
    except Exception:
        pass

