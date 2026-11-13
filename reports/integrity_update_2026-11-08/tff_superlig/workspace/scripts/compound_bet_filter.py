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

    # Win-to-Nil European asymmetry check:
    # If a team is heavily favored to win (P >= 0.60) and compound bet requires BTTS 'yes',
    # European group/knockout dominance frequently leads to clean sheet shutouts.
    if prim_market == "result" and prim_sel in ("1", "2") and sec_market == "both_teams_score" and sec_sel == "yes":
        if p_prim >= 0.58 and p_sec_given_prim < 0.72:
            reasons.append("Avrupa Maçı Clean-Sheet (Win-to-Nil) riski yüksek; favori takım maçı gol yemeden bitirebilir")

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

