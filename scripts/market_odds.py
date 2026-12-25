"""Price 90-minute football markets from one calibrated score distribution.

Odds are a dated, fixture-bound input. This module does not fetch prices or
claim that the score model beats a bookmaker after margin.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo


RESULT = {"1": lambda h, a: h > a, "X": lambda h, a: h == a,
          "2": lambda h, a: h < a}
BTTS = {"yes": lambda h, a: h > 0 and a > 0,
        "no": lambda h, a: h == 0 or a == 0}


MODEL_DERIVED = "model_derived"


def is_model_derived(data: dict) -> bool:
    """True for prices computed from this project's own forecast, not read from a bookmaker."""
    return data.get("provenance") == MODEL_DERIVED


def devig_probabilities(offered_odds: dict[str, float], method: str = "proportional") -> tuple[dict[str, float], float]:
    """Remove bookmaker overround using proportional, power, or Shin (1993) devigging."""
    valid = {k: float(v) for k, v in offered_odds.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 1.0}
    if not valid:
        return {}, 0.0
    keys = list(valid.keys())
    invs = [1.0 / valid[k] for k in keys]
    inv_sum = sum(invs)
    overround = inv_sum - 1.0

    if method == "proportional" or len(keys) < 2 or inv_sum <= 1.0:
        return {k: inv / inv_sum for k, inv in zip(keys, invs)}, overround

    if method == "power":
        lo, hi = 1.0, 2.0
        while sum(inv ** hi for inv in invs) > 1.0 and hi < 64.0:
            hi *= 2.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if sum(inv ** mid for inv in invs) > 1.0:
                lo = mid
            else:
                hi = mid
        k_val = 0.5 * (lo + hi)
        probs = [inv ** k_val for inv in invs]
        norm = sum(probs)
        return {k: p / norm for k, p in zip(keys, probs)}, overround

    if method == "shin":
        def shin_probs(z: float) -> list[float]:
            denom = 2.0 * (1.0 - z)
            return [(math.sqrt(z * z + 4.0 * (1.0 - z) * (inv * inv / inv_sum)) - z) / denom for inv in invs]

        lo, hi = 0.0, 1.0 - 1e-9
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if sum(shin_probs(mid)) > 1.0:
                lo = mid
            else:
                hi = mid
        z_opt = 0.5 * (lo + hi)
        probs = shin_probs(z_opt)
        norm = sum(probs)
        return {k: p / norm for k, p in zip(keys, probs)}, overround

    raise ValueError(f"Unsupported devig method: {method}")


def market_probabilities(scores: list[tuple[int, int, float]], market: str) -> dict[str, float]:
    """Return a complete selection partition for a supported full-time market."""
    if market == "result":
        predicates = RESULT
    elif market == "both_teams_score":
        predicates = BTTS
    else:
        matched = re.fullmatch(r"(result_and_)?total_goals_([0-4])_5(_and_btts)?", market)
        team = re.fullmatch(r"team_goals_(home|away)_([0-4])_5", market)
        if matched:
            result_prefix, line, btts_suffix = matched.groups()
            threshold = int(line) + 1
            totals = {"under": lambda h, a: h + a < threshold,
                      "over": lambda h, a: h + a >= threshold}
            if result_prefix:
                predicates = {f"{result}_{side}":
                              (lambda h, a, r=result_test, t=total_test:
                               r(h, a) and t(h, a))
                              for result, result_test in RESULT.items()
                              for side, total_test in totals.items()}
            elif btts_suffix:
                predicates = {f"{side}_{answer}":
                              (lambda h, a, t=total_test, b=btts_test:
                               t(h, a) and b(h, a))
                              for side, total_test in totals.items()
                              for answer, btts_test in BTTS.items()}
            else:
                predicates = totals
        elif market == "result_and_btts":
            predicates = {f"{result}_{answer}":
                          (lambda h, a, r=result_test, b=btts_test:
                           r(h, a) and b(h, a))
                          for result, result_test in RESULT.items()
                          for answer, btts_test in BTTS.items()}
        elif team:
            side, line = team.groups()
            threshold = int(line) + 1
            goals = (lambda h, a: h) if side == "home" else (lambda h, a: a)
            predicates = {"under": lambda h, a: goals(h, a) < threshold,
                          "over": lambda h, a: goals(h, a) >= threshold}
        else:
            raise ValueError(f"Unsupported 90-minute score market: {market}")
    probabilities = {selection: sum(prob for home, away, prob in scores
                                    if predicate(home, away))
                     for selection, predicate in predicates.items()}
    if not math.isclose(sum(probabilities.values()), 1.0, abs_tol=1e-8):
        raise ValueError("Score distribution or market selection partition is incomplete")
    return probabilities


