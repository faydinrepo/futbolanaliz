"""
Evaluate Night 2 (14 Nov 2026) UEFA Nations League results against locked predictions and closing lines.
Follows PRE_REGISTRATION_NATIONAL_EVALUATION.md (Commit a733fb3).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np

ROOT = Path.cwd()
LOCKED_PREDS_PATH = ROOT / "reports" / "national_evaluation" / "pre_kickoff_predictions_locked.json"
CLOSING_SNAP_2240 = ROOT / "data" / "market_odds" / "national_snapshots" / "2026-11-14_22h40"
CLOSING_SNAP_0205 = ROOT / "data" / "market_odds" / "national_snapshots" / "2026-11-14_02h05"
REPORTS_DIR = ROOT / "reports" / "national_evaluation"

# Actual settled results for 14 Nov 2026 matches
RESULTS_NIGHT_2 = {
    "Portekiz vs Danimarka": {
        "score": "1-4",
        "home_goals": 1,
        "away_goals": 4,
        "outcome": 2,  # 0: Home win, 1: Draw, 2: Away win
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-14_22h40"
    },
    "Avusturya vs İrlanda Cumhuriyeti": {
        "score": "1-0",
        "home_goals": 1,
        "away_goals": 0,
        "outcome": 0,
        "over_25": 0,
        "btts": 0,
        "snap_bucket": "2026-11-14_22h40"
    },
    "Norveç vs Galler": {
        "score": "3-1",
        "home_goals": 3,
        "away_goals": 1,
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-14_02h05" # 19h30 missed due to sleep state
    }
}


def main():
    with open(LOCKED_PREDS_PATH, "r", encoding="utf-8") as f:
        locked_data = json.load(f)

    # Load snapshots
    snap_matches_2240 = {}
    for fp in CLOSING_SNAP_2240.glob("*.json"):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
            key = f"{d.get('home')} vs {d.get('away')}"
            snap_matches_2240[key] = d
        except Exception:
            pass

    snap_matches_0205 = {}
    for fp in CLOSING_SNAP_0205.glob("*.json"):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
            key = f"{d.get('home')} vs {d.get('away')}"
            snap_matches_0205[key] = d
        except Exception:
            pass

    records = []

    for fix in locked_data["fixtures"]:
        h = fix["home_team"]
        a = fix["away_team"]
        m_key = f"{h} vs {a}"

        if m_key not in RESULTS_NIGHT_2:
            continue

        actual = RESULTS_NIGHT_2[m_key]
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

        # Market Closing line from snapshot
        snap_matches = snap_matches_2240 if actual["snap_bucket"] == "2026-11-14_22h40" else snap_matches_0205
        snap_match = None
        for k, v in snap_matches.items():
            # Match home team and partial away team
            if h in k or k.split(" vs ")[0] in h:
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
            "snap_bucket": actual["snap_bucket"],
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
    print("📋 14 KASIM 2026 GECE 2 SONUÇLARI DEĞERLENDİRMESİ (PRE-REGISTERED)")
    print("==================================================================================")
    
    for r in records:
        print(f"\n⚽ {r['fixture']} — Skor: {r['score']} (Sonuç: MS {r['outcome']}) [Hat: {r['snap_bucket']}]")
        print(f"   Model 1X2:   MS1 %{r['model_1x2'][0]*100:.1f} | X %{r['model_1x2'][1]*100:.1f} | MS2 %{r['model_1x2'][2]*100:.1f}")
        print(f"   Piyasa Shin: MS1 %{r['market_shin_1x2'][0]*100:.1f} | X %{r['market_shin_1x2'][1]*100:.1f} | MS2 %{r['market_shin_1x2'][2]*100:.1f}")
        print(f"   1X2 Log-Loss: Model {r['ll_model_1x2']:.4f} vs Piyasa {r['ll_shin_1x2']:.4f} | dLL: {r['delta_ll_1x2']:+.4f}")
        print(f"   Brier Skoru:  Model {r['brier_model']:.4f} vs Piyasa {r['brier_shin']:.4f} | dBrier: {r['delta_brier']:+.4f}")
        print(f"   2.5 Ü/A Log-Loss: Model {r['ll_model_ou']:.4f} vs Piyasa {r['ll_shin_ou']:.4f} | dLL: {r['delta_ll_ou']:+.4f}")
        print(f"   KG V/Y Log-Loss:  Model {r['ll_model_btts']:.4f} vs Piyasa {r['ll_shin_btts']:.4f} | dLL: {r['delta_ll_btts']:+.4f}")

    mean_m_ll = np.mean([r['ll_model_1x2'] for r in records])
    mean_s_ll = np.mean([r['ll_shin_1x2'] for r in records])
    mean_dll = mean_m_ll - mean_s_ll
    
    print("\n----------------------------------------------------------------------------------")
    print(f"📊 Gece 2 Özeti (N=3 Maç):")
    print(f"   Ortalama Model 1X2 Log-Loss:   {mean_m_ll:.4f}")
    print(f"   Ortalama Piyasa Shin Log-Loss: {mean_s_ll:.4f}")
    print(f"   Ortalama Delta LL:             {mean_dll:+.4f} (Pozitif: Piyasa daha iyi)")
    print("----------------------------------------------------------------------------------")

    # Load Night 1 results to compute cumulative
    night1_path = REPORTS_DIR / "night1_evaluation_settled.json"
    if night1_path.exists():
        n1_data = json.loads(night1_path.read_text(encoding="utf-8"))
        all_records = n1_data.get("matches_evaluated", []) + records
        cum_m_ll = np.mean([r['ll_model_1x2'] for r in all_records])
        cum_s_ll = np.mean([r['market_shin_1x2'][0] for r in all_records]) # wait, use ll_shin_1x2
        cum_s_ll = np.mean([r['ll_shin_1x2'] for r in all_records])
        cum_dll = cum_m_ll - cum_s_ll
        print(f"\n📈 KÜMÜLATİF ULUSLAR LİGİ ÖZETİ (Gece 1 + Gece 2, Toplam N={len(all_records)} Maç):")
        print(f"   Kümülatif Model 1X2 Log-Loss:   {cum_m_ll:.4f}")
        print(f"   Kümülatif Piyasa Shin Log-Loss: {cum_s_ll:.4f}")
        print(f"   Kümülatif Delta LL:             {cum_dll:+.4f}")

    # Save output json
    with open(REPORTS_DIR / "night2_evaluation_settled.json", "w", encoding="utf-8") as out:
        json.dump({
            "date": "2026-11-14",
            "matches_evaluated": records,
            "mean_model_ll": mean_m_ll,
            "mean_shin_ll": mean_s_ll,
            "mean_delta_ll": mean_dll,
            "cumulative_evaluated_matches": len(all_records) if night1_path.exists() else len(records),
            "cumulative_model_ll": cum_m_ll if night1_path.exists() else mean_m_ll,
            "cumulative_shin_ll": cum_s_ll if night1_path.exists() else mean_s_ll,
            "cumulative_delta_ll": cum_dll if night1_path.exists() else mean_dll
        }, out, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
