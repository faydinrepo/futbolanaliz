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

ROOT = Path(__file__).resolve().parents[1]
LOCKED_PATH = ROOT / "reports" / "national_evaluation" / "pre_kickoff_predictions_locked.json"
SNAPSHOTS_DIR = ROOT / "data" / "market_odds" / "national_snapshots"
OUTPUT_JSON = ROOT / "reports" / "national_evaluation" / "national_master_evaluation.json"

# All official match outcomes for locked fixtures
SETTLED_FIXTURES = {
    # 13 Kasım 2026
    "Hollanda vs Yunanistan": {
        "status": "EVALUATED",
        "line_type": "CLOSING_LINE",
        "score": "5-0",
        "outcome": 0,  # 0: 1, 1: X, 2: 2
        "over_25": 1,
        "btts": 0,
        "snap_bucket": "2026-11-13_22h40",
        "snap_file": "uefa_nations_league_2026-11-13_hollanda_vs_yunanistan.json",
        "lead_hours": 0.08,
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },
    "Sırbistan vs Almanya": {
        "status": "EVALUATED",
        "line_type": "CLOSING_LINE",
        "score": "1-3",
        "outcome": 2,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-13_22h40",
        "snap_file": "uefa_nations_league_2026-11-13_sırbistan_vs_almanya.json",
        "lead_hours": 0.08,
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },
    "Slovenya vs İsviçre": {
        "status": "DATA_MISSING",
        "line_type": None,
        "score": "0-0",
        "outcome": 1,
        "over_25": 0,
        "btts": 0,
        "snap_bucket": None,
        "snap_file": None,
        "lead_hours": None,
        "note": "13 Kasım'da Türkçe 'İ' normalizasyon hatası nedeniyle hiçbir snapshot klasöründe (13h30, 21h58, 22h15, 22h40) yer almadı. Veri yok."
    },
    "İskoçya vs Kuzey Makedonya": {
        "status": "DATA_MISSING",
        "line_type": None,
        "score": "2-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": None,
        "snap_file": None,
        "lead_hours": None,
        "note": "13 Kasım'da Türkçe 'İ' normalizasyon hatası nedeniyle hiçbir snapshot klasöründe (13h30, 21h58, 22h15, 22h40) yer almadı. Veri yok."
    },
    # 14 Kasım 2026
    "Portekiz vs Danimarka": {
        "status": "EVALUATED",
        "line_type": "CLOSING_LINE",
        "score": "1-4",
        "outcome": 2,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-14_22h40",
        "snap_file": "uefa_nations_league_2026-11-14_portekiz_vs_danimarka.json",
        "lead_hours": 0.08,
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },
    "Avusturya vs İrlanda Cumhuriyeti": {
        "status": "EVALUATED",
        "line_type": "CLOSING_LINE",
        "score": "1-0",
        "outcome": 0,
        "over_25": 0,
        "btts": 0,
        "snap_bucket": "2026-11-14_22h40",
        "snap_file": "uefa_nations_league_2026-11-14_avusturya_vs_i̇rlanda.json",
        "lead_hours": 0.08,
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45; Feed adı: Avusturya vs İrlanda)."
    },
    "Norveç vs Galler": {
        "status": "EVALUATED",
        "line_type": "EARLY_LINE_T18H",
        "score": "3-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-14_02h05",
        "snap_file": "uefa_nations_league_2026-11-14_norveç_vs_galler.json",
        "lead_hours": 17.92,
        "note": "19:30 kapanış görevi bilgisayar uyku modunda olduğu için 21:51'de 0xC000013A ile sonlandı; maç 20:00'de bittiğinden kapanış yakalanamadı. Maçtan 18 saat önceki 02:05 snapshot'ı T-18s erken çizgi olarak değerlendirildi."
    },

    # 15 Kasım 2026
    "Fransa vs Türkiye": {
        "status": "EVALUATED",
        "score": "2-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-15_22h40",
        "snap_file": "uefa_nations_league_2026-11-15_fransa_vs_türkiye.json",
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },
    "Belçika vs İtalya": {
        "status": "EVALUATED",
        "score": "4-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-15_22h40",
        "snap_file": "uefa_nations_league_2026-11-15_belçika_vs_i̇talya.json",
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },
    "İspanya vs İngiltere": {
        "status": "EVALUATED",
        "score": "2-3",
        "outcome": 2,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-15_22h40",
        "snap_file": "uefa_nations_league_2026-11-15_i̇spanya_vs_i̇ngiltere.json",
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },
    "Hırvatistan vs Çekya": {
        "status": "EVALUATED",
        "score": "2-1",
        "outcome": 0,
        "over_25": 1,
        "btts": 1,
        "snap_bucket": "2026-11-15_22h40",
        "snap_file": "uefa_nations_league_2026-11-15_hırvatistan_vs_çekya.json",
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
    },

    # 16 Kasım 2026
    "Almanya vs Hollanda": {
        "status": "EVALUATED",
        "score": "5-0",
        "outcome": 0,
        "over_25": 1,
        "btts": 0,
        "snap_bucket": "2026-11-16_22h40",
        "snap_file": "uefa_nations_league_2026-11-16_almanya_vs_hollanda.json",
        "note": "T-5m kapanış hattı ile değerlendirildi (22:40 snapshot, kickoff 22:45)."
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
            "line_type": info.get("line_type"),
            "lead_hours": info.get("lead_hours"),
            "score": info.get("score"),
            "note": info.get("note")
        }
        
        if st == "EVALUATED":
            bucket = info["snap_bucket"]
            snap_file = info["snap_file"]
            snap_path = SNAPSHOTS_DIR / bucket / snap_file
            snap_data = json.loads(snap_path.read_text(encoding="utf-8"))
            
            # Dinamik lead time hesaplama ve katı kapanış denetimi
            cat_iso = snap_data.get("captured_at")
            ko_iso = snap_data.get("kickoff")
            if cat_iso and ko_iso:
                from datetime import datetime
                cat_dt = datetime.fromisoformat(cat_iso)
                ko_dt = datetime.fromisoformat(ko_iso)
                computed_lead = (ko_dt - cat_dt).total_seconds() / 3600.0
            else:
                computed_lead = info.get("lead_hours")
                
            # Katı kural: Maç başladıktan sonra çekilmişse asla kullanılamaz
            if computed_lead is not None and computed_lead < 0.0:
                record["status"] = "INVALID_POST_KICKOFF"
                record["line_type"] = None
                record["note"] = f"HATA: Oran çekimi maç başladıktan sonra yapılmış ({computed_lead:.2f}s). Kapanış verisi yok sayıldı."
                rows.append(record)
                continue
                
            # Katı kural: Kapanış hattı yalnızca 0.05 ile 0.50 saat (3-30 dk) aralığında olabilir
            if computed_lead is not None and 0.05 <= computed_lead <= 0.50:
                line_type_eval = "CLOSING_LINE"
            else:
                lead_tag = round(computed_lead) if computed_lead is not None else 0
                line_type_eval = f"EARLY_LINE_T{lead_tag}H"
                
            record["line_type"] = line_type_eval
            record["lead_hours"] = round(computed_lead, 2) if computed_lead is not None else None
            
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
            ll_m_ou = -math.log(max(p_m_over if act_ou == 1 else (1.0 - p_m_over), 1e-12))

            p_m_btts = m_p["p_btts"]
            ll_m_btts = -math.log(max(p_m_btts if act_btts == 1 else (1.0 - p_m_btts), 1e-12))

            # Market Shin Probs (1X2)
            no_vig = snap_data["no_vig_analysis"]["result"]["shin_method"]
            p_s_1x2 = np.array([no_vig["1"], no_vig["X"], no_vig["2"]])
            ll_s_1x2 = -math.log(max(p_s_1x2[act_out], 1e-12))
            brier_s_1x2 = float(np.sum((p_s_1x2 - y_1x2)**2))

            # 2.5 OU and BTTS (Two-way Power Method devig, fallback proportional)
            ou_nv = snap_data["no_vig_analysis"]["total_goals_2_5"]
            ou_probs = ou_nv.get("power_method") or ou_nv["proportional"]
            p_s_over = ou_probs["over"]
            ll_s_ou = -math.log(max(p_s_over if act_ou == 1 else (1.0 - p_s_over), 1e-12))

            btts_nv = snap_data["no_vig_analysis"]["both_teams_score"]
            btts_probs = btts_nv.get("power_method") or btts_nv["proportional"]
            p_s_btts = btts_probs["yes"]
            ll_s_btts = -math.log(max(p_s_btts if act_btts == 1 else (1.0 - p_s_btts), 1e-12))
            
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
    closing_rows = [r for r in eval_rows if r.get("line_type") == "CLOSING_LINE"]
    
    print("=========================================================================================================")
    print("📋 ULUSLAR LİGİ TÜM KİLİTLİ FİKSTÜRLER DEĞERLENDİRME TABLOSU (PRE-REGISTERED MASTER)")
    print("=========================================================================================================")
    print(f"{'Tarih':10s} | {'Fikstür':30s} | {'Skor':5s} | {'Hat Tipi':16s} | {'Model LL':8s} | {'Piyasa LL':9s} | {'dLL':8s} | {'1X2 Üstün'}")
    print("-" * 110)
    
    for r in rows:
        m_ll_str = f"{r['ll_model_1x2']:.4f}" if "ll_model_1x2" in r else "—"
        s_ll_str = f"{r['ll_shin_1x2']:.4f}" if "ll_shin_1x2" in r else "—"
        dll_str = f"{r['delta_ll_1x2']:+.4f}" if "delta_ll_1x2" in r else "—"
        sc_str = r.get("score") or "—"
        lt_str = r.get("line_type") or r.get("status") or "—"
        win_str = r.get("winner_1x2") or "—"
        print(f"{r['date']:10s} | {r['fixture'][:30]:30s} | {sc_str:5s} | {lt_str:16s} | {m_ll_str:8s} | {s_ll_str:9s} | {dll_str:8s} | {win_str}")
        
    def calc_metrics(subset):
        m_ll = float(np.mean([r["ll_model_1x2"] for r in subset]))
        s_ll = float(np.mean([r["ll_shin_1x2"] for r in subset]))
        d_ll = m_ll - s_ll
        m_br = float(np.mean([r["brier_model"] for r in subset]))
        s_br = float(np.mean([r["brier_shin"] for r in subset]))
        d_br = m_br - s_br
        m_ou = float(np.mean([r["ll_model_ou"] for r in subset]))
        s_ou = float(np.mean([r["ll_shin_ou"] for r in subset]))
        d_ou = m_ou - s_ou
        m_btts = float(np.mean([r["ll_model_btts"] for r in subset]))
        s_btts = float(np.mean([r["ll_shin_btts"] for r in subset]))
        d_btts = m_btts - s_btts
        n_mkt = sum(1 for r in subset if r["winner_1x2"] == "PIYASA")
        n_mod = sum(1 for r in subset if r["winner_1x2"] == "MODEL")
        return {
            "n": len(subset),
            "1x2_log_loss": {"model": m_ll, "market_shin": s_ll, "delta": d_ll},
            "1x2_brier": {"model": m_br, "market_shin": s_br, "delta": d_br},
            "ou_25_log_loss": {"model": m_ou, "market_shin": s_ou, "delta": d_ou},
            "btts_log_loss": {"model": m_btts, "market_shin": s_btts, "delta": d_btts},
            "market_win_count": n_mkt,
            "model_win_count": n_mod
        }

    metrics_closing = calc_metrics(closing_rows)
    metrics_all = calc_metrics(eval_rows)

    def favor_label(delta: float) -> str:
        if delta > 1e-12:
            return "Piyasa lehine"
        if delta < -1e-12:
            return "Model lehine"
        return "Eşit"

    print("\n---------------------------------------------------------------------------------------------------------")
    print(f"📊 1. SALT KAPANIŞ HATTI ÖZETİ (N = {len(closing_rows)} Maç, Erken Çizgiler Hariç):")
    print(f"   1X2 Log-Loss:          Model {metrics_closing['1x2_log_loss']['model']:.4f} vs Piyasa {metrics_closing['1x2_log_loss']['market_shin']:.4f} | dLL: {metrics_closing['1x2_log_loss']['delta']:+.4f} ({favor_label(metrics_closing['1x2_log_loss']['delta'])})")
    print(f"   1X2 Brier Skoru:       Model {metrics_closing['1x2_brier']['model']:.4f} vs Piyasa {metrics_closing['1x2_brier']['market_shin']:.4f} | dBrier: {metrics_closing['1x2_brier']['delta']:+.4f} ({favor_label(metrics_closing['1x2_brier']['delta'])})")
    print(f"   2.5 Alt/Üst Log-Loss:  Model {metrics_closing['ou_25_log_loss']['model']:.4f} vs Piyasa {metrics_closing['ou_25_log_loss']['market_shin']:.4f} | dLL: {metrics_closing['ou_25_log_loss']['delta']:+.4f} ({favor_label(metrics_closing['ou_25_log_loss']['delta'])})")
    print(f"   KG Var/Yok Log-Loss:   Model {metrics_closing['btts_log_loss']['model']:.4f} vs Piyasa {metrics_closing['btts_log_loss']['market_shin']:.4f} | dLL: {metrics_closing['btts_log_loss']['delta']:+.4f} ({favor_label(metrics_closing['btts_log_loss']['delta'])})")
    print(f"   1X2 Maç Sayımı:        Piyasa {metrics_closing['market_win_count']} maçta daha iyi, Model {metrics_closing['model_win_count']} maçta daha iyi")

    print("\n---------------------------------------------------------------------------------------------------------")
    print(f"📊 2. TÜM SONUÇLANAN MAÇLAR ÖZETİ (N = {len(eval_rows)} Maç, Erken Çizgiler Dahil):")
    print(f"   1X2 Log-Loss:          Model {metrics_all['1x2_log_loss']['model']:.4f} vs Piyasa {metrics_all['1x2_log_loss']['market_shin']:.4f} | dLL: {metrics_all['1x2_log_loss']['delta']:+.4f} ({favor_label(metrics_all['1x2_log_loss']['delta'])})")
    print(f"   1X2 Brier Skoru:       Model {metrics_all['1x2_brier']['model']:.4f} vs Piyasa {metrics_all['1x2_brier']['market_shin']:.4f} | dBrier: {metrics_all['1x2_brier']['delta']:+.4f} ({favor_label(metrics_all['1x2_brier']['delta'])})")
    print(f"   2.5 Alt/Üst Log-Loss:  Model {metrics_all['ou_25_log_loss']['model']:.4f} vs Piyasa {metrics_all['ou_25_log_loss']['market_shin']:.4f} | dLL: {metrics_all['ou_25_log_loss']['delta']:+.4f} ({favor_label(metrics_all['ou_25_log_loss']['delta'])})")
    print(f"   KG Var/Yok Log-Loss:   Model {metrics_all['btts_log_loss']['model']:.4f} vs Piyasa {metrics_all['btts_log_loss']['market_shin']:.4f} | dLL: {metrics_all['btts_log_loss']['delta']:+.4f} ({favor_label(metrics_all['btts_log_loss']['delta'])})")
    print(f"   1X2 Maç Sayımı:        Piyasa {metrics_all['market_win_count']} maçta daha iyi, Model {metrics_all['model_win_count']} maçta daha iyi")
    print("---------------------------------------------------------------------------------------------------------")
    print(f"⚠️  UYARI: N={len(closing_rows)} veya N={len(eval_rows)} hiçbir istatistiksel genelleme gücüne sahip değildir. Güven aralığı sıfırı kapsar.")
    print("---------------------------------------------------------------------------------------------------------")
    
    # Save master evaluation json
    with open(OUTPUT_JSON, "w", encoding="utf-8") as out:
        json.dump({
            "total_locked_fixtures": len(rows),
            "evaluated_count": len(eval_rows),
            "closing_line_count": len(closing_rows),
            "early_line_count": len(eval_rows) - len(closing_rows),
            "data_missing_count": sum(1 for r in rows if r["status"] == "DATA_MISSING"),
            "pending_count": sum(1 for r in rows if r["status"] == "PENDING"),
            "methodology": {
                "1x2_devig": "Shin (1993) model with insider proportion z estimation",
                "ou_25_devig": "Two-way Power Method solving (1/O_over)^k + (1/O_under)^k = 1, fallback proportional",
                "btts_devig": "Two-way Power Method solving (1/O_yes)^k + (1/O_no)^k = 1, fallback proportional"
            },
            "fixtures": rows,
            "metrics_strictly_closing_lines": metrics_closing,
            "metrics_all_settled": metrics_all
        }, out, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
