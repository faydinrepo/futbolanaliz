"""Compound Bet Veto Gate & Conditional Dependency Analyzer.

Prevents the "Compound Bet Fallacy" (Çift Koşullu Bahis Tuzağı) where adding a
secondary condition (e.g. 've Var', 've Üst') exponentially increases variance
and ruins positive expected value without sufficient conditional probability.

Mathematical Criteria for Approval:
1. P(Secondary | Primary) >= 0.70 (Strong conditional dependency)
2. Risk Inflation Factor = Var(Compound) / Var(Primary) < 2.0x
3. EV(Compound) >= EV(Primary) (Reward justifies variance expansion)
4. Heavy Favorite Win-to-Nil Guard: In European matches where P(Favorite) >= 0.60,
   P(BTTS | Favorite Win) is penalized against clean sheet asymmetry.
"""

from __future__ import annotations

import math
from typing import Any

from market_odds import market_probabilities


def decompose_compound_selection(market: str, selection: str) -> tuple[str, str, str, str] | None:
    """Decompose compound market selection into primary and secondary sub-markets.

    Returns (primary_market, primary_sel, secondary_market, secondary_sel) or None.
    """
    if market == "result_and_btts":
        # selection e.g. "1_yes", "2_no", "X_yes"
        parts = selection.split("_")
        if len(parts) == 2:
            return "result", parts[0], "both_teams_score", parts[1]
    elif market.startswith("result_and_total_goals_"):
        # e.g. "result_and_total_goals_1_5", selection "1_over", "2_over"
        line_part = market.replace("result_and_", "")
        parts = selection.split("_")
        if len(parts) == 2:
            return "result", parts[0], line_part, parts[1]
    elif market.endswith("_and_btts"):
        # e.g. "total_goals_2_5_and_btts", selection "over_yes"
        total_market = market.replace("_and_btts", "")
        parts = selection.split("_")
        if len(parts) == 2:
            return total_market, parts[0], "both_teams_score", parts[1]
    return None


def evaluate_compound_bet(
    scores: list[tuple[int, int, float]],
    market: str,
    selection: str,
    compound_odds: float,
    primary_odds: float | None = None,
) -> dict[str, Any]:
    """Evaluate whether a compound selection is mathematically safe or a variance trap.

    Calculates:
    - P(Primary), P(Compound), P(Secondary | Primary)
    - Risk Inflation: [(1 - P_comp)/P_comp] / [(1 - P_prim)/P_prim]
    - Expected Value comparisons if primary odds are provided
    - Strict Veto verdict
    """
    decomp = decompose_compound_selection(market, selection)
    if not decomp:
        # Not a recognized compound market; treat as atomic
        comp_probs = market_probabilities(scores, market)
        p_val = comp_probs.get(selection, 0.0)
        return {
            "is_compound": False,
            "market": market,
            "selection": selection,
            "probability": round(p_val, 4),
            "approved": True,
            "verdict": "ATOMIC (Tekil Bahis - Bileşik filtre gerekmez)",
        }

    prim_market, prim_sel, sec_market, sec_sel = decomp

    comp_probs = market_probabilities(scores, market)
    prim_probs = market_probabilities(scores, prim_market)

    p_comp = comp_probs.get(selection, 0.0)
    p_prim = prim_probs.get(prim_sel, 0.0)

    if p_prim <= 1e-6:
        p_sec_given_prim = 0.0
    else:
        p_sec_given_prim = min(1.0, p_comp / p_prim)

    # Variance inflation
    var_prim = (1.0 - p_prim) / max(p_prim, 1e-6)
    var_comp = (1.0 - p_comp) / max(p_comp, 1e-6)
    risk_inflation = var_comp / max(var_prim, 1e-6)

    # EV checks
    ev_comp = (p_comp * compound_odds - 1.0) * 100.0
    ev_prim = ((p_prim * primary_odds - 1.0) * 100.0) if primary_odds else None

    # Safety checks
    reasons = []
    if p_sec_given_prim < 0.70:
        reasons.append(f"Koşullu olasılık yetersiz: P({sec_sel}|{prim_sel}) = %{p_sec_given_prim*100:.1f} < %70.0")
    if risk_inflation >= 2.0:
        reasons.append(f"Varyans patlaması: Risk {risk_inflation:.2f}x katına fırlıyor (Limit: < 2.0x)")
    if ev_prim is not None and ev_comp < ev_prim:
        reasons.append(f"Negatif marjinal getiri: Bileşik EV (%{ev_comp:+.1f}) < Tekil EV (%{ev_prim:+.1f})")

    # Win-to-Nil & Clean Sheet Asymmetry Check:
    # If favorite team has clean sheet probability >= 0.35, or conditional BTTS is weak,
    # clean sheet shutouts ruin 'yes' secondary conditions.
    cs_home = sum(p for sh, sa, p in scores if sa == 0)
    cs_away = sum(p for sh, sa, p in scores if sh == 0)

    if sec_market == "both_teams_score" and sec_sel == "yes":
        if prim_market == "result" and prim_sel == "1" and cs_home >= 0.35:
            reasons.append(f"Clean-Sheet (Win-to-Nil) riski yüksek: Ev sahibi kalesini kapatabilir (%{cs_home*100:.1f} >= %35.0)")
        elif prim_market == "result" and prim_sel == "2" and cs_away >= 0.35:
            reasons.append(f"Clean-Sheet (Win-to-Nil) riski yüksek: Deplasman takımı kalesini kapatabilir (%{cs_away*100:.1f} >= %35.0)")
        elif prim_market.startswith("total_goals_") and max(cs_home, cs_away) >= 0.35:
            reasons.append(f"Bileşik Clean-Sheet Tuzağı: Takımlardan birinin gol yememe ihtimali (%{max(cs_home, cs_away)*100:.1f} >= %35.0) KG Var şartını batırabilir")

    is_approved = len(reasons) == 0
    if is_approved:
        verdict = "ONAYLANDI (Yüksek koşullu bağ ve dengeli risk profili)"
    else:
        verdict = f"VETO ({'; '.join(reasons)})"

    return {
        "is_compound": True,
        "market": market,
        "selection": selection,
        "primary_market": prim_market,
        "primary_selection": prim_sel,
        "secondary_market": sec_market,
        "secondary_selection": sec_sel,
        "p_primary": round(p_prim, 4),
        "p_compound": round(p_comp, 4),
        "p_secondary_given_primary": round(p_sec_given_prim, 4),
        "risk_inflation": round(risk_inflation, 2),
        "ev_compound_pct": round(ev_comp, 2),
        "ev_primary_pct": round(ev_prim, 2) if ev_prim is not None else None,
        "approved": is_approved,
        "reasons": reasons,
        "verdict": verdict,
    }


