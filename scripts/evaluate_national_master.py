"""
Unified Master Evaluation Script for UEFA Nations League Locked Predictions.
Evaluates all 12 fixtures pre-registered in PRE_REGISTRATION_NATIONAL_EVALUATION.md (Commit a733fb3)
and pre_kickoff_predictions_locked.json (Commit 8574c57).
Reports symmetrically: 1X2 Log-Loss, 1X2 Brier, 2.5 Over/Under Log-Loss, and BTTS Log-Loss.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np

ROOT = Path.cwd()
LOCKED_PATH = ROOT / "reports" / "national_evaluation" / "pre_kickoff_predictions_locked.json"
SNAPSHOTS_DIR = ROOT / "data" / "market_odds" / "national_snapshots"
OUTPUT_JSON = ROOT / "reports" / "national_evaluation" / "national_master_evaluation.json"

# All official match outcomes for locked fixtures
SETTLED_FIXTURES = {
    # 13 Kasım 2026
    "Hollanda vs Yunanistan": {
        "status": "EVALUATED",
        "score": "5-0",
        "outcome": 0,  # 0: 1, 1: X, 2: 2
        "over_25": 1,
        "btts": 0,
        "snap_bucket": "2026-11-13_22h40",
        "snap_file": "uefa_nations_league_2026-11-13_hollanda_vs_yunanistan.json",
        "note": "T-5m kapanış hattı ile değerlendirildi."
    },
    "Sırbistan vs Almanya": {
        "status": "EVALUATED",
        "score": "1-3",
        "outcome": 2,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-13_22h40",
        "snap_file": "uefa_nations_league_2026-11-13_sırbistan_vs_almanya.json",
        "note": "T-5m kapanış hattı ile değerlendirildi."
    },
    "Slovenya vs İsviçre": {
        "status": "DATA_MISSING",
        "score": "0-0",
        "outcome": 1,
        "over_25": 0,
        "btts": 0,
        "snap_bucket": None,
        "snap_file": None,
        "note": "13 Kasım'da Türkçe 'İ' normalizasyon hatası nedeniyle snapshot alınamadı. Kapanış hattı verisi yok."
    },
    "İskoçya vs Kuzey Makedonya": {
        "status": "DATA_MISSING",
        "score": "2-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": None,
        "snap_file": None,
        "note": "13 Kasım'da Türkçe 'İ' normalizasyon hatası nedeniyle snapshot alınamadı. Kapanış hattı verisi yok."
    },

    # 14 Kasım 2026
    "Portekiz vs Danimarka": {
        "status": "EVALUATED",
        "score": "1-4",
        "outcome": 2,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-14_22h40",
        "snap_file": "uefa_nations_league_2026-11-14_portekiz_vs_danimarka.json",
        "note": "T-5m kapanış hattı ile değerlendirildi."
    },
    "Avusturya vs İrlanda Cumhuriyeti": {
        "status": "EVALUATED",
        "score": "1-0",
        "outcome": 0,
        "over_25": 0,
        "btts": 0,
        "snap_bucket": "2026-11-14_22h40",
        "snap_file": "uefa_nations_league_2026-11-14_avusturya_vs_i̇rlanda.json",
        "note": "T-5m kapanış hattı ile değerlendirildi (Feed adı: Avusturya vs İrlanda)."
    },
    "Norveç vs Galler": {
        "status": "EVALUATED",
        "score": "3-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-14_02h05",
        "snap_file": "uefa_nations_league_2026-11-14_norveç_vs_galler.json",
        "note": "19:30 kapanışı bilgisayar uykuda olduğu için kaçtı; 02:05 erken snapshot'ı ile değerlendirildi."
    },

    # 15 Kasım 2026 (Bugün)
    "Fransa vs Türkiye": {
        "status": "PENDING",
        "score": None,
        "outcome": None,
        "snap_bucket": None,
        "note": "15 Kasım 22:45 TSİ'de oynanacak."
    },
    "Belçika vs İtalya": {
        "status": "PENDING",
        "score": None,
        "outcome": None,
        "snap_bucket": None,
        "note": "15 Kasım 22:45 TSİ'de oynanacak."
    },
    "İspanya vs İngiltere": {
        "status": "PENDING",
        "score": None,
        "outcome": None,
        "snap_bucket": None,
        "note": "15 Kasım 22:45 TSİ'de oynanacak."
    },
    "Hırvatistan vs Çekya": {
        "status": "PENDING",
        "score": None,
        "outcome": None,
        "snap_bucket": None,
        "note": "15 Kasım 22:45 TSİ'de oynanacak."
    },

    # 16 Kasım 2026
    "Almanya vs Hollanda": {
        "status": "PENDING",
        "score": None,
        "outcome": None,
        "snap_bucket": None,
        "note": "16 Kasım 22:45 TSİ'de oynanacak."
    }
}


def main():
    locked_data = json.loads(LOCKED_PATH.read_text(encoding="utf-8"))
    
    rows = []
    
    for fix in locked_data["fixtures"]:
        h = fix["home_team"]
        a = fix["away_team"]
        m_key = f"{h} vs {a}"
        
        info = SETTLED_FIXTURES.get(m_key, {"status": "UNKNOWN"})
        st = info["status"]
        
        record = {
            "match_id": fix.get("match_id"),
            "date": fix.get("date"),
            "fixture": m_key,
            "status": st,
            "score": info.get("score"),
            "note": info.get("note")
        }
        
        if st == "EVALUATED":
            bucket = info["snap_bucket"]
            snap_file = info["snap_file"]
            snap_path = SNAPSHOTS_DIR / bucket / snap_file
            snap_data = json.loads(snap_path.read_text(encoding="utf-8"))
            
            act_out = info["outcome"]
            act_ou = info["over_25"]
            act_btts = info["btts"]
            
            # Model Probs
            m_p = fix["model_probabilities"]
            p_m_1x2 = np.array([m_p["p_home"], m_p["p_draw"], m_p["p_away"]])
            ll_m_1x2 = -math.log(max(p_m_1x2[act_out], 1e-12))
            
            y_1x2 = np.zeros(3)
            y_1x2[act_out] = 1.0
            brier_m_1x2 = float(np.sum((p_m_1x2 - y_1x2)**2))
            
            # Model OU / BTTS
            p_m_over = m_p["p_over_25"]
            ll_m_ou = -math.log(p_m_over if act_ou == 1 else (1.0 - p_m_over))
            
            p_m_btts = m_p["p_btts"]
            ll_m_btts = -math.log(p_m_btts if act_btts == 1 else (1.0 - p_m_btts))
            
            # Market Shin Probs
            no_vig = snap_data["no_vig_analysis"]["result"]["shin_method"]
            p_s_1x2 = np.array([no_vig["1"], no_vig["X"], no_vig["2"]])
            ll_s_1x2 = -math.log(max(p_s_1x2[act_out], 1e-12))
            brier_s_1x2 = float(np.sum((p_s_1x2 - y_1x2)**2))
            
            ou_probs = snap_data["no_vig_analysis"]["total_goals_2_5"].get("power_method", snap_data["no_vig_analysis"]["total_goals_2_5"]["proportional"])
            p_s_over = ou_probs["over"]
            ll_s_ou = -math.log(p_s_over if act_ou == 1 else (1.0 - p_s_over))
            
            btts_probs = snap_data["no_vig_analysis"]["both_teams_score"].get("power_method", snap_data["no_vig_analysis"]["both_teams_score"]["proportional"])
            p_s_btts = btts_probs["yes"]
            ll_s_btts = -math.log(p_s_btts if act_btts == 1 else (1.0 - p_s_btts))
            
            record.update({
                "outcome_1x2": ["1", "X", "2"][act_out],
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
                "delta_ll_btts": ll_m_btts - ll_s_btts,
                "winner_1x2": "PIYASA" if (ll_m_1x2 > ll_s_1x2) else "MODEL"
            })
            
        rows.append(record)

    eval_rows = [r for r in rows if r["status"] == "EVALUATED"]
    
    print("=========================================================================================================")
    print("📋 ULUSLAR LİGİ TÜM KİLİTLİ FİKSTÜRLER DEĞERLENDİRME TABLOSU (PRE-REGISTERED MASTER)")
    print("=========================================================================================================")
    print(f"{'Tarih':10s} | {'Fikstür':32s} | {'Skor':5s} | {'Durum':12s} | {'Model LL':8s} | {'Piyasa LL':9s} | {'dLL':8s} | {'1X2 Üstün'}")
    print("-" * 105)
    
    for r in rows:
        m_ll_str = f"{r['ll_model_1x2']:.4f}" if "ll_model_1x2" in r else "—"
        s_ll_str = f"{r['ll_shin_1x2']:.4f}" if "ll_shin_1x2" in r else "—"
        dll_str = f"{r['delta_ll_1x2']:+.4f}" if "delta_ll_1x2" in r else "—"
        sc_str = r.get("score") or "—"
        win_str = r.get("winner_1x2") or "—"
        print(f"{r['date']:10s} | {r['fixture'][:32]:32s} | {sc_str:5s} | {r['status']:12s} | {m_ll_str:8s} | {s_ll_str:9s} | {dll_str:8s} | {win_str}")
        
    print("\n---------------------------------------------------------------------------------------------------------")
    print(f"📊 DEĞERLENDİRİLEN MAÇLAR SİMETRİK ÖZETİ (N = {len(eval_rows)} Maç):")
    
    m_ll = np.mean([r["ll_model_1x2"] for r in eval_rows])
    s_ll = np.mean([r["ll_shin_1x2"] for r in eval_rows])
    d_ll = m_ll - s_ll
    
    m_br = np.mean([r["brier_model"] for r in eval_rows])
    s_br = np.mean([r["brier_shin"] for r in eval_rows])
    d_br = m_br - s_br
    
    m_ou = np.mean([r["ll_model_ou"] for r in eval_rows])
    s_ou = np.mean([r["ll_shin_ou"] for r in eval_rows])
    d_ou = m_ou - s_ou
    
    m_btts = np.mean([r["ll_model_btts"] for r in eval_rows])
    s_btts = np.mean([r["ll_shin_btts"] for r in eval_rows])
    d_btts = m_btts - s_btts
    
    n_market_wins = sum(1 for r in eval_rows if r["winner_1x2"] == "PIYASA")
    n_model_wins = sum(1 for r in eval_rows if r["winner_1x2"] == "MODEL")
    
    print(f"   1X2 Log-Loss:          Model {m_ll:.4f} vs Piyasa {s_ll:.4f} | dLL: {d_ll:+.4f}")
    print(f"   1X2 Brier Skoru:       Model {m_br:.4f} vs Piyasa {s_br:.4f} | dBrier: {d_br:+.4f}")
    print(f"   2.5 Alt/Üst Log-Loss:  Model {m_ou:.4f} vs Piyasa {s_ou:.4f} | dLL: {d_ou:+.4f}")
    print(f"   KG Var/Yok Log-Loss:   Model {m_btts:.4f} vs Piyasa {s_btts:.4f} | dLL: {d_btts:+.4f}")
    print(f"   1X2 Maç Sayımı:        Piyasa {n_market_wins} maçta daha iyi, Model {n_model_wins} maçta daha iyi")
    print("---------------------------------------------------------------------------------------------------------")
    
    # Save master evaluation json
    with open(OUTPUT_JSON, "w", encoding="utf-8") as out:
        json.dump({
            "total_locked_fixtures": len(rows),
            "evaluated_count": len(eval_rows),
            "data_missing_count": sum(1 for r in rows if r["status"] == "DATA_MISSING"),
            "pending_count": sum(1 for r in rows if r["status"] == "PENDING"),
            "fixtures": rows,
            "metrics_symmetric": {
                "1x2_log_loss": {"model": m_ll, "market_shin": s_ll, "delta": d_ll},
                "1x2_brier": {"model": m_br, "market_shin": s_br, "delta": d_br},
                "ou_25_log_loss": {"model": m_ou, "market_shin": s_ou, "delta": d_ou},
                "btts_log_loss": {"model": m_btts, "market_shin": s_btts, "delta": d_btts},
                "market_win_count": n_market_wins,
                "model_win_count": n_model_wins
            }
        }, out, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
