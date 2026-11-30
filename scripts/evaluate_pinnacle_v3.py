"""Leak-free out-of-sample evaluation of Club Goal Model v3 vs v2 vs v1 vs Pinnacle Closing Lines.

All transition priors and pooled hyperparameters are selected strictly on
2024-25 + 2025-26 validation matches across the 7 leagues (never touching 2026-27),
then evaluated walk-forward on 2026-27 matches (N=615) against Pinnacle Shin closing lines.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_goal_model import load_matches
from evaluate_pinnacle_v2 import _compute_ece_and_classwise
from evaluate_pinnacle_walk_forward import (
    LEAGUES_FILES,
    TEAM_MAP,
    TIPSAUDIT_CSV,
    shin_devig,
)
from goal_model_v2 import (
    blend_score_matrices,
    matrix_outcomes,
    matrix_temperature_scale,
    score_matrix_dixon_coles,
)
from goal_model_v3 import (
    JointGoalModelV3,
    PriorAwareRunningLeague,
    classify_season_teams,
    estimate_transition_priors,
    load_higher_tier_teams,
)

REPORTS_DIR = ROOT / "reports" / "pinnacle_evaluation"

# Pooled hyperparameter search grid (evaluated strictly on 2024-25 + 2025-26).
HALF_LIFE_CANDIDATES = (365.0, 540.0)
PRECISION_CANDIDATES = (10.0, 15.0)
OFFSEASON_DECAY_CANDIDATES = (0.85, 1.0)
RHO_CANDIDATES = (-0.08, -0.04, 0.0)
BLEND_CANDIDATES = (0.0, 0.25, 0.50, 0.75, 1.0)
TEMP_CANDIDATES = (1.0, 1.05, 1.10)


def _season_team_priors(
    statuses: dict[str, str],
    transition_priors: dict[str, tuple[float, float]],
) -> dict[str, tuple[float, float]]:
    return {t: transition_priors.get(st, (0.0, 0.0)) for t, st in statuses.items()}


def _eval_validation_grid(
    league_matches: dict[str, list[dict]],
    higher_tier: dict[tuple[str, str], set[str]],
    val_seasons: tuple[str, ...] = ("2024-25", "2025-26"),
) -> tuple[dict, list[dict]]:
    """Select one pooled v3 hyperparameter config strictly on pre-2026-27 seasons."""
    priors_by_season = {
        vs: estimate_transition_priors(league_matches, higher_tier, vs) for vs in val_seasons
    }
    statuses_by_ls = {
        (lg, vs): classify_season_teams(lg, matches, vs, higher_tier)
        for lg, matches in league_matches.items()
        for vs in val_seasons
    }

    # Precompute PriorAwareRunningLeague(5.0, 365.0) base rates per league/season strictly without leakage
    base_cache: dict[tuple[str, str], dict[tuple[str, str, str], tuple[float, float]]] = {}
    for lg, matches in league_matches.items():
        season_priors = {
            (vs, t): priors_by_season[vs].get(st, (0.0, 0.0))
            for vs in val_seasons
            for t, st in statuses_by_ls[(lg, vs)].items()
        }
        rl = PriorAwareRunningLeague(5.0, 365.0, team_priors=season_priors)
        by_day = defaultdict(list)
        for row in matches:
            if row["season"] <= max(val_seasons):
                by_day[row["match_date"]].append(row)
        season_rates: dict[str, dict] = defaultdict(dict)
        for day in sorted(by_day):
            daily = sorted(by_day[day], key=lambda r: (r["home"], r["away"]))
            for row in daily:
                _, _, rh, ra = rl.predict(row)
                if row["season"] in val_seasons:
                    season_rates[row["season"]][(row["date"], row["home"], row["away"])] = (rh, ra)
            for row in daily:
                rl.update(row)
        for vs in val_seasons:
            base_cache[(lg, vs)] = season_rates[vs]

    best_cfg = None
    leaderboard = []

    for hl in HALF_LIFE_CANDIDATES:
        for prec in PRECISION_CANDIDATES:
            for os_decay in OFFSEASON_DECAY_CANDIDATES:
                # Fit monthly JointGoalModelV3 once per (hl, prec, os_decay) and cache log_rate distributions
                cached_preds = []
                for vs in val_seasons:
                    priors = priors_by_season[vs]
                    for lg, all_m in league_matches.items():
                        statuses = statuses_by_ls[(lg, vs)]
                        groups = defaultdict(list)
                        for row in all_m:
                            if row["season"] == vs:
                                groups[row["date"][:7]].append(row)
                        for month in sorted(groups):
                            rows = sorted(groups[month], key=lambda r: (r['date'], r['home'], r['away']))
                            cutoff = rows[0]["match_date"]
                            hist = [r for r in all_m if r["match_date"] < cutoff]
                            if not hist:
                                continue
                            jm = JointGoalModelV3(hl, prec, os_decay, prec).fit(
                                hist, cutoff, vs, statuses, priors
                            )
                            for r in rows:
                                mean, cov = jm.log_rate_distribution(r["home"], r["away"], r["match_date"])
                                act = 0 if r["goals_home"] > r["goals_away"] else 1 if r["goals_home"] == r["goals_away"] else 2
                                rh_b, ra_b = base_cache[(lg, vs)][(r["date"], r["home"], r["away"])]
                                cached_preds.append((mean, cov, rh_b, ra_b, act))

                for rho in RHO_CANDIDATES:
                    # Build unblended joint matrices with Laplace quadrature + rho
                    from numpy.polynomial.hermite import hermgauss
                    nodes, masses = hermgauss(3)
                    joint_mats = []
                    base_mats = []
                    for mean, cov, rh_b, ra_b, _ in cached_preds:
                        vals, vecs = np.linalg.eigh(cov)
                        root = vecs @ np.diag(np.sqrt(np.maximum(vals, 0.0)))
                        log_rates, weights = [], []
                        for i, x in enumerate(nodes):
                            for j, y in enumerate(nodes):
                                log_rates.append(mean + math.sqrt(2.0) * root @ np.array([x, y]))
                                weights.append(float(masses[i] * masses[j] / math.pi))
                        rates = np.exp(np.asarray(log_rates))
                        maximum = float(np.max(rates))
                        gl = min(100, max(12, math.ceil(maximum + 10.0 * math.sqrt(maximum) + 6)))
                        jmat = np.zeros((gl + 1, gl + 1), dtype=float)
                        for (hr, ar), w in zip(rates, weights):
                            jmat += w * score_matrix_dixon_coles(float(hr), float(ar), rho=rho, goal_limit=gl)
                        jmat /= float(jmat.sum())
                        joint_mats.append(jmat)
                        base_mats.append(score_matrix_dixon_coles(rh_b, ra_b, rho=rho))

                    for blend in BLEND_CANDIDATES:
                        blended_mats = (
                            joint_mats if blend == 1.0
                            else [blend_score_matrices(bm, jm, blend) for bm, jm in zip(base_mats, joint_mats)]
                        )
                        for temp in TEMP_CANDIDATES:
                            losses = []
                            for mat, (_, _, _, _, act) in zip(blended_mats, cached_preds):
                                cal = matrix_temperature_scale(mat, temp)
                                probs = matrix_outcomes(cal)
                                losses.append(-math.log(max(probs[act], 1e-12)))
                            val_ll = float(np.mean(losses))
                            cfg = {
                                "val_log_loss": val_ll,
                                "half_life_days": hl,
                                "team_precision": prec,
                                "offseason_decay": os_decay,
                                "rho": rho,
                                "blend": blend,
                                "temperature": temp,
                            }
                            leaderboard.append(cfg)
                            if best_cfg is None or val_ll < best_cfg["val_log_loss"]:
                                best_cfg = cfg

    leaderboard.sort(key=lambda c: c["val_log_loss"])
    return best_cfg, leaderboard[:10]


def main() -> None:
    tips = pd.read_csv(TIPSAUDIT_CSV)
    valid_tips = tips[tips["league"].isin(LEAGUES_FILES.keys()) & tips["void_reason"].isnull()].copy()

    v2_df = pd.read_csv(REPORTS_DIR / "v2_comparison.json") if False else None
    v1_df = pd.read_csv(REPORTS_DIR / "walk_forward_evaluation_records.csv")
    v1_by_id = {int(r["id"]): r for _, r in v1_df.iterrows()}

    higher_tier = load_higher_tier_teams(ROOT / "data" / "matches_curated.csv")
    league_matches: dict[str, list[dict]] = {}
    league_name_to_id: dict[str, dict[str, str]] = {}
    for lg in LEAGUES_FILES:
        matches, _ = load_matches(lg)
        league_matches[lg] = matches
        n2i = {}
        for row in matches:
            if "home_name" in row:
                n2i[row["home_name"]] = row["home"]
            if "away_name" in row:
                n2i[row["away_name"]] = row["away"]
        league_name_to_id[lg] = n2i

    print("Selecting pooled Club Model v3 hyperparameters strictly on 2024-25 + 2025-26...", flush=True)
    best_cfg, top10 = _eval_validation_grid(league_matches, higher_tier)
    print(f"Selected pooled v3 config: {best_cfg}", flush=True)

    # Leak-free 2026-27 transition priors (estimated strictly from <= 2025-26)
    priors_26_27 = estimate_transition_priors(league_matches, higher_tier, "2026-27")
    print(f"2026-27 transition priors (from <=2025-26): {priors_26_27}", flush=True)

    statuses_26_27 = {
        lg: classify_season_teams(lg, league_matches[lg], "2026-27", higher_tier)
        for lg in LEAGUES_FILES
    }

    base_rates_26_27: dict[str, dict[tuple[date, str, str], tuple[float, float]]] = {}
    if best_cfg["blend"] < 1.0:
        for lg, all_m in league_matches.items():
            season_priors = {
                ("2026-27", t): priors_26_27.get(st, (0.0, 0.0))
                for t, st in statuses_26_27[lg].items()
            }
            rl = PriorAwareRunningLeague(5.0, 365.0, team_priors=season_priors)
            by_day = defaultdict(list)
            for row in all_m:
                by_day[row["match_date"]].append(row)
            rates = {}
            for day in sorted(by_day):
                daily = sorted(by_day[day], key=lambda x: (x["home"], x["away"]))
                for row in daily:
                    if row["season"] == "2026-27":
                        _, _, rh_b, ra_b = rl.predict(row)
                        rates[(day, row["home"], row["away"])] = (rh_b, ra_b)
                for row in daily:
                    rl.update(row)
            base_rates_26_27[lg] = rates

    joint_models: dict[tuple[str, str], JointGoalModelV3] = {}
    rows = []
    result_map = {"1": 0, "X": 1, "2": 2}

    for _, r in valid_tips.iterrows():
        lg = r["league"]
        all_m = league_matches[lg]
        n2i = league_name_to_id[lg]
        statuses = statuses_26_27[lg]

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

        h_id = n2i.get(h, h)
        a_id = n2i.get(a, a)
        m_date = date.fromisoformat(str(r["kickoff_utc"])[:10])
        act_idx = result_map[raw_res]
        p_shin, _ = shin_devig(pin_h, pin_x, pin_a)

        h_st = statuses.get(h_id, "established")
        a_st = statuses.get(a_id, "established")
        if h_st == "relegated" or a_st == "relegated":
            match_status = "has_relegated"
        elif h_st == "promoted" or a_st == "promoted":
            match_status = "has_promoted"
        else:
            match_status = "established_both"

        month_key = m_date.strftime("%Y-%m")
        if (lg, month_key) not in joint_models:
            month_dates = [
                row["match_date"] for row in all_m
                if row["match_date"].year == m_date.year and row["match_date"].month == m_date.month
            ]
            cutoff = min(month_dates + [m_date])
            joint_hist = [row for row in all_m if row["match_date"] < cutoff]
            joint_models[(lg, month_key)] = JointGoalModelV3(
                best_cfg["half_life_days"],
                best_cfg["team_precision"],
                best_cfg["offseason_decay"],
                best_cfg["team_precision"],
            ).fit(joint_hist, cutoff, "2026-27", statuses, priors_26_27)

        jm = joint_models[(lg, month_key)]
        joint_mat = jm.score_matrix(
            h_id, a_id, m_date, rho=best_cfg["rho"], uncertainty=True, temperature=1.0
        )

        if best_cfg["blend"] < 1.0:
            season_priors = {
                ("2026-27", t): priors_26_27.get(st, (0.0, 0.0))
                for t, st in statuses_26_27[lg].items()
            }
            rh_b, ra_b = base_rates_26_27[lg].get(
                (m_date, h_id, a_id),
                PriorAwareRunningLeague(5.0, 365.0, team_priors=season_priors).predict(
                    {"home": h_id, "away": a_id, "season": "2026-27", "match_date": m_date}
                )[2:],
            )
            base_mat = score_matrix_dixon_coles(rh_b, ra_b, rho=best_cfg["rho"])
            blended_mat = blend_score_matrices(base_mat, joint_mat, best_cfg["blend"])
        else:
            blended_mat = joint_mat

        cal_mat = matrix_temperature_scale(blended_mat, best_cfg["temperature"])
        p_v3 = matrix_outcomes(cal_mat)
        p_v3 = p_v3 / np.sum(p_v3)

        y = np.zeros(3)
        y[act_idx] = 1.0
        ll_v3 = -math.log(max(float(p_v3[act_idx]), 1e-12))
        brier_v3 = float(np.sum((p_v3 - y) ** 2))

        v1_rec = v1_by_id[int(r["id"])]
        rows.append({
            "id": int(r["id"]),
            "date": str(m_date),
            "cluster": str(m_date),
            "league": lg,
            "match_status": match_status,
            "actual_idx": act_idx,
            "p_v3_home": float(p_v3[0]),
            "p_v3_draw": float(p_v3[1]),
            "p_v3_away": float(p_v3[2]),
            "p_shin_home": float(p_shin[0]),
            "p_shin_draw": float(p_shin[1]),
            "p_shin_away": float(p_shin[2]),
            "ll_v3": ll_v3,
            "ll_v1": float(v1_rec["ll_model"]),
            "ll_shin": float(v1_rec["ll_pinnacle_shin"]),
            "brier_v3": brier_v3,
            "brier_v1": float(v1_rec["brier_model"]),
            "brier_shin": float(v1_rec["brier_shin"]),
        })

    df = pd.DataFrame(rows)
    df.to_csv(REPORTS_DIR / "v3_evaluation_records.csv", index=False)

    # Cluster-bootstrap (B=10,000, seed=42)
    rng = np.random.default_rng(42)
    clusters = df["cluster"].unique()
    groups = {c: df[df["cluster"] == c] for c in clusters}
    d_v3_pin, d_v3_v1 = [], []
    for _ in range(10000):
        sampled = pd.concat([groups[c] for c in rng.choice(clusters, size=len(clusters), replace=True)], ignore_index=True)
        d_v3_pin.append(float(sampled["ll_v3"].mean() - sampled["ll_shin"].mean()))
        d_v3_v1.append(float(sampled["ll_v3"].mean() - sampled["ll_v1"].mean()))

    ci_pin = np.percentile(d_v3_pin, [2.5, 97.5]).tolist()
    ci_v1 = np.percentile(d_v3_v1, [2.5, 97.5]).tolist()

    v3_top1_ece, v3_cw_ece = _compute_ece_and_classwise(
        df[["p_v3_home", "p_v3_draw", "p_v3_away"]].values, df["actual_idx"].values
    )
    v1_summary = json.loads((REPORTS_DIR / "evaluation_summary.json").read_text(encoding="utf-8"))
    v2_summary = json.loads((REPORTS_DIR / "v2_comparison.json").read_text(encoding="utf-8"))

    per_league = {}
    for lg in LEAGUES_FILES:
        sub = df[df["league"] == lg]
        v2_lg = v2_summary["leagues"][lg]
        per_league[lg] = {
            "n": int(len(sub)),
            "ll_v1": float(sub["ll_v1"].mean()),
            "ll_v2": v2_lg["ll_v2"],
            "ll_v3": float(sub["ll_v3"].mean()),
            "ll_shin": float(sub["ll_shin"].mean()),
            "delta_v3_vs_v1": float(sub["ll_v3"].mean() - sub["ll_v1"].mean()),
            "delta_v3_vs_shin": float(sub["ll_v3"].mean() - sub["ll_shin"].mean()),
        }

    by_status = {}
    for st in ("established_both", "has_promoted", "has_relegated"):
        sub = df[df["match_status"] == st]
        if len(sub):
            by_status[st] = {
                "n": int(len(sub)),
                "ll_v1": float(sub["ll_v1"].mean()),
                "ll_v3": float(sub["ll_v3"].mean()),
                "ll_shin": float(sub["ll_shin"].mean()),
                "delta_v3_vs_v1": float(sub["ll_v3"].mean() - sub["ll_v1"].mean()),
                "delta_v3_vs_shin": float(sub["ll_v3"].mean() - sub["ll_shin"].mean()),
            }

    sub_new = df[df["match_status"] != "established_both"]
    by_status["any_new_team"] = {
        "n": int(len(sub_new)),
        "ll_v1": float(sub_new["ll_v1"].mean()),
        "ll_v3": float(sub_new["ll_v3"].mean()),
        "ll_shin": float(sub_new["ll_shin"].mean()),
        "delta_v3_vs_v1": float(sub_new["ll_v3"].mean() - sub_new["ll_v1"].mean()),
        "delta_v3_vs_shin": float(sub_new["ll_v3"].mean() - sub_new["ll_shin"].mean()),
    }

    comparison = {
        "n_matches": int(len(df)),
        "n_clusters": int(len(clusters)),
        "selected_v3_config": best_cfg,
        "validation_top10": top10,
        "transition_priors_2026_27": priors_26_27,
        "metrics": {
            "ll_v1": float(df["ll_v1"].mean()),
            "ll_v2": v2_summary["metrics"]["ll_v2"],
            "ll_v3": float(df["ll_v3"].mean()),
            "ll_pinnacle_shin": float(df["ll_shin"].mean()),
            "delta_v3_minus_shin": float(df["ll_v3"].mean() - df["ll_shin"].mean()),
            "ci_95_v3_minus_shin": ci_pin,
            "delta_v3_minus_v1": float(df["ll_v3"].mean() - df["ll_v1"].mean()),
            "ci_95_v3_minus_v1": ci_v1,
            "brier_v1": float(df["brier_v1"].mean()),
            "brier_v2": v2_summary["metrics"]["brier_v2"],
            "brier_v3": float(df["brier_v3"].mean()),
            "brier_shin": float(df["brier_shin"].mean()),
            "top1_ece": {
                "v1": v1_summary["ece"]["model"],
                "v2": v2_summary["metrics"]["top1_ece"]["v2"],
                "v3": v3_top1_ece,
                "pinnacle_shin": v2_summary["metrics"]["top1_ece"]["pinnacle_shin"],
            },
            "classwise_ece": {
                "v1": v1_summary["ece_classwise"]["model"],
                "v2": v2_summary["metrics"]["classwise_ece"]["v2"],
                "v3": v3_cw_ece,
                "pinnacle_shin": v2_summary["metrics"]["classwise_ece"]["pinnacle_shin"],
            },
        },
        "leagues": per_league,
        "team_status_breakdown": by_status,
        "decision_rule_passed": bool(ci_pin[1] < 0.0),
    }

    (REPORTS_DIR / "v3_comparison.json").write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    m = comparison["metrics"]
    md = [
        "# Kulüp Gol Modeli v3 vs v2 vs v1 vs Pinnacle Kapanış Karşılaştırması",
        "",
        f"**Örneklem:** $N = {len(df)}$ maç ($K = {len(clusters)}$ tarih kümesi)  ",
        "**Yenilikler (v3):** Terfi/düşme Bayesçi ön dağılımları (`<= 2025-26` verisinden), sezon arası yaşlanma (`offseason_decay`), Dixon–Coles $\\rho$, Laplace belirsizlik entegrasyonu ve 2-sezon (`2024-25` + `2025-26`) havuzlanmış sızıntısız hiperparametre seçimi.",
        "",
        f"**Seçilen Havuzlanmış Konfigürasyon:** `half_life={best_cfg['half_life_days']}`, `precision={best_cfg['team_precision']}`, `offseason_decay={best_cfg['offseason_decay']}`, `rho={best_cfg['rho']}`, `blend={best_cfg['blend']}`, `temperature={best_cfg['temperature']}` (2024-25/2025-26 val LL: `{best_cfg['val_log_loss']:.5f}`)",
        f"**2026-27 Terfi/Düşme Öncülleri (`<= 2025-26`):** `promoted={priors_26_27['promoted']}`, `relegated={priors_26_27['relegated']}`",
        "",
        "## 1. Genel Özet",
        "",
        "| Model | 1X2 Log-Loss | 1X2 Brier | Top-1 ECE | Sınıf-Bazlı ECE | Pinnacle Farkı ($\\Delta LL$) | %95 Bootstrap GA |",
        "|---|---:|---:|---:|---:|---:|:---:|",
        f"| **v1 (Mevcut)** | {m['ll_v1']:.5f} | {m['brier_v1']:.5f} | {m['top1_ece']['v1']*100:.2f}% | {m['classwise_ece']['v1']*100:.2f}% | {v1_summary['full_sample']['obs_delta_ll']:+.5f} | [{v1_summary['full_sample']['ci_lower']:+.5f}, {v1_summary['full_sample']['ci_upper']:+.5f}] |",
        f"| **v2 (Tek Sezon/Lig)** | {m['ll_v2']:.5f} | {m['brier_v2']:.5f} | {m['top1_ece']['v2']*100:.2f}% | {m['classwise_ece']['v2']*100:.2f}% | {v2_summary['metrics']['delta_v2_minus_shin']:+.5f} | [{v2_summary['metrics']['ci_95_v2_minus_shin'][0]:+.5f}, {v2_summary['metrics']['ci_95_v2_minus_shin'][1]:+.5f}] |",
        f"| **v3 (Terfi/Düşme+Laplace)** | **{m['ll_v3']:.5f}** | **{m['brier_v3']:.5f}** | **{m['top1_ece']['v3']*100:.2f}%** | **{m['classwise_ece']['v3']*100:.2f}%** | **{m['delta_v3_minus_shin']:+.5f}** | **[{ci_pin[0]:+.5f}, {ci_pin[1]:+.5f}]** |",
        f"| **Pinnacle Shin** | {m['ll_pinnacle_shin']:.5f} | {m['brier_shin']:.5f} | {m['top1_ece']['pinnacle_shin']*100:.2f}% | {m['classwise_ece']['pinnacle_shin']*100:.2f}% | 0.00000 | — |",
        "",
        f"- **v3 vs v1 Farkı:** $\\Delta LL = {m['delta_v3_minus_v1']:+.5f}$ (%95 GA: `[{ci_v1[0]:+.5f}, {ci_v1[1]:+.5f}]`)",
        f"- **Bağlayıcı Karar Kuralı ($CI_{{\\text{{upper}}}} < 0$):** `{'PASSED' if comparison['decision_rule_passed'] else 'DESTEKLENMEZ'}`",
        "",
        "## 2. Terfi / Düşme Alt Kırılımı",
        "",
        "| Alt Küme | Maç | v1 LL | v3 LL | Pinnacle LL | v3 − v1 | v3 − Pinnacle |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {
        "established_both": "Her İki Takım Yerleşik",
        "any_new_team": "Yeni Takım İçeren (Toplam)",
        "has_promoted": "Yükselen (Promoted) İçeren",
        "has_relegated": "Düşen (Relegated PL→Champ) İçeren",
    }
    for key in ("established_both", "any_new_team", "has_promoted", "has_relegated"):
        if key in by_status:
            vals = by_status[key]
            md.append(
                f"| {labels[key]} | {vals['n']} | {vals['ll_v1']:.5f} | {vals['ll_v3']:.5f} | {vals['ll_shin']:.5f} | {vals['delta_v3_vs_v1']:+.5f} | {vals['delta_v3_vs_shin']:+.5f} |"
            )

    md += [
        "",
        "## 3. Lig Bazlı Karşılaştırma",
        "",
        "| Lig | Maç | v1 LL | v2 LL | v3 LL | Pinnacle LL | v3 − v1 | v3 − Pinnacle |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for lg, vals in per_league.items():
        md.append(
            f"| {lg} | {vals['n']} | {vals['ll_v1']:.5f} | {vals['ll_v2']:.5f} | {vals['ll_v3']:.5f} | {vals['ll_shin']:.5f} | {vals['delta_v3_vs_v1']:+.5f} | {vals['delta_v3_vs_shin']:+.5f} |"
        )
    (REPORTS_DIR / "v3_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n=== V3 SUMMARY ===")
    print(json.dumps(comparison["metrics"], indent=2))
    print("=== TEAM STATUS BREAKDOWN ===")
    print(json.dumps(by_status, indent=2))


if __name__ == "__main__":
    main()
