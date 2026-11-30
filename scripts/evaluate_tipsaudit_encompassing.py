"""Phase 1 Large-Sample / TipsAudit (615-match 3-way) Encompassing, Calibration & CLV Evaluation.

Pre-registered in PRE_REGISTRATION_ADDENDUM_LARGE_SAMPLE.md (Revizyon 2, 2026-11-30).
Data source: tipsaudit/track-record-public (CC BY 4.0).

Computes:
1. Zero-leakage v1 and v2 1X2 probabilities and exact-score log-likelihoods (score_log_loss).
2. Market Shin de-vig (plus Power & Proportional sensitivity) and market-only recalibration
   controls (temperature scaling & multiclass logistic recalibration).
3. Expanding monthly walk-forward OOS encompassing test (>= 2026-10-01; refit strictly < month)
   plus full-sample in-sample diagnostic w* to expose optimism.
4. Secondary metrics: 1X2 Log-Loss, Brier, Ranked Probability Score (RPS), exact-score LL,
   multiclass logistic calibration slope (ideal=1.0), Top-1 & classwise ECE.
5. Paired date-clustered bootstrap (B=10,000, seed=42) for Pool vs Market Recal, Model vs Shin,
   and paired v2 vs v1 (Log-Loss, RPS, Score LL).
6. True Opening -> Closing CLV analysis (pin_open_* -> pin_close_*).
"""

from __future__ import annotations

