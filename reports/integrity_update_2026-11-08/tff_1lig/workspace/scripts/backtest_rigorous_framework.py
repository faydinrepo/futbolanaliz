"""Rigorous, Leak-Free Walk-Forward Backtesting Framework for Match Forecast Models.

Evaluates:
  1. Baseline (Independent Time-Decayed Poisson)
  2. Adaptive Score Mixture (Dixon-Coles with Dynamic Weights)
  3. Joint Goal Model (Bivariate Regularized Poisson-Laplace)
  4. Blended Ensemble (50% Adaptive + 50% Joint)
  5. C-ZIP Hypothesis (Conditional Zero-Inflation / Clean-Sheet Calibrated Model)

Across hundreds/thousands of strictly out-of-sample matches (2025-26 Hold-Out Season).

Metrics:
  - 1X2 Log Loss, 1X2 Brier Score, 1X2 Accuracy
  - KG Var (BTTS) Brier Score & Binary Log Loss
  - 2.5 Üst (Over 2.5) Brier Score & Binary Log Loss
  - Reliability Diagrams (Calibration Curves): Binned Mean Pred vs Actual Obs, ECE, MCE
"""

import math
import json
import csv
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd

ROOT = Path(".")

SLUGS = {
    "Premier League": "premier_league",
    "Championship": "championship",
    "La Liga": "la_liga",
    "Serie A": "serie_a",
    "Bundesliga": "bundesliga",
    "Ligue 1": "ligue_1",
    "Süper Lig": "tff_superlig",
    "Türkiye 1. Lig": "tff_1lig"
}

def parse_probs(val):
    if isinstance(val, (list, tuple, np.ndarray)):
        return [float(x) for x in val]
    if isinstance(val, str):
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            return [float(x) for x in val[1:-1].split(",") if x.strip()]
        return [float(x) for x in json.loads(val)]
    return [float(val)]

def binary_log_loss(p, y, eps=1e-12):
    p = min(max(p, eps), 1.0 - eps)
    return -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))

def multiclass_log_loss(probs, y, eps=1e-12):
    return -math.log(max(probs[y], eps))

def multiclass_brier(probs, y):
    target = [1.0 if i == y else 0.0 for i in range(len(probs))]
    return sum((pi - ti) ** 2 for pi, ti in zip(probs, target))

def compute_calibration(pred_probs, true_labels, bins=None):
    """Compute reliability diagram bins, Expected Calibration Error (ECE), and Max Calibration Error (MCE)."""
    if bins is None:
        bins = [(0.2, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.0)]
    
    bin_stats = []
    total_n = len(pred_probs)
    if total_n == 0:
        return {"bins": [], "ece": 0.0, "mce": 0.0}
        
    ece = 0.0
    mce = 0.0
    
    for low, high in bins:
        idxs = [i for i, p in enumerate(pred_probs) if low <= p < high or (high == 1.0 and p == 1.0)]
        count = len(idxs)
        if count == 0:
            bin_stats.append({
                "range": f"[{low:.1f}, {high:.1f})",
                "count": 0,
                "mean_pred": 0.0,
                "actual_freq": 0.0,
                "gap": 0.0
            })
            continue
            
        mean_p = float(np.mean([pred_probs[i] for i in idxs]))
        act_freq = float(np.mean([true_labels[i] for i in idxs]))
        gap = mean_p - act_freq
        
        ece += (count / total_n) * abs(gap)
        mce = max(mce, abs(gap))
        
        bin_stats.append({
            "range": f"[{low:.1f}, {high:.1f})",
            "count": count,
            "mean_pred": round(mean_p, 4),
            "actual_freq": round(act_freq, 4),
            "gap": round(gap, 4)
        })
        
    return {"bins": bin_stats, "ece": round(ece, 4), "mce": round(mce, 4)}

def generate_poisson_score_matrix(lh, la, limit=10):
    ph = [math.exp(-lh + k * math.log(lh) - math.lgamma(k + 1)) for k in range(limit + 1)]
    pa = [math.exp(-la + k * math.log(la) - math.lgamma(k + 1)) for k in range(limit + 1)]
    mat = np.outer(ph, pa)
    return mat / mat.sum()

