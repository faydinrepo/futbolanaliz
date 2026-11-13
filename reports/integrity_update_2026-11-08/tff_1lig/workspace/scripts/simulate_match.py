"""Match scenario explorer and Monte Carlo simulation tool.

Simulates N prospective match instances by sampling directly from the model's
calibrated joint bivariate score distribution, calibrated total corner Negative
Binomial distribution, and research yellow card Poisson model. Reports both
analytical model probabilities and simulation frequencies with explicit
Monte Carlo Standard Error (MCSE) and approx. 95% sampling intervals.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ISTANBUL = ZoneInfo("Europe/Istanbul")

LINES_GOALS = (1.5, 2.5, 3.5)
LINES_CORNERS = (7.5, 8.5, 9.5, 10.5, 11.5)
LINES_YELLOW = (3.5, 4.5, 5.5)


def run_model_forecast(league: str, home: str, away: str, match_date: date) -> dict[str, Any]:
    """Retrieve pre-match forecast and exact bivariate distribution from predict_goal.py."""
    cmd = [
        sys.executable,
        str(ROOT / "scripts/predict_goal.py"),
        "--league", league,
        "--home", home,
        "--away", away,
        "--date", str(match_date),
        "--mode", "comprehensive",
        "--format", "json",
        "--include-distribution",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise ValueError(f"Goal model prediction failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def simulate_match_scenarios(
    forecast: dict[str, Any],
    n_simulations: int = 10000,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Execute Monte Carlo sampling from model distributions and compute comparisons."""
    if n_simulations < 100:
        raise ValueError("n_simulations must be at least 100")

    dist = forecast.get("score_distribution")
    if not dist:
        raise ValueError("Forecast does not contain bivariate score_distribution")

    # 1. Setup RNG
    rng = np.random.default_rng(seed)

    # 2. Sample Scores from Model's Joint Bivariate Distribution Grid
    probs = np.array([cell[2] for cell in dist], dtype=np.float64)
    probs = probs / probs.sum()  # Guarantee exact simplex sum to 1.0

    sampled_indices = rng.choice(len(dist), size=n_simulations, p=probs)
    sampled_home_goals = np.array([dist[i][0] for i in sampled_indices], dtype=np.int32)
    sampled_away_goals = np.array([dist[i][1] for i in sampled_indices], dtype=np.int32)
    sampled_total_goals = sampled_home_goals + sampled_away_goals

    # 3. Sample Total Corners from Calibrated Negative Binomial Distribution
    corners_info = forecast.get("corners", {}) if forecast else {}
    exp_corners = corners_info.get("expected_corners", {}) if corners_info else {}
    raw_tot_corner = exp_corners.get("total") if exp_corners else None

    dist_info = corners_info.get("distribution", {}) if corners_info else {}
    raw_disp_r = dist_info.get("dispersion_r") if dist_info else None

    if (raw_tot_corner is not None and math.isfinite(float(raw_tot_corner)) and float(raw_tot_corner) > 0
            and raw_disp_r is not None and math.isfinite(float(raw_disp_r)) and float(raw_disp_r) > 0):
        tot_corner_mu = float(raw_tot_corner)
        disp_r = float(raw_disp_r)
        nb_p = disp_r / (disp_r + tot_corner_mu)
        sampled_corners = rng.negative_binomial(disp_r, nb_p, size=n_simulations)
    else:
        tot_corner_mu = None
        disp_r = None
        sampled_corners = None

    # 4. Sample Yellow Cards (TFF Research Model or None)
    yellow_info = forecast.get("yellow_cards", {})
    has_yellow = bool(yellow_info and yellow_info.get("status") == "research_model")
    raw_tot_yellow = yellow_info.get("expected_yellow", {}).get("total") if has_yellow else None
    if has_yellow and raw_tot_yellow is not None and math.isfinite(float(raw_tot_yellow)) and float(raw_tot_yellow) > 0:
        tot_yellow_mu = float(raw_tot_yellow)
        sampled_yellow = rng.poisson(tot_yellow_mu, size=n_simulations)
    else:
        tot_yellow_mu = None
        sampled_yellow = None

    # Helper function to compute comparative statistics
    def calc_metric_row(
        p_analytical: float | None,
        event_mask: np.ndarray | None,
        label: str,
        category: str,
        note: str = "",
    ) -> dict[str, Any]:
        if event_mask is None or p_analytical is None:
            return {
                "category": category,
                "label": label,
                "analytical_prob": None,
                "simulated_count": None,
                "simulated_prob": None,
                "mcse": None,
                "moe_95": None,
                "ci_95": [None, None],
                "note": "Hesaplanamadı / Model desteği yok" if not note else note,
            }
        count = int(np.sum(event_mask))
        p_sim = float(count / n_simulations)
        mcse = float(math.sqrt(p_sim * (1.0 - p_sim) / n_simulations))
        moe_95 = float(1.96 * mcse)
        ci_low = float(max(0.0, p_sim - moe_95))
        ci_high = float(min(1.0, p_sim + moe_95))
        return {
            "category": category,
            "label": label,
            "analytical_prob": round(p_analytical, 4),
            "simulated_count": count,
            "simulated_prob": round(p_sim, 4),
            "mcse": round(mcse, 5),
            "moe_95": round(moe_95, 4),
            "ci_95": [round(ci_low, 4), round(ci_high, 4)],
            "note": note,
        }

    metrics = []

    # --- Outcomes (1-X-2) ---
    p_hw = sum(p for h, a, p in dist if h > a)
    p_d = sum(p for h, a, p in dist if h == a)
    p_aw = sum(p for h, a, p in dist if h < a)

    metrics.append(calc_metric_row(p_hw, sampled_home_goals > sampled_away_goals, "Ev Sahibi Galibiyeti (1)", "Maç Sonu (1-X-2)"))
    metrics.append(calc_metric_row(p_d, sampled_home_goals == sampled_away_goals, "Beraberlik (X)", "Maç Sonu (1-X-2)"))
    metrics.append(calc_metric_row(p_aw, sampled_home_goals < sampled_away_goals, "Deplasman Galibiyeti (2)", "Maç Sonu (1-X-2)"))

    # --- Goal Lines ---
    for line in LINES_GOALS:
        threshold = int(math.floor(line)) + 1
        p_over = sum(p for h, a, p in dist if h + a >= threshold)
        p_under = 1.0 - p_over
        metrics.append(calc_metric_row(p_over, sampled_total_goals >= threshold, f"{line} Üst Gol", "Toplam Gol"))
        metrics.append(calc_metric_row(p_under, sampled_total_goals < threshold, f"{line} Alt Gol", "Toplam Gol"))

    p_btts = sum(p for h, a, p in dist if h >= 1 and a >= 1)
    metrics.append(calc_metric_row(p_btts, (sampled_home_goals >= 1) & (sampled_away_goals >= 1), "Karşılıklı Gol Var (KG Var)", "Gol Pazarları"))
    metrics.append(calc_metric_row(1.0 - p_btts, (sampled_home_goals == 0) | (sampled_away_goals == 0), "Karşılıklı Gol Yok (KG Yok)", "Gol Pazarları"))

    # --- Score-Internal Exact Combinations (Analytically Exact from Score Grid) ---
    p_hw_o25 = sum(p for h, a, p in dist if h > a and h + a >= 3)
    p_hw_cs = sum(p for h, a, p in dist if h > 0 and a == 0)
    p_aw_o25 = sum(p for h, a, p in dist if a > h and h + a >= 3)
    p_aw_cs = sum(p for h, a, p in dist if a > 0 and h == 0)
    p_d_btts = sum(p for h, a, p in dist if h == a and h >= 1)

    metrics.append(calc_metric_row(p_hw_o25, (sampled_home_goals > sampled_away_goals) & (sampled_total_goals >= 3), "Ev Sahibi Kazanır & 2,5 Üst", "Skor İçi Kombinasyon", "Doğrudan skor matrisinden kesin hesap"))
    metrics.append(calc_metric_row(p_hw_cs, (sampled_home_goals > 0) & (sampled_away_goals == 0), "Ev Sahibi Kazanır & Gol Yemez (Clean Sheet)", "Skor İçi Kombinasyon", "Doğrudan skor matrisinden kesin hesap"))
    metrics.append(calc_metric_row(p_aw_o25, (sampled_away_goals > sampled_home_goals) & (sampled_total_goals >= 3), "Deplasman Kazanır & 2,5 Üst", "Skor İçi Kombinasyon", "Doğrudan skor matrisinden kesin hesap"))
    metrics.append(calc_metric_row(p_aw_cs, (sampled_away_goals > 0) & (sampled_home_goals == 0), "Deplasman Kazanır & Gol Yemez (Clean Sheet)", "Skor İçi Kombinasyon", "Doğrudan skor matrisinden kesin hesap"))
    metrics.append(calc_metric_row(p_d_btts, (sampled_home_goals == sampled_away_goals) & (sampled_home_goals >= 1), "Beraberlik & KG Var", "Skor İçi Kombinasyon", "Doğrudan skor matrisinden kesin hesap"))

    # --- Corners (Calibrated Total Negative Binomial) ---
    from corner_stats import negative_binomial_over
    if tot_corner_mu is not None and sampled_corners is not None and disp_r is not None:
        for line in LINES_CORNERS:
            p_c_over = negative_binomial_over(line, tot_corner_mu, disp_r)
            metrics.append(calc_metric_row(
                p_c_over,
                sampled_corners > line,
                f"{line} Üst Korner",
                "Toplam Korner",
                "Kalibre Negatif Binom (r=65.0)" if corners_info.get("observed_corner_matches", 0) > 0 else "Avrupa çapraz öncülü (r=65.0)"
            ))
    else:
        for line in LINES_CORNERS:
            metrics.append(calc_metric_row(
                None, None, f"{line} Üst Korner", "Toplam Korner", "Hesaplanamadı / Korner modeli girdisi eksik"
            ))

    # --- Yellow Cards (Research Model if available) ---
    if has_yellow and tot_yellow_mu is not None and sampled_yellow is not None:
        from corner_stats import poisson_over
        for line in LINES_YELLOW:
            p_y_over = poisson_over(line, tot_yellow_mu)
            metrics.append(calc_metric_row(
                p_y_over,
                sampled_yellow > line,
                f"{line} Üst Sarı Kart",
                "Sarı Kart (Araştırma Modeli)",
                "Geçmiş testleri bulunan zaman sıralı TFF araştırma modeli"
            ))
    else:
        card_note = "Bu lig için kart modeli bulunmuyor" if not has_yellow else "Hesaplanamadı / Sarı kart modeli girdisi eksik"
        for line in LINES_YELLOW:
            metrics.append(calc_metric_row(None, None, f"{line} Üst Sarı Kart", "Sarı Kart (Araştırma Modeli)", card_note))

    # --- Cross-Domain Combinations (Goals + Corners) ---
    if tot_corner_mu is not None and sampled_corners is not None and disp_r is not None:
        p_c95_ana = negative_binomial_over(9.5, tot_corner_mu, disp_r)
        p_hw_c95_indep = p_hw * p_c95_ana
        p_o25_c95_indep = sum(p for h, a, p in dist if h + a >= 3) * p_c95_ana
        p_btts_c95_indep = p_btts * p_c95_ana

        metrics.append(calc_metric_row(
            p_hw_c95_indep,
            (sampled_home_goals > sampled_away_goals) & (sampled_corners > 9.5),
            "Ev Sahibi Kazanır & 9,5 Üst Korner",
            "Çapraz Kombinasyon",
            "Bağımsızlık varsayımı altında referans senaryo (koşullu dinamikler modellenmemiştir)"
        ))
        metrics.append(calc_metric_row(
            p_o25_c95_indep,
            (sampled_total_goals >= 3) & (sampled_corners > 9.5),
            "2,5 Üst Gol & 9,5 Üst Korner",
            "Çapraz Kombinasyon",
            "Bağımsızlık varsayımı altında referans senaryo (koşullu dinamikler modellenmemiştir)"
        ))
        metrics.append(calc_metric_row(
            p_btts_c95_indep,
            ((sampled_home_goals >= 1) & (sampled_away_goals >= 1)) & (sampled_corners > 9.5),
            "KG Var & 9,5 Üst Korner",
            "Çapraz Kombinasyon",
            "Bağımsızlık varsayımı altında referans senaryo (koşullu dinamikler modellenmemiştir)"
        ))
    else:
        for comb_label in (
            "Ev Sahibi Kazanır & 9,5 Üst Korner",
            "2,5 Üst Gol & 9,5 Üst Korner",
            "KG Var & 9,5 Üst Korner",
        ):
            metrics.append(calc_metric_row(
                None, None, comb_label, "Çapraz Kombinasyon", "Hesaplanamadı / Korner modeli girdisi eksik"
            ))

    # --- Top 10 Scores Ranked Strictly by Model Analytical Probability ---
    # Count simulation occurrences for all scores
    score_counts = {}
    for h, a in zip(sampled_home_goals, sampled_away_goals):
        score_counts[(int(h), int(a))] = score_counts.get((int(h), int(a)), 0) + 1

    sorted_by_model = sorted(dist, key=lambda cell: cell[2], reverse=True)[:10]
    top_scores = []
    for h, a, p_model in sorted_by_model:
        sim_cnt = score_counts.get((h, a), 0)
        p_sim = float(sim_cnt / n_simulations)
        mcse = float(math.sqrt(p_sim * (1.0 - p_sim) / n_simulations))
        moe_95 = float(1.96 * mcse)
        top_scores.append({
            "score": f"{h} - {a}",
            "home": int(h),
            "away": int(a),
            "model_prob": round(float(p_model), 4),
            "simulated_count": sim_cnt,
            "simulated_prob": round(p_sim, 4),
            "mcse": round(mcse, 5),
            "moe_95": round(moe_95, 4),
            "ci_95": [round(max(0.0, p_sim - moe_95), 4), round(min(1.0, p_sim + moe_95), 4)],
        })

    # Summary Distributions
    summary = {
        "goals": {
            "expected_mean_home": float(forecast.get("expected_goals", {}).get("home", 0.0)),
            "expected_mean_away": float(forecast.get("expected_goals", {}).get("away", 0.0)),
            "simulated_mean_home": round(float(np.mean(sampled_home_goals)), 3),
            "simulated_mean_away": round(float(np.mean(sampled_away_goals)), 3),
            "simulated_mean_total": round(float(np.mean(sampled_total_goals)), 3),
        },
        "corners": {
            "basis": corners_info.get("baseline_basis", "unknown") if corners_info else "unavailable",
            "observed_matches": corners_info.get("observed_corner_matches", 0) if corners_info else 0,
            "model_expected_total": tot_corner_mu,
            "simulated_mean_total": round(float(np.mean(sampled_corners)), 3) if sampled_corners is not None else None,
            "simulated_variance_total": round(float(np.var(sampled_corners)), 3) if sampled_corners is not None else None,
        },
        "yellow_cards": {
            "status": yellow_info.get("status", "unavailable") if yellow_info else "unavailable",
            "model_expected_total": tot_yellow_mu,
            "simulated_mean_total": round(float(np.mean(sampled_yellow)), 3) if sampled_yellow is not None else None,
        },
    }

    return {
        "metadata": {
            "match": {
                "league": forecast["league"],
                "home": forecast["home"],
                "away": forecast["away"],
                "date": forecast["date"],
            },
            "simulation": {
                "n_simulations": n_simulations,
                "seed": seed,
                "simulated_at": datetime.now(ISTANBUL).isoformat(),
            },
            "provenance": {
                "model_name": forecast.get("model_provenance", {}).get("model_snapshot", {}).get("model", "calibrated_bivariate_poisson"),
                "model_sha256": forecast.get("model_provenance", {}).get("model_sha256", "unknown"),
                "score_distribution_cells": len(dist),
                "corner_model": "calibrated_negative_binomial_v1",
                "yellow_card_model": "tff_yellow_cards_poisson_v1" if has_yellow else None,
            },
        },
        "top_10_scores": top_scores,
        "metrics": metrics,
        "summary": summary,
    }


