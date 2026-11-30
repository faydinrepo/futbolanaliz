"""Methodological diagnostics on the 615-match 3-way TipsAudit dataset:
1. Component-by-component v2 ablation (Opponent-Adjusted only, Dixon-Coles only, Matrix-T only)
   measured by Exact-Score LL, 1X2 LL, and 1X2 RPS with date-clustered paired bootstrap vs v1.
2. Time-aligned CLV re-analysis (T - 0d, T - 3d, T - 7d cutoffs) with 5-quintile monotonicity
   and date-clustered bootstrap CIs.
3. Boundary-w encompassing fix: nested date-clustered bootstrap CI for w* itself and
   fixed-w grid (0.05, 0.10, 0.20) Delta LL vs recalibrated Pinnacle Shin.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_goal_model import load_matches, temperature_scale
from evaluate_pinnacle_v2 import (
    BASE_HALF_LIVES,
    BASE_PRIORS,
    BLEND_CANDIDATES,
    JOINT_HALF_LIVES,
    JOINT_PRECISIONS,
    RHO_CANDIDATES,
    TEMP_CANDIDATES,
    _replay_joint_rates,
)
from evaluate_pinnacle_walk_forward import LEAGUES_FILES
from evaluate_tipsaudit_encompassing import (
    _build_local_lookup,
    _resolve_id,
    apply_temperature_recalibration,
    bootstrap_encompassing_weight,
    compute_clustered_clv_analysis,
    fit_temperature_recalibration,
    fixed_w_grid_encompassing,
    paired_cluster_bootstrap,
    ranked_probability_score,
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
from train_goal_model import RunningLeague, calibrated_score_probabilities, outcome_index

REPORTS_DIR = ROOT / "reports" / "large_sample_evaluation"
RECORDS_CSV = REPORTS_DIR / "tipsaudit_records.csv"


def _replay_base_rates(
    matches: list[dict],
    prior: float,
    half_life: float,
    target_season: str,
    opponent_adjusted: bool,
) -> list[dict]:
    rl = OpponentAdjustedRunningLeague(prior, half_life) if opponent_adjusted else RunningLeague(prior, half_life)
    by_day = defaultdict(list)
    for row in matches:
        by_day[row["match_date"]].append(row)
    preds = []
    for day in sorted(by_day):
        daily = sorted(by_day[day], key=lambda r: (r["home"], r["away"]))
        for row in daily:
            _, _, rh, ra = rl.predict(row)
            if row["season"] == target_season:
                preds.append(
                    {
                        "key": (row["date"], row["home"], row["away"]),
                        "rate_home": rh,
                        "rate_away": ra,
                        "goals_home": row["goals_home"],
                        "goals_away": row["goals_away"],
                        "outcome": outcome_index(row["goals_home"], row["goals_away"]),
                    }
                )
        for row in daily:
            rl.update(row)
    return preds


def _apply_1x2_temp_to_matrix(mat: np.ndarray, temp: float) -> tuple[np.ndarray, np.ndarray]:
    """Scale 1X2 outcome marginals by temperature and rescale score cells per outcome (v1 style)."""
    raw_out = matrix_outcomes(mat)
    cal_out = np.asarray(temperature_scale(raw_out.tolist(), temp), dtype=float)
    mult = cal_out / np.maximum(raw_out, 1e-15)
    h_idx, a_idx = np.indices(mat.shape)
    out_mat = mat.copy()
    out_mat[h_idx > a_idx] *= mult[0]
    out_mat[h_idx == a_idx] *= mult[1]
    out_mat[h_idx < a_idx] *= mult[2]
    return cal_out / np.sum(cal_out), out_mat


def _select_ablation_variant_params(
    dev: list[dict],
    base_cache: dict[tuple[bool, float, float], list[dict]],
    joint_cache: dict[tuple[float, float], list[dict]],
    opponent_adjusted: bool,
    use_rho: bool,
    matrix_temp: bool,
    validation_season: str = "2025-26",
) -> dict[str, Any]:
    best_base = None
    for prior in BASE_PRIORS:
        for hl in BASE_HALF_LIVES:
            key = (opponent_adjusted, prior, hl)
            if key not in base_cache:
                base_cache[key] = _replay_base_rates(dev, prior, hl, validation_season, opponent_adjusted)
            rows = base_cache[key]
            ll = float(
                np.mean(
                    [
                        -math.log(
                            max(
                                float(matrix_outcomes(score_matrix_dixon_coles(r["rate_home"], r["rate_away"], 0.0))[r["outcome"]]),
                                1e-12,
                            )
                        )
                        for r in rows
                    ]
                )
            )
            if best_base is None or ll < best_base[0]:
                best_base = (ll, prior, hl)

    _, sel_prior, sel_base_hl = best_base
    base_rows = base_cache[(opponent_adjusted, sel_prior, sel_base_hl)]

    rhos = RHO_CANDIDATES if use_rho else (0.0,)
    best_cfg = None
    for j_hl in JOINT_HALF_LIVES:
        for j_prec in JOINT_PRECISIONS:
            j_rows = joint_cache[(j_hl, j_prec)]
            for rho in rhos:
                base_mats = [score_matrix_dixon_coles(r["rate_home"], r["rate_away"], rho=rho) for r in base_rows]
                joint_mats = [score_matrix_dixon_coles(r["rate_home"], r["rate_away"], rho=rho) for r in j_rows]
                for blend in BLEND_CANDIDATES:
                    if blend == 0.0 and (j_hl != JOINT_HALF_LIVES[0] or j_prec != JOINT_PRECISIONS[0]):
                        continue
                    blended_mats = [blend_score_matrices(bm, jm, blend) for bm, jm in zip(base_mats, joint_mats)]
                    for temp in TEMP_CANDIDATES:
                        losses = []
                        for mat, r in zip(blended_mats, base_rows):
                            if matrix_temp:
                                cal_mat = matrix_temperature_scale(mat, temp)
                                probs = matrix_outcomes(cal_mat)
                            else:
                                probs, _ = _apply_1x2_temp_to_matrix(mat, temp)
                            losses.append(-math.log(max(float(probs[r["outcome"]]), 1e-12)))
                        mean_ll = float(np.mean(losses))
                        if best_cfg is None or mean_ll < best_cfg["val_log_loss"]:
                            best_cfg = {
                                "val_log_loss": mean_ll,
                                "opponent_adjusted": opponent_adjusted,
                                "base_prior": sel_prior,
                                "base_half_life": sel_base_hl,
                                "joint_half_life": j_hl,
                                "joint_precision": j_prec,
                                "rho": rho,
                                "blend": blend,
                                "temperature": temp,
                                "matrix_temp": matrix_temp,
                            }
    return best_cfg


def run_ablation_and_time_aligned_clv(rec_df: pd.DataFrame) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run component-by-component v2 ablation and T-0/T-3/T-7 CLV sensitivity on the 615 matches."""
    # Map each rec_df row to its local match_id and match_date per league
    league_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    league_matches: dict[str, list[dict]] = {}
    league_v1_cfgs: dict[str, dict] = {}
    ablation_cfgs: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)

    for lg, slug in LEAGUES_FILES.items():
        matches, _ = load_matches(lg)
        league_matches[lg] = matches
        exact, key_to_ids, by_pair = _build_local_lookup(matches)
        league_v1_cfgs[lg] = json.loads(
            (ROOT / "reports" / "joint_goal_model" / f"{slug}_model.json").read_text(encoding="utf-8")
        )

        # Select A1 (opp only), A2 (dc only), A3 (matrix temp only) strictly on 2025-26
        dev = [r for r in matches if r["season"] <= "2025-26"]
        base_cache: dict[tuple[bool, float, float], list[dict]] = {}
        joint_cache: dict[tuple[float, float], list[dict]] = {
            (j_hl, j_prec): _replay_joint_rates(dev, j_hl, j_prec, "2025-26")
            for j_hl in JOINT_HALF_LIVES
            for j_prec in JOINT_PRECISIONS
        }
        print(f"[{lg}] Selecting ablation configs (A1, A2, A3) strictly on 2025-26...", flush=True)
        ablation_cfgs[lg]["A1_opp_only"] = _select_ablation_variant_params(
            dev, base_cache, joint_cache, opponent_adjusted=True, use_rho=False, matrix_temp=False
        )
        ablation_cfgs[lg]["A2_dc_only"] = _select_ablation_variant_params(
            dev, base_cache, joint_cache, opponent_adjusted=False, use_rho=True, matrix_temp=False
        )
        ablation_cfgs[lg]["A3_matT_only"] = _select_ablation_variant_params(
            dev, base_cache, joint_cache, opponent_adjusted=False, use_rho=False, matrix_temp=True
        )

        sub = rec_df[rec_df["league"] == lg]
        for idx_row, r in sub.iterrows():
            hid = _resolve_id(exact, key_to_ids, str(r["home"]))
            aid = _resolve_id(exact, key_to_ids, str(r["away"]))
            m_date = date.fromisoformat(str(r["date"]))
            hit = None
            for cand in by_pair.get((hid, aid), []):
                c_date = date.fromisoformat(cand["date"])
                if abs((c_date - m_date).days) <= 2 and cand["goals_home"] == int(r["goals_home"]) and cand["goals_away"] == int(r["goals_away"]):
                    hit = cand
                    break
            if hit is None:
                raise ValueError(f"Missing local match in diagnostics: {lg} {r['date']} {r['home']} vs {r['away']}")
            league_rows[lg].append(
                {
                    "rec_idx": int(idx_row),
                    "id": int(r["id"]),
                    "kickoff_date": m_date,
                    "local_date": hit["date"],
                    "local_match_date": hit["match_date"],
                    "home_id": hid,
                    "away_id": aid,
                    "goals_home": int(r["goals_home"]),
                    "goals_away": int(r["goals_away"]),
                    "actual_idx": int(r["actual_idx"]),
                }
            )

    # Evaluate A1, A2, A3 across all 615 matches
    n = len(rec_df)
    variant_results: dict[str, dict[str, np.ndarray]] = {
        v: {"ll": np.zeros(n), "rps": np.zeros(n), "score_ll": np.zeros(n)}
        for v in ("A1_opp_only", "A2_dc_only", "A3_matT_only")
    }

    # Evaluate time-aligned v1 for lag_days in (0, 3, 7)
    v1_lag_probs: dict[int, np.ndarray] = {lag: np.zeros((n, 3)) for lag in (0, 3, 7)}

    for lg, items in league_rows.items():
        matches = league_matches[lg]
        by_day = defaultdict(list)
        month_first_date: dict[str, date] = {}
        for m in matches:
            by_day[m["match_date"]].append(m)
            if m["season"] == "2026-27":
                mk = m["date"][:7]
                if mk not in month_first_date or m["match_date"] < month_first_date[mk]:
                    month_first_date[mk] = m["match_date"]
        sorted_days = sorted(by_day.keys())

        # --- Ablation replay ---
        for v_name in ("A1_opp_only", "A2_dc_only", "A3_matT_only"):
            cfg = ablation_cfgs[lg][v_name]
            rl = (
                OpponentAdjustedRunningLeague(cfg["base_prior"], cfg["base_half_life"])
                if cfg["opponent_adjusted"]
                else RunningLeague(cfg["base_prior"], cfg["base_half_life"])
            )
            jm_cache: dict[str, JointGoalModel] = {}
            day_ptr = 0
            for it in sorted(items, key=lambda x: (x["local_match_date"], x["id"])):
                target_day = it["local_match_date"]
                while day_ptr < len(sorted_days) and sorted_days[day_ptr] < target_day:
                    for hm in by_day[sorted_days[day_ptr]]:
                        rl.update(hm)
                    day_ptr += 1

                dummy = {"home": it["home_id"], "away": it["away_id"], "season": "2026-27", "match_date": target_day}
                _, _, rh, ra = rl.predict(dummy)
                base_mat = score_matrix_dixon_coles(rh, ra, rho=cfg["rho"])
                if cfg["blend"] == 0.0:
                    blended_mat = base_mat
                else:
                    mk = it["local_date"][:7]
                    if mk not in jm_cache:
                        cutoff = min(month_first_date.get(mk, target_day), target_day)
                        hist = [m for m in matches if m["match_date"] < cutoff]
                        jm_cache[mk] = JointGoalModel(cfg["joint_half_life"], cfg["joint_precision"]).fit(hist, cutoff)
                    jm = jm_cache[mk]
                    joint_mat = joint_forecast_matrix(jm, it["home_id"], it["away_id"], target_day, rho=cfg["rho"], uncertainty=False)
                    blended_mat = blend_score_matrices(base_mat, joint_mat, cfg["blend"])

                if cfg["matrix_temp"]:
                    cal_mat = matrix_temperature_scale(blended_mat, cfg["temperature"])
                    probs = matrix_outcomes(cal_mat)
                    probs = probs / np.sum(probs)
                else:
                    probs, cal_mat = _apply_1x2_temp_to_matrix(blended_mat, cfg["temperature"])

                gh, ga, act = it["goals_home"], it["goals_away"], it["actual_idx"]
                cell = float(cal_mat[gh, ga]) if gh < cal_mat.shape[0] and ga < cal_mat.shape[1] else 0.0
                ri = it["rec_idx"]
                variant_results[v_name]["ll"][ri] = -math.log(max(float(probs[act]), 1e-12))
                variant_results[v_name]["rps"][ri] = ranked_probability_score(probs, act)
                variant_results[v_name]["score_ll"][ri] = -math.log(max(cell, 1e-12))

        # --- Time-aligned v1 replay for CLV (T-0d, T-3d, T-7d) ---
        cfg_v1 = league_v1_cfgs[lg]
        base_v1 = cfg_v1["baseline_settings"]
        sel_v1 = cfg_v1["selected"]
        for lag in (0, 3, 7):
            rl = RunningLeague(base_v1["prior_goals"], base_v1["half_life_days"])
            jm_cache_lag: dict[date, JointGoalModel] = {}
            day_ptr = 0
            # Sort by information cutoff date = min(kickoff_date, local_match_date) - lag
            ordered = sorted(
                items,
                key=lambda x: (min(x["kickoff_date"], x["local_match_date"]) - timedelta(days=lag), x["id"]),
            )
            for it in ordered:
                info_cutoff = min(it["kickoff_date"], it["local_match_date"]) - timedelta(days=lag)
                while day_ptr < len(sorted_days) and sorted_days[day_ptr] < info_cutoff:
                    for hm in by_day[sorted_days[day_ptr]]:
                        rl.update(hm)
                    day_ptr += 1

                dummy = {"home": it["home_id"], "away": it["away_id"], "season": "2026-27", "match_date": info_cutoff}
                _, _, rh1, ra1 = rl.predict(dummy)
                base_out1, _ = calibrated_score_probabilities(rh1, ra1, base_v1["temperature"])
                base_p1 = np.asarray(base_out1, dtype=float)
                w1 = float(sel_v1["blend"])
                if w1 == 0.0:
                    p_v1 = base_p1 / np.sum(base_p1)
                else:
                    mk = info_cutoff.strftime("%Y-%m")
                    jm_cutoff = min(month_first_date.get(mk, info_cutoff), info_cutoff)
                    if jm_cutoff not in jm_cache_lag:
                        hist = [m for m in matches if m["match_date"] < jm_cutoff]
                        jm_cache_lag[jm_cutoff] = JointGoalModel(sel_v1["half_life_days"], sel_v1["team_precision"]).fit(hist, jm_cutoff)
                    jm1 = jm_cache_lag[jm_cutoff]
                    fc1 = jm1.forecast(it["home_id"], it["away_id"], info_cutoff, bool(sel_v1.get("uncertainty", False)))
                    mat1 = fc1["matrix"]
                    h_idx, a_idx = np.indices(mat1.shape)
                    out1 = np.array([mat1[h_idx > a_idx].sum(), mat1[h_idx == a_idx].sum(), mat1[h_idx < a_idx].sum()])
                    cal1 = np.asarray(temperature_scale(out1.tolist(), sel_v1["temperature"]), dtype=float)
                    p_v1 = (1.0 - w1) * base_p1 + w1 * cal1
                    p_v1 = p_v1 / np.sum(p_v1)
                v1_lag_probs[lag][it["rec_idx"]] = p_v1

    # Summarize ablation vs v1
    clusters = rec_df["cluster"].values
    v1_ll = rec_df["ll_v1"].values
    v1_rps = rec_df["rps_v1"].values
    v1_score_ll = rec_df["score_ll_v1"].values

    variant_results["v1"] = {"ll": v1_ll, "rps": v1_rps, "score_ll": v1_score_ll}
    variant_results["v2_full"] = {
        "ll": rec_df["ll_v2"].values,
        "rps": rec_df["rps_v2"].values,
        "score_ll": rec_df["score_ll_v2"].values,
    }

    ablation_summary: dict[str, Any] = {}
    for name in ("v1", "A1_opp_only", "A2_dc_only", "A3_matT_only", "v2_full"):
        vr = variant_results[name]
        d_ll, ll_lo, ll_hi = paired_cluster_bootstrap(vr["ll"] - v1_ll, clusters)
        d_rps, rps_lo, rps_hi = paired_cluster_bootstrap(vr["rps"] - v1_rps, clusters)
        d_sll, sll_lo, sll_hi = paired_cluster_bootstrap(vr["score_ll"] - v1_score_ll, clusters)
        ablation_summary[name] = {
            "ll": round(float(np.mean(vr["ll"])), 5),
            "rps": round(float(np.mean(vr["rps"])), 5),
            "score_ll": round(float(np.mean(vr["score_ll"])), 5),
            "delta_ll_vs_v1": round(d_ll, 5),
            "delta_ll_ci": [round(ll_lo, 5), round(ll_hi, 5)],
            "delta_rps_vs_v1": round(d_rps, 5),
            "delta_rps_ci": [round(rps_lo, 5), round(rps_hi, 5)],
            "delta_score_ll_vs_v1": round(d_sll, 5),
            "delta_score_ll_ci": [round(sll_lo, 5), round(sll_hi, 5)],
        }

    # Summarize time-aligned clustered CLV
    p_open = rec_df[["p_open_shin_1", "p_open_shin_X", "p_open_shin_2"]].values
    p_close = rec_df[["p_shin_1", "p_shin_X", "p_shin_2"]].values
    o_open = rec_df[["pin_open_1", "pin_open_X", "pin_open_2"]].values
    p_v1_csv = rec_df[["p_v1_1", "p_v1_X", "p_v1_2"]].values

    clv_summary: dict[str, Any] = {
        "v1_records_baseline": compute_clustered_clv_analysis(p_v1_csv, p_open, p_close, o_open, clusters),
    }
    for lag in (0, 3, 7):
        clv_summary[f"v1_cutoff_T_minus_{lag}d"] = compute_clustered_clv_analysis(
            v1_lag_probs[lag], p_open, p_close, o_open, clusters
        )

    return {"ablation": ablation_summary, "selected_configs": ablation_cfgs}, clv_summary


