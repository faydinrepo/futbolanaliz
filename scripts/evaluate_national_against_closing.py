"""
Compare locked national engine predictions against closing odds snapshots.
Evaluates probability divergence (MAD), EV claims vs closing line, and log-loss when results arrive.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from market_odds import devig_probabilities
from track_national_snapshots import canonical_national_team

LOCKED_PREDS_PATH = ROOT / "reports" / "national_evaluation" / "pre_kickoff_predictions_locked.json"
SNAPSHOTS_DIR = ROOT / "data" / "market_odds" / "national_snapshots"


def shin_devig(o_home: float, o_draw: float, o_away: float) -> tuple[np.ndarray, float]:
    probs_dict, _ = devig_probabilities({"1": o_home, "X": o_draw, "2": o_away}, method="shin")
    p = np.array([probs_dict["1"], probs_dict["X"], probs_dict["2"]], dtype=float)
    inv = np.array([1.0 / o_home, 1.0 / o_draw, 1.0 / o_away], dtype=float)
    inv_sum = float(np.sum(inv))
    # Recover implied z from Shin formula for reporting
    z_opt = float(max(0.0, 1.0 - inv_sum / float(np.sum(np.sqrt(inv ** 2 / inv_sum))) if inv_sum > 1.0 else 0.0))
    return p, z_opt


def compare_with_snapshot(snapshot_tag: str):
    snap_dir = SNAPSHOTS_DIR / snapshot_tag
    if not snap_dir.exists():
        print(f"Hata: Snapshot dizini bulunamadı: {snap_dir}")
        return

    with open(LOCKED_PREDS_PATH, "r", encoding="utf-8") as f:
        locked_data = json.load(f)

    # Load all json files in snapshot directory
    snap_files = list(snap_dir.glob("*.json"))
    if not snap_files:
        print(f"Hata: {snap_dir} altında hiç maç JSON dosyası bulunamadı.")
        return

    snap_matches = []
    for fp in snap_files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                snap_matches.append(json.load(f))
        except Exception:
            pass

    print(f"\n==================================================================================")
    print(f"📊 MİLLİ MAÇ MOTORU TAHMİNLERİ VS İDDAA SNAPSHOT'I: [{snapshot_tag}]")
    print(f"   Kaynak: {snap_dir} (Yüklü Maç: {len(snap_matches)})")
    print(f"==================================================================================")

    comparison_rows = []
    
    for fix in locked_data['fixtures']:
        h = fix['home_team']
        a = fix['away_team']
        
        # Match lookup in snapshot using canonical national team names
        h_c = canonical_national_team(h)
        a_c = canonical_national_team(a)
        snap_match = None
        for sm in snap_matches:
            sm_h = canonical_national_team(sm.get('home', ''))
            sm_a = canonical_national_team(sm.get('away', ''))
            if sm_h == h_c and sm_a == a_c:
                snap_match = sm
                break
        
        if not snap_match:
            continue
            
        m_probs = fix['model_probabilities']
        p_m_1 = m_probs['p_home']
        p_m_x = m_probs['p_draw']
        p_m_2 = m_probs['p_away']
        
        # Market odds from snapshot
        markets = snap_match.get('markets', {})
        res_markets = markets.get('result', {})
        odds_1 = res_markets.get('1')
        odds_x = res_markets.get('X')
        odds_2 = res_markets.get('2')
        
        if not (odds_1 and odds_x and odds_2):
            continue
            
        p_shin, z_val = shin_devig(odds_1, odds_x, odds_2)
        p_s_1, p_s_x, p_s_2 = p_shin[0], p_shin[1], p_shin[2]
        
        diff_1 = p_m_1 - p_s_1
        diff_x = p_m_x - p_s_x
        diff_2 = p_m_2 - p_s_2
        mad_1x2 = (abs(diff_1) + abs(diff_x) + abs(diff_2)) / 3.0
        
        # Claimed EV of MS1 under market closing fair price
        claimed_ev_1 = (p_m_1 * odds_1) - 1.0
        
        # Over/Under 2.5
        ou_market = markets.get('total_goals_2_5', {})
        ou_over_odd = ou_market.get('over')
        ou_under_odd = ou_market.get('under')
        
        # BTTS
        btts_market = markets.get('both_teams_score', {})
        btts_yes_odd = btts_market.get('yes')
        
        comparison_rows.append({
            'fixture': f"{h} vs {a}",
            'date': fix['date'],
            'model_1x2': f"{p_m_1*100:.1f}% / {p_m_x*100:.1f}% / {p_m_2*100:.1f}%",
            'market_odds': f"{odds_1:.2f} / {odds_x:.2f} / {odds_2:.2f}",
            'shin_fair': f"{p_s_1*100:.1f}% / {p_s_x*100:.1f}% / {p_s_2*100:.1f}%",
            'mad_pct': mad_1x2 * 100,
            'claimed_ev_ms1': claimed_ev_1 * 100,
            'shin_z': z_val
        })
        
        print(f"\n⚽ {h} vs {a} ({fix['date']} {fix['time_tsi']})")
        print(f"   Model Projeksiyonu: xG {fix['xg_home']} - {fix['xg_away']}")
        print(f"   Model 1X2 Olasılığı: MS1: %{p_m_1*100:.1f} | Beraberlik: %{p_m_x*100:.1f} | MS2: %{p_m_2*100:.1f}")
        print(f"   İddaa Oranları:      MS1: {odds_1:.2f}  | Beraberlik: {odds_x:.2f}  | MS2: {odds_2:.2f}")
        print(f"   Piyasa Shin No-Vig:  MS1: %{p_s_1*100:.1f} | Beraberlik: %{p_s_x*100:.1f} | MS2: %{p_s_2*100:.1f}")
        print(f"   1X2 Sapması (MAD):   %{mad_1x2*100:.2f} (MS1 Farkı: {diff_1*100:+.1f} puan)")
        print(f"   Modelin İddia Ettiği MS1 EV: %{claimed_ev_1*100:+.1f}")
        if ou_over_odd:
            m_ou = fix['model_probabilities']['p_over_25']
            claimed_ev_ou = (m_ou * ou_over_odd) - 1.0
            print(f"   2.5 Üst: Model %{m_ou*100:.1f} vs Oran {ou_over_odd:.2f} (İddia Edilen EV: %{claimed_ev_ou*100:+.1f})")

    if comparison_rows:
        avg_mad = np.mean([r['mad_pct'] for r in comparison_rows])
        print(f"\n----------------------------------------------------------------------------------")
        print(f"📈 Özet İstatistikler: Eşleşen Maç: {len(comparison_rows)} | Ortalama 1X2 Piyasa Sapması (MAD): %{avg_mad:.2f}")
        print(f"----------------------------------------------------------------------------------")


if __name__ == '__main__':
    import sys
    tag = sys.argv[1] if len(sys.argv) > 1 else "2026-11-13_13h30"
    compare_with_snapshot(tag)
