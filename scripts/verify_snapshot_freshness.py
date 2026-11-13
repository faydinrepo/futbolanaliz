"""
Audit snapshot freshness and market completeness.
Compares a new snapshot against a reference snapshot to verify:
1. File count and match completeness
2. Market coverage (1X2, Over/Under 2.5, BTTS)
3. Line movement vs feed staleness (did odds move, or is feed stuck?)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path.cwd()
SNAPSHOTS_DIR = ROOT / "data" / "market_odds" / "national_snapshots"


def verify_snapshot(target_tag: str, reference_tag: str = "2026-11-13_13h30"):
    target_dir = SNAPSHOTS_DIR / target_tag
    ref_dir = SNAPSHOTS_DIR / reference_tag

    print(f"\n==================================================================================")
    print(f"🔍 SNAPSHOT TAZELİK VE DOLULUK DENETİMİ: [{target_tag}]")
    print(f"   Karşılaştırma Tabanı: [{reference_tag}]")
    print(f"==================================================================================")

    if not target_dir.exists():
        print(f"❌ HATA: {target_dir} klasörü bulunamadı!")
        print(f"   Operasyonel Uyarı: Görev tetiklenmemiş olabilir. Yedek çalıştırma komutu:")
        print(f"   python scripts/track_national_snapshots.py \"{target_tag}\"")
        return False

    t_files = list(target_dir.glob("*.json"))
    if not t_files:
        print(f"❌ HATA: {target_dir} klasörü boş, JSON dosyası yok!")
        return False

    print(f"✅ Klasör mevcut. Toplam maç dosyası: {len(t_files)}")

    # Load matches
    target_matches = {}
    for f in t_files:
        try:
            with open(f, "r", encoding="utf-8") as fp:
                d = json.load(fp)
                key = f"{d.get('home')} vs {d.get('away')}"
                target_matches[key] = d
        except Exception as e:
            print(f"⚠️ Dosya okuma hatası {f.name}: {e}")

    ref_matches = {}
    if ref_dir.exists():
        for f in ref_dir.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    d = json.load(fp)
                    key = f"{d.get('home')} vs {d.get('away')}"
                    ref_matches[key] = d
            except Exception:
                pass

    # Check key markets for tonight's 4 matches
    tonight_keys = [
        "Hollanda vs Yunanistan",
        "Sırbistan vs Almanya",
        "Slovenya vs İsviçre",
        "İskoçya vs Kuzey Makedonya"
    ]

    print("\n📋 Bu Akşamın Maçları Pazar Doluluk ve Oran Hareketi Denetimi:")
    all_markets_ok = True
    odds_moved_count = 0

    for m_key in tonight_keys:
        # Match lookup
        t_data = None
        for k, v in target_matches.items():
            h, a = m_key.split(" vs ")
            if (h in k) and (a in k):
                t_data = v
                break

        if not t_data:
            print(f"❌ {m_key}: Hedef snapshot'ta BULUNAMADI!")
            all_markets_ok = False
            continue

        mkts = t_data.get('markets', {})
        res = mkts.get('result', {})
        ou25 = mkts.get('total_goals_2_5', {})
        btts = mkts.get('both_teams_score', {})

        has_1x2 = (res.get('1') and res.get('X') and res.get('2'))
        has_ou = (ou25.get('over') and ou25.get('under'))
        has_btts = (btts.get('yes') and btts.get('no'))

        status_str = f"1X2: {'✅' if has_1x2 else '❌'} ({res.get('1')}/{res.get('X')}/{res.get('2')}) | 2.5 Ü/A: {'✅' if has_ou else '❌'} ({ou25.get('over')}/{ou25.get('under')}) | KG: {'✅' if has_btts else '❌'}"
        
        # Line movement check
        movement_str = "Referans yok"
        r_data = None
        for k, v in ref_matches.items():
            h, a = m_key.split(" vs ")
            if (h in k) and (a in k):
                r_data = v
                break

        if r_data:
            r_res = r_data.get('markets', {}).get('result', {})
            diff_1 = (res.get('1', 0) - r_res.get('1', 0)) if (res.get('1') and r_res.get('1')) else 0
            diff_x = (res.get('X', 0) - r_res.get('X', 0)) if (res.get('X') and r_res.get('X')) else 0
            diff_2 = (res.get('2', 0) - r_res.get('2', 0)) if (res.get('2') and r_res.get('2')) else 0
            if abs(diff_1) > 0.001 or abs(diff_x) > 0.001 or abs(diff_2) > 0.001:
                movement_str = f"Oran Hareketi: MS1 {diff_1:+.2f}, X {diff_x:+.2f}, MS2 {diff_2:+.2f}"
                odds_moved_count += 1
            else:
                movement_str = "Oranlar Değişmedi (Sabit)"

        print(f"⚽ {m_key}: {status_str} | {movement_str}")
        if not (has_1x2 and has_ou):
            all_markets_ok = False

    print(f"\n----------------------------------------------------------------------------------")
    print(f"Sonuç: Pazarlar Tam mı?: {'✅ EVET' if all_markets_ok else '⚠️ EKSİK'} | Değişen Oran Sayısı: {odds_moved_count}/{len(tonight_keys)}")
    print(f"----------------------------------------------------------------------------------")
    return all_markets_ok


if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else "2026-11-13_13h30"
    ref = sys.argv[2] if len(sys.argv) > 2 else "2026-11-13_13h30"
    verify_snapshot(target, ref)