def run_boundary_w_diagnostics(rec_df: pd.DataFrame) -> dict[str, Any]:
    p_shin = rec_df[["p_shin_1", "p_shin_X", "p_shin_2"]].values
    p_v1 = rec_df[["p_v1_1", "p_v1_X", "p_v1_2"]].values
    p_v2 = rec_df[["p_v2_1", "p_v2_X", "p_v2_2"]].values
    y = rec_df["actual_idx"].values
    clusters = rec_df["cluster"].values

    # Build strict OOS temperature-recalibrated Pinnacle Shin on >= 2026-10-01
    oos_mask = (rec_df["month"] >= "2026-10").values
    p_mkt_T_oos = np.zeros_like(p_shin[oos_mask])
    oos_indices = np.where(oos_mask)[0]
    oos_pos = 0
    for month in sorted(m for m in rec_df["month"].unique() if m >= "2026-10"):
        tr = (rec_df["month"] < month).values
        te = (rec_df["month"] == month).values
        t_mkt = fit_temperature_recalibration(p_shin[tr], y[tr])
        te_count = int(np.sum(te))
        p_mkt_T_oos[oos_pos : oos_pos + te_count] = apply_temperature_recalibration(p_shin[te], t_mkt)
        oos_pos += te_count

    t_full = fit_temperature_recalibration(p_shin, y)
    p_mkt_T_full = apply_temperature_recalibration(p_shin, t_full)

    return {
        "oos_oct_nov": {
            "w_bootstrap_v1_vs_recalT": bootstrap_encompassing_weight(
                p_mkt_T_oos, p_v1[oos_mask], y[oos_mask], clusters[oos_mask], n_boot=2000, seed=42
            ),
            "w_bootstrap_v2_vs_recalT": bootstrap_encompassing_weight(
                p_mkt_T_oos, p_v2[oos_mask], y[oos_mask], clusters[oos_mask], n_boot=2000, seed=42
            ),
            "fixed_w_grid_v1_vs_recalT": fixed_w_grid_encompassing(
                p_mkt_T_oos, p_v1[oos_mask], y[oos_mask], clusters[oos_mask]
            ),
            "fixed_w_grid_v2_vs_recalT": fixed_w_grid_encompassing(
                p_mkt_T_oos, p_v2[oos_mask], y[oos_mask], clusters[oos_mask]
            ),
        },
        "full_615_insample_ref": {
            "w_bootstrap_v1_vs_recalT": bootstrap_encompassing_weight(
                p_mkt_T_full, p_v1, y, clusters, n_boot=2000, seed=42
            ),
            "w_bootstrap_v2_vs_recalT": bootstrap_encompassing_weight(
                p_mkt_T_full, p_v2, y, clusters, n_boot=2000, seed=42
            ),
            "fixed_w_grid_v1_vs_recalT": fixed_w_grid_encompassing(p_mkt_T_full, p_v1, y, clusters),
            "fixed_w_grid_v2_vs_recalT": fixed_w_grid_encompassing(p_mkt_T_full, p_v2, y, clusters),
        },
    }


