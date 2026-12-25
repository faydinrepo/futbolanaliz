"""
Analyze Closing Line Value (CLV) and Expected Value distribution of Iddaa odds against Pinnacle closing lines (Shin no-vig).
Evaluates the empirical overlap dataset between local Iddaa snapshots and TipsAudit Pinnacle closing lines.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
import numpy as np
import scipy.optimize as opt

from market_odds import is_model_derived

def shin_devig(o_home: float, o_draw: float, o_away: float) -> tuple[np.ndarray, float]:
    odds = np.array([o_home, o_draw, o_away], dtype=float)
    inv = 1.0 / odds
    inv_sum = np.sum(inv)
    
    def obj(z):
        p = (np.sqrt(z**2 + 4 * (1 - z) * (inv**2 / inv_sum)) - z) / (2 * (1 - z))
        return (np.sum(p) - 1.0)**2
    
    res = opt.minimize_scalar(obj, bounds=(1e-5, 0.45), method='bounded')
    z_opt = float(res.x)
    p = (np.sqrt(z_opt**2 + 4 * (1 - z_opt) * (inv**2 / inv_sum)) - z_opt) / (2 * (1 - z_opt))
    p = p / np.sum(p)
    return p, z_opt


def main():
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
                local_odds[(dt, h, a)] = (m, p.name)
        except Exception:
            pass

    if not local_odds:
        sys.exit("data/market_odds içinde gerçek İddaa kaydı yok (modelden türetilmiş kayıtlar hariç tutulur).")

    GENERIC = {
        'fc', 'fk', 'sc', 'cf', 'as', 'ss', 'ac', 'sk', 'afc', '1.', '2.', 'cd',
        'club', 'de', 'the', 'city', 'town', 'united', 'athletic', 'rovers',
        'albion', 'wanderers', 'county', 'hotspur', 'sportif', 'faaliyetler',
        'a.ş.', 'a.s.'
    }

    def clean_name(name):
        toks = [
            t for t in name.lower().replace('.', ' ').replace('-', ' ').replace('\'', ' ').split()
            if len(t) > 2 and t not in GENERIC
        ]
        return set(toks)

    tips_path = Path("data/validation/tipsaudit_predictions_all.csv")
    clean_matches = []
    matched_local_keys = set()
    with open(tips_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            dt = r["kickoff_utc"][:10]
            th = clean_name(r["home"])
            ta = clean_name(r["away"])
            for (ldt, lh, la), (lodds, fname) in local_odds.items():
                if ldt == dt:
                    lh_toks = clean_name(lh)
                    la_toks = clean_name(la)
                    if (th & lh_toks) and (ta & la_toks):
                        if (ldt, lh, la) not in matched_local_keys:
                            matched_local_keys.add((ldt, lh, la))
                            clean_matches.append((r, lodds, r["home"], r["away"], dt, fname))
                        break

    print(f"=== TEMİZ EŞLEŞEN {len(clean_matches)} MAÇIN ANALİZİ ===")

    clv_all = []
    clv_by_outcome = {'1': [], 'X': [], '2': []}
    positive_clv_bets = []
    iddaa_margins = []
    pinnacle_margins = []

    for r, lodds, th, ta, dt, fname in clean_matches:
        try:
            ph, pd, pa = float(r["pin_close_home"]), float(r["pin_close_draw"]), float(r["pin_close_away"])
            ih, id_, ia = float(lodds["1"]), float(lodds["X"]), float(lodds["2"])
            act_res = r["result"]  # '1', 'X', or '2'
            
            p_shin, z = shin_devig(ph, pd, pa)
            
            p_mar = (1.0/ph + 1.0/pd + 1.0/pa - 1.0) * 100
            i_mar = (1.0/ih + 1.0/id_ + 1.0/ia - 1.0) * 100
            pinnacle_margins.append(p_mar)
            iddaa_margins.append(i_mar)
            
            outcomes = [('1', ih, p_shin[0]), ('X', id_, p_shin[1]), ('2', ia, p_shin[2])]
            for out_name, i_odd, p_fair in outcomes:
                clv = (i_odd * p_fair) - 1.0
                clv_all.append(clv)
                clv_by_outcome[out_name].append(clv)
                
                won = (out_name == act_res)
                ret = (i_odd - 1.0) if won else -1.0
                
                if clv > 0.0:
                    positive_clv_bets.append({
                        "match": f"{th} vs {ta}",
                        "date": dt,
                        "outcome": out_name,
                        "iddaa_odd": i_odd,
                        "pin_shin_prob": p_fair,
                        "clv": clv,
                        "won": won,
                        "return": ret
                    })
        except Exception as e:
            pass

    clv_all = np.array(clv_all)
    print(f"Toplam İncelenen Seçim Sayısı: {len(clv_all)} ({len(clean_matches)} maç x 3 = {len(clv_all)} seçim)")
    print(f"Ortalama İddaa Marjı: %{np.mean(iddaa_margins):.2f}")
    print(f"Ortalama Pinnacle Kapanış Marjı: %{np.mean(pinnacle_margins):.2f}\n")

    print(f"--- CLV (İddaa Oranı * Pinnacle Shin - 1) Dağılımı ---")
    print(f"Ortalama CLV : %{np.mean(clv_all)*100:+.2f}")
    print(f"Medyan CLV   : %{np.median(clv_all)*100:+.2f}")
    print(f"Standart Sapma: %{np.std(clv_all)*100:.2f}")
    print(f"Min CLV      : %{np.min(clv_all)*100:+.2f}")
    print(f"Max CLV      : %{np.max(clv_all)*100:+.2f}\n")

    print(f"MS 1 Ortalama CLV: %{np.mean(clv_by_outcome['1'])*100:+.2f}")
    print(f"MS X Ortalama CLV: %{np.mean(clv_by_outcome['X'])*100:+.2f}")
    print(f"MS 2 Ortalama CLV: %{np.mean(clv_by_outcome['2'])*100:+.2f}\n")

    n_pos = np.sum(clv_all > 0)
    n_pos_3 = np.sum(clv_all > 0.03)
    n_pos_5 = np.sum(clv_all > 0.05)
    print(f"CLV > %0 Pozitif Seçim Sayısı : {n_pos} / {len(clv_all)} (%{n_pos/len(clv_all)*100:.1f})")
    print(f"CLV > +%3 Pozitif Seçim Sayısı: {n_pos_3} / {len(clv_all)} (%{n_pos_3/len(clv_all)*100:.1f})")
    print(f"CLV > +%5 Pozitif Seçim Sayısı: {n_pos_5} / {len(clv_all)} (%{n_pos_5/len(clv_all)*100:.1f})\n")

    print(f"--- Pozitif CLV (> 0) Seçimleri ({len(positive_clv_bets)} adet) ---")
    total_profit = 0.0
    for b in positive_clv_bets:
        status_str = "KAZANDI" if b['won'] else "KAYBETTİ"
        print(f"{b['date']} | {b['match']:35s} | MS {b['outcome']} @ {b['iddaa_odd']:.2f} | P_Shin: %{b['pin_shin_prob']*100:.1f} | CLV: %{b['clv']*100:+.2f} | {status_str} ({b['return']:+.2f}u)")
        total_profit += b['return']

    if positive_clv_bets:
        roi = (total_profit / len(positive_clv_bets)) * 100
        print(f"\nPozitif CLV Seçimlerinin Toplam Getirisi: {total_profit:+.2f} birim")
        print(f"ROI: %{roi:+.2f} (Örneklem: {len(positive_clv_bets)} bahis)")


if __name__ == "__main__":
    main()