def validate_single_bet_safety(
    scores: list[tuple[int, int, float]],
    market: str,
    selection: str,
    odds: float,
) -> dict[str, Any]:
    """Validate atomic or non-compound selections against fake banko & clean sheet traps."""
    if market == "double_chance":
        p_1 = sum(p for sh, sa, p in scores if sh > sa)
        p_x = sum(p for sh, sa, p in scores if sh == sa)
        p_2 = sum(p for sh, sa, p in scores if sh < sa)
        p_map = {"1X": p_1 + p_x, "X2": p_x + p_2, "12": p_1 + p_2}
        model_p = p_map.get(selection, 0.0)
    else:
        probs = market_probabilities(scores, market)
        model_p = probs.get(selection, 0.0)

    be_p = 1.0 / max(1.01, odds)
    ev_pct = (model_p * odds - 1.0) * 100.0

    cs_home = sum(p for sh, sa, p in scores if sa == 0)
    cs_away = sum(p for sh, sa, p in scores if sh == 0)

    reasons = []
    # 1. Fake banko trap: low odds with negative EV
    if odds <= 1.55 and ev_pct < -8.0:
        reasons.append(
            f"Yalancı Banko Tuzağı: Düşük oran ({odds:.2f}) için gereken başabaş (%{be_p*100:.1f}), "
            f"model olasılığının (%{model_p*100:.1f}) çok üzerinde; iddaa komisyon tuzağı (EV: %{ev_pct:+.1f})."
        )
    elif ev_pct < 0:
        reasons.append(f"Negatif beklenen getiri (EV: %{ev_pct:+.1f}): oran, model olasılığını karşılamıyor.")

    # 2. Clean sheet trap on atomic BTTS
    if market == "both_teams_score" and selection == "yes":
        if cs_home >= 0.35 or cs_away >= 0.35:
            max_cs = max(cs_home, cs_away)
            reasons.append(
                f"Clean-Sheet Tuzağı: Takımlardan birinin gol yememe ihtimali (%{max_cs*100:.1f} >= %35.0) "
                f"KG Var seçimini aşırı riskli kılıyor."
            )

    approved = len(reasons) == 0
    return {
        "market": market,
        "selection": selection,
        "odds": odds,
        "model_probability": round(model_p, 4),
        "break_even_probability": round(be_p, 4),
        "ev_pct": round(ev_pct, 2),
        "approved": approved,
        "reasons": reasons,
        "verdict": "ONAYLANDI" if approved else f"VETO ({'; '.join(reasons)})",
    }