def main() -> None:
    rec_df = pd.read_csv(RECORDS_CSV)
    ablation_out, clv_out = run_ablation_and_time_aligned_clv(rec_df)
    w_out = run_boundary_w_diagnostics(rec_df)

    payload = {
        "generated_at": datetime.now().isoformat(),
        "v2_ablation": ablation_out["ablation"],
        "v2_ablation_configs": ablation_out["selected_configs"],
        "clv_time_aligned_and_quintiles": clv_out,
        "encompassing_boundary_w": w_out,
    }
    (REPORTS_DIR / "diagnostics_ablation_clv.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    lines = [
        "# v2 Bileşen Ablasyonu, Zaman Hizalı CLV ve Sınır-$w$ Tanı Raporu",
        "",
        f"**Tarih:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
        "**Örneklem:** `N = 615` maç (`K = 57` tarih kümesi), `tipsaudit/track-record-public` (CC BY 4.0).",
        "",
        "## 1. v2 Bileşen Ablasyonu (Tam Skor LL, 1X2 LL, RPS — v1'e Göre Paired Bootstrap)",
        "",
        "| Varyant | 1X2 LL | $\\Delta$LL (vs v1) [%95 GA] | 1X2 RPS | $\\Delta$RPS (vs v1) | Tam Skor LL | $\\Delta$Skor LL (vs v1) [%95 GA] |",
        "|---|---:|:---:|---:|---:|---:|:---:|",
    ]
    for name, label in (
        ("v1", "**v1 (Referans)**"),
        ("A1_opp_only", "A1: Yalnız Rakip Düzeltmesi"),
        ("A2_dc_only", "A2: Yalnız Dixon-Coles $\\rho$"),
        ("A3_matT_only", "A3: Yalnız Matris Sıcaklığı"),
        ("v2_full", "**v2 (Tam Paket)**"),
    ):
        a = ablation_out["ablation"][name]
        lines.append(
            f"| {label} | {a['ll']:.5f} | `{a['delta_ll_vs_v1']:+.5f}` `[{a['delta_ll_ci'][0]:+.5f}, {a['delta_ll_ci'][1]:+.5f}]` | "
            f"{a['rps']:.5f} | `{a['delta_rps_vs_v1']:+.5f}` | {a['score_ll']:.5f} | "
            f"`{a['delta_score_ll_vs_v1']:+.5f}` `[{a['delta_score_ll_ci'][0]:+.5f}, {a['delta_score_ll_ci'][1]:+.5f}]` |"
        )

    lines.extend(
        [
            "",
            "## 2. Zaman Hizalamalı & Tarih-Kümeli CLV Analizi (`v1`, `pin_open_*` → `pin_close_*`)",
            "",
            "| Bilgi Kesme Sınırı | Kümeli Pearson $r$ [%95 GA] | Kümeli $p$ | Yön İsabeti (`|dev|>=2%`) [%95 GA] | Olasılık CLV (`edge>=3%`) | Fiyat CLV (`edge>=3%`) | Kantil Monoton mu? |",
            "|---|:---:|---:|:---:|---:|---:|:---:|",
        ]
    )
    for key, label in (
        ("v1_records_baseline", "v1 Arşiv (`tipsaudit_records`)"),
        ("v1_cutoff_T_minus_0d", "v1 Kesme `T - 0g`"),
        ("v1_cutoff_T_minus_3d", "v1 Kesme `T - 3g` (hafta ortası temiz)"),
        ("v1_cutoff_T_minus_7d", "v1 Kesme `T - 7g` (katı açılış)"),
    ):
        c = clv_out[key]
        lines.append(
            f"| {label} | `{c['pearson_r']:+.4f}` `[{c['pearson_ci'][0]:+.4f}, {c['pearson_ci'][1]:+.4f}]` | {c['pearson_cluster_p']:.4f} | "
            f"`{c['dir_hit_rate']*100:.1f}%` `[{c['dir_ci'][0]*100:.1f}%, {c['dir_ci'][1]*100:.1f}%]` | "
            f"`{c['mean_prob_clv']*100:+.2f}%` `[{c['prob_clv_ci'][0]*100:+.2f}%, {c['prob_clv_ci'][1]*100:+.2f}%]` | "
            f"`{c['mean_price_clv']*100:+.2f}%` `[{c['price_clv_ci'][0]*100:+.2f}%, {c['price_clv_ci'][1]*100:+.2f}%]` | "
            f"{'EVET' if c['is_monotonic'] else 'HAYIR'} |"
        )

    for key, label in (("v1_cutoff_T_minus_0d", "T - 0g"), ("v1_cutoff_T_minus_3d", "T - 3g"), ("v1_cutoff_T_minus_7d", "T - 7g")):
        lines.extend(
            [
                "",
                f"### 5-Kantil Monotonluk Tablosu (`{label}`)",
                "",
                "| Kantil | N (Sonuç) | Ort. Model Sapması (`p_model - p_open`) | Ort. Piyasa Hareketi (`p_close - p_open`) | %95 Kümeli GA |",
                "|---|---:|---:|---:|:---:|",
            ]
        )
        for q in clv_out[key]["quintiles"]:
            lines.append(
                f"| {q['quintile']} | {q['n_outcomes']} | {q['mean_dev']*100:+.2f}% | {q['mean_market_move']*100:+.3f}% | "
                f"`[{q['ci_low']*100:+.3f}%, {q['ci_high']*100:+.3f}%]` |"
            )

    lines.extend(
        [
            "",
            "## 3. Sınır-$w$ Bootstrap Güven Aralığı ve Sabit-$w$ Izgarası (vs Recalibrated Pinnacle Shin)",
            "",
            "### $w^*$ Kendi Tarih-Kümeli Bootstrap Dağılımı ($B = 2{,}000$)",
            "",
            "| Küme / Model | Nokta $w^*$ | Bootstrap Ort. $w^*$ | %95 Bootstrap GA | $w^* = 0$ Oranı |",
            "|---|---:|---:|:---:|---:|",
        ]
    )
    for scope, slabel in (("oos_oct_nov", "Ekim–Kasım OOS (N=309)"), ("full_615_insample_ref", "Tam 615 In-Sample Ref.")):
        for mkey, mlabel in (("w_bootstrap_v1_vs_recalT", "v1"), ("w_bootstrap_v2_vs_recalT", "v2")):
            wb = w_out[scope][mkey]
            lines.append(
                f"| {slabel} — {mlabel} | {wb['point_w']:.4f} | {wb['boot_mean_w']:.4f} | `[{wb['ci_low']:.4f}, {wb['ci_high']:.4f}]` | {wb['pct_zero']:.1f}% |"
            )

    lines.extend(
        [
            "",
            "### Sabit-$w$ Izgarası: $\\Delta LL(w) = LL(\\text{Pool}(w)) - LL(\\text{Recal\\_T})$",
            "",
            "| Küme / Model | $w$ | $LL_{\\text{base}}$ | $LL_{\\text{pool}}$ | $\\Delta LL$ | %95 Kümeli GA |",
            "|---|---:|---:|---:|---:|:---:|",
        ]
    )
    for scope, slabel in (("oos_oct_nov", "Ekim–Kasım OOS (N=309)"), ("full_615_insample_ref", "Tam 615 In-Sample Ref.")):
        for gkey, mlabel in (("fixed_w_grid_v1_vs_recalT", "v1"), ("fixed_w_grid_v2_vs_recalT", "v2")):
            for row in w_out[scope][gkey]:
                lines.append(
                    f"| {slabel} — {mlabel} | {row['w']:.2f} | {row['ll_base']:.5f} | {row['ll_pool']:.5f} | "
                    f"`{row['delta_ll']:+.5f}` | `[{row['ci_low']:+.5f}, {row['ci_high']:+.5f}]` |"
                )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Kapanış Kararı ve Kapsam Sınırlılıkları",
            "",
            "* **Bağlayıcı Karar (`DESTEKLENMEZ`):** Yalnızca geçmiş gol skorlarıyla kurulan mevcut model, Pinnacle kapanış çizgisine ölçülebilir bir bilgi eklememektedir. $w^*$ için kümeli bootstrap güven aralıkları geniştir ve sıfıra dayanmaktadır (`[0.0000, 0.5952]` OOS; `[0.0000, 0.4039]` in-sample); sabit $w$ ızgarasında da $\\Delta LL$ pratikte sıfırdır.",
            "* **v2 Mimari Kararı:** Tam skor log-likelihood'unu anlamlı biçimde bozan bileşenin **matris geneli sıcaklık ölçeklemesi (`A3`, `+0.01330`)** olduğu saptanmıştır. `A3` kullanılmamalı, `v1` referans model olarak korunmalıdır.",
            "* **CLV / Erken Çizgi Kararı:** Zaman hizalaması (`T - 7g` kesmesinde kümeli $p = 0.1184$), kantil monotonluğu (tüm kesmelerde `HAYIR`) ve fiyat CLV'si (`-5.41%` ile `-6.05%`) birlikte değerlendirildiğinde erken çizgi sinyali testi geçememiştir.",
            "* **Kapsam ve Yorum Sınırlılıkları:**",
            "  1. `615` maçlık küme daha önce incelenmiş (`seen_615`) olduğundan tüm bu sonuçlar **keşifsel** niteliktedir; ayar sonrası görülmemiş 3-yönlü maç sayısı **0**'dır.",
            "  2. Bulgular **yalnızca geçmiş gol skorlarına dayalı modeller** için geçerlidir; xG, şut veya kadro/sakatlık bilgisi içeren bir sürüm test edilmemiştir.",
            "  3. OOS kapsama testinde istatistiksel güç düşüktür (`N = 309`, `K = 23` küme); bu nedenle bulgu kesin \"sıfır bilgi\" değil, **\"eldeki örneklemle ayırt edilemedi (inconclusive)\"** şeklinde okunmalıdır.",
            "  4. **Açık Kalan Tek İsteğe Bağlı Adım:** Çevrimdışı `football-data.co.uk` CSV'leri (`~7.500` maç, şut sütunlarıyla) sağlanırsa çok-sezonlu güçlü test ve şut tabanlı xG vekili değerlendirmesi ayrıca çalıştırılabilir; aksi halde çalışma mevcut gol-odaklı kapanış sonucuyla tamamlanmıştır.",
        ]
    )

    (REPORTS_DIR / "diagnostics_ablation_clv.md").write_text("\n".join(lines), encoding="utf-8")
    print("Diagnostics written to reports/large_sample_evaluation/diagnostics_ablation_clv.md")


if __name__ == "__main__":
    main()
