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
import csv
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
from dynamic_team_ratings import resolve_dynamic_fixture_rates, validate_cross_league_market, teams_match
from match_live_context import get_match_live_context
from market_odds import market_probabilities, load_odds
from unified_forecast import run_baseline, validate_prematch_kickoff
from evaluate_goal_model import SLUGS
from fixture_kickoffs import verified_kickoff
from low_score_model import low_score_probabilities
from train_goal_model import calibrated_score_probabilities, outcome_index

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


def generate_game_state_calibrated_scores(
    home_rate: float,
    away_rate: float,
    temperature: float = 1.05,
) -> tuple[list[float], list[tuple[int, int, float]]]:
    """Generate coherent score distribution with game-state tempo dampening & Dixon-Coles dependency.

    Incorporates empirical football realities:
    1. Dixon-Coles low-score correction: negative correlation on low scores (0-0, 1-1 boost).
    2. Favorite Lead Tempo Compression: when a heavy favorite leads, goal arrival intensity
       drops due to tactical game management / possession retention (boosting 1-0, 2-0, 2-1).
    3. Low-Tempo Grind Compression: when total match xG < 2.30, slow build-up boosts 0-0/1-0.
    """
    total_xg = home_rate + away_rate
    rho = -0.08 if total_xg < 2.5 else -0.04

    outcomes, raw_scores = low_score_probabilities(home_rate, away_rate, temperature, rho=rho)

    ratio_h = home_rate / max(away_rate, 0.35)
    ratio_a = away_rate / max(home_rate, 0.35)

    adjusted = []
    for h, a, p in raw_scores:
        factor = 1.0
        tot = h + a

        if ratio_h >= 1.5:
            intensity = min(1.0, (ratio_h - 1.5) / 1.5)
            if (h, a) in ((1, 0), (2, 0), (2, 1)):
                factor *= (1.0 + 0.15 * intensity)
            elif tot >= 5:
                factor *= (1.0 - 0.20 * intensity)
        elif ratio_a >= 1.5:
            intensity = min(1.0, (ratio_a - 1.5) / 1.5)
            if (h, a) in ((0, 1), (0, 2), (1, 2)):
                factor *= (1.0 + 0.15 * intensity)
            elif tot >= 5:
                factor *= (1.0 - 0.20 * intensity)

        if total_xg < 2.30:
            if tot <= 1:
                factor *= 1.10
            elif tot >= 4:
                factor *= 0.80

        adjusted.append((h, a, p * factor))

    tot_p = sum(p for _, _, p in adjusted)
    scores = [(h, a, p / tot_p) for h, a, p in adjusted]
    outcomes = [
        sum(p for h, a, p in scores if outcome_index(h, a) == result)
        for result in range(3)
    ]
    return outcomes, scores