def apply_czip_to_matrix(raw_mat, lh, la, alpha_h=0.04, alpha_a=0.06):
    """C-ZIP hypothesis: conditional clean-sheet adjustment."""
    mat = np.copy(raw_mat)
    dominance_h = max(0.0, (lh / max(la, 0.2)) - 1.0)
    boost_a0 = min(0.10, alpha_a * (1.0 + 0.5 * dominance_h) * math.exp(-0.5 * la))
    
    dominance_a = max(0.0, (la / max(lh, 0.2)) - 1.0)
    boost_h0 = min(0.08, alpha_h * (1.0 + 0.5 * dominance_a) * math.exp(-0.5 * lh))
    
    col0 = mat[:, 0].sum()
    if col0 > 0:
        mat[:, 0] += boost_a0 * (mat[:, 0] / col0)
        rest = mat[:, 1:].sum()
        if rest > 0:
            mat[:, 1:] *= max(0.0, 1.0 - boost_a0 / rest)
            
    row0 = mat[0, :].sum()
    if row0 > 0:
        mat[0, :] += boost_h0 * (mat[0, :] / row0)
        rest_row = mat[1:, :].sum()
        if rest_row > 0:
            mat[1:, :] *= max(0.0, 1.0 - boost_h0 / rest_row)
            
    mat = np.maximum(mat, 0.0)
    return mat / mat.sum()

def run_backtest(season="2025-26", leagues=None):
    if leagues is None:
        leagues = list(SLUGS.keys())
        
    records = []
    
    for league in leagues:
        slug = SLUGS.get(league)
        ad_file = ROOT / f"reports/adaptive_score_model/{slug}_predictions.csv"
        jt_file = ROOT / f"reports/joint_goal_model/{slug}_predictions.csv"
        
        if not ad_file.exists() or not jt_file.exists():
            continue
            
        df_ad = pd.read_csv(ad_file)
        df_jt = pd.read_csv(jt_file)
        
        df_ad['home'] = df_ad['home'].astype(str)
        df_ad['away'] = df_ad['away'].astype(str)
        df_jt['home'] = df_jt['home'].astype(str)
        df_jt['away'] = df_jt['away'].astype(str)
        
        merged = pd.merge(
            df_ad[['season', 'date', 'home', 'away', 'goals_home', 'goals_away', 'outcome',
                   'expected_goals_home', 'expected_goals_away', 'probabilities', 'reference_probabilities',
                   'over_2_5', 'btts']],
            df_jt[['season', 'date', 'home', 'away', 'probabilities', 'over_2_5', 'btts', 'joint_blend']],
            on=['season', 'date', 'home', 'away'],
            suffixes=('_ad', '_jt')
        )
        
        # Filter for the target hold-out season
        target_df = merged[merged['season'] == season]
        
        for _, row in target_df.iterrows():
            gh = int(row['goals_home'])
            ga = int(row['goals_away'])
            out = int(row['outcome']) # 0=home, 1=draw, 2=away
            
            act_btts = 1.0 if (gh > 0 and ga > 0) else 0.0
            act_over = 1.0 if (gh + ga >= 3) else 0.0
            
            lh = float(row['expected_goals_home'])
            la = float(row['expected_goals_away'])
            
            # 1. Baseline
            p_base_1x2 = parse_probs(row['reference_probabilities'])
            base_mat = generate_poisson_score_matrix(lh, la)
            p_base_btts = float(sum(base_mat[h, a] for h in range(1, 11) for a in range(1, 11)))
            p_base_over = float(sum(base_mat[h, a] for h in range(11) for a in range(11) if h + a >= 3))
            
            # 2. Adaptive
            p_ad_1x2 = parse_probs(row['probabilities_ad'])
            p_ad_btts = float(row['btts_ad'])
            p_ad_over = float(row['over_2_5_ad'])
            
            # 3. Joint
            p_jt_1x2 = parse_probs(row['probabilities_jt'])
            p_jt_btts = float(row['btts_jt'])
            p_jt_over = float(row['over_2_5_jt'])
            
            # 4. Ensemble (50% Adaptive + 50% Joint)
            p_en_1x2 = [0.5 * a + 0.5 * b for a, b in zip(p_ad_1x2, p_jt_1x2)]
            p_en_btts = 0.5 * p_ad_btts + 0.5 * p_jt_btts
            p_en_over = 0.5 * p_ad_over + 0.5 * p_jt_over
            
            # 5. C-ZIP Hypothesis applied to Baseline score matrix
            czip_mat = apply_czip_to_matrix(base_mat, lh, la)
            p_czip_1x2 = [
                float(np.tril(czip_mat, -1).sum()),
                float(np.diag(czip_mat).sum()),
                float(np.triu(czip_mat, 1).sum())
            ]
            p_czip_btts = float(sum(czip_mat[h, a] for h in range(1, 11) for a in range(1, 11)))
            p_czip_over = float(sum(czip_mat[h, a] for h in range(11) for a in range(11) if h + a >= 3))
            
            records.append({
                "league": league,
                "season": season,
                "date": row['date'],
                "home": row['home'],
                "away": row['away'],
                "gh": gh, "ga": ga, "outcome": out,
                "act_btts": act_btts,
                "act_over": act_over,
                "models": {
                    "Baseline": {"1x2": p_base_1x2, "btts": p_base_btts, "over": p_base_over},
                    "Adaptive": {"1x2": p_ad_1x2, "btts": p_ad_btts, "over": p_ad_over},
                    "Joint": {"1x2": p_jt_1x2, "btts": p_jt_btts, "over": p_jt_over},
                    "Ensemble": {"1x2": p_en_1x2, "btts": p_en_btts, "over": p_en_over},
                    "C-ZIP Hypothesis": {"1x2": p_czip_1x2, "btts": p_czip_btts, "over": p_czip_over},
                }
            })
            
    return records

