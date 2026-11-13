"""Audit tipsaudit dataset for selection bias, completeness and Pinnacle overround."""

import csv
from collections import defaultdict
from pathlib import Path
import numpy as np

csv_path = Path("data/validation/tipsaudit_predictions_all.csv")
with open(csv_path, encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

target_leagues = ["Premier League", "La Liga", "Bundesliga", "Serie A", "Ligue 1", "Championship", "Süper Lig"]
matches_by_league = defaultdict(list)

for r in rows:
    if r["league"] in target_leagues:
        matches_by_league[r["league"]].append(r)

print("="*75)
print("TIPSAUDIT VERİ SETİ DENETİM RAPORU (Seçim Yanlılığı & Kapanış Marjı)")
print("="*75)

total_target_matches = 0
total_valid_closing = 0

for lg in target_leagues:
    lg_matches = matches_by_league[lg]
    n_matches = len(lg_matches)
    total_target_matches += n_matches
    
    # Overrounds
    ovs = []
    missing_closing = 0
    dates = set()
    for m in lg_matches:
        dates.add(m["kickoff_utc"][:10])
        try:
            ph = float(m["pin_close_home"])
            pd = float(m["pin_close_draw"])
            pa = float(m["pin_close_away"])
            if ph > 1.0 and pd > 1.0 and pa > 1.0:
                ov = (1.0/ph + 1.0/pd + 1.0/pa) - 1.0
                ovs.append(ov)
            else:
                missing_closing += 1
        except (ValueError, TypeError):
            missing_closing += 1
            
    valid_c = len(ovs)
    total_valid_closing += valid_c
    mean_ov = np.mean(ovs) * 100 if ovs else 0.0
    min_ov = np.min(ovs) * 100 if ovs else 0.0
    max_ov = np.max(ovs) * 100 if ovs else 0.0
    min_date = min(dates) if dates else "N/A"
    max_date = max(dates) if dates else "N/A"
    
    print(f"\n📌 Lig: {lg:15s}")
    print(f"   Maç Sayısı      : {n_matches} maç (Tarih Aralığı: {min_date} ile {max_date})")
    print(f"   Pinnacle Kapanış: {valid_c} geçerli / {missing_closing} eksik")
    print(f"   Pinnacle Marjı  : Ort = +%{mean_ov:.2f} (Min: +%{min_ov:.2f}, Max: +%{max_ov:.2f})")

print("\n" + "="*75)
print(f"TOPLAM 7 HEDEF LİG: {total_target_matches} maç | Geçerli Pinnacle Kapanış: {total_valid_closing} maç")
print("="*75)

