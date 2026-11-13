"""
Evaluate Night 1 (13 Nov 2026) UEFA Nations League results against locked predictions and 22:40 closing line.
Follows PRE_REGISTRATION_NATIONAL_EVALUATION.md (Commit a733fb3).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np

ROOT = Path.cwd()
LOCKED_PREDS_PATH = ROOT / "reports" / "national_evaluation" / "pre_kickoff_predictions_locked.json"
CLOSING_SNAP_DIR = ROOT / "data" / "market_odds" / "national_snapshots" / "2026-11-13_22h40"
REPORTS_DIR = ROOT / "reports" / "national_evaluation"

# Actual settled results for 13 Nov 2026 matches
RESULTS_NIGHT_1 = {
    "Hollanda vs Yunanistan": {
        "score": "5-0",
        "home_goals": 5,
        "away_goals": 0,
        "outcome": 0,  # 0: Home win, 1: Draw, 2: Away win
        "over_25": 1,
        "btts": 0
    },
    "Sırbistan vs Almanya": {
        "score": "1-3",
        "home_goals": 1,
        "away_goals": 3,
        "outcome": 2,  # 0: Home win, 1: Draw, 2: Away win
        "over_25": 1,
        "btts": 1
    }
}


def main():
    with open(LOCKED_PREDS_PATH, "r", encoding="utf-8") as f:
        locked_data = json.load(f)

    # Load 22:40 snapshot
    snap_files = list(CLOSING_SNAP_DIR.glob("*.json"))
    snap_matches = {}
    for fp in snap_files:
        try:
            with open(fp, "r", encoding="utf-8") as sfp:
                d = json.load(sfp)
                key = f"{d.get('home')} vs {d.get('away')}"
                snap_matches[key] = d
        except Exception:
            pass

    records = []

    for fix in locked_data["fixtures"]:
        h = fix["home_team"]
        a = fix["away_team"]
        m_key = f"{h} vs {a}"

        if m_key not in RESULTS_NIGHT_1:
            continue

        actual = RESULTS_NIGHT_1[m_key]
        act_out = actual["outcome"]

        # Model probs
        m_p = fix["model_probabilities"]
        p_m_1x2 = np.array([m_p["p_home"], m_p["p_draw"], m_p["p_away"]])
        ll_m_1x2 = -math.log(max(p_m_1x2[act_out], 1e-12))
        
        y_1x2 = np.zeros(3)
        y_1x2[act_out] = 1.0
        brier_m_1x2 = float(np.sum((p_m_1x2 - y_1x2)**2))

        # Model Over/Under 2.5
        p_m_over = m_p["p_over_25"]
        ll_m_ou = -math.log(p_m_over if actual["over_25"] == 1 else (1.0 - p_m_over))

        # Model BTTS
        p_m_btts = m_p["p_btts"]
        ll_m_btts = -math.log(p_m_btts if actual["btts"] == 1 else (1.0 - p_m_btts))

        # Market Closing line from 22:40 snapshot
        snap_match = None
        for k, v in snap_matches.items():
            if h in k and a in k:
                snap_match = v
                break

        # Extract Shin no-vig from snapshot
        no_vig = snap_match["no_vig_analysis"]["result"]["shin_method"]
        p_s_1x2 = np.array([no_vig["1"], no_vig["X"], no_vig["2"]])
        ll_s_1x2 = -math.log(max(p_s_1x2[act_out], 1e-12))
        brier_s_1x2 = float(np.sum((p_s_1x2 - y_1x2)**2))

        # Market Over 2.5 no-vig (power method)
        ou_probs = snap_match["no_vig_analysis"]["total_goals_2_5"].get("power_method", snap_match["no_vig_analysis"]["total_goals_2_5"]["proportional"])
        p_s_over = ou_probs["over"]
        ll_s_ou = -math.log(p_s_over if actual["over_25"] == 1 else (1.0 - p_s_over))

        # Market BTTS no-vig (power method)
        btts_probs = snap_match["no_vig_analysis"]["both_teams_score"].get("power_method", snap_match["no_vig_analysis"]["both_teams_score"]["proportional"])
        p_s_btts = btts_probs["yes"]
        ll_s_btts = -math.log(p_s_btts if actual["btts"] == 1 else (1.0 - p_s_btts))

        records.append({
            "fixture": m_key,
            "score": actual["score"],
            "outcome": ["1", "X", "2"][act_out],
            "model_1x2": p_m_1x2.tolist(),
            "market_shin_1x2": p_s_1x2.tolist(),
            "ll_model_1x2": ll_m_1x2,
            "ll_shin_1x2": ll_s_1x2,
            "delta_ll_1x2": ll_m_1x2 - ll_s_1x2,
            "brier_model": brier_m_1x2,
            "brier_shin": brier_s_1x2,
            "delta_brier": brier_m_1x2 - brier_s_1x2,
            "ll_model_ou": ll_m_ou,
            "ll_shin_ou": ll_s_ou,
            "delta_ll_ou": ll_m_ou - ll_s_ou,
            "ll_model_btts": ll_m_btts,
            "ll_shin_btts": ll_s_btts,
            "delta_ll_btts": ll_m_btts - ll_s_btts
        })

    print("==================================================================================")
    print("📋 13 KASIM 2026 GECE 1 SONUÇLARI DEĞERLENDİRMESİ (PRE-REGISTERED)")
    print("==================================================================================")
    
    total_delta_ll = 0.0
    for r in records:
        print(f"\n⚽ {r['fixture']} — Skor: {r['score']} (Sonuç: {r['outcome']})")
        print(f"   Model 1X2:   MS1 %{r['model_1x2'][0]*100:.1f} | X %{r['model_1x2'][1]*100:.1f} | MS2 %{r['model_1x2'][2]*100:.1f}")
        print(f"   Piyasa Shin: MS1 %{r['market_shin_1x2'][0]*100:.1f} | X %{r['market_shin_1x2'][1]*100:.1f} | MS2 %{r['market_shin_1x2'][2]*100:.1f}")
        print(f"   1X2 Log-Loss: Model {r['ll_model_1x2']:.4f} vs Piyasa {r['ll_shin_1x2']:.4f} | dLL: {r['delta_ll_1x2']:+.4f}")
        print(f"   Brier Skoru:  Model {r['brier_model']:.4f} vs Piyasa {r['brier_shin']:.4f} | dBrier: {r['delta_brier']:+.4f}")
        print(f"   2.5 Ü/A Log-Loss: Model {r['ll_model_ou']:.4f} vs Piyasa {r['ll_shin_ou']:.4f} | dLL: {r['delta_ll_ou']:+.4f}")
        print(f"   KG V/Y Log-Loss:  Model {r['ll_model_btts']:.4f} vs Piyasa {r['ll_shin_btts']:.4f} | dLL: {r['delta_ll_btts']:+.4f}")
        total_delta_ll += r['delta_ll_1x2']

    mean_m_ll = np.mean([r['ll_model_1x2'] for r in records])
    mean_s_ll = np.mean([r['ll_shin_1x2'] for r in records])
    mean_dll = mean_m_ll - mean_s_ll
    
    print("\n----------------------------------------------------------------------------------")
    print(f"📊 Gece 1 Özeti (N=2 Maç):")
    print(f"   Ortalama Model 1X2 Log-Loss:   {mean_m_ll:.4f}")
    print(f"   Ortalama Piyasa Shin Log-Loss: {mean_s_ll:.4f}")
    print(f"   Ortalama Delta LL:             {mean_dll:+.4f} (Pozitif: Piyasa daha iyi)")
    print("----------------------------------------------------------------------------------")

    # Save output json
    with open(REPORTS_DIR / "night1_evaluation_settled.json", "w", encoding="utf-8") as out:
        json.dump({
            "date": "2026-11-13",
            "matches_evaluated": records,
            "mean_model_ll": mean_m_ll,
            "mean_shin_ll": mean_s_ll,
            "mean_delta_ll": mean_dll
        }, out, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    main()
