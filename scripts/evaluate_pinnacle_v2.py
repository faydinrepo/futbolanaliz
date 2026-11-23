"""Out-of-sample evaluation of Club Goal Model v2 vs v1 vs Pinnacle Closing Lines (615 matches).

Hyperparameters (opponent-adjusted prior/half-life, joint half-life/precision,
Dixon-Coles rho, blend weight, and matrix temperature) are selected strictly on
2025-26 validation matches per league, then evaluated walk-forward on 2026-27
matches against Pinnacle Shin closing probabilities.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_goal_model import load_matches
from evaluate_pinnacle_walk_forward import (
    LEAGUES_FILES,
    TEAM_MAP,
    TIPSAUDIT_CSV,
    shin_devig,
)
from goal_model_v2 import (
    OpponentAdjustedRunningLeague,
    blend_score_matrices,
    joint_forecast_matrix,
    matrix_outcomes,
    matrix_temperature_scale,
    score_matrix_dixon_coles,
)
from joint_goal_model import JointGoalModel

REPORTS_DIR = ROOT / "reports" / "pinnacle_evaluation"

BASE_PRIORS = (10.0, 20.0, 40.0)
BASE_HALF_LIVES = (180.0, 365.0)
JOINT_HALF_LIVES = (365.0, 730.0)
JOINT_PRECISIONS = (5.0, 15.0)
RHO_CANDIDATES = (-0.12, -0.06, 0.0)
BLEND_CANDIDATES = (0.0, 0.25, 0.50, 0.75, 1.0)
TEMP_CANDIDATES = (0.90, 1.0, 1.10, 1.20)


def _compute_ece_and_classwise(probs: np.ndarray, actuals: np.ndarray, n_bins: int = 10) -> tuple[float, float]:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    n_total = len(actuals)

    conf = np.max(probs, axis=1)
    pred = np.argmax(probs, axis=1)
    correct = (pred == actuals).astype(float)
    top1_ece = 0.0
    for i in range(n_bins):
        mask = (conf >= bins[i]) & (conf <= bins[i + 1] if i == n_bins - 1 else conf < bins[i + 1])
        if np.sum(mask) > 0:
            top1_ece += float(np.sum(mask) / n_total) * abs(float(np.mean(correct[mask])) - float(np.mean(conf[mask])))

    cw_list = []
    for c in range(probs.shape[1]):
        cp = probs[:, c]
        ca = (actuals == c).astype(float)
        ce = 0.0
        for i in range(n_bins):
            mask = (cp >= bins[i]) & (cp <= bins[i + 1] if i == n_bins - 1 else cp < bins[i + 1])
            if np.sum(mask) > 0:
                ce += float(np.sum(mask) / n_total) * abs(float(np.mean(ca[mask])) - float(np.mean(cp[mask])))
        cw_list.append(ce)
    return float(top1_ece), float(np.mean(cw_list))


def _replay_base_v2(matches: list[dict], prior: float, half_life: float, target_season: str) -> list[dict]:
    rl = OpponentAdjustedRunningLeague(prior, half_life)
    by_day = defaultdict(list)
    for row in matches:
        by_day[row["match_date"]].append(row)
    preds = []
    for day in sorted(by_day):
        daily = sorted(by_day[day], key=lambda r: (r["home"], r["away"]))
        for row in daily:
            _, _, rh, ra = rl.predict(row)
            if row["season"] == target_season:
                preds.append({
                    "key": (row["date"], row["home"], row["away"]),
                    "rate_home": rh,
                    "rate_away": ra,
                    "goals_home": row["goals_home"],
                    "goals_away": row["goals_away"],
                    "outcome": 0 if row["goals_home"] > row["goals_away"] else 1 if row["goals_home"] == row["goals_away"] else 2,
                })
        for row in daily:
            rl.update(row)
    return preds


def _replay_joint_rates(matches: list[dict], half_life: float, precision: float, target_season: str) -> list[dict]:
    groups = defaultdict(list)
    for row in matches:
        if row["season"] == target_season:
            groups[row["date"][:7]].append(row)
    preds = []
    for month in sorted(groups):
        rows = sorted(groups[month], key=lambda r: (r["date"], r["home"], r["away"]))
        cutoff = rows[0]["match_date"]
        history = [r for r in matches if r["match_date"] < cutoff]
        jm = JointGoalModel(half_life, precision).fit(history, cutoff)
        for row in rows:
            mean, _ = jm.log_rate_distribution(row["home"], row["away"], row["match_date"])
            preds.append({
                "key": (row["date"], row["home"], row["away"]),
                "rate_home": float(math.exp(mean[0])),
                "rate_away": float(math.exp(mean[1])),
            })
    return preds


def select_v2_params_for_league(matches: list[dict], validation_season: str = "2025-26") -> dict:
    dev = [r for r in matches if r["season"] <= validation_season]

    best_base = None
    base_cache = {}
    for prior in BASE_PRIORS:
        for hl in BASE_HALF_LIVES:
            rows = _replay_base_v2(dev, prior, hl, validation_season)
            ll = float(np.mean([
                -math.log(max(matrix_outcomes(score_matrix_dixon_coles(r["rate_home"], r["rate_away"], 0.0))[r["outcome"]], 1e-12))
                for r in rows
            ]))
            base_cache[(prior, hl)] = rows
            if best_base is None or ll < best_base[0]:
                best_base = (ll, prior, hl)

    _, sel_prior, sel_base_hl = best_base
    base_rows = base_cache[(sel_prior, sel_base_hl)]

    joint_cache = {}
    for j_hl in JOINT_HALF_LIVES:
        for j_prec in JOINT_PRECISIONS:
            joint_cache[(j_hl, j_prec)] = _replay_joint_rates(dev, j_hl, j_prec, validation_season)

    best_cfg = None
    for j_hl in JOINT_HALF_LIVES:
        for j_prec in JOINT_PRECISIONS:
            j_rows = joint_cache[(j_hl, j_prec)]
            for rho in RHO_CANDIDATES:
                base_mats = [score_matrix_dixon_coles(r["rate_home"], r["rate_away"], rho=rho) for r in base_rows]
                joint_mats = [score_matrix_dixon_coles(r["rate_home"], r["rate_away"], rho=rho) for r in j_rows]
                for blend in BLEND_CANDIDATES:
                    if blend == 0.0 and (j_hl != JOINT_HALF_LIVES[0] or j_prec != JOINT_PRECISIONS[0]):
                        continue
                    blended_mats = [blend_score_matrices(bm, jm, blend) for bm, jm in zip(base_mats, joint_mats)]
                    for temp in TEMP_CANDIDATES:
                        losses = []
                        for mat, r in zip(blended_mats, base_rows):
                            cal_mat = matrix_temperature_scale(mat, temp)
                            probs = matrix_outcomes(cal_mat)
                            losses.append(-math.log(max(probs[r["outcome"]], 1e-12)))
                        mean_ll = float(np.mean(losses))
                        if best_cfg is None or mean_ll < best_cfg["val_log_loss"]:
                            best_cfg = {
                                "val_log_loss": mean_ll,
                                "base_prior": sel_prior,
                                "base_half_life": sel_base_hl,
                                "joint_half_life": j_hl,
                                "joint_precision": j_prec,
                                "rho": rho,
                                "blend": blend,
                                "temperature": temp,
                            }
    return best_cfg


def main() -> None:
    tips = pd.read_csv(TIPSAUDIT_CSV)
    valid_tips = tips[tips["league"].isin(LEAGUES_FILES.keys()) & tips["void_reason"].isnull()].copy()

    v1_df = pd.read_csv(REPORTS_DIR / "walk_forward_evaluation_records.csv")
    v1_by_id = {int(r["id"]): r for _, r in v1_df.iterrows()}

    league_matches = {}
    league_name_to_id = {}
    selected_configs = {}

    for lg in LEAGUES_FILES:
        matches, _ = load_matches(lg)
        league_matches[lg] = matches
        name_map = {}
        for row in matches:
            if "home_name" in row:
                name_map[row["home_name"]] = row["home"]
            if "away_name" in row:
                name_map[row["away_name"]] = row["away"]
        league_name_to_id[lg] = name_map
        cfg = select_v2_params_for_league(matches, "2025-26")
        selected_configs[lg] = cfg
        print(f"[{lg}] Selected v2 on 2025-26: {cfg}", flush=True)

    # Pre-cache monthly JointGoalModel fits per league/month for 2026-27
    joint_models: dict[tuple[str, str], JointGoalModel] = {}
    rows = []
    result_map = {"1": 0, "X": 1, "2": 2}

    for _, r in valid_tips.iterrows():
        lg = r["league"]
        cfg = selected_configs[lg]
        all_m = league_matches[lg]
        name_map = league_name_to_id[lg]

        h = TEAM_MAP.get(r["home"], r["home"])
        a = TEAM_MAP.get(r["away"], r["away"])
        pin_h = float(r["pin_close_home"])
        pin_x = float(r["pin_close_draw"])
        pin_a = float(r["pin_close_away"])
        raw_res = str(r["result"]).strip()
        if r.get("teams_reversed_after_logging") == 1:
            h, a = a, h
            pin_h, pin_a = pin_a, pin_h
            raw_res = "2" if raw_res == "1" else "1" if raw_res == "2" else raw_res

        h_id = name_map.get(h, h)
        a_id = name_map.get(a, a)
        m_date = date.fromisoformat(str(r["kickoff_utc"])[:10])
        act_idx = result_map[raw_res]

        p_shin, _ = shin_devig(pin_h, pin_x, pin_a)

        # Opponent-adjusted base v2 strictly before match date
        rl = OpponentAdjustedRunningLeague(cfg["base_prior"], cfg["base_half_life"])
        for hist_row in all_m:
            if hist_row["match_date"] < m_date:
                rl.update(hist_row)
        _, _, rh, ra = rl.predict({"home": h_id, "away": a_id, "season": "2026-27", "match_date": m_date})
        base_mat = score_matrix_dixon_coles(rh, ra, rho=cfg["rho"])

        if cfg["blend"] == 0.0:
            blended_mat = base_mat
        else:
            month_key = m_date.strftime("%Y-%m")
            if (lg, month_key) not in joint_models:
                month_dates = [
                    row["match_date"] for row in all_m
                    if row["match_date"].year == m_date.year and row["match_date"].month == m_date.month
                ]
                cutoff = min(month_dates + [m_date])
                joint_hist = [row for row in all_m if row["match_date"] < cutoff]
                joint_models[(lg, month_key)] = JointGoalModel(
                    cfg["joint_half_life"], cfg["joint_precision"]
                ).fit(joint_hist, cutoff)
            jm = joint_models[(lg, month_key)]
            joint_mat = joint_forecast_matrix(jm, h_id, a_id, m_date, rho=cfg["rho"], uncertainty=False)
            blended_mat = blend_score_matrices(base_mat, joint_mat, cfg["blend"])

        cal_mat = matrix_temperature_scale(blended_mat, cfg["temperature"])
        p_v2 = matrix_outcomes(cal_mat)
        p_v2 = p_v2 / np.sum(p_v2)

        y = np.zeros(3)
        y[act_idx] = 1.0
        ll_v2 = -math.log(max(float(p_v2[act_idx]), 1e-12))
        brier_v2 = float(np.sum((p_v2 - y) ** 2))

        v1_rec = v1_by_id[int(r["id"])]
        rows.append({
            "id": int(r["id"]),
            "date": str(m_date),
            "cluster": str(m_date),
            "league": lg,
            "actual_idx": act_idx,
            "p_v2_home": float(p_v2[0]),
            "p_v2_draw": float(p_v2[1]),
            "p_v2_away": float(p_v2[2]),
            "p_shin_home": float(p_shin[0]),
            "p_shin_draw": float(p_shin[1]),
            "p_shin_away": float(p_shin[2]),
            "ll_v2": ll_v2,
            "ll_v1": float(v1_rec["ll_model"]),
            "ll_shin": float(v1_rec["ll_pinnacle_shin"]),
            "brier_v2": brier_v2,
            "brier_v1": float(v1_rec["brier_model"]),
            "brier_shin": float(v1_rec["brier_shin"]),
        })

    df = pd.DataFrame(rows)

    # Cluster-bootstrap (B=10,000, same seed=42) for v2 vs Pinnacle Shin and v2 vs v1
    rng = np.random.default_rng(42)
    clusters = df["cluster"].unique()
    groups = {c: df[df["cluster"] == c] for c in clusters}
    d_v2_pin, d_v2_v1 = [], []
    for _ in range(10000):
        sampled = pd.concat([groups[c] for c in rng.choice(clusters, size=len(clusters), replace=True)], ignore_index=True)
        d_v2_pin.append(float(sampled["ll_v2"].mean() - sampled["ll_shin"].mean()))
        d_v2_v1.append(float(sampled["ll_v2"].mean() - sampled["ll_v1"].mean()))

    ci_pin = np.percentile(d_v2_pin, [2.5, 97.5]).tolist()
    ci_v1 = np.percentile(d_v2_v1, [2.5, 97.5]).tolist()

    v2_top1_ece, v2_cw_ece = _compute_ece_and_classwise(
        df[["p_v2_home", "p_v2_draw", "p_v2_away"]].values, df["actual_idx"].values
    )
    shin_top1_ece, shin_cw_ece = _compute_ece_and_classwise(
        df[["p_shin_home", "p_shin_draw", "p_shin_away"]].values, df["actual_idx"].values
    )
    v1_summary = json.loads((REPORTS_DIR / "evaluation_summary.json").read_text(encoding="utf-8"))

    per_league = {}
    for lg in LEAGUES_FILES:
        sub = df[df["league"] == lg]
        per_league[lg] = {
            "n": int(len(sub)),
            "ll_v1": float(sub["ll_v1"].mean()),
            "ll_v2": float(sub["ll_v2"].mean()),
            "ll_shin": float(sub["ll_shin"].mean()),
            "delta_v2_vs_v1": float(sub["ll_v2"].mean() - sub["ll_v1"].mean()),
            "delta_v2_vs_shin": float(sub["ll_v2"].mean() - sub["ll_shin"].mean()),
        }

    comparison = {
        "n_matches": int(len(df)),
        "n_clusters": int(len(clusters)),
        "selected_v2_configs": selected_configs,
        "metrics": {
            "ll_v1": float(df["ll_v1"].mean()),
            "ll_v2": float(df["ll_v2"].mean()),
            "ll_pinnacle_shin": float(df["ll_shin"].mean()),
            "delta_v2_minus_shin": float(df["ll_v2"].mean() - df["ll_shin"].mean()),
            "ci_95_v2_minus_shin": ci_pin,
            "delta_v2_minus_v1": float(df["ll_v2"].mean() - df["ll_v1"].mean()),
            "ci_95_v2_minus_v1": ci_v1,
            "brier_v1": float(df["brier_v1"].mean()),
            "brier_v2": float(df["brier_v2"].mean()),
            "brier_shin": float(df["brier_shin"].mean()),
            "top1_ece": {"v1": v1_summary["ece"]["model"], "v2": v2_top1_ece, "pinnacle_shin": shin_top1_ece},
            "classwise_ece": {"v1": v1_summary["ece_classwise"]["model"], "v2": v2_cw_ece, "pinnacle_shin": shin_cw_ece},
        },
        "leagues": per_league,
        "decision_rule_passed": bool(ci_pin[1] < 0.0),
    }

    (REPORTS_DIR / "v2_comparison.json").write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# Kulüp Gol Modeli v2 vs v1 vs Pinnacle Kapanış Karşılaştırması",
        "",
        f"**Örneklem:** $N = {len(df)}$ maç ($K = {len(clusters)}$ tarih kümesi)  ",
        "**Yenilikler (v2):** Rakip-gücü düzeltmeli `OpponentAdjustedRunningLeague` + Dixon–Coles $\\rho$ + tam skor matrisi sıcaklık kalibrasyonu (`2025-26` üzerinde sızıntısız seçim).",
        "",
        "## Genel Özet",
        "",
        "| Model | 1X2 Log-Loss | 1X2 Brier | Top-1 ECE | Sınıf-Bazlı ECE | Pinnacle Farkı ($\\Delta LL$) | %95 Bootstrap GA |",
        "|---|---:|---:|---:|---:|---:|:---:|",
        f"| **v1 (Mevcut)** | {comparison['metrics']['ll_v1']:.5f} | {comparison['metrics']['brier_v1']:.5f} | {comparison['metrics']['top1_ece']['v1']*100:.2f}% | {comparison['metrics']['classwise_ece']['v1']*100:.2f}% | {v1_summary['full_sample']['obs_delta_ll']:+.5f} | [{v1_summary['full_sample']['ci_lower']:+.5f}, {v1_summary['full_sample']['ci_upper']:+.5f}] |",
        f"| **v2 (Rakip+DC+Matris T)** | **{comparison['metrics']['ll_v2']:.5f}** | **{comparison['metrics']['brier_v2']:.5f}** | **{comparison['metrics']['top1_ece']['v2']*100:.2f}%** | **{comparison['metrics']['classwise_ece']['v2']*100:.2f}%** | **{comparison['metrics']['delta_v2_minus_shin']:+.5f}** | **[{ci_pin[0]:+.5f}, {ci_pin[1]:+.5f}]** |",
        f"| **Pinnacle Shin** | {comparison['metrics']['ll_pinnacle_shin']:.5f} | {comparison['metrics']['brier_shin']:.5f} | {comparison['metrics']['top1_ece']['pinnacle_shin']*100:.2f}% | {comparison['metrics']['classwise_ece']['pinnacle_shin']*100:.2f}% | 0.00000 | — |",
        "",
        f"- **v2 vs v1 Farkı:** $\\Delta LL = {comparison['metrics']['delta_v2_minus_v1']:+.5f}$ (%95 GA: `[{ci_v1[0]:+.5f}, {ci_v1[1]:+.5f}]`)",
        f"- **Bağlayıcı Karar Kuralı ($CI_{{\\text{{upper}}}} < 0$):** `{'PASSED' if comparison['decision_rule_passed'] else 'DESTEKLENMEZ'}`",
        "",
        "## Lig Bazlı Karşılaştırma",
        "",
        "| Lig | Maç | v1 LL | v2 LL | Pinnacle LL | v2 − v1 | v2 − Pinnacle |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for lg, vals in per_league.items():
        md_lines.append(
            f"| {lg} | {vals['n']} | {vals['ll_v1']:.5f} | {vals['ll_v2']:.5f} | {vals['ll_shin']:.5f} | {vals['delta_v2_vs_v1']:+.5f} | {vals['delta_v2_vs_shin']:+.5f} |"
        )
    (REPORTS_DIR / "v2_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print("\n=== V2 SUMMARY ===")
    print(json.dumps(comparison["metrics"], indent=2))


if __name__ == "__main__":
    main()