import ast
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy.optimize as opt
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from audit_tipsaudit_gates import resolve_team_name
from dynamic_team_ratings import team_key
from evaluate_goal_model import load_matches, temperature_scale
from evaluate_pinnacle_v2 import _compute_ece_and_classwise, select_v2_params_for_league
from evaluate_pinnacle_walk_forward import (
    LEAGUES_FILES,
    TIPSAUDIT_CSV,
    power_devig,
    prop_devig,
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
from train_goal_model import GOAL_LIMIT, RunningLeague, calibrated_score_probabilities, outcome_index

REPORTS_DIR = ROOT / "reports" / "large_sample_evaluation"
PIN_EVAL_DIR = ROOT / "reports" / "pinnacle_evaluation"


# ---------------------------------------------------------------------------
# Pure statistical & calibration helpers (imported by unit tests)
# ---------------------------------------------------------------------------


def _clip_probs(probs: np.ndarray) -> np.ndarray:
    p = np.asarray(probs, dtype=float)
    p = np.clip(p, 1e-12, 1.0)
    if p.ndim == 1:
        return p / np.sum(p)
    return p / np.sum(p, axis=1, keepdims=True)


def _softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - np.max(logits, axis=-1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=-1, keepdims=True)


def ranked_probability_score(probs: np.ndarray | list[float], actual_idx: int) -> float:
    """Compute 1X2 Ranked Probability Score: 0.5 * sum_{k=0..1} (CDF_p[k] - CDF_y[k])^2."""
    p = _clip_probs(np.asarray(probs, dtype=float))
    y = np.zeros(3, dtype=float)
    y[actual_idx] = 1.0
    cdf_p = np.cumsum(p)[:2]
    cdf_y = np.cumsum(y)[:2]
    return float(0.5 * np.sum((cdf_p - cdf_y) ** 2))


def multiclass_log_loss(probs: np.ndarray, actuals: np.ndarray) -> float:
    p = _clip_probs(probs)
    idx = np.asarray(actuals, dtype=int)
    return float(-np.mean(np.log(np.maximum(p[np.arange(len(idx)), idx], 1e-12))))


def apply_temperature_recalibration(probs: np.ndarray, temperature: float) -> np.ndarray:
    p = _clip_probs(probs)
    scaled = np.power(p, 1.0 / float(temperature))
    return scaled / np.sum(scaled, axis=-1, keepdims=True)


def fit_temperature_recalibration(probs: np.ndarray, actuals: np.ndarray) -> float:
    p = _clip_probs(probs)
    y = np.asarray(actuals, dtype=int)

    def obj(t: float) -> float:
        return multiclass_log_loss(apply_temperature_recalibration(p, t), y)

    res = opt.minimize_scalar(obj, bounds=(0.5, 2.0), method="bounded")
    return float(res.x)


def apply_logistic_recalibration(probs: np.ndarray, a: float, b0: float, b1: float) -> np.ndarray:
    log_p = np.log(_clip_probs(probs))
    bias = np.array([b0, b1, 0.0], dtype=float)
    logits = float(a) * log_p + bias
    return _softmax(logits)


def fit_logistic_recalibration(probs: np.ndarray, actuals: np.ndarray) -> tuple[float, float, float]:
    log_p = np.log(_clip_probs(probs))
    y = np.asarray(actuals, dtype=int)
    rows = np.arange(len(y))

    def obj(params: np.ndarray) -> float:
        a, b0, b1 = params
        logits = a * log_p + np.array([b0, b1, 0.0], dtype=float)
        sm = _softmax(logits)
        return float(-np.mean(np.log(np.maximum(sm[rows, y], 1e-12))))

    res = opt.minimize(
        obj,
        x0=np.array([1.0, 0.0, 0.0], dtype=float),
        method="L-BFGS-B",
        bounds=[(0.25, 4.0), (-2.0, 2.0), (-2.0, 2.0)],
    )
    return float(res.x[0]), float(res.x[1]), float(res.x[2])


def fit_calibration_slope(probs: np.ndarray, actuals: np.ndarray) -> float:
    """Fit scalar logistic calibration slope beta in softmax(beta * log(p)); ideal = 1.0."""
    return fit_temperature_recalibration(probs, actuals) ** -1.0


def geometric_pool(p_base: np.ndarray, p_model: np.ndarray, w: float) -> np.ndarray:
    pb = _clip_probs(p_base)
    pm = _clip_probs(p_model)
    w_clamped = float(np.clip(w, 0.0, 1.0))
    pooled = np.power(pb, 1.0 - w_clamped) * np.power(pm, w_clamped)
    return pooled / np.sum(pooled, axis=-1, keepdims=True)


def fit_encompassing_weight(p_base: np.ndarray, p_model: np.ndarray, actuals: np.ndarray) -> float:
    pb = _clip_probs(p_base)
    pm = _clip_probs(p_model)
    y = np.asarray(actuals, dtype=int)

    def obj(w: float) -> float:
        return multiclass_log_loss(geometric_pool(pb, pm, w), y)

    res = opt.minimize_scalar(obj, bounds=(0.0, 1.0), method="bounded")
    w_opt = float(res.x)
    # Check boundary 0.0 and 1.0 explicitly in case optimum sits on boundary
    candidates = [(obj(0.0), 0.0), (obj(1.0), 1.0), (float(res.fun), w_opt)]
    return float(min(candidates, key=lambda x: x[0])[1])


def paired_cluster_bootstrap(
    diffs: np.ndarray,
    clusters: np.ndarray | list[str],
    n_boot: int = 10000,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Date-clustered paired bootstrap for mean difference and 95% CI."""
    d = np.asarray(diffs, dtype=float)
    cl = np.asarray(clusters)
    unique_clusters = np.unique(cl)
    k = len(unique_clusters)
    cluster_sums = np.array([d[cl == c].sum() for c in unique_clusters], dtype=float)
    cluster_counts = np.array([int(np.sum(cl == c)) for c in unique_clusters], dtype=int)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_boot, k))
    boot_means = cluster_sums[idx].sum(axis=1) / cluster_counts[idx].sum(axis=1)
    ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])
    return float(np.mean(d)), float(ci_low), float(ci_high)


def compute_clv_metrics(
    p_model: np.ndarray,
    p_open: np.ndarray,
    p_close: np.ndarray,
    o_open: np.ndarray,
    edge_thresh: float = 0.03,
    dir_thresh: float = 0.02,
) -> dict[str, Any]:
    """Measure whether model vs opening probability deviations predict opening -> closing line movement."""
    pm = np.asarray(p_model, dtype=float).ravel()
    po = np.asarray(p_open, dtype=float).ravel()
    pc = np.asarray(p_close, dtype=float).ravel()
    oo = np.asarray(o_open, dtype=float).ravel()

    model_dev = pm - po
    market_move = pc - po

    r_pearson, p_pearson = pearsonr(model_dev, market_move)
    r_spearman, p_spearman = spearmanr(model_dev, market_move)

    dir_mask = np.abs(model_dev) >= dir_thresh
    nonzero_move = market_move != 0.0
    valid_dir = dir_mask & nonzero_move
    dir_hits = int(np.sum(np.sign(model_dev[valid_dir]) == np.sign(market_move[valid_dir])))
    dir_n = int(np.sum(valid_dir))
    dir_rate = float(dir_hits / dir_n) if dir_n > 0 else None

    pos_mask = model_dev >= edge_thresh
    pos_n = int(np.sum(pos_mask))
    mean_prob_clv = float(np.mean(market_move[pos_mask])) if pos_n > 0 else None
    mean_price_clv = float(np.mean(pc[pos_mask] * oo[pos_mask] - 1.0)) if pos_n > 0 else None

    return {
        "n_outcomes": int(len(pm)),
        "pearson_r": round(float(r_pearson), 5),
        "pearson_p": round(float(p_pearson), 6),
        "spearman_r": round(float(r_spearman), 5),
        "spearman_p": round(float(p_spearman), 6),
        "dir_thresh": dir_thresh,
        "dir_n": dir_n,
        "dir_hits": dir_hits,
        "dir_hit_rate": round(dir_rate, 4) if dir_rate is not None else None,
        "edge_thresh": edge_thresh,
        "pos_edge_n": pos_n,
        "mean_prob_clv_pos_edge": round(mean_prob_clv, 5) if mean_prob_clv is not None else None,
        "mean_price_clv_pos_edge": round(mean_price_clv, 5) if mean_price_clv is not None else None,
    }


def bootstrap_encompassing_weight(
    p_base: np.ndarray,
    p_model: np.ndarray,
    actuals: np.ndarray,
    clusters: np.ndarray | list[str],
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Nested date-clustered bootstrap 95% CI for the encompassing weight w* itself."""
    pb = _clip_probs(p_base)
    pm = _clip_probs(p_model)
    y = np.asarray(actuals, dtype=int)
    cl = np.asarray(clusters)
    unique_clusters = np.unique(cl)
    k = len(unique_clusters)
    cluster_idx = [np.where(cl == c)[0] for c in unique_clusters]

    log_pb = np.log(pb)
    log_pm = np.log(pm)

    def _fit_fast(idx: np.ndarray) -> float:
        lpb = log_pb[idx]
        lpm = log_pm[idx]
        yy = y[idx]
        rows = np.arange(len(yy))

        def obj(w: float) -> float:
            logits = (1.0 - w) * lpb + w * lpm
            sm = _softmax(logits)
            return float(-np.mean(np.log(np.maximum(sm[rows, yy], 1e-12))))

        res = opt.minimize_scalar(obj, bounds=(0.0, 1.0), method="bounded")
        cands = [(obj(0.0), 0.0), (obj(1.0), 1.0), (float(res.fun), float(res.x))]
        return float(min(cands, key=lambda t: t[0])[1])

    all_idx = np.arange(len(y))
    point_w = _fit_fast(all_idx)
    rng = np.random.default_rng(seed)
    boot_ws = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        chosen = rng.integers(0, k, size=k)
        b_idx = np.concatenate([cluster_idx[i] for i in chosen])
        boot_ws[b] = _fit_fast(b_idx)

    ci_low, ci_high = np.percentile(boot_ws, [2.5, 97.5])
    return {
        "n": int(len(y)),
        "k_clusters": int(k),
        "n_boot": int(n_boot),
        "point_w": round(point_w, 4),
        "boot_mean_w": round(float(np.mean(boot_ws)), 4),
        "boot_median_w": round(float(np.median(boot_ws)), 4),
        "ci_low": round(float(ci_low), 4),
        "ci_high": round(float(ci_high), 4),
        "pct_zero": round(float(np.mean(boot_ws <= 1e-4) * 100.0), 2),
    }


def fixed_w_grid_encompassing(
    p_base: np.ndarray,
    p_model: np.ndarray,
    actuals: np.ndarray,
    clusters: np.ndarray | list[str],
    w_grid: tuple[float, ...] = (0.05, 0.10, 0.20),
    n_boot: int = 10000,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Evaluate Delta LL = LL(pool(w)) - LL(base) over a fixed grid of w with clustered 95% CIs."""
    pb = _clip_probs(p_base)
    pm = _clip_probs(p_model)
    y = np.asarray(actuals, dtype=int)
    rows = np.arange(len(y))
    ll_base = -np.log(np.maximum(pb[rows, y], 1e-12))

    out: list[dict[str, Any]] = []
    for w in w_grid:
        pooled = geometric_pool(pb, pm, float(w))
        ll_pool = -np.log(np.maximum(pooled[rows, y], 1e-12))
        mean_d, lo, hi = paired_cluster_bootstrap(ll_pool - ll_base, clusters, n_boot=n_boot, seed=seed)
        out.append(
            {
                "w": float(w),
                "ll_base": round(float(np.mean(ll_base)), 5),
                "ll_pool": round(float(np.mean(ll_pool)), 5),
                "delta_ll": round(mean_d, 5),
                "ci_low": round(lo, 5),
                "ci_high": round(hi, 5),
            }
        )
    return out


def compute_clustered_clv_analysis(
    p_model: np.ndarray,
    p_open: np.ndarray,
    p_close: np.ndarray,
    o_open: np.ndarray,
    clusters: np.ndarray | list[str],
    edge_thresh: float = 0.03,
    dir_thresh: float = 0.02,
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    """Date-clustered CLV inference (keeping 3 match outcomes together) + 5-quintile monotonicity."""
    pm = np.asarray(p_model, dtype=float)
    po = np.asarray(p_open, dtype=float)
    pc = np.asarray(p_close, dtype=float)
    oo = np.asarray(o_open, dtype=float)
    cl = np.asarray(clusters)
    if pm.ndim != 2 or pm.shape[1] != 3:
        raise ValueError("Expected (N, 3) probability arrays for clustered CLV analysis")

    dev = pm - po
    move = pc - po
    price_clv_mat = pc * oo - 1.0

    # Point estimates
    dev_flat = dev.ravel()
    move_flat = move.ravel()
    r_point = float(pearsonr(dev_flat, move_flat)[0])

    dir_mask = (np.abs(dev) >= dir_thresh) & (move != 0.0)
    dir_hits_point = (np.sign(dev) == np.sign(move)) & dir_mask
    dir_rate_point = float(dir_hits_point.sum() / dir_mask.sum()) if dir_mask.sum() > 0 else None

    pos_mask = dev >= edge_thresh
    prob_clv_point = float(move[pos_mask].mean()) if pos_mask.sum() > 0 else None
    price_clv_point = float(price_clv_mat[pos_mask].mean()) if pos_mask.sum() > 0 else None

    # Date-clustered bootstrap (resampling whole date clusters -> preserves intra-match & intra-day corr)
    unique_clusters = np.unique(cl)
    k = len(unique_clusters)
    cluster_idx = [np.where(cl == c)[0] for c in unique_clusters]
    rng = np.random.default_rng(seed)

    boot_r = np.empty(n_boot, dtype=float)
    boot_dir = []
    boot_prob_clv = []
    boot_price_clv = []

    for b in range(n_boot):
        chosen = rng.integers(0, k, size=k)
        b_idx = np.concatenate([cluster_idx[i] for i in chosen])
        d_b = dev[b_idx].ravel()
        m_b = move[b_idx].ravel()
        sd_d = np.std(d_b)
        sd_m = np.std(m_b)
        boot_r[b] = float(np.mean((d_b - d_b.mean()) * (m_b - m_b.mean())) / (sd_d * sd_m)) if sd_d > 0 and sd_m > 0 else 0.0

        dm_b = dir_mask[b_idx]
        if dm_b.sum() > 0:
            boot_dir.append(float(dir_hits_point[b_idx][dm_b].mean()))
        pm_b = pos_mask[b_idx]
        if pm_b.sum() > 0:
            boot_prob_clv.append(float(move[b_idx][pm_b].mean()))
            boot_price_clv.append(float(price_clv_mat[b_idx][pm_b].mean()))

    r_lo, r_hi = np.percentile(boot_r, [2.5, 97.5])
    p_boot_r = float(min(1.0, 2.0 * min(np.mean(boot_r <= 0.0), np.mean(boot_r >= 0.0))))

    dir_ci = np.percentile(boot_dir, [2.5, 97.5]).tolist() if boot_dir else [None, None]
    prob_ci = np.percentile(boot_prob_clv, [2.5, 97.5]).tolist() if boot_prob_clv else [None, None]
    price_ci = np.percentile(boot_price_clv, [2.5, 97.5]).tolist() if boot_price_clv else [None, None]

    # 5-Quintile monotonicity check across the 3N outcomes (with date-clustered CIs per quintile)
    ranks = np.argsort(np.argsort(dev_flat))
    q_labels = (ranks * 5) // len(dev_flat)  # 0..4 equal-count bins
    q_labels_mat = q_labels.reshape(dev.shape)

    quintiles: list[dict[str, Any]] = []
    for q in range(5):
        mask_q = q_labels_mat == q
        mean_dev_q = float(dev[mask_q].mean())
        mean_move_q = float(move[mask_q].mean())

        # Per-cluster sum & count for outcomes falling in quintile q
        c_sums = np.array([move[idx][mask_q[idx]].sum() for idx in cluster_idx], dtype=float)
        c_cnts = np.array([int(mask_q[idx].sum()) for idx in cluster_idx], dtype=int)
        rng_q = np.random.default_rng(seed + 100 + q)
        b_idx_q = rng_q.integers(0, k, size=(n_boot, k))
        tot_cnt = c_cnts[b_idx_q].sum(axis=1)
        valid_b = tot_cnt > 0
        q_boots = c_sums[b_idx_q[valid_b]].sum(axis=1) / tot_cnt[valid_b]
        q_lo, q_hi = np.percentile(q_boots, [2.5, 97.5])
        quintiles.append(
            {
                "quintile": f"Q{q + 1}",
                "n_outcomes": int(mask_q.sum()),
                "mean_dev": round(mean_dev_q, 5),
                "mean_market_move": round(mean_move_q, 5),
                "ci_low": round(float(q_lo), 5),
                "ci_high": round(float(q_hi), 5),
            }
        )

    q_moves = [q["mean_market_move"] for q in quintiles]
    is_monotonic = all(q_moves[i] < q_moves[i + 1] for i in range(4))

    return {
        "n_matches": int(len(pm)),
        "k_clusters": int(k),
        "pearson_r": round(r_point, 5),
        "pearson_ci": [round(float(r_lo), 5), round(float(r_hi), 5)],
        "pearson_cluster_p": round(p_boot_r, 4),
        "dir_n": int(dir_mask.sum()),
        "dir_hit_rate": round(dir_rate_point, 4) if dir_rate_point is not None else None,
        "dir_ci": [round(float(dir_ci[0]), 4), round(float(dir_ci[1]), 4)] if dir_ci[0] is not None else None,
        "pos_edge_n": int(pos_mask.sum()),
        "mean_prob_clv": round(prob_clv_point, 5) if prob_clv_point is not None else None,
        "prob_clv_ci": [round(float(prob_ci[0]), 5), round(float(prob_ci[1]), 5)] if prob_ci[0] is not None else None,
        "mean_price_clv": round(price_clv_point, 5) if price_clv_point is not None else None,
        "price_clv_ci": [round(float(price_ci[0]), 5), round(float(price_ci[1]), 5)] if price_ci[0] is not None else None,
        "quintiles": quintiles,
        "is_monotonic": bool(is_monotonic),
    }


# ---------------------------------------------------------------------------
# Model replay helpers
# ---------------------------------------------------------------------------


def _build_local_lookup(matches: list[dict]) -> tuple[dict[str, str], dict[str, set[str]], dict[tuple[str, str], list[dict]]]:
    exact: dict[str, str] = {}
    key_to_ids: dict[str, set[str]] = {}
    by_pair: dict[tuple[str, str], list[dict]] = {}
    for m in matches:
        for side in ("home", "away"):
            tid = m[side]
            nm = m.get(f"{side}_name") or tid
            for cand in {tid, nm}:
                exact[cand] = tid
                key_to_ids.setdefault(team_key(cand), set()).add(tid)
        if m["season"] == "2026-27":
            by_pair.setdefault((m["home"], m["away"]), []).append(m)
    return exact, key_to_ids, by_pair


def _resolve_id(exact: dict[str, str], key_to_ids: dict[str, set[str]], raw_name: str) -> str:
    cand = resolve_team_name(raw_name)
    for nm in (cand, raw_name):
        if nm in exact:
            return exact[nm]
    for nm in (cand, raw_name):
        ids = key_to_ids.get(team_key(nm), set())
        if len(ids) == 1:
            return next(iter(ids))
    raise KeyError(f"Unable to resolve team '{raw_name}'")


def _compute_v1_and_v2_predictions(tips_valid: pd.DataFrame) -> pd.DataFrame:
    """Compute strictly zero-leakage v1 and v2 1X2 probs and exact-score log-losses."""
    league_data: dict[str, dict[str, Any]] = {}
    for lg, slug in LEAGUES_FILES.items():
        matches, _ = load_matches(lg)
        exact, key_to_ids, by_pair = _build_local_lookup(matches)
        cfg_v1 = json.loads((ROOT / "reports" / "joint_goal_model" / f"{slug}_model.json").read_text(encoding="utf-8"))
        pred_v1_df = pd.read_csv(ROOT / "reports" / "joint_goal_model" / f"{slug}_predictions.csv")
        pred_v1_df = pred_v1_df[pred_v1_df["season"] == "2026-27"]
        v1_locked_map = {
            (str(r["date"]), str(r["home"]), str(r["away"])): r for _, r in pred_v1_df.iterrows()
        }

        print(f"[{lg}] Selecting v2 parameters strictly on 2025-26...", flush=True)
        cfg_v2 = select_v2_params_for_league(matches, "2025-26")
        print(f"[{lg}] v2 selected: {cfg_v2}", flush=True)

        # Precompute daily RunningLeague (v1) and OpponentAdjustedRunningLeague (v2) snapshots
        by_day = defaultdict(list)
        for m in matches:
            by_day[m["match_date"]].append(m)

        base_cfg_v1 = cfg_v1["baseline_settings"]
        rl_v1 = RunningLeague(base_cfg_v1["prior_goals"], base_cfg_v1["half_life_days"])
        rl_v2 = OpponentAdjustedRunningLeague(cfg_v2["base_prior"], cfg_v2["base_half_life"])

        # Pre-fit monthly JointGoalModel objects for 2026-27
        month_first_date: dict[str, date] = {}
        for m in matches:
            if m["season"] == "2026-27":
                mk = m["date"][:7]
                if mk not in month_first_date or m["match_date"] < month_first_date[mk]:
                    month_first_date[mk] = m["match_date"]

        jm_v1_cache: dict[str, JointGoalModel] = {}
        jm_v2_cache: dict[str, JointGoalModel] = {}
        sel_v1 = cfg_v1["selected"]

        # Map target tips rows to local fixtures first
        league_data[lg] = {
            "matches": matches,
            "by_day": by_day,
            "exact": exact,
            "key_to_ids": key_to_ids,
            "by_pair": by_pair,
            "cfg_v1": cfg_v1,
            "cfg_v2": cfg_v2,
            "v1_locked_map": v1_locked_map,
            "rl_v1": rl_v1,
            "rl_v2": rl_v2,
            "month_first_date": month_first_date,
            "jm_v1_cache": jm_v1_cache,
            "jm_v2_cache": jm_v2_cache,
            "sel_v1": sel_v1,
        }

    # Resolve all tips rows and group by (league, local_date) so daily models advance monotonically
    resolved_rows: list[dict[str, Any]] = []
    for _, r in tips_valid.iterrows():
        lg = r["league"]
        ld = league_data[lg]
        h_raw, a_raw = str(r["home"]), str(r["away"])
        pin_ch, pin_cx, pin_ca = float(r["pin_close_home"]), float(r["pin_close_draw"]), float(r["pin_close_away"])
        pin_oh, pin_ox, pin_oa = float(r["pin_open_home"]), float(r["pin_open_draw"]), float(r["pin_open_away"])
        raw_res = str(r["result"]).strip()
        if r.get("teams_reversed_after_logging") == 1:
            h_raw, a_raw = a_raw, h_raw
            pin_ch, pin_ca = pin_ca, pin_ch
            pin_oh, pin_oa = pin_oa, pin_oh
            raw_res = "2" if raw_res == "1" else "1" if raw_res == "2" else raw_res

        hid = _resolve_id(ld["exact"], ld["key_to_ids"], h_raw)
        aid = _resolve_id(ld["exact"], ld["key_to_ids"], a_raw)
        m_date = date.fromisoformat(str(r["kickoff_utc"])[:10])

        hit = None
        for cand in ld["by_pair"].get((hid, aid), []):
            c_date = date.fromisoformat(cand["date"])
            act_code = "1" if cand["goals_home"] > cand["goals_away"] else "X" if cand["goals_home"] == cand["goals_away"] else "2"
            if abs((c_date - m_date).days) <= 2 and act_code == raw_res:
                hit = cand
                break
        if hit is None:
            raise ValueError(f"Unmatched fixture in evaluator: {lg} {m_date} {h_raw} vs {a_raw}")

        resolved_rows.append(
            {
                "id": int(r["id"]),
                "kickoff_date": str(m_date),
                "local_date": hit["date"],
                "local_match_date": hit["match_date"],
                "league": lg,
                "home_id": hid,
                "away_id": aid,
                "home_name": h_raw,
                "away_name": a_raw,
                "goals_home": int(hit["goals_home"]),
                "goals_away": int(hit["goals_away"]),
                "actual_idx": {"1": 0, "X": 1, "2": 2}[raw_res],
                "pin_close": (pin_ch, pin_cx, pin_ca),
                "pin_open": (pin_oh, pin_ox, pin_oa),
            }
        )

    # Advance each league chronologically day by day and score predictions
    out_records: list[dict[str, Any]] = []
    by_lg_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in resolved_rows:
        by_lg_rows[row["league"]].append(row)

    for lg, lg_rows in by_lg_rows.items():
        ld = league_data[lg]
        sorted_days = sorted(ld["by_day"].keys())
        day_ptr = 0
        rl_v1: RunningLeague = ld["rl_v1"]
        rl_v2: OpponentAdjustedRunningLeague = ld["rl_v2"]
        cfg_v1 = ld["cfg_v1"]
        cfg_v2 = ld["cfg_v2"]
        sel_v1 = ld["sel_v1"]
        base_cfg_v1 = cfg_v1["baseline_settings"]

        for row in sorted(lg_rows, key=lambda x: (x["local_match_date"], x["id"])):
            target_day = row["local_match_date"]
            while day_ptr < len(sorted_days) and sorted_days[day_ptr] < target_day:
                for hm in ld["by_day"][sorted_days[day_ptr]]:
                    rl_v1.update(hm)
                    rl_v2.update(hm)
                day_ptr += 1

            gh, ga = row["goals_home"], row["goals_away"]
            act_idx = row["actual_idx"]
            dummy = {"home": row["home_id"], "away": row["away_id"], "season": "2026-27", "match_date": target_day}

            # --- v1 prediction (prefer locked CSV if present, else replay) ---
            locked = ld["v1_locked_map"].get((row["local_date"], row["home_id"], row["away_id"]))
            if locked is not None:
                raw_p = locked["probabilities"]
                p_v1 = np.asarray(ast.literal_eval(raw_p) if isinstance(raw_p, str) else raw_p, dtype=float)
                p_v1 = p_v1 / np.sum(p_v1)
                score_ll_v1 = float(locked["score_log_loss"])
            else:
                _, _, rh1, ra1 = rl_v1.predict(dummy)
                base_out1, base_scores1 = calibrated_score_probabilities(rh1, ra1, base_cfg_v1["temperature"])
                base_p1 = np.asarray(base_out1, dtype=float)
                base_cell1 = next((p for h, a, p in base_scores1 if h == gh and a == ga), 0.0)
                w1 = float(sel_v1["blend"])
                if w1 == 0.0:
                    p_v1 = base_p1 / np.sum(base_p1)
                    score_ll_v1 = -math.log(max(base_cell1, 1e-12))
                else:
                    mk = row["local_date"][:7]
                    if mk not in ld["jm_v1_cache"]:
                        cutoff = min(ld["month_first_date"].get(mk, target_day), target_day)
                        hist = [m for m in ld["matches"] if m["match_date"] < cutoff]
                        ld["jm_v1_cache"][mk] = JointGoalModel(sel_v1["half_life_days"], sel_v1["team_precision"]).fit(hist, cutoff)
                    jm1 = ld["jm_v1_cache"][mk]
                    fc1 = jm1.forecast(row["home_id"], row["away_id"], target_day, bool(sel_v1.get("uncertainty", False)))
                    mat1 = fc1["matrix"]
                    h_idx, a_idx = np.indices(mat1.shape)
                    out1 = np.array([mat1[h_idx > a_idx].sum(), mat1[h_idx == a_idx].sum(), mat1[h_idx < a_idx].sum()])
                    cal1 = np.asarray(temperature_scale(out1.tolist(), sel_v1["temperature"]), dtype=float)
                    mult1 = cal1 / out1
                    p_v1 = (1.0 - w1) * base_p1 + w1 * cal1
                    p_v1 = p_v1 / np.sum(p_v1)
                    j_cell = float(mat1[gh, ga]) if gh < mat1.shape[0] and ga < mat1.shape[1] else 0.0
                    actual_cell = (1.0 - w1) * base_cell1 + w1 * j_cell * float(mult1[act_idx])
                    score_ll_v1 = -math.log(max(actual_cell, 1e-12))

            # --- v2 prediction ---
            _, _, rh2, ra2 = rl_v2.predict(dummy)
            base_mat2 = score_matrix_dixon_coles(rh2, ra2, rho=cfg_v2["rho"])
            if cfg_v2["blend"] == 0.0:
                blended_mat2 = base_mat2
            else:
                mk = row["local_date"][:7]
                if mk not in ld["jm_v2_cache"]:
                    cutoff = min(ld["month_first_date"].get(mk, target_day), target_day)
                    hist = [m for m in ld["matches"] if m["match_date"] < cutoff]
                    ld["jm_v2_cache"][mk] = JointGoalModel(cfg_v2["joint_half_life"], cfg_v2["joint_precision"]).fit(hist, cutoff)
                jm2 = ld["jm_v2_cache"][mk]
                joint_mat2 = joint_forecast_matrix(jm2, row["home_id"], row["away_id"], target_day, rho=cfg_v2["rho"], uncertainty=False)
                blended_mat2 = blend_score_matrices(base_mat2, joint_mat2, cfg_v2["blend"])
            cal_mat2 = matrix_temperature_scale(blended_mat2, cfg_v2["temperature"])
            p_v2 = matrix_outcomes(cal_mat2)
            p_v2 = p_v2 / np.sum(p_v2)
            v2_cell = float(cal_mat2[gh, ga]) if gh < cal_mat2.shape[0] and ga < cal_mat2.shape[1] else 0.0
            score_ll_v2 = -math.log(max(v2_cell, 1e-12))

            # --- Market probabilities ---
            ch, cx, ca = row["pin_close"]
            oh, ox, oa = row["pin_open"]
            p_close_shin, z_close = shin_devig(ch, cx, ca)
            p_close_power = power_devig(ch, cx, ca)
            p_close_prop = prop_devig(ch, cx, ca)
            p_open_shin, z_open = shin_devig(oh, ox, oa)

            y_vec = np.zeros(3, dtype=float)
            y_vec[act_idx] = 1.0

            out_records.append(
                {
                    "id": row["id"],
                    "date": row["kickoff_date"],
                    "cluster": row["kickoff_date"],
                    "month": row["kickoff_date"][:7],
                    "league": lg,
                    "home": row["home_name"],
                    "away": row["away_name"],
                    "goals_home": gh,
                    "goals_away": ga,
                    "actual_idx": act_idx,
                    "p_v1_1": float(p_v1[0]),
                    "p_v1_X": float(p_v1[1]),
                    "p_v1_2": float(p_v1[2]),
                    "p_v2_1": float(p_v2[0]),
                    "p_v2_X": float(p_v2[1]),
                    "p_v2_2": float(p_v2[2]),
                    "p_shin_1": float(p_close_shin[0]),
                    "p_shin_X": float(p_close_shin[1]),
                    "p_shin_2": float(p_close_shin[2]),
                    "p_power_1": float(p_close_power[0]),
                    "p_power_X": float(p_close_power[1]),
                    "p_power_2": float(p_close_power[2]),
                    "p_prop_1": float(p_close_prop[0]),
                    "p_prop_X": float(p_close_prop[1]),
                    "p_prop_2": float(p_close_prop[2]),
                    "p_open_shin_1": float(p_open_shin[0]),
                    "p_open_shin_X": float(p_open_shin[1]),
                    "p_open_shin_2": float(p_open_shin[2]),
                    "pin_open_1": oh,
                    "pin_open_X": ox,
                    "pin_open_2": oa,
                    "pin_close_1": ch,
                    "pin_close_X": cx,
                    "pin_close_2": ca,
                    "ll_v1": float(-math.log(max(float(p_v1[act_idx]), 1e-12))),
                    "ll_v2": float(-math.log(max(float(p_v2[act_idx]), 1e-12))),
                    "ll_shin": float(-math.log(max(float(p_close_shin[act_idx]), 1e-12))),
                    "ll_power": float(-math.log(max(float(p_close_power[act_idx]), 1e-12))),
                    "ll_prop": float(-math.log(max(float(p_close_prop[act_idx]), 1e-12))),
                    "score_ll_v1": score_ll_v1,
                    "score_ll_v2": score_ll_v2,
                    "brier_v1": float(np.sum((p_v1 - y_vec) ** 2)),
                    "brier_v2": float(np.sum((p_v2 - y_vec) ** 2)),
                    "brier_shin": float(np.sum((p_close_shin - y_vec) ** 2)),
                    "rps_v1": ranked_probability_score(p_v1, act_idx),
                    "rps_v2": ranked_probability_score(p_v2, act_idx),
                    "rps_shin": ranked_probability_score(p_close_shin, act_idx),
                }
            )

    df_out = pd.DataFrame(out_records).sort_values(["date", "id"]).reset_index(drop=True)
    return df_out


def _summarize_model_block(df: pd.DataFrame, prefix: str) -> dict[str, Any]:
    probs = df[[f"p_{prefix}_1", f"p_{prefix}_X", f"p_{prefix}_2"]].values
    actuals = df["actual_idx"].values
    top1_ece, cw_ece = _compute_ece_and_classwise(probs, actuals)
    slope = fit_calibration_slope(probs, actuals)
    res = {
        "n": int(len(df)),
        "log_loss": round(float(df[f"ll_{prefix}"].mean()), 5),
        "brier": round(float(df[f"brier_{prefix}"].mean()), 5),
        "rps": round(float(df[f"rps_{prefix}"].mean()), 5),
        "cal_slope": round(float(slope), 4),
        "top1_ece_pct": round(float(top1_ece * 100.0), 2),
        "classwise_ece_pct": round(float(cw_ece * 100.0), 2),
    }
    if f"score_ll_{prefix}" in df.columns:
        res["score_log_loss"] = round(float(df[f"score_ll_{prefix}"].mean()), 5)
    return res


def run_evaluation() -> dict[str, Any]:
    tips = pd.read_csv(TIPSAUDIT_CSV)
    tips_valid = tips[tips["league"].isin(LEAGUES_FILES.keys()) & tips["void_reason"].isnull()].copy()

    df = _compute_v1_and_v2_predictions(tips_valid)
    assert len(df) == 615, f"Expected 615 matched rows, got {len(df)}"

    # Sanity check against v2_report.md (0.98393 and 0.98720)
    ll_v1_all = float(df["ll_v1"].mean())
    ll_v2_all = float(df["ll_v2"].mean())
    ll_shin_all = float(df["ll_shin"].mean())
    print(f"Sanity check (N={len(df)}): v1_LL={ll_v1_all:.5f}, v2_LL={ll_v2_all:.5f}, shin_LL={ll_shin_all:.5f}")
    if abs(ll_v1_all - 0.98393) > 0.005 or abs(ll_v2_all - 0.98720) > 0.005:
        raise RuntimeError(f"Sanity check failed: v1={ll_v1_all:.5f}, v2={ll_v2_all:.5f}")

    # -----------------------------------------------------------------------
    # Expanding monthly walk-forward encompassing (>= 2026-10-01)
    # -----------------------------------------------------------------------
    oos_months = sorted(m for m in df["month"].unique() if m >= "2026-10")
    oos_rows: list[dict[str, Any]] = []
    monthly_params: list[dict[str, Any]] = []

    p_shin_all = df[["p_shin_1", "p_shin_X", "p_shin_2"]].values
    p_v1_all = df[["p_v1_1", "p_v1_X", "p_v1_2"]].values
    p_v2_all = df[["p_v2_1", "p_v2_X", "p_v2_2"]].values
    y_all = df["actual_idx"].values

    for month in oos_months:
        train_mask = (df["month"] < month).values
        test_mask = (df["month"] == month).values

        p_shin_tr, y_tr = p_shin_all[train_mask], y_all[train_mask]
        p_v1_tr, p_v2_tr = p_v1_all[train_mask], p_v2_all[train_mask]

        # Fit market recalibrations strictly on prior months
        t_mkt = fit_temperature_recalibration(p_shin_tr, y_tr)
        a_log, b0_log, b1_log = fit_logistic_recalibration(p_shin_tr, y_tr)

        p_mkt_T_tr = apply_temperature_recalibration(p_shin_tr, t_mkt)
        p_mkt_L_tr = apply_logistic_recalibration(p_shin_tr, a_log, b0_log, b1_log)

        # Fit encompassing weights strictly on prior months
        w_v1_raw = fit_encompassing_weight(p_shin_tr, p_v1_tr, y_tr)
        w_v2_raw = fit_encompassing_weight(p_shin_tr, p_v2_tr, y_tr)
        w_v1_T = fit_encompassing_weight(p_mkt_T_tr, p_v1_tr, y_tr)
        w_v2_T = fit_encompassing_weight(p_mkt_T_tr, p_v2_tr, y_tr)
        w_v1_L = fit_encompassing_weight(p_mkt_L_tr, p_v1_tr, y_tr)
        w_v2_L = fit_encompassing_weight(p_mkt_L_tr, p_v2_tr, y_tr)

        monthly_params.append(
            {
                "eval_month": month,
                "train_n": int(np.sum(train_mask)),
                "eval_n": int(np.sum(test_mask)),
                "t_mkt": round(t_mkt, 4),
                "logistic_recal": [round(a_log, 4), round(b0_log, 4), round(b1_log, 4)],
                "w_v1_vs_raw": round(w_v1_raw, 4),
                "w_v2_vs_raw": round(w_v2_raw, 4),
                "w_v1_vs_recal_T": round(w_v1_T, 4),
                "w_v2_vs_recal_T": round(w_v2_T, 4),
                "w_v1_vs_recal_logit": round(w_v1_L, 4),
                "w_v2_vs_recal_logit": round(w_v2_L, 4),
            }
        )

        # Apply frozen weights to test month
        p_shin_te, y_te = p_shin_all[test_mask], y_all[test_mask]
        p_v1_te, p_v2_te = p_v1_all[test_mask], p_v2_all[test_mask]
        p_mkt_T_te = apply_temperature_recalibration(p_shin_te, t_mkt)
        p_mkt_L_te = apply_logistic_recalibration(p_shin_te, a_log, b0_log, b1_log)

        pool_v1_raw = geometric_pool(p_shin_te, p_v1_te, w_v1_raw)
        pool_v2_raw = geometric_pool(p_shin_te, p_v2_te, w_v2_raw)
        pool_v1_T = geometric_pool(p_mkt_T_te, p_v1_te, w_v1_T)
        pool_v2_T = geometric_pool(p_mkt_T_te, p_v2_te, w_v2_T)
        pool_v1_L = geometric_pool(p_mkt_L_te, p_v1_te, w_v1_L)
        pool_v2_L = geometric_pool(p_mkt_L_te, p_v2_te, w_v2_L)

        test_sub = df[test_mask].reset_index(drop=True)
        for idx_i in range(len(test_sub)):
            act = int(y_te[idx_i])
            ll_shin_i = float(-math.log(max(p_shin_te[idx_i, act], 1e-12)))
            ll_T_i = float(-math.log(max(p_mkt_T_te[idx_i, act], 1e-12)))
            ll_L_i = float(-math.log(max(p_mkt_L_te[idx_i, act], 1e-12)))
            oos_rows.append(
                {
                    "id": int(test_sub.loc[idx_i, "id"]),
                    "cluster": str(test_sub.loc[idx_i, "cluster"]),
                    "month": month,
                    "ll_shin": ll_shin_i,
                    "ll_mkt_T": ll_T_i,
                    "ll_mkt_L": ll_L_i,
                    "ll_pool_v1_raw": float(-math.log(max(pool_v1_raw[idx_i, act], 1e-12))),
                    "ll_pool_v2_raw": float(-math.log(max(pool_v2_raw[idx_i, act], 1e-12))),
                    "ll_pool_v1_T": float(-math.log(max(pool_v1_T[idx_i, act], 1e-12))),
                    "ll_pool_v2_T": float(-math.log(max(pool_v2_T[idx_i, act], 1e-12))),
                    "ll_pool_v1_L": float(-math.log(max(pool_v1_L[idx_i, act], 1e-12))),
                    "ll_pool_v2_L": float(-math.log(max(pool_v2_L[idx_i, act], 1e-12))),
                }
            )

    oos_df = pd.DataFrame(oos_rows)
    oos_clusters = oos_df["cluster"].values

    def _boot_pair(col_a: str, col_b: str, frame: pd.DataFrame) -> dict[str, Any]:
        mean_d, lo, hi = paired_cluster_bootstrap((frame[col_a] - frame[col_b]).values, frame["cluster"].values)
        return {
            "mean_a": round(float(frame[col_a].mean()), 5),
            "mean_b": round(float(frame[col_b].mean()), 5),
            "delta": round(mean_d, 5),
            "ci_low": round(lo, 5),
            "ci_high": round(hi, 5),
            "n": int(len(frame)),
            "k_clusters": int(frame["cluster"].nunique()),
        }

    # In-sample full-615 weights (explicitly labeled as in-sample optimism reference only)
    t_mkt_full = fit_temperature_recalibration(p_shin_all, y_all)
    p_mkt_T_full = apply_temperature_recalibration(p_shin_all, t_mkt_full)
    a_full, b0_full, b1_full = fit_logistic_recalibration(p_shin_all, y_all)
    p_mkt_L_full = apply_logistic_recalibration(p_shin_all, a_full, b0_full, b1_full)

    insample_weights = {
        "t_mkt_full": round(t_mkt_full, 4),
        "w_v1_vs_raw_insample": round(fit_encompassing_weight(p_shin_all, p_v1_all, y_all), 4),
        "w_v2_vs_raw_insample": round(fit_encompassing_weight(p_shin_all, p_v2_all, y_all), 4),
        "w_v1_vs_recal_T_insample": round(fit_encompassing_weight(p_mkt_T_full, p_v1_all, y_all), 4),
        "w_v2_vs_recal_T_insample": round(fit_encompassing_weight(p_mkt_T_full, p_v2_all, y_all), 4),
        "w_v1_vs_recal_logit_insample": round(fit_encompassing_weight(p_mkt_L_full, p_v1_all, y_all), 4),
        "w_v2_vs_recal_logit_insample": round(fit_encompassing_weight(p_mkt_L_full, p_v2_all, y_all), 4),
    }

    # Full 615 paired comparisons
    paired_615 = {
        "v1_vs_shin_ll": _boot_pair("ll_v1", "ll_shin", df),
        "v2_vs_shin_ll": _boot_pair("ll_v2", "ll_shin", df),
        "v2_vs_v1_ll": _boot_pair("ll_v2", "ll_v1", df),
        "v2_vs_v1_rps": _boot_pair("rps_v2", "rps_v1", df),
        "v2_vs_v1_score_ll": _boot_pair("score_ll_v2", "score_ll_v1", df),
        "v1_vs_shin_rps": _boot_pair("rps_v1", "rps_shin", df),
        "v2_vs_shin_rps": _boot_pair("rps_v2", "rps_shin", df),
    }

    # Encompassing OOS comparisons (>= 2026-10-01)
    encompassing_oos = {
        "pool_v1_recalT_vs_recalT": _boot_pair("ll_pool_v1_T", "ll_mkt_T", oos_df),
        "pool_v2_recalT_vs_recalT": _boot_pair("ll_pool_v2_T", "ll_mkt_T", oos_df),
        "pool_v1_recalL_vs_recalL": _boot_pair("ll_pool_v1_L", "ll_mkt_L", oos_df),
        "pool_v2_recalL_vs_recalL": _boot_pair("ll_pool_v2_L", "ll_mkt_L", oos_df),
        "pool_v1_raw_vs_raw": _boot_pair("ll_pool_v1_raw", "ll_shin", oos_df),
        "pool_v2_raw_vs_raw": _boot_pair("ll_pool_v2_raw", "ll_shin", oos_df),
        "recalT_vs_raw_shin": _boot_pair("ll_mkt_T", "ll_shin", oos_df),
        "recalL_vs_raw_shin": _boot_pair("ll_mkt_L", "ll_shin", oos_df),
    }

    # True Opening -> Closing CLV analysis
    p_open_mat = df[["p_open_shin_1", "p_open_shin_X", "p_open_shin_2"]].values
    p_close_mat = df[["p_shin_1", "p_shin_X", "p_shin_2"]].values
    o_open_mat = df[["pin_open_1", "pin_open_X", "pin_open_2"]].values
    oos_mask_full = (df["month"] >= "2026-10").values

    clv_analysis = {
        "v1_all_615": compute_clv_metrics(p_v1_all, p_open_mat, p_close_mat, o_open_mat),
        "v2_all_615": compute_clv_metrics(p_v2_all, p_open_mat, p_close_mat, o_open_mat),
        "v1_oos_oct_nov": compute_clv_metrics(
            p_v1_all[oos_mask_full], p_open_mat[oos_mask_full], p_close_mat[oos_mask_full], o_open_mat[oos_mask_full]
        ),
        "v2_oos_oct_nov": compute_clv_metrics(
            p_v2_all[oos_mask_full], p_open_mat[oos_mask_full], p_close_mat[oos_mask_full], o_open_mat[oos_mask_full]
        ),
    }

    # League breakdown (descriptive)
    by_league = {}
    for lg, g in df.groupby("league"):
        by_league[lg] = {
            "n": int(len(g)),
            "ll_v1": round(float(g["ll_v1"].mean()), 5),
            "ll_v2": round(float(g["ll_v2"].mean()), 5),
            "ll_shin": round(float(g["ll_shin"].mean()), 5),
            "rps_v1": round(float(g["rps_v1"].mean()), 5),
            "rps_v2": round(float(g["rps_v2"].mean()), 5),
            "rps_shin": round(float(g["rps_shin"].mean()), 5),
            "score_ll_v1": round(float(g["score_ll_v1"].mean()), 5),
            "score_ll_v2": round(float(g["score_ll_v2"].mean()), 5),
            "delta_v1_shin": round(float(g["ll_v1"].mean() - g["ll_shin"].mean()), 5),
            "delta_v2_shin": round(float(g["ll_v2"].mean() - g["ll_shin"].mean()), 5),
        }

    # Add OOS recalibrated market block for summary
    df["p_mkt_T_1"] = p_mkt_T_full[:, 0]
    df["p_mkt_T_X"] = p_mkt_T_full[:, 1]
    df["p_mkt_T_2"] = p_mkt_T_full[:, 2]
    df["ll_mkt_T"] = [
        -math.log(max(float(p_mkt_T_full[i, y_all[i]]), 1e-12)) for i in range(len(df))
    ]
    df["brier_mkt_T"] = [
        float(np.sum((p_mkt_T_full[i] - np.eye(3)[y_all[i]]) ** 2)) for i in range(len(df))
    ]
    df["rps_mkt_T"] = [ranked_probability_score(p_mkt_T_full[i], int(y_all[i])) for i in range(len(df))]

    summary = {
        "generated_at": datetime.now().isoformat(),
        "license": "CC BY 4.0 (tipsaudit/track-record-public)",
        "sample_status": (
            "KEŞİFSEL / EXPANDING WALK-FORWARD ON PREVIOUSLY SEEN 615-MATCH WINDOW "
            "(tipsaudit-predictions-all.csv stopped at 2026-11-06; post_tuning_unseen = 0)."
        ),
        "n_total": int(len(df)),
        "k_clusters": int(df["cluster"].nunique()),
        "models_615": {
            "v1": _summarize_model_block(df, "v1"),
            "v2": _summarize_model_block(df, "v2"),
            "pinnacle_shin": _summarize_model_block(df, "shin"),
            "pinnacle_shin_recal_T_insample": _summarize_model_block(df, "mkt_T"),
        },
        "paired_615": paired_615,
        "expanding_oos_months": monthly_params,
        "encompassing_oos_oct_nov": encompassing_oos,
        "insample_weights_reference": insample_weights,
        "clv_open_to_close": clv_analysis,
        "by_league_descriptive": by_league,
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(REPORTS_DIR / "tipsaudit_records.csv", index=False)
    (REPORTS_DIR / "tipsaudit_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Render concise, transparent Markdown report
    m_v1 = summary["models_615"]["v1"]
    m_v2 = summary["models_615"]["v2"]
    m_sh = summary["models_615"]["pinnacle_shin"]
    e1 = encompassing_oos["pool_v1_recalT_vs_recalT"]
    e2 = encompassing_oos["pool_v2_recalT_vs_recalT"]

    lines = [
        "# TipsAudit 3-Yönlü Pinnacle Kapsama, Kalibrasyon ve CLV Değerlendirmesi",
        "",
        f"**Tarih:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
        "**Veri Kaynağı / Atıf:** `tipsaudit/track-record-public` (**CC BY 4.0**)  ",
        "**Protokol:** [PRE_REGISTRATION_ADDENDUM_LARGE_SAMPLE.md](../../PRE_REGISTRATION_ADDENDUM_LARGE_SAMPLE.md) (Revizyon 2)  ",
        "",
        "> [!WARNING]",
        "> **ÖRNEKLEM STATÜSÜ (KAPILAR 1 & 2):** `tipsaudit-predictions-all.csv` 6 Kasım 2026'da durduğu için `post_tuning_unseen` = **0 maçtır**. "
        "Bu rapordaki tüm ölçümler önceki **615 maçlık (`seen_615`)** 3-yönlü Pinnacle arşivinde **keşifsel / genişleyen walk-forward** olarak sunulmaktadır. "
        "Çok-sezonlu gerçek büyük örneklem (`~7.500` maç) ve şut tabanlı xG vekili testi, çevrimdışı `football-data.co.uk` CSV'leri sağlandığında ayrıca çalıştırılacaktır.",
        "",
        "## 1. Kapsamlı Model Özeti (N = 615 Maç, K = 57 Tarih Kümesi)",
        "",
        "| Model | 1X2 Log-Loss | 1X2 Brier | 1X2 RPS | Tam Skor LL | Kalibrasyon Eğimi ($\\beta$) | Top-1 ECE | Sınıf ECE |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| **v1 (`JointGoalModel`)** | {m_v1['log_loss']:.5f} | {m_v1['brier']:.5f} | {m_v1['rps']:.5f} | {m_v1['score_log_loss']:.5f} | {m_v1['cal_slope']:.4f} | {m_v1['top1_ece_pct']:.2f}% | {m_v1['classwise_ece_pct']:.2f}% |",
        f"| **v2 (Rakip+DC+Matris T)** | {m_v2['log_loss']:.5f} | {m_v2['brier']:.5f} | {m_v2['rps']:.5f} | {m_v2['score_log_loss']:.5f} | {m_v2['cal_slope']:.4f} | {m_v2['top1_ece_pct']:.2f}% | {m_v2['classwise_ece_pct']:.2f}% |",
        f"| **Pinnacle Shin (Kapanış)** | **{m_sh['log_loss']:.5f}** | **{m_sh['brier']:.5f}** | **{m_sh['rps']:.5f}** | — | **{m_sh['cal_slope']:.4f}** | **{m_sh['top1_ece_pct']:.2f}%** | **{m_sh['classwise_ece_pct']:.2f}%** |",
        "",
        "### Eşleştirilmiş (Paired) Kümelenmiş Bootstrap Karşılaştırmaları ($B = 10{,}000$)",
        "",
        "| Karşılaştırma | Ortalama Fark | %95 Bootstrap GA |",
        "|---|---:|:---:|",
    ]
    for label, key in (
        ("v1 − Pinnacle Shin (1X2 LL)", "v1_vs_shin_ll"),
        ("v2 − Pinnacle Shin (1X2 LL)", "v2_vs_shin_ll"),
        ("v2 − v1 (1X2 LL)", "v2_vs_v1_ll"),
        ("v2 − v1 (1X2 RPS)", "v2_vs_v1_rps"),
        ("v2 − v1 (Tam Skor LL)", "v2_vs_v1_score_ll"),
        ("v1 − Pinnacle Shin (1X2 RPS)", "v1_vs_shin_rps"),
        ("v2 − Pinnacle Shin (1X2 RPS)", "v2_vs_shin_rps"),
    ):
        p = paired_615[key]
        lines.append(f"| {label} | {p['delta']:+.5f} | `[{p['ci_low']:+.5f}, {p['ci_high']:+.5f}]` |")

    lines.extend(
        [
            "",
            "## 2. Genişleyen Aylık Walk-Forward Kapsama Testi (`>= 2026-10-01` OOS)",
            "",
            "| Eval Ayı | Eğitim N | Test N | $T^*_{\\text{mkt}}$ | $w^*_{v1}$ (vs Recal T) | $w^*_{v2}$ (vs Recal T) | $w^*_{v1}$ (vs Raw) | $w^*_{v2}$ (vs Raw) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for mp in monthly_params:
        lines.append(
            f"| {mp['eval_month']} | {mp['train_n']} | {mp['eval_n']} | {mp['t_mkt']:.4f} | "
            f"{mp['w_v1_vs_recal_T']:.4f} | {mp['w_v2_vs_recal_T']:.4f} | "
            f"{mp['w_v1_vs_raw']:.4f} | {mp['w_v2_vs_raw']:.4f} |"
        )

    lines.extend(
        [
            "",
            f"- **OOS Havuz Sonucu (Ekim–Kasım, $N={e1['n']}$, $K={e1['k_clusters']}$ küme):**",
            f"  - `Pool(Recal_T, v1) − Recal_T`: $\\Delta LL_{{enc}} = {e1['delta']:+.5f}$ (%95 GA: `[{e1['ci_low']:+.5f}, {e1['ci_high']:+.5f}]`)",
            f"  - `Pool(Recal_T, v2) − Recal_T`: $\\Delta LL_{{enc}} = {e2['delta']:+.5f}$ (%95 GA: `[{e2['ci_low']:+.5f}, {e2['ci_high']:+.5f}]`)",
            f"  - `Pool(Recal_Logit, v1) − Recal_Logit`: $\\Delta LL = {encompassing_oos['pool_v1_recalL_vs_recalL']['delta']:+.5f}$ (`[{encompassing_oos['pool_v1_recalL_vs_recalL']['ci_low']:+.5f}, {encompassing_oos['pool_v1_recalL_vs_recalL']['ci_high']:+.5f}]`)",
            f"  - `Recal_T − Raw_Shin`: `{encompassing_oos['recalT_vs_raw_shin']['delta']:+.5f}` (`[{encompassing_oos['recalT_vs_raw_shin']['ci_low']:+.5f}, {encompassing_oos['recalT_vs_raw_shin']['ci_high']:+.5f}]`)",
            f"- **Tam 615 Maç In-Sample Referans Ağırlıkları (yalnızca iyimserlik kontrolü):** `w_v1_recalT={insample_weights['w_v1_vs_recal_T_insample']:.4f}`, `w_v2_recalT={insample_weights['w_v2_vs_recal_T_insample']:.4f}`, `t_mkt_full={insample_weights['t_mkt_full']:.4f}`",
            "",
            "## 3. Gerçek Açılış → Kapanış CLV Analizi (`pin_open_*` → `pin_close_*`)",
            "",
            "| Model / Küme | Pearson $r$ (p) | Spearman $\\rho$ (p) | Yön İsabeti (`|dev|>=2%`) | Ort. Olasılık CLV (`edge>=3%`) | Ort. Fiyat CLV (`edge>=3%`) |",
            "|---|---|---|---:|---:|---:|",
        ]
    )
    for label, ck in (
        ("v1 (Tüm 615)", "v1_all_615"),
        ("v2 (Tüm 615)", "v2_all_615"),
        ("v1 (Ekim–Kasım OOS)", "v1_oos_oct_nov"),
        ("v2 (Ekim–Kasım OOS)", "v2_oos_oct_nov"),
    ):
        c = clv_analysis[ck]
        dr = f"{c['dir_hit_rate']*100:.1f}% ({c['dir_hits']}/{c['dir_n']})" if c["dir_hit_rate"] is not None else "—"
        pc = f"{c['mean_prob_clv_pos_edge']*100:+.2f}% (n={c['pos_edge_n']})" if c["mean_prob_clv_pos_edge"] is not None else "—"
        fc = f"{c['mean_price_clv_pos_edge']*100:+.2f}%" if c["mean_price_clv_pos_edge"] is not None else "—"
        lines.append(
            f"| {label} | {c['pearson_r']:+.4f} (p={c['pearson_p']:.4f}) | {c['spearman_r']:+.4f} (p={c['spearman_p']:.4f}) | {dr} | {pc} | {fc} |"
        )

    lines.extend(
        [
            "",
            "## 4. Lig Bazlı Betimleyici Kırılım",
            "",
            "| Lig | N | v1 LL | v2 LL | Shin LL | v1 RPS | v2 RPS | Shin RPS | v1 Skor LL | v2 Skor LL |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for lg, st in by_league.items():
        lines.append(
            f"| {lg} | {st['n']} | {st['ll_v1']:.5f} | {st['ll_v2']:.5f} | {st['ll_shin']:.5f} | "
            f"{st['rps_v1']:.5f} | {st['rps_v2']:.5f} | {st['rps_shin']:.5f} | "
            f"{st['score_ll_v1']:.5f} | {st['score_ll_v2']:.5f} |"
        )

    (REPORTS_DIR / "tipsaudit_report.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def main() -> None:
    summary = run_evaluation()
    print("Evaluation completed. Written to reports/large_sample_evaluation/tipsaudit_report.md")
    print("OOS Encompassing (v1 vs Recal T):", summary["encompassing_oos_oct_nov"]["pool_v1_recalT_vs_recalT"])
    print("OOS Encompassing (v2 vs Recal T):", summary["encompassing_oos_oct_nov"]["pool_v2_recalT_vs_recalT"])
    print("Paired v2 vs v1 (LL / RPS / Score LL):",
          summary["paired_615"]["v2_vs_v1_ll"],
          summary["paired_615"]["v2_vs_v1_rps"],
          summary["paired_615"]["v2_vs_v1_score_ll"])


if __name__ == "__main__":
    main()
