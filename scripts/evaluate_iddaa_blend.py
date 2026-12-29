"""Pre-registered evaluator for the model + live İddaa 1X2 blend experiment.

Implements PRE_REGISTRATION_IDDAA_BLEND.md verbatim using stdlib + existing
audited loaders. Enforces the strict blind look gate: no accuracy or log-loss
metrics are computed or printed until 520 eligible settled matches exist or the
season-end cutoff (2027-06-30) is reached.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dynamic_team_ratings import team_key
from evaluate_prematch_forecasts import AuditedResults, ISTANBUL, season_for
from log_iddaa_odds import LOG_DIR, same_club
from market_odds import devig_probabilities

FIRST_LOOK_MATCHES = 520
FINAL_LOOK_DATE = date(2027, 6, 30)
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 42
CI_LOW_PCT = 0.0125
CI_HIGH_PCT = 0.9875
MIN_BOOKSUM = 1.00
MAX_BOOKSUM = 1.35


def _canonical_match_key(record: dict) -> tuple[str, str, str, str]:
    kickoff_date = datetime.fromisoformat(record["kickoff"]).astimezone(ISTANBUL).date()
    fixture = record.get("fixture") or {}
    home = fixture.get("home") or record["home"]
    away = fixture.get("away") or record["away"]
    return (record["league"], season_for(kickoff_date), team_key(home), team_key(away))


def _match_audited_row(entry: dict, rows: list[dict]) -> dict | None:
    league = entry["league"]
    season = entry["season"]
    home = entry["home"]
    away = entry["away"]
    fixture = entry.get("fixture") or {}
    candidates = [r for r in rows if r.get("competition") == league and r.get("season") == season]
    if fixture.get("tff_match_id"):
        matched = [r for r in candidates if r.get("tff_match_id") == fixture["tff_match_id"]]
        return matched[0] if len(matched) == 1 else None
    matched = [r for r in candidates if same_club(home, r.get("home", "")) and same_club(away, r.get("away", ""))]
    return matched[0] if len(matched) == 1 else None


def _normalize_triple(values: list[float]) -> list[float]:
    total = sum(values)
    if total <= 0.0 or not all(math.isfinite(v) and v >= 0.0 for v in values):
        raise ValueError("Invalid probability triple")
    return [v / total for v in values]


def _quantile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        raise ValueError("Empty sample for quantile")
    pos = (len(sorted_values) - 1) * q
    low = int(math.floor(pos))
    high = int(math.ceil(pos))
    if low == high:
        return sorted_values[low]
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (pos - low)


def _date_clustered_bootstrap(
    records: list[dict],
    replicates: int = BOOTSTRAP_REPLICATES,
    seed: int = BOOTSTRAP_SEED,
) -> dict:
    clusters: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for rec in records:
        c = clusters[rec["kickoff_date"]]
        c[0] += 1.0
        c[1] += rec["delta_ll"]
        c[2] += rec["acc_diff"]
        c[3] += rec["aday_minus_oran_ll"]
    cluster_list = list(clusters.values())
    num_clusters = len(cluster_list)
    rng = random.Random(seed)
    delta_samples: list[float] = []
    acc_samples: list[float] = []
    oran_samples: list[float] = []
    for _ in range(replicates):
        n_sum = 0.0
        d_sum = 0.0
        a_sum = 0.0
        o_sum = 0.0
        for _ in range(num_clusters):
            chosen = cluster_list[rng.randrange(num_clusters)]
            n_sum += chosen[0]
            d_sum += chosen[1]
            a_sum += chosen[2]
            o_sum += chosen[3]
        delta_samples.append(d_sum / n_sum)
        acc_samples.append(a_sum / n_sum)
        oran_samples.append(o_sum / n_sum)
    delta_samples.sort()
    acc_samples.sort()
    oran_samples.sort()
    return {
        "clusters": num_clusters,
        "replicates": replicates,
        "seed": seed,
        "ci_level": 0.975,
        "delta_log_loss_ci": [_quantile(delta_samples, CI_LOW_PCT), _quantile(delta_samples, CI_HIGH_PCT)],
        "accuracy_diff_ci": [_quantile(acc_samples, CI_LOW_PCT), _quantile(acc_samples, CI_HIGH_PCT)],
        "aday_minus_oran_ll_ci": [_quantile(oran_samples, CI_LOW_PCT), _quantile(oran_samples, CI_HIGH_PCT)],
    }


def evaluate_blend(
    log_dir: Path = LOG_DIR,
    as_of: datetime | None = None,
    results: AuditedResults | None = None,
    *,
    _unblind_for_testing: bool = False,
) -> dict:
    """Evaluate pre-registered blend rules while enforcing the blind look gate."""
    current = (as_of or datetime.now(ISTANBUL)).astimezone(ISTANBUL)
    auditor = results or AuditedResults(ROOT)

    grouped: dict[tuple[str, str, str, str], dict] = {}
    run_files = sorted(log_dir.glob("*.json")) if log_dir.is_dir() else []
    for path in run_files:
        run = json.loads(path.read_text(encoding="utf-8"))
        for record in run.get("records", []):
            if "kickoff" not in record or "captured_at" not in record:
                continue
            kickoff = datetime.fromisoformat(record["kickoff"])
            captured = datetime.fromisoformat(record["captured_at"])
            if kickoff.tzinfo is None or captured.tzinfo is None or captured >= kickoff:
                continue
            market_1x2 = (record.get("markets") or {}).get("result")
            if not isinstance(market_1x2, dict) or set(market_1x2) != {"1", "X", "2"}:
                continue
            key = _canonical_match_key(record)
            slot = grouped.setdefault(key, {
                "league": key[0],
                "season": key[1],
                "home": (record.get("fixture") or {}).get("home") or record["home"],
                "away": (record.get("fixture") or {}).get("away") or record["away"],
                "fixture": record.get("fixture"),
                "last_odds": None,
                "last_forecast": None,
                "last_unavailable_reason": None,
            })
            if slot["last_odds"] is None or captured >= slot["last_odds"]["captured"]:
                slot["last_odds"] = {
                    "captured": captured,
                    "kickoff": kickoff,
                    "kickoff_date": kickoff.astimezone(ISTANBUL).date(),
                    "odds": {k: float(market_1x2[k]) for k in ("1", "X", "2")},
                }
            if record.get("fixture"):
                slot["fixture"] = record["fixture"]
            fc = record.get("forecast") or {}
            if fc.get("status") == "ready" and fc.get("probabilities") and fc.get("forecast_generated_at"):
                generated = datetime.fromisoformat(fc["forecast_generated_at"])
                if generated.tzinfo is not None and generated < kickoff:
                    if slot["last_forecast"] is None or generated >= slot["last_forecast"]["generated"]:
                        probs = fc["probabilities"]
                        slot["last_forecast"] = {
                            "generated": generated,
                            "probs": [float(probs["home_win"]), float(probs["draw"]), float(probs["away_win"])],
                        }
            elif fc.get("status") != "ready":
                slot["last_unavailable_reason"] = fc.get("reason") or "unavailable"

    counts = Counter()
    missing_forecast_reasons: Counter[str] = Counter()
    eligible_settled: list[dict] = []
    league_rows_cache: dict[str, tuple[list[dict], dict]] = {}

    for entry in grouped.values():
        odds_info = entry["last_odds"]
        if odds_info is None:
            continue
        league = entry["league"]
        if league not in league_rows_cache:
            league_rows_cache[league] = auditor.load(league)
        rows, source_meta = league_rows_cache[league]
        row = _match_audited_row(entry, rows)
        if row is None:
            counts["unmatched_result"] += 1
            continue
        flag = (row.get("quality_flag") or "").lower()
        if any(word in flag for word in ("postponed", "cancelled", "canceled", "abandoned")):
            counts["excluded_postponed_or_ineligible"] += 1
            continue
        kickoff_date_str = str(odds_info["kickoff_date"])
        ft_home = str(row.get("ft_home", "")).strip()
        ft_away = str(row.get("ft_away", "")).strip()
        if ft_home == "" and ft_away == "":
            counts["pending"] += 1
            continue
        if odds_info["kickoff"] > current:
            counts["pending"] += 1
            continue
        if row.get("prediction_eligible") != "1" or row.get("score_basis") != source_meta["allowed_score_basis"]:
            counts["excluded_postponed_or_ineligible"] += 1
            continue
        if row.get("date") != kickoff_date_str:
            counts["excluded_date_changed_after_capture"] += 1
            continue
        odds = odds_info["odds"]
        booksum = sum(1.0 / odds[k] for k in ("1", "X", "2"))
        if any(not math.isfinite(odds[k]) or odds[k] <= 1.0 for k in ("1", "X", "2")) or not (MIN_BOOKSUM <= booksum <= MAX_BOOKSUM):
            counts["excluded_overround_out_of_range"] += 1
            continue
        fc_info = entry["last_forecast"]
        if fc_info is None:
            counts["excluded_missing_forecast"] += 1
            missing_forecast_reasons[entry["last_unavailable_reason"] or "unavailable"] += 1
            continue
        if not ft_home.isdigit() or not ft_away.isdigit():
            counts["excluded_postponed_or_ineligible"] += 1
            continue
        gh, ga = int(ft_home), int(ft_away)
        actual = 0 if gh > ga else (1 if gh == ga else 2)
        counts["eligible_settled"] += 1
        eligible_settled.append({
            "league": league,
            "kickoff_date": kickoff_date_str,
            "odds": odds,
            "model_probs": fc_info["probs"],
            "actual": actual,
        })

    n_eligible = len(eligible_settled)
    look_unlocked = _unblind_for_testing or n_eligible >= FIRST_LOOK_MATCHES or current.date() >= FINAL_LOOK_DATE
    base_summary = {
        "as_of": current.isoformat(),
        "runs": len(run_files),
        "unique_matches_logged": len(grouped),
        "eligible_settled": n_eligible,
        "first_look_threshold": FIRST_LOOK_MATCHES,
        "remaining_for_first_look": max(0, FIRST_LOOK_MATCHES - n_eligible),
        "final_look_date": str(FINAL_LOOK_DATE),
        "counts": {
            "eligible_settled": counts["eligible_settled"],
            "pending": counts["pending"],
            "excluded_postponed_or_ineligible": counts["excluded_postponed_or_ineligible"],
            "excluded_date_changed_after_capture": counts["excluded_date_changed_after_capture"],
            "excluded_overround_out_of_range": counts["excluded_overround_out_of_range"],
            "excluded_missing_forecast": counts["excluded_missing_forecast"],
            "unmatched_result": counts["unmatched_result"],
        },
        "missing_forecast_reasons": dict(missing_forecast_reasons),
    }
    if not look_unlocked:
        return {
            **base_summary,
            "status": "blinded_until_look_threshold",
            "decision": None,
            "metrics": None,
        }

    if n_eligible == 0:
        return {
            **base_summary,
            "status": "no_eligible_matches",
            "decision": "NOT_SUPPORTED",
            "metrics": None,
        }

    scored_rows: list[dict] = []
    by_league: dict[str, list[dict]] = defaultdict(list)
    for rec in eligible_settled:
        shin_map, _ = devig_probabilities(rec["odds"], method="shin")
        p_oran = _normalize_triple([shin_map["1"], shin_map["X"], shin_map["2"]])
        p_model = _normalize_triple(rec["model_probs"])
        p_aday = _normalize_triple([math.sqrt(pm * po) for pm, po in zip(p_model, p_oran)])
        actual = rec["actual"]
        ll_model = -math.log(max(p_model[actual], 1e-12))
        ll_oran = -math.log(max(p_oran[actual], 1e-12))
        ll_aday = -math.log(max(p_aday[actual], 1e-12))
        acc_model = int(max(range(3), key=lambda i: p_model[i]) == actual)
        acc_aday = int(max(range(3), key=lambda i: p_aday[i]) == actual)
        item = {
            "league": rec["league"],
            "kickoff_date": rec["kickoff_date"],
            "ll_model": ll_model,
            "ll_oran": ll_oran,
            "ll_aday": ll_aday,
            "delta_ll": ll_aday - ll_model,
            "aday_minus_oran_ll": ll_aday - ll_oran,
            "acc_model": acc_model,
            "acc_aday": acc_aday,
            "acc_diff": acc_aday - acc_model,
        }
        scored_rows.append(item)
        by_league[rec["league"]].append(item)

    mean_ll_model = sum(r["ll_model"] for r in scored_rows) / n_eligible
    mean_ll_oran = sum(r["ll_oran"] for r in scored_rows) / n_eligible
    mean_ll_aday = sum(r["ll_aday"] for r in scored_rows) / n_eligible
    mean_delta_ll = sum(r["delta_ll"] for r in scored_rows) / n_eligible
    mean_aday_minus_oran = sum(r["aday_minus_oran_ll"] for r in scored_rows) / n_eligible
    mean_acc_model = sum(r["acc_model"] for r in scored_rows) / n_eligible
    mean_acc_aday = sum(r["acc_aday"] for r in scored_rows) / n_eligible
    mean_acc_diff = sum(r["acc_diff"] for r in scored_rows) / n_eligible

    boot = _date_clustered_bootstrap(scored_rows)
    decision = "ACCEPTED" if (boot["delta_log_loss_ci"][1] < 0.0 and mean_acc_diff > 0.0) else "NOT_SUPPORTED"

    league_breakdown = {
        lg: {
            "n": len(items),
            "model_log_loss": sum(r["ll_model"] for r in items) / len(items),
            "oran_log_loss": sum(r["ll_oran"] for r in items) / len(items),
            "aday_log_loss": sum(r["ll_aday"] for r in items) / len(items),
            "delta_log_loss": sum(r["delta_ll"] for r in items) / len(items),
            "accuracy_diff": sum(r["acc_diff"] for r in items) / len(items),
        }
        for lg, items in sorted(by_league.items())
    }
    return {
        **base_summary,
        "status": "evaluated",
        "decision": decision,
        "metrics": {
            "model_log_loss": mean_ll_model,
            "oran_log_loss": mean_ll_oran,
            "aday_log_loss": mean_ll_aday,
            "delta_log_loss": mean_delta_ll,
            "aday_minus_oran_ll": mean_aday_minus_oran,
            "model_accuracy": mean_acc_model,
            "aday_accuracy": mean_acc_aday,
            "accuracy_diff": mean_acc_diff,
            "bootstrap": boot,
            "by_league": league_breakdown,
        },
    }


def format_text(report: dict) -> str:
    lines = [
        f"İddaa Birleşim Deneyi Durumu: {report['status']}",
        f"Değerlendirme zamanı: {report['as_of']}",
        f"Kayıt dosyası: {report['runs']} | Tekil maç: {report['unique_matches_logged']}",
        f"Uygun sonuçlanan maç: {report['eligible_settled']} / {report['first_look_threshold']} "
        f"(ilk bakışa kalan: {report['remaining_for_first_look']})",
        f"Sayımlar: {json.dumps(report['counts'], ensure_ascii=False)}",
    ]
    if report["missing_forecast_reasons"]:
        lines.append(f"Tahmini eksik nedenleri: {json.dumps(report['missing_forecast_reasons'], ensure_ascii=False)}")
    if report["status"] == "blinded_until_look_threshold":
        lines.append("Bakış eşiği dolmadığı için (520 maç veya 2027-06-30) başarı ölçüleri kilitlidir.")
    elif report["metrics"] is not None:
        m = report["metrics"]
        lo, hi = m["bootstrap"]["delta_log_loss_ci"]
        lines += [
            f"Karar: {report['decision']}",
            f"Log-loss (taban / oran / aday): {m['model_log_loss']:.5f} / {m['oran_log_loss']:.5f} / {m['aday_log_loss']:.5f}",
            f"Birincil fark (aday - taban): {m['delta_log_loss']:+.5f} (%97,5 GA: [{lo:+.5f}, {hi:+.5f}])",
            f"İsabet farkı (aday - taban): {m['accuracy_diff']:+.4f}",
        ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=LOG_DIR)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args()
    report = evaluate_blend(log_dir=args.log_dir)
    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "text":
        print(format_text(report))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
