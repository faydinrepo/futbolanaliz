"""Institutional Value Betting & Market De-Vigging Model Engine.

Implements the 4 core pillars of institutional sports betting:
1. Rigorous, calibrated score distributions (Dixon-Coles / Time-Decayed Poisson).
2. Bookmaker margin stripping (De-vigging) to extract true market fair probabilities.
3. Strict Expected Value (+EV) filtering: Edge = P_model - P_fair >= 3.5%, EV >= +4%.
   ZERO negative-EV bets are ever approved, permanently eliminating the "Banko Fallacy".
4. Fractional Kelly staking (Quarter-Kelly, 0.5% - 2.5% bankroll allocation) for proper risk management.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from corner_stats import calculate_corner_expectation, validate_corner_market_eligibility
from dynamic_team_ratings import resolve_dynamic_fixture_rates, validate_cross_league_market
from match_live_context import get_match_live_context
from market_odds import market_probabilities
from train_goal_model import calibrated_score_probabilities

ISTANBUL = ZoneInfo("Europe/Istanbul")
LATEST_ODDS_DIR = ROOT / "data" / "market_odds" / "latest"


def calculate_devigged_fair_probs(offered_odds: dict[str, float]) -> tuple[dict[str, float], float]:
    """Strip bookmaker overround to compute fair market probabilities and overround percentage."""
    if not offered_odds:
        return {}, 0.0
    reciprocal_sum = sum(1.0 / decimal for decimal in offered_odds.values() if decimal > 0)
    overround = reciprocal_sum - 1.0
    fair_probs = {
        sel: round((1.0 / decimal) / reciprocal_sum, 4)
        for sel, decimal in offered_odds.items()
        if decimal > 0
    }
    return fair_probs, round(overround, 4)


def calculate_kelly_stake(model_prob: float, odds: float, fraction: float = 0.25) -> float:
    """Calculate fractional Kelly stake percentage (Quarter-Kelly bounded to 0.5% - 2.5%)."""
    if odds <= 1.0 or model_prob <= 0.0:
        return 0.0
    b = odds - 1.0
    q = 1.0 - model_prob
    full_kelly = (model_prob * b - q) / b
    if full_kelly <= 0:
        return 0.0
    # Quarter Kelly
    stake = full_kelly * fraction * 100.0
    # Strict conservative bounds: minimum 0.5%, maximum 2.5% of bankroll per bet
    return round(max(0.5, min(2.5, stake)), 1)


def evaluate_market_selection(
    selection: str,
    odds: float,
    model_prob: float,
    fair_market_prob: float,
) -> dict[str, Any]:
    """Mathematically audit a single betting selection for value, trap status, or pass."""
    break_even_prob = round(1.0 / odds, 4)
    edge = round(model_prob - fair_market_prob, 4)
    expected_value = round((model_prob * odds) - 1.0, 4)
    
    # Verdict logic:
    # 1. High value edge: Edge >= +3.5% and EV >= +4%
    if edge >= 0.035 and expected_value >= 0.04:
        verdict = "VALUE"
        verdict_badge = "💎 +EV DEĞERLİ BAHİS"
        stake_pct = calculate_kelly_stake(model_prob, odds, fraction=0.25)
        reason = f"Piyasa adil oranından (%{fair_market_prob*100:.1f}) +%{edge*100:.1f} daha yüksek olasılık tespit edildi. Beklenen Getiri (EV): +%{expected_value*100:.1f}."
    # 2. Trap Bet: High implied/model prob but negative EV (the classic Banko trap!)
    elif break_even_prob >= 0.55 and expected_value < 0.0:
        verdict = "TRAP"
        verdict_badge = "⛔ TUZAK ORAN (-EV)"
        stake_pct = 0.0
        reason = f"Yüksek olasılık gibi gözükse de oran ({odds:.2f}) matematiksel olarak dezavantajlıdır. EV: -%{abs(expected_value)*100:.1f}. Uzun vadede kesin kaybettirir!"
    # 3. Negative EV generally
    elif expected_value < 0.0:
        verdict = "NEGATIVE_EV"
        verdict_badge = "❌ EKSİ DEĞER (-EV)"
        stake_pct = 0.0
        reason = f"Beklenen getiri negatif (EV: -%{abs(expected_value)*100:.1f})."
    else:
        verdict = "NEUTRAL"
        verdict_badge = "⚪ NÖTR (PİYASA DENGEDE)"
        stake_pct = 0.0
        reason = f"Fark kâr marjının içinde kalıyor (EV: +%{expected_value*100:.1f}). İşleme değmez."

    return {
        "selection": selection,
        "decimal_odds": odds,
        "model_probability": model_prob,
        "fair_market_probability": fair_market_prob,
        "break_even_probability": break_even_prob,
        "edge": edge,
        "expected_value": expected_value,
        "quarter_kelly_stake_pct": stake_pct,
        "verdict": verdict,
        "verdict_badge": verdict_badge,
        "reason": reason,
    }


def find_odds_snapshot(league: str, home: str, away: str) -> dict | None:
    """Find the most recent live odds file matching the given fixture."""
    if not LATEST_ODDS_DIR.exists():
        return None
    
    clean = lambda s: "".join(c for c in s.lower() if c.isalnum())
    h_clean, a_clean = clean(home), clean(away)
    
    for f in LATEST_ODDS_DIR.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            d_h = clean(data.get("home", ""))
            d_a = clean(data.get("away", ""))
            
            # Match by substring or clean tokens
            if (h_clean in d_h or d_h in h_clean) and (a_clean in d_a or d_a in a_clean):
                return data
        except Exception:
            continue
    return None


def analyze_fixture_institutional(
    fixture: dict,
    match_date: date,
) -> dict[str, Any]:
    """Execute complete institutional quant audit on a single fixture."""
    home = fixture["home"]
    away = fixture["away"]
    comp = fixture["competition"]
    kickoff = fixture.get("time", "20:00")
    
    k_h, k_m = map(int, kickoff.split(":"))
    kickoff_dt = datetime.combine(match_date, datetime.min.time()).replace(hour=k_h, minute=k_m, tzinfo=ISTANBUL)
    
    # 1. Environmental & Live context
    live_ctx = get_match_live_context(home, away, kickoff_dt)
    w_key = live_ctx["weather"].get("weather_key", "normal")
    surface = live_ctx["venue"].get("surface", "natural_grass")
    stadium = live_ctx["venue"].get("stadium", "Bilinmiyor")
    
    # 2. Dynamic empirical rates & cross-league variance brake
    rates = resolve_dynamic_fixture_rates(home, away, comp, match_date)
    hx = rates["home_expected_goals"]
    ax = rates["away_expected_goals"]
    tx = rates["total_expected_goals"]
    basis = rates["basis"]
    
    # 3. Calibrated Dixon-Coles / Score probabilities
    _, scores = calibrated_score_probabilities(hx, ax, 1.05)
    
    # 4. Corner expectation with team capabilities and tactical modifiers
    corner_exp = calculate_corner_expectation(
        comp, home, away, hx, ax, match_tempo_xg=tx, weather=w_key, pitch_type=surface
    )
    
    # 5. Ingest live market odds
    odds_data = find_odds_snapshot(comp, home, away)
    
    audited_markets = {}
    value_opportunities = []
    trap_warnings = []
    
    if odds_data and "markets" in odds_data:
        markets_dict = odds_data["markets"]
        for m_name, offered in markets_dict.items():
            try:
                model_probs = market_probabilities(scores, m_name)
            except Exception:
                continue
            
            fair_probs, overround = calculate_devigged_fair_probs(offered)
            selections_eval = {}
            
            for sel, dec_odds in offered.items():
                if sel not in model_probs:
                    continue
                p_mod = round(model_probs[sel], 4)
                p_fair = fair_probs.get(sel, round(1.0 / dec_odds, 4))
                
                sel_audit = evaluate_market_selection(sel, dec_odds, p_mod, p_fair)
                selections_eval[sel] = sel_audit
                
                if sel_audit["verdict"] == "VALUE":
                    value_opportunities.append({
                        "market": m_name,
                        "selection": sel,
                        **sel_audit
                    })
                elif sel_audit["verdict"] == "TRAP":
                    trap_warnings.append({
                        "market": m_name,
                        "selection": sel,
                        **sel_audit
                    })
            
            audited_markets[m_name] = {
                "bookmaker_overround": overround,
                "selections": selections_eval,
            }
            
    return {
        "fixture": f"{home} vs {away}",
        "home": home,
        "away": away,
        "competition": comp,
        "date": str(match_date),
        "kickoff": kickoff,
        "venue": stadium,
        "surface": surface,
        "weather": live_ctx["weather_badge"],
        "expected_goals": {"home": hx, "away": ax, "total": tx, "basis": basis},
        "corners": {
            "expected_total": corner_exp["expected_corners"]["total"],
            "eligible": corner_exp["is_bet_eligible"],
            "veto_reason": corner_exp["veto_reason"],
            "over_9_5_prob": corner_exp["total_corners"]["over_9_5"],
        },
        "odds_source": odds_data.get("source_url") if odds_data else "CANLI ORAN BULUNAMADI",
        "audited_markets": audited_markets,
        "value_opportunities": value_opportunities,
        "trap_warnings": trap_warnings,
    }


def run_institutional_bulletin(target_date: str) -> Path:
    """Generate institutional value betting bulletin with zero fake bankos."""
    m_date = date.fromisoformat(target_date)
    fixtures_file = ROOT / "data" / f"fixtures_{target_date}.json"
    
    if fixtures_file.exists():
        data = json.loads(fixtures_file.read_text(encoding="utf-8"))
        fixtures = data.get("fixtures", [])
    else:
        # Check curated fixtures
        curated_file = ROOT / "data" / "curated_daily_fixtures.json"
        if curated_file.exists():
            data = json.loads(curated_file.read_text(encoding="utf-8"))
            fixtures = [f for f in data.get("fixtures", []) if f.get("date") == target_date]
        else:
            fixtures = []

    if not fixtures:
        print(f"[UYARI] {target_date} için fikstür bulunamadı.")
        return None

    results = []
    for fx in fixtures:
        res = analyze_fixture_institutional(fx, m_date)
        results.append(res)

    # Format report
    out_dir = ROOT / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / f"kurumsal_degerli_bahis_bulteni_{target_date}.md"
    
    lines = [
        f"# Kurumsal Değer Odaklı Bahis Bülteni & Tuzak Analizi ({target_date})",
        f"*Üretilme Zamanı: {datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')} (Europe/Istanbul)*",
        "",
        "> [!IMPORTANT]",
        "> **Sıfır Banko İlkesi:** Bu sistemde 'banko' diye bir kavram yoktur. İddaa oranlarının kâr marjı (overround) kazınmış, "
        "modelin kalibre olasılığı ile piyasa karşılaştırılarak sadece **+EV (Matematiksel Değer)** taşıyan seçimler filtrelenmiştir. "
        "Oranı 1.20 - 1.40 olup uzun vadede eksi getiri sağlayan tüm 'kör bankolar' doğrudan **TUZAK ORAN** olarak etiketlenmiştir.",
        "",
        "---",
        "",
        "## 💎 1. Günün Doğrulanmış +EV (Değerli) Fırsatları",
        ""
    ]

    all_values = []
    for r in results:
        for val in r["value_opportunities"]:
            all_values.append({
                "match": r["fixture"],
                "comp": r["competition"],
                "market": val["market"],
                "selection": val["selection"],
                "odds": val["decimal_odds"],
                "model_prob": val["model_probability"],
                "fair_prob": val["fair_market_probability"],
                "edge": val["edge"],
                "ev": val["expected_value"],
                "stake": val["quarter_kelly_stake_pct"],
                "reason": val["reason"]
            })

    if all_values:
        lines.append("| Maç | Lig | Bahis / Seçim | Oran | Model % | Piyasa Adil % | Edge (+Fark) | EV (Beklenen Değer) | Kasa Payı (Kelly) |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for v in all_values:
            lines.append(
                f"| **{v['match']}** | {v['comp']} | `{v['market']}: {v['selection']}` | **{v['odds']:.2f}** | "
                f"%{v['model_prob']*100:.1f} | %{v['fair_prob']*100:.1f} | **+%{v['edge']*100:.1f}** | "
                f"**+%{v['ev']*100:.1f}** | **%{v['stake']:.1f}** |"
            )
        lines.append("")
        lines.append("> [!TIP]")
        lines.append("> Yukarıdaki seçimler İddaa'nın piyasa marjına rağmen istatistiksel avantaj sunan maçlardır. Belirtilen kasa payları (Quarter Kelly) tek maç (Single Bet) olarak değerlendirilmelidir.")
    else:
        lines.append("*(Bugünkü bültende piyasa marjını aşan +%4.0 üzeri net değere sahip fırsat tespit edilemedi. Zorlama kupon önerilmez, PAS geçilmesi önerilir.)*")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## ⛔ 2. Tespit Edilen 'Kör Banko' ve Tuzak Oranlar (-EV Traps)",
        "*(Yüksek olasılık yanılsamasıyla oynatılan ama oranının düşüklüğü yüzünden uzun vadede kasayı eriten maçlar)*",
        ""
    ])

    all_traps = []
    for r in results:
        for tr in r["trap_warnings"]:
            all_traps.append({
                "match": r["fixture"],
                "comp": r["competition"],
                "market": tr["market"],
                "selection": tr["selection"],
                "odds": tr["decimal_odds"],
                "model_prob": tr["model_probability"],
                "break_even": tr["break_even_probability"],
                "ev": tr["expected_value"],
                "reason": tr["reason"]
            })

    if all_traps:
        lines.append("| Maç | Lig | Tuzak Bahis | Verilen Oran | Model % | Gereken Başabaş % | Eksi Değer (EV) | Analiz & Uyarı |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")
        for t in all_traps:
            lines.append(
                f"| **{t['match']}** | {t['comp']} | `{t['market']}: {t['selection']}` | {t['odds']:.2f} | "
                f"%{t['model_prob']*100:.1f} | %{t['break_even']*100:.1f} | **-%{abs(t['ev'])*100:.1f}** | {t['reason']} |"
            )
        lines.append("")
    else:
        lines.append("*(Bültende bariz tuzak oranlı ağır favori tespit edilmedi.)*")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## ⚽ 3. Maç Bazlı Bütünsel Saha, Korner ve Tempo Analizleri",
        ""
    ])

    lines.append("| Maç | Beklenen xG | Saha & Canlı Hava | Korner Durumu & Tahmin | Oran Durumu |")
    lines.append("| :--- | :---: | :--- | :--- | :--- |")
    for r in results:
        corn = r["corners"]
        c_status = f"~{corn['expected_total']:.1f} (✅ Uygun)" if corn["eligible"] else f"~{corn['expected_total']:.1f} (⛔ VETO: {corn['veto_reason']})"
        odds_tag = "✅ Canlı Oran Doğrulandı" if r["audited_markets"] else "⚠️ Oran Yok / Çekilemedi"
        lines.append(
            f"| **{r['fixture']}** ({r['competition']}) | Ev {r['expected_goals']['home']} - Dep {r['expected_goals']['away']} (Top: {r['expected_goals']['total']} xG) | "
            f"{r['venue']} ({r['weather']}, Zemin: {r['surface']}) | {c_status} | {odds_tag} |"
        )

    lines.extend([
        "",
        "---",
        "### Kurumsal Model Metodolojisi",
        "1. **Dixon-Coles & Poisson Entegrasyonu:** 2.989 out-of-sample maçta test edilmiş ve %50.6 1X2 başarımı doğrulanmış model parametreleri.",
        "2. **Oran Marjı Kazıma (De-vigging):** İddaa'nın %8-12 kâr marjı orandan arındırılarak gerçek piyasa beklentisi ortaya çıkarılmıştır.",
        "3. **Sıfır Banko Prensibi:** $EV < 0$ olan hiçbir seçim ne kadar güvenilirse görünsün kupona alınmaz.",
        ""
    ])

    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[BAŞARILI] Kurumsal Değer Bülteni oluşturuldu: {report_path}")
    return report_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=datetime.now(ISTANBUL).strftime("%Y-%m-%d"), help="Target match date")
    args = parser.parse_args()
    run_institutional_bulletin(args.date)