def evaluate_metrics(records):
    model_names = ["Baseline", "Adaptive", "Joint", "Ensemble", "C-ZIP Hypothesis"]
    summary = {}
    
    N = len(records)
    if N == 0:
        return summary
        
    for name in model_names:
        ll_1x2_list = []
        br_1x2_list = []
        acc_1x2_list = []
        
        br_btts_list = []
        ll_btts_list = []
        pred_btts_list = []
        act_btts_list = []
        
        br_over_list = []
        ll_over_list = []
        pred_over_list = []
        act_over_list = []
        
        for r in records:
            m = r["models"][name]
            y = r["outcome"]
            y_btts = r["act_btts"]
            y_over = r["act_over"]
            
            # 1X2
            p_1x2 = m["1x2"]
            ll_1x2_list.append(multiclass_log_loss(p_1x2, y))
            br_1x2_list.append(multiclass_brier(p_1x2, y))
            acc_1x2_list.append(1.0 if np.argmax(p_1x2) == y else 0.0)
            
            # BTTS
            p_btts = m["btts"]
            br_btts_list.append((p_btts - y_btts) ** 2)
            ll_btts_list.append(binary_log_loss(p_btts, y_btts))
            pred_btts_list.append(p_btts)
            act_btts_list.append(y_btts)
            
            # Over 2.5
            p_over = m["over"]
            br_over_list.append((p_over - y_over) ** 2)
            ll_over_list.append(binary_log_loss(p_over, y_over))
            pred_over_list.append(p_over)
            act_over_list.append(y_over)
            
        # Calibration
        btts_cal = compute_calibration(pred_btts_list, act_btts_list)
        over_cal = compute_calibration(pred_over_list, act_over_list)
        
        summary[name] = {
            "n": N,
            "1x2": {
                "log_loss": round(float(np.mean(ll_1x2_list)), 5),
                "brier": round(float(np.mean(br_1x2_list)), 5),
                "accuracy": round(float(np.mean(acc_1x2_list)) * 100.0, 2),
            },
            "btts": {
                "brier": round(float(np.mean(br_btts_list)), 5),
                "log_loss": round(float(np.mean(ll_btts_list)), 5),
                "mean_pred": round(float(np.mean(pred_btts_list)) * 100.0, 1),
                "actual_freq": round(float(np.mean(act_btts_list)) * 100.0, 1),
                "ece": btts_cal["ece"],
                "mce": btts_cal["mce"],
                "calibration_bins": btts_cal["bins"],
            },
            "over_2_5": {
                "brier": round(float(np.mean(br_over_list)), 5),
                "log_loss": round(float(np.mean(ll_over_list)), 5),
                "mean_pred": round(float(np.mean(pred_over_list)) * 100.0, 1),
                "actual_freq": round(float(np.mean(act_over_list)) * 100.0, 1),
                "ece": over_cal["ece"],
                "mce": over_cal["mce"],
                "calibration_bins": over_cal["bins"],
            }
        }
        
    return summary

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--season", default="2025-26", help="Hold-out season to evaluate (e.g. 2025-26, 2024-25)")
    args = parser.parse_args()
    
    print(f"Executing rigorous walk-forward backtest on Hold-Out Season {args.season}...")
    recs = run_backtest(season=args.season)
    print(f"Total out-of-sample matches evaluated: {len(recs)}")
    
    res = evaluate_metrics(recs)
    
    out_path = ROOT / f"scratch/backtest_results_{args.season.replace('-', '_')}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(f"Detailed JSON results written to {out_path}")