def format_text_output(result: dict[str, Any]) -> str:
    """Format clean, quiet, non-slop text table."""
    meta = result["metadata"]
    match = meta["match"]
    sim = meta["simulation"]

    lines = [
        "==========================================================================================",
        f" MAÇ SENARYO İNCELEME VE DAĞILIM SİMÜLASYONU ({sim['n_simulations']:,} Çekiliş | Seed: {sim['seed']})",
        f" Fikstür: {match['home']} vs {match['away']} ({match['league']} - {match['date']})",
        f" Model: {meta['provenance']['model_name']} | Skor Dağılımı: {meta['provenance']['score_distribution_cells']} hücre",
        "==========================================================================================",
        "",
        "1. EN OLASI 10 SKOR (Model Analitik Olasılığına Göre Sıralı)",
        "-" * 88,
        f"{'Skor':^7} | {'Model Olasılığı':^16} | {'Simülasyon Adedi':^17} | {'Simülasyon %':^13} | {'MCSE':^9} | {'%95 Hata Payı':^15}",
        "-" * 88,
    ]

    for s in result["top_10_scores"]:
        lines.append(
            f"{s['score']:^7} | {s['model_prob']*100:14.2f}% | {s['simulated_count']:15d}   | "
            f"{s['simulated_prob']*100:11.2f}% | {s['mcse']*100:7.3f}% | ±{s['moe_95']*100:5.2f}% [{s['ci_95'][0]*100:4.1f}% - {s['ci_95'][1]*100:4.1f}%]"
        )

    lines.extend([
        "-" * 88,
        "",
        "2. SENARYO VE PAZAR KARŞILAŞTIRMASI",
        "-" * 96,
        f"{'Pazar / Olay':<38} | {'Analitik %':^11} | {'Simülasyon %':^13} | {'%95 Hata Payı':^15} | {'Not':<12}",
        "-" * 96,
    ])

    current_cat = None
    for m in result["metrics"]:
        if m["category"] != current_cat:
            current_cat = m["category"]
            lines.append(f"\n[{current_cat}]")

        if m["analytical_prob"] is None:
            lines.append(f"  {m['label']:<36} | {'Mevcut Değil':^11} | {'Mevcut Değil':^13} | {'-':^15} | {m['note']}")
        else:
            moe_str = f"±{m['moe_95']*100:4.2f}%"
            ci_str = f"[{m['ci_95'][0]*100:4.1f}% - {m['ci_95'][1]*100:4.1f}%]"
            lines.append(
                f"  {m['label']:<36} | {m['analytical_prob']*100:9.2f}% | {m['simulated_prob']*100:11.2f}% | "
                f"{moe_str} {ci_str:<10} | {m['note']}"
            )

    lines.extend([
        "-" * 96,
        "",
        "3. DAĞILIM ORTALAMALARI ÖZETİ",
        f"- Goller       : Ev {result['summary']['goals']['simulated_mean_home']:.2f} | "
        f"Dep {result['summary']['goals']['simulated_mean_away']:.2f} | "
        f"Toplam {result['summary']['goals']['simulated_mean_total']:.2f}",
    ])

    c_sum = result["summary"]["corners"]
    if c_sum["model_expected_total"] is not None:
        lines.append(f"- Kornerler    : Toplam Beklenen {c_sum['model_expected_total']:.2f} | "
                     f"Simüle Ortalama {c_sum['simulated_mean_total']:.2f} | "
                     f"Varyans {c_sum['simulated_variance_total']:.2f} "
                     f"({c_sum['basis']}, gözlem: {c_sum['observed_matches']})")
    else:
        lines.append("- Kornerler    : Bu fikstür için korner modeli girdisi bulunmuyor.")

    y_sum = result["summary"]["yellow_cards"]
    if y_sum["status"] == "research_model" and y_sum["model_expected_total"] is not None:
        lines.append(f"- Sarı Kartlar : Beklenen {y_sum['model_expected_total']:.2f} | "
                     f"Simüle Ortalama {y_sum['simulated_mean_total']:.2f} (TFF Araştırma Modeli)")
    elif y_sum["status"] == "research_model":
        lines.append("- Sarı Kartlar : Model tanımlı ancak sarı kart beklenti girdisi eksik.")
    else:
        lines.append("- Sarı Kartlar : Bu lig için kart modeli bulunmamaktadır.")

    lines.extend([
        "",
        "[Metodolojik Not]",
        "Simülasyon frekanslarındaki fark yalnızca sonlu örnekleme varyansıdır (MCSE).",
        "Çapraz olaylar (gol + korner) bağımsızlık referansıdır; maç içi reaktif bağımlılık (game-state) modellenmemiştir.",
    ])

    return "\n".join(lines)