def audit_and_optimize_coupon(
    coupon_legs: list[dict[str, Any]],
    scores_by_fixture: dict[str, list[tuple[int, int, float]]],
    max_combo_legs: int = 3,
) -> dict[str, Any]:
    """Audit every leg of a coupon, weed out traps, and prune down to an optimal 2-3 leg combo."""
    audited_legs = []
    approved_legs = []
    vetoed_legs = []

    orig_total_odds = 1.0
    orig_joint_p = 1.0

    for leg in coupon_legs:
        key = leg.get("key") or f"{leg['home']} vs {leg['away']}"
        scores = scores_by_fixture.get(key)
        if not scores:
            continue

        odds = float(leg["odds"])
        mkt = leg["market"]
        sel = leg["sel"]

        decomp = decompose_compound_selection(mkt, sel)
        is_compound = decomp is not None

        # Run audits
        comp_eval = evaluate_compound_bet(scores, mkt, sel, odds) if is_compound else None
        single_eval = validate_single_bet_safety(scores, mkt, sel, odds)

        all_reasons = []
        if comp_eval and not comp_eval["approved"]:
            all_reasons.extend(comp_eval["reasons"])
        if not single_eval["approved"]:
            all_reasons.extend(single_eval["reasons"])

        all_reasons = list(dict.fromkeys(all_reasons))
        is_safe = len(all_reasons) == 0

        p_sel = single_eval["model_probability"]
        ev = single_eval["ev_pct"]

        orig_total_odds *= odds
        orig_joint_p *= p_sel

        # Suggest safe alternatives if vetoed
        safe_alts = []
        if not is_safe:
            p_1 = sum(p for sh, sa, p in scores if sh > sa)
            p_x = sum(p for sh, sa, p in scores if sh == sa)
            p_2 = sum(p for sh, sa, p in scores if sh < sa)
            p_o15 = sum(p for sh, sa, p in scores if sh + sa >= 2)
            p_u35 = sum(p for sh, sa, p in scores if sh + sa < 4)

            if p_1 + p_x >= 0.70:
                safe_alts.append(("1X Çifte Şans", round(p_1 + p_x, 3)))
            if p_x + p_2 >= 0.70:
                safe_alts.append(("X2 Çifte Şans", round(p_x + p_2, 3)))
            if p_o15 >= 0.72:
                safe_alts.append(("1.5 Gol Üst", round(p_o15, 3)))
            if p_u35 >= 0.72:
                safe_alts.append(("3.5 Gol Alt", round(p_u35, 3)))

        leg_report = {
            **leg,
            "model_p": p_sel,
            "ev_pct": ev,
            "is_compound": is_compound,
            "approved": is_safe,
            "reasons": all_reasons,
            "safe_alternatives": safe_alts[:2],
        }
        audited_legs.append(leg_report)
        if is_safe:
            approved_legs.append(leg_report)
        else:
            vetoed_legs.append(leg_report)

    # Sort approved legs: prioritize positive EV then highest win probability
    approved_sorted = sorted(approved_legs, key=lambda l: (l["ev_pct"] > 0, l["ev_pct"], l["model_p"]), reverse=True)
    optimized_legs = approved_sorted[:max_combo_legs]

    # Calculate metrics
    opt_odds = 1.0
    opt_p = 1.0
    for l in optimized_legs:
        opt_odds *= float(l["odds"])
        opt_p *= l["model_p"]

    orig_ev = (orig_joint_p * orig_total_odds - 1.0) * 100.0 if orig_total_odds > 1.0 else 0.0
    opt_ev = (opt_p * opt_odds - 1.0) * 100.0 if opt_odds > 1.0 else 0.0

    return {
        "audited_legs": audited_legs,
        "approved_legs": approved_legs,
        "vetoed_legs": vetoed_legs,
        "optimized_legs": optimized_legs,
        "original_coupon": {
            "total_odds": round(orig_total_odds, 2),
            "joint_probability_pct": round(orig_joint_p * 100.0, 4),
            "break_even_pct": round((1.0 / max(1e-6, orig_total_odds)) * 100.0, 4),
            "ev_pct": round(orig_ev, 2),
        },
        "optimized_coupon": {
            "total_odds": round(opt_odds, 2),
            "joint_probability_pct": round(opt_p * 100.0, 2),
            "break_even_pct": round((1.0 / max(1e-6, opt_odds)) * 100.0, 2),
            "ev_pct": round(opt_ev, 2),
            "leg_count": len(optimized_legs),
        },
    }