def evaluate_market_selection(
    selection: str,
    odds: float,
    model_prob: float,
    fair_market_prob: float,
    market_name: str = "",
    opposite_model_prob: float | None = None,
    total_expected_goals: float | None = None,
) -> dict[str, Any]:
    """Mathematically audit a single betting selection for value, trap status, or pass."""
    break_even_prob = round(1.0 / odds, 4)
    edge = round(model_prob - fair_market_prob, 4)
    expected_value = round((model_prob * odds) - 1.0, 4)

    # 1. Directional Minority Trap Guard (Binary Markets: Over/Under, BTTS):
    # If the model's own forecast favors the opposite outcome (opposite_model_prob > model_prob
    # or model_prob < 0.50 in a two-way market), recommending this selection purely due to
    # bookmaker high decimal odds is a mechanical minority trap.
    is_minority_trap = False
    minority_trap_reason = ""

    is_binary_market = any(k in market_name for k in ("total_goals", "both_teams", "over_under")) or selection in ("under", "over", "yes", "no")
    if is_binary_market and opposite_model_prob is not None:
        if model_prob < 0.50 and opposite_model_prob > model_prob:
            is_minority_trap = True
            minority_trap_reason = (
                f"YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%{opposite_model_prob*100:.1f}) "
                f"öngörüyor. Model olasılığı (%{model_prob*100:.1f}) %50'nin altında kaldığından, "
                f"oran cazibesi ({odds:.2f}) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz."
            )

    # 2. High-Tempo Under Veto:
    # If total match expected goals >= 2.70, Under 2.5 contradicts the tempo forecast.
    if total_expected_goals is not None and total_expected_goals >= 2.70:
        if "2_5" in market_name and selection in ("under", "alt"):
            is_minority_trap = True
            minority_trap_reason = (
                f"YÜKSEK TEMPO VETOSU: Maçın toplam beklenen golü ({total_expected_goals:.2f} xG >= 2.70) "
                f"gol beklentisi yüksek bir mücadeleye işaret ediyor. 2.5 Alt seçimi yön çelişkisi nedeniyle VETO edildi."
            )

    # Verdict logic:
    # 1. Minority Trap Veto (strictly blocks high-odds minority traps against the primary prediction)
    if is_minority_trap:
        verdict = "TRAP"
        verdict_badge = "⚠️ AZINLIK TUZAĞI (VETO)"
        stake_pct = 0.0
        reason = minority_trap_reason
    # 2. High value edge: Edge >= +3.5% and EV >= +4%
    elif edge >= 0.035 and expected_value >= 0.04:
        verdict = "VALUE"
        verdict_badge = "💎 +EV DEĞERLİ BAHİS"
        stake_pct = calculate_kelly_stake(model_prob, odds, fraction=0.25)
        reason = f"Piyasa adil oranından (%{fair_market_prob*100:.1f}) +%{edge*100:.1f} daha yüksek olasılık tespit edildi. Beklenen Getiri (EV): +%{expected_value*100:.1f}."
    # 3. Trap Bet: High implied/model prob but negative EV (the classic Banko trap!)
    elif break_even_prob >= 0.55 and expected_value < 0.0:
        verdict = "TRAP"
        verdict_badge = "⛔ TUZAK ORAN (-EV)"
        stake_pct = 0.0
        reason = f"Yüksek olasılık gibi gözükse de oran ({odds:.2f}) matematiksel olarak dezavantajlıdır. EV: -%{abs(expected_value)*100:.1f}. Uzun vadede kesin kaybettirir!"
    # 4. Negative EV generally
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


def find_odds_snapshot(league: str, home: str, away: str, match_date: date,
                       kickoff: datetime) -> dict | None:
    """Find the newest validated snapshot bound to this exact fixture."""
    candidates = []
    for path in LATEST_ODDS_DIR.glob("*.json"):
        try:
            identity = json.loads(path.read_text(encoding="utf-8"))
            if not teams_match(home, identity.get("home", "")) or not teams_match(away, identity.get("away", "")):
                continue
            data = load_odds(path, league, identity["home"], identity["away"], match_date, kickoff=kickoff)
            if not data.get("event_id") or not data.get("source_fixture"):
                continue
            candidates.append(data)
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return max(candidates, key=lambda d: datetime.fromisoformat(d["captured_at"]), default=None)