def format_markdown_output(result: dict[str, Any]) -> str:
    """Format clean GitHub-style markdown report."""
    meta = result["metadata"]
    match = meta["match"]
    sim = meta["simulation"]

    lines = [
        f"# Maç Senaryo İnceleme Raporu: {match['home']} – {match['away']}",
        "",
        f"- **Lig ve Tarih:** {match['league']} | {match['date']}",
        f"- **Simülasyon Kapsamı:** {sim['n_simulations']:,} çekiliş (Tohum / Seed: `{sim['seed']}`)",
        f"- **Model Kaynağı:** `{meta['provenance']['model_name']}` ({meta['provenance']['score_distribution_cells']} hücreli ortak skor dağılımı)",
        "",
        "## 1. En Olası 10 Skor",
        "",
        "> [!NOTE]",
        "> Skorlar **modelin kalibre edilmiş analitik olasılığına göre** sıralanmıştır; simülasyon frekansları ve %95 örnekleme hata payları yanlarında yer almaktadır.",
        "",
        "| Skor | Model Analitik Olasılığı | Simülasyon Adedi (10.000'de) | Simülasyon Frekansı | MCSE | %95 Örnekleme Aralığı |",
        "|---|---|---|---|---|---|",
    ]

    for s in result["top_10_scores"]:
        lines.append(
            f"| **{s['score']}** | %{s['model_prob']*100:.2f} | {s['simulated_count']} | %{s['simulated_prob']*100:.2f} | "
            f"%{s['mcse']*100:.3f} | %{s['simulated_prob']*100:.2f} ± %{s['moe_95']*100:.2f} (`[{s['ci_95'][0]*100:.1f}%, {s['ci_95'][1]*100:.1f}%]`) |"
        )

    lines.extend([
        "",
        "## 2. Senaryo ve Pazar Karşılaştırması",
        "",
        "| Kategori | Olay / Senaryo | Model Analitik Olasılığı | Simülasyon Frekansı | %95 Hata Payı | Metodolojik Not |",
        "|---|---|---|---|---|---|",
    ])

    for m in result["metrics"]:
        if m["analytical_prob"] is None:
            lines.append(f"| {m['category']} | **{m['label']}** | *Hesaplanamadı* | *Hesaplanamadı* | - | {m['note']} |")
        else:
            lines.append(
                f"| {m['category']} | **{m['label']}** | %{m['analytical_prob']*100:.2f} | %{m['simulated_prob']*100:.2f} | "
                f"±%{m['moe_95']*100:.2f} | {m['note'] if m['note'] else 'Doğrulandı'} |"
            )

    lines.extend([
        "",
        "## 3. Dağılım Ortalamaları",
        "",
        f"- **Goller:** Simüle Edilen Ev: {result['summary']['goals']['simulated_mean_home']:.2f} | "
        f"Deplasman: {result['summary']['goals']['simulated_mean_away']:.2f} | "
        f"Toplam: {result['summary']['goals']['simulated_mean_total']:.2f}",
    ])

    c_sum = result["summary"]["corners"]
    if c_sum["model_expected_total"] is not None:
        lines.append(f"- **Kornerler:** Model Beklentisi: {c_sum['model_expected_total']:.2f} | "
                     f"Simüle Ortalama: {c_sum['simulated_mean_total']:.2f} "
                     f"(`{c_sum['basis']}`, {c_sum['observed_matches']} gözlem)")
    else:
        lines.append("- **Kornerler:** Bu fikstür için korner modeli girdisi bulunmuyor.")

    y_sum = result["summary"]["yellow_cards"]
    if y_sum["status"] == "research_model" and y_sum["model_expected_total"] is not None:
        lines.append(f"- **Sarı Kartlar:** Model Beklentisi: {y_sum['model_expected_total']:.2f} | "
                     f"Simüle Ortalama: {y_sum['simulated_mean_total']:.2f} (TFF Araştırma Modeli)")
    elif y_sum["status"] == "research_model":
        lines.append("- **Sarı Kartlar:** Model tanımlı ancak sarı kart beklenti girdisi eksik.")
    else:
        lines.append("- **Sarı Kartlar:** Bu lig için kart modeli bulunmamaktadır.")

    lines.extend([
        "",
        "> [!IMPORTANT]",
        "> 1. **Örnekleme Hatası:** Simülasyon ile model analitik olasılığı arasındaki küçük farklar yalnızca Monte Carlo örnekleme varyansıdır (MCSE); tahmin gücünü artırmaz.",
        "> 2. **Bağımsızlık Sınırı:** Gol ile korner arasındaki bileşik senaryolar, bağımsızlık varsayımı ($P(A \\cap B) = P(A) \\times P(B)$) altında hesaplanmıştır. Takımın geriye düşmesi gibi dinamik maç içi reaktif etkiler bu sürümde modellenmemiştir.",
    ])

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--away", required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--simulations", type=int, default=10000, help="Number of Monte Carlo simulations (default: 10000)")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for reproducibility (default: 42)")
    parser.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    parser.add_argument("--save-report", type=Path, default=None, help="Save report to specified path")
    args = parser.parse_args()

    forecast = run_model_forecast(args.league, args.home, args.away, args.date)
    result = simulate_match_scenarios(forecast, n_simulations=args.simulations, seed=args.seed)

    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "json":
        output = json.dumps(result, ensure_ascii=False, indent=2)
    elif args.format == "markdown":
        output = format_markdown_output(result)
    else:
        output = format_text_output(result)

    if args.save-report if False else args.save_report:
        args.save_report.parent.mkdir(parents=True, exist_ok=True)
        args.save_report.write_text(output + "\n", encoding="utf-8")

    print(output)


if __name__ == "__main__":
    main()