def load_odds(path: Path, league: str, home: str, away: str, match_date: date,
              kickoff: datetime | None = None, now: datetime | None = None,
              allow_historical: bool = False) -> dict:
    """Validate a fresh or archived, cited iddaa.com odds snapshot for the selected fixture."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return validate_odds(data, league, home, away, match_date, kickoff, now, allow_historical)


def validate_odds(data: dict, league: str, home: str, away: str, match_date: date,
                  kickoff: datetime | None = None, now: datetime | None = None,
                  allow_historical: bool = False) -> dict:
    """Validate in memory before any durable file is replaced."""
    if is_model_derived(data):
        raise ValueError("Model-derived prices are not bookmaker odds")
    if (data.get("league"), data.get("home"), data.get("away"), data.get("date")) != (
            league, home, away, str(match_date)):
        raise ValueError("Odds do not match the selected fixture")
    source = urlparse(data.get("source_url", ""))
    allowed_hosts = (
        "iddaa.com", "www.iddaa.com", "sportsbookv2.iddaa.com",
        "vd.mackolik.com", "mackolik.com", "www.mackolik.com",
        "misli.com", "www.misli.com",
    )
    if source.scheme != "https" or source.hostname not in allowed_hosts:
        raise ValueError("Odds snapshot needs a direct iddaa.com, mackolik.com, or misli.com HTTPS source URL")
    captured = datetime.fromisoformat(data["captured_at"])
    if captured.tzinfo is None:
        raise ValueError("Odds captured_at must include a timezone")
    current = now or datetime.now(timezone.utc)
    if not allow_historical and (captured > current or current - captured > timedelta(hours=12)):
        raise ValueError("Odds snapshot is future-dated or older than 12 hours")
    elif allow_historical and captured > current:
        raise ValueError("Odds snapshot cannot be future-dated")
    if captured.astimezone(ZoneInfo("Europe/Istanbul")).date() > match_date:
        raise ValueError("Odds snapshot cannot postdate the fixture")
    if kickoff is not None:
        stored = datetime.fromisoformat(data.get("kickoff", ""))
        if kickoff.tzinfo is None or stored.tzinfo is None or stored != kickoff:
            raise ValueError("Odds kickoff does not match verified fixture kickoff")
        if stored.astimezone(ZoneInfo("Europe/Istanbul")).date() != match_date:
            raise ValueError("Odds kickoff contradicts fixture date")
        if captured >= kickoff:
            raise ValueError("Odds snapshot must predate kickoff")
    evidence = data.get("source_fixture")
    if evidence is not None:
        from dynamic_team_ratings import teams_match
        if source.hostname == "sportsbookv2.iddaa.com" and source.path != f"/sportsbook/event/{data.get('event_id')}":
            raise ValueError("Odds source URL does not identify the selected event")
        if (not data.get("event_id") or str(evidence.get("event_id")) != str(data["event_id"])
                or evidence.get("league") != league
                or not teams_match(home, evidence.get("home", ""))
                or not teams_match(away, evidence.get("away", ""))
                or evidence.get("date") != str(match_date)
                or datetime.fromisoformat(evidence.get("kickoff", "")) != datetime.fromisoformat(data["kickoff"])):
            raise ValueError("Provider fixture evidence contradicts odds identity")
    markets = data.get("markets")
    if not isinstance(markets, dict) or not markets:
        raise ValueError("Odds snapshot needs at least one market")
    for market, offered in markets.items():
        selections = market_probabilities([(0, 0, 1.0)], market).keys()
        if not isinstance(offered, dict) or not offered:
            raise ValueError(f"Empty odds market: {market}")
        for selection, decimal_odds in offered.items():
            if selection not in selections:
                raise ValueError(f"Unknown selection {selection} for {market}")
            if (not isinstance(decimal_odds, (int, float)) or isinstance(decimal_odds, bool)
                    or not math.isfinite(decimal_odds) or decimal_odds <= 1.0):
                raise ValueError("Decimal odds must be finite numbers greater than 1")
    return data


def compare_odds(scores: list[tuple[int, int, float]], snapshot: dict) -> dict:
    """Show break-even math and bookmaker margin; leave sparse markets partial."""
    from compound_bet_filter import evaluate_compound_bet

    output = {}
    for market, offered in snapshot["markets"].items():
        model = market_probabilities(scores, market)
        complete = set(offered) == set(model)
        booksum = sum(1.0 / decimal for decimal in offered.values())
        selections = {}
        for selection, decimal in offered.items():
            sel_dict = {
                "decimal_odds": decimal,
                "model_probability": round(model[selection], 4),
                "break_even_probability": round(1.0 / decimal, 4),
                "model_minus_break_even": round(model[selection] - 1.0 / decimal, 4),
                "model_expected_return_per_unit": round(model[selection] * decimal - 1.0, 4),
                "no_vig_market_probability": round((1.0 / decimal) / booksum, 4)
                if complete else None,
            }
            comp_eval = evaluate_compound_bet(scores, market, selection, decimal)
            if comp_eval.get("is_compound"):
                sel_dict["compound_veto"] = not comp_eval["approved"]
                sel_dict["compound_verdict"] = comp_eval["verdict"]
                sel_dict["risk_inflation"] = comp_eval.get("risk_inflation")
                sel_dict["p_secondary_given_primary"] = comp_eval.get("p_secondary_given_primary")
            selections[selection] = sel_dict

        output[market] = {
            "complete_market": complete,
            "bookmaker_overround": round(booksum - 1.0, 4) if complete else None,
            "selections": selections,
        }
    return {"source_url": snapshot["source_url"], "captured_at": snapshot["captured_at"],
            "markets": output,
            "scope_note": "Research comparison only. Model edge is unverified against odds; "
                          "prices and team news can change before kickoff."}


def main() -> None:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--odds", type=Path, required=True, help="Path to validated odds JSON file")
    parser.add_argument("--forecast", type=Path, required=True, help="Path to prematch forecast JSON file")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    args = parser.parse_args()

    forecast_data = json.loads(args.forecast.read_text(encoding="utf-8"))
    scores = forecast_data.get("scores")
    if not scores:
        sys.exit(f"Forecast file {args.forecast} contains no score distribution.")

    odds_data = load_odds(
        args.odds,
        forecast_data["league"],
        forecast_data["home"],
        forecast_data["away"],
        date.fromisoformat(forecast_data["date"]),
        allow_historical=True,
    )

    comparison = compare_odds(scores, odds_data)

    if args.format == "json":
        print(json.dumps(comparison, ensure_ascii=False, indent=2))
        return

    print("=" * 80)
    print(f"PİYASA ORAN VE MODEL KARŞILAŞTIRMASI: {forecast_data['home']} – {forecast_data['away']}")
    print(f"Lig/Tarih   : {forecast_data['league']} | {forecast_data['date']}")
    print(f"Kaynak URL  : {comparison['source_url']}")
    print(f"Kayıt Zamanı: {comparison['captured_at']}")
    print("=" * 80)

    for m_name, m_info in comparison["markets"].items():
        overround = m_info["bookmaker_overround"]
        ov_str = f"+%{overround*100:.1f} marj" if overround is not None else "Kısmi pazar"
        print(f"\n[Pazar: {m_name}] ({ov_str})")
        print(f"{'Seçim':<12} {'Oran':<8} {'Model P':<10} {'Başabaş (1/O)':<14} {'Marjsız P':<12} {'Beklenen Getiri':<15}")
        print("-" * 75)
        for sel, vals in m_info["selections"].items():
            novig_str = f"%{vals['no_vig_market_probability']*100:.1f}" if vals['no_vig_market_probability'] is not None else "-"
            edge = vals["model_expected_return_per_unit"]
            edge_str = f"%{edge*100:+.1f}"
            print(f"{sel:<12} {vals['decimal_odds']:<8.2f} %{vals['model_probability']*100:<9.1f} %{vals['break_even_probability']*100:<13.1f} {novig_str:<12} {edge_str:<15}")

    print("\n" + comparison["scope_note"])


if __name__ == "__main__":
    main()