def analyze_fixture_institutional(
    fixture: dict,
    match_date: date,
) -> dict[str, Any]:
    """Execute complete institutional quant audit on a single fixture."""
    home = fixture["home"]
    away = fixture["away"]
    comp = fixture["competition"]
    kickoff = fixture.get("time")
    try:
        if comp not in SLUGS:
            raise ValueError(f"No supported trained production model for {comp}")
        slug = SLUGS[comp]
        source = ROOT / (f"data/{slug}/matches_verified.csv" if slug.startswith("tff_") else "data/matches_curated.csv")
        with source.open(encoding="utf-8", newline="") as handle:
            matching = [row for row in csv.DictReader(handle)
                        if row["competition"] == comp and row["date"] == str(match_date)
                        and teams_match(home, row["home"]) and teams_match(away, row["away"])]
        if len(matching) != 1:
            raise ValueError("Fixture names/date are missing or ambiguous in the pinned source")
        forecast = run_baseline(comp, matching[0]["home"], matching[0]["away"], match_date)
        pinned = forecast.get("fixture")
        scheduled = forecast.get("scheduled_kickoff")
        if pinned and not scheduled:
            evidence = verified_kickoff(pinned)
            scheduled = evidence.get("kickoff_utc") if evidence else None
        if not pinned or not scheduled:
            raise ValueError("Model source has no verified fixture or kickoff")
        kickoff_dt = datetime.fromisoformat(scheduled)
        validate_prematch_kickoff(pinned, datetime.now(ISTANBUL), kickoff_dt)
        scores = forecast["score_distribution"]
        market_probabilities(scores, "result")
        hx, ax = (forecast["expected_goals"][side] for side in ("home", "away"))
        tx = hx + ax
        basis = forecast["model"]
        kickoff = kickoff_dt.astimezone(ISTANBUL).strftime("%H:%M")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return {"fixture": f"{home} vs {away}", "home": home, "away": away,
                "competition": comp, "date": str(match_date), "status": "unavailable",
                "reason": str(exc), "value_opportunities": [], "trap_warnings": [],
                "audited_markets": {}}

    live_ctx = get_match_live_context(home, away, kickoff_dt)
    w_key = live_ctx["weather"].get("weather_key", "unknown")
    surface = live_ctx["venue"].get("surface", "unknown")
    stadium = live_ctx["venue"].get("stadium", "Unknown")

    # 4. Corner expectation with team capabilities and tactical modifiers
    corner_exp = calculate_corner_expectation(
        comp, home, away, hx, ax, match_tempo_xg=tx, weather=w_key, pitch_type=surface
    )

    # 5. Ingest live market odds
    odds_data = find_odds_snapshot(comp, home, away, match_date, kickoff_dt)

    audited_markets = {}
    value_opportunities = []
    trap_warnings = []

    if odds_data and "markets" in odds_data:
        markets_dict = odds_data["markets"]
        opp_map = {"under": "over", "over": "under", "yes": "no", "no": "yes"}
        for m_name, offered in markets_dict.items():
            try:
                model_probs = market_probabilities(scores, m_name)
            except Exception:
                continue

            if set(offered) != set(model_probs):
                continue
            fair_probs, overround = calculate_devigged_fair_probs(offered)
            selections_eval = {}

            for sel, dec_odds in offered.items():
                if sel not in model_probs:
                    continue
                p_mod = round(model_probs[sel], 4)
                p_fair = fair_probs.get(sel, round(1.0 / dec_odds, 4))

                opp_sel = opp_map.get(sel)
                p_opp = round(model_probs[opp_sel], 4) if opp_sel and opp_sel in model_probs else None

                sel_audit = evaluate_market_selection(
                    sel,
                    dec_odds,
                    p_mod,
                    p_fair,
                    market_name=m_name,
                    opposite_model_prob=p_opp,
                    total_expected_goals=tx,
                )
                selections_eval[sel] = sel_audit

                if sel_audit["verdict"] == "VALUE":
                    value_opportunities.append({
                        "market": m_name,
                        "selection": sel,
                        **sel_audit
                    })
                elif sel_audit["verdict"] in ("TRAP", "MINORITY_TRAP"):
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
        "status": "evaluated",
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
        "odds_captured_at": odds_data.get("captured_at") if odds_data else None,
        "odds_event_id": odds_data.get("event_id") if odds_data else None,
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

    compared = sum(bool(result["audited_markets"]) for result in results)
    unavailable = sum(result.get("status") == "unavailable" for result in results)
    missing_odds = len(results) - compared - unavailable

    # Format report
    out_dir = ROOT / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / f"kurumsal_degerli_bahis_bulteni_{target_date}.md"

    lines = [
        f"# Kurumsal Değer Odaklı Bahis Bülteni & Tuzak Analizi ({target_date})",
        f"*Üretilme Zamanı: {datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')} (Europe/Istanbul)*",
        "",
        "> [!IMPORTANT]",
        "> Karşılaştırma yalnızca doğrulanmış maç öncesi oran ve eğitilmiş model çıktısı birlikte bulunduğunda yapılır. "
        "Modelin piyasa karşısındaki üstünlüğü doğrulanmış değildir; hesaplanan EV model olasılığına bağlıdır.",
        "",
        f"Kapsam: {len(results)} maç; {compared} maçta piyasa karşılaştırması; "
        f"{missing_odds} maçta kullanılabilir tam oran pazarı yok; {unavailable} maçta model/fikstür denetimi geçilemedi.",
        "",
        "---",
        "",
        "## 💎 1. Model ve piyasa araştırma karşılaştırması",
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
        lines.append("> Modelin piyasa karşısındaki avantajı doğrulanmış değildir. Hesaplar araştırma karşılaştırmasıdır.")
    elif not compared:
        lines.append("**Piyasa karşılaştırması yapılamadı.** Doğrulanmış model çıktısı ve kullanılabilir tam oran pazarı birlikte bulunamadı; değer veya kupon sonucu üretilemez.")
        lines.append("")
    else:
        lines.append("Karşılaştırılabilen maçlarda seçim koşullarını sağlayan aday bulunamadı. Oranı veya model çıktısı eksik maçlar bu sonuca dahil değildir.")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## 2. Model varsayımlarına göre elenen seçimler",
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
                f"%{t['model_prob']*100:.1f} | %{t['break_even']*100:.1f} | **%{t['ev']*100:+.1f}** | {t['reason']} |"
            )
        lines.append("")
    else:
        lines.append("Piyasa karşılaştırması yapılamadığı için elenen seçim hesabı yok." if not compared
                     else "Karşılaştırılan pazarlarda bu gruba giren seçim bulunamadı.")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## ⚽ 3. Maç Bazlı Bütünsel Saha, Korner ve Tempo Analizleri",
        ""
    ])

    lines.append("| Maç | Modelin beklediği gol | Saha ve maç saati hava tahmini | Korner bağlamı | Oran durumu |")
    lines.append("| :--- | :---: | :--- | :--- | :--- |")
    for r in results:
        if r.get("status") == "unavailable":
            lines.append(f"| **{r['fixture']}** ({r['competition']}) | Değerlendirilemedi: {r['reason'].replace(chr(10), ' ').replace('|', '/')} | — | — | — |")
            continue
        corn = r["corners"]
        c_status = (f"~{corn['expected_total']:.1f} (araştırma bağlamı; doğrulanmış korner oranı karşılaştırılmadı)"
                    if corn["eligible"] else f"~{corn['expected_total']:.1f} (⚠️ {corn['veto_reason']})")
        odds_tag = (f"[Kaynak]({r['odds_source']}); kayıt: {r.get('odds_captured_at')}; etkinlik: {r.get('odds_event_id')}"
                    if r["audited_markets"] else "⚠️ Kullanılabilir tam oran pazarı doğrulanamadı")
        lines.append(
            f"| **{r['fixture']}** ({r['competition']}, {r['kickoff']}) | Ev {r['expected_goals']['home']:.3f} - Dep {r['expected_goals']['away']:.3f} "
            f"(Top: {r['expected_goals']['total']:.3f}); [DOĞRULANMIŞ_MODEL] `{r['expected_goals']['basis']}` | "
            f"{r['venue']} ({r['weather']}, Zemin: {r['surface']}) | {c_status} | {odds_tag} |"
        )

    lines.extend([
        "",
        "---",
        "### Kurumsal Model Metodolojisi",
        "1. **Model kaynağı:** Fikstür, başlama saati, veri özeti ve güncellik denetimlerinden geçen eğitilmiş üretim modelinin skor dağılımı kullanılır.",
        "2. **Marj hesabı:** Tam pazarlarda overround = Σ(1/oran) − 1; marjdan arındırılmış piyasa olasılığı = (1/oran) / Σ(1/oran). Sabit marj varsayılmaz.",
        "3. **Beklenen değer:** EV = model olasılığı × oran − 1. Negatif EV seçimleri elenir; pozitif EV kâr garantisi değildir.",
        "4. **Veri kapsamı:** Gol beklentisi skor modelinden gelir; şut olaylarından ölçülmüş xG değildir. Korner değerleri ayrı araştırma bağlamıdır.",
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

