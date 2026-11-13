"""Chronologically compare a low-score dependence correction with the baseline.

Strength/temperature settings are selected on the preceding validation season.
Then rho is selected on that same validation season, minimizing outcome loss
subject to not worsening full-score loss. Rho=0 is always available. All test
seasons, including the ongoing 2026/27 season, remain outside parameter selection.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from evaluate_goal_model import (CURRENT_SEASON, ROOT, SLUGS, TEST_SEASONS,
    block_interval, enrich, error_slices, load_matches, metrics, plot_calibration,
    reliability, replay, season_before, select_parameters, write_csv)
from low_score_model import low_score_probabilities
from train_goal_model import brier, log_loss

RHO_GRID = (-0.20, -0.15, -0.10, -0.05, 0.0, 0.025, 0.05)
PRIMARY_FIELDS = ("log_loss", "score_log_loss", "over_2_5_brier", "btts_brier")


def correct(row: dict, temperature: float, rho: float) -> dict:
    base = enrich(row, temperature)
    if rho == 0:
        return {**base, "rho": rho}
    probabilities, scores = low_score_probabilities(
        row["expected_goals_home"], row["expected_goals_away"], temperature, rho)
    outcome = row["outcome"]
    observed_score = next((p for h, a, p in scores
                           if h == row["goals_home"] and a == row["goals_away"]), 0.0)
    over = sum(p for h, a, p in scores if h + a >= 3)
    btts = sum(p for h, a, p in scores if h > 0 and a > 0)
    maximum = max(probabilities)
    favorite = max(range(3), key=lambda index: probabilities[index])
    return {**base, "rho": rho, "probabilities": probabilities, "over_2_5": over, "btts": btts,
            "log_loss": log_loss(probabilities, outcome), "brier": brier(probabilities, outcome),
            "score_log_loss": -math.log(max(observed_score, 1e-12)),
            "over_2_5_brier": (over - int(row["goals_home"] + row["goals_away"] >= 3)) ** 2,
            "btts_brier": (btts - int(row["goals_home"] > 0 and row["goals_away"] > 0)) ** 2,
            "favorite_correct": int(favorite == outcome), "favorite_confidence": maximum,
            "surprise": probabilities[outcome] < 0.2,
            "confidence_group": "below_45" if maximum < 0.45 else "45_to_60" if maximum < 0.6 else "60_plus"}


def select_rho(validation: list[dict], temperature: float) -> tuple[float, list[dict]]:
    if not validation:
        raise ValueError("Validation predictions are required")
    seasons = {row["season"] for row in validation}
    if len(seasons) != 1:
        raise ValueError("Rho selection must receive exactly one validation season")
    candidates = []
    for rho in RHO_GRID:
        measured = metrics([correct(row, temperature, rho) for row in validation])
        candidates.append({"rho": rho, **measured})
    baseline = next(item for item in candidates if item["rho"] == 0)
    eligible = [item for item in candidates if item["score_log_loss"] <= baseline["score_log_loss"] + 1e-12
                and item["log_loss"] <= baseline["log_loss"] + 1e-12]
    selected = min(eligible, key=lambda item: (item["log_loss"], abs(item["rho"]), item["rho"]))
    return selected["rho"], candidates


def compare_fold(matches: list[dict], test_season: str, as_of: date,
                 bootstrap: int = 1000) -> tuple[dict, list[dict], list[dict]]:
    matches = [row for row in matches if row["match_date"] <= as_of]
    validation_season = season_before(test_season)
    development = [row for row in matches if row["season"] <= validation_season]
    testing = [row for row in matches if row["season"] == test_season]
    if not development or not testing:
        raise ValueError("Fold has no development or test matches")
    if max(row["match_date"] for row in development) >= min(row["match_date"] for row in testing):
        raise ValueError("Development and test dates overlap")
    selected = select_parameters(development, validation_season)
    validation = replay(development, selected["prior_goals"], selected["half_life_days"], validation_season)
    rho, candidates = select_rho(validation, selected["temperature"])
    predictions = replay(development + testing, selected["prior_goals"], selected["half_life_days"], test_season)
    baseline = [correct(row, selected["temperature"], 0) for row in predictions]
    alternative = [correct(row, selected["temperature"], rho) for row in predictions]
    before, after = metrics(baseline), metrics(alternative)
    comparisons = {}
    for field in PRIMARY_FIELDS:
        paired = [{"date": a["date"], "log_loss": a[field], "baseline_loss": b[field]}
                  for a, b in zip(alternative, baseline)]
        comparisons[field] = block_interval(paired, "baseline_loss", repetitions=bootstrap)
    for old, new in zip(baseline, alternative):
        new["baseline_log_loss"] = old["log_loss"]
        new["baseline_score_log_loss"] = old["score_log_loss"]
        new["baseline_draw_probability"] = old["probabilities"][1]
    return {"test_season": test_season, "validation_season": validation_season,
            "partial_season": test_season == CURRENT_SEASON,
            "development_through": str(max(row["match_date"] for row in development)),
            "test_from": str(min(row["match_date"] for row in testing)),
            "test_through": str(max(row["match_date"] for row in testing)),
            "selected": {**selected, "rho": rho}, "validation_candidates": candidates,
            "baseline": before, "low_score": after,
            "paired_intervals": comparisons,
            "all_four_metrics_improve": all(after[field] < before[field] - 1e-6 for field in PRIMARY_FIELDS),
            "baseline_calibration": reliability(baseline), "calibration": reliability(alternative),
            "baseline_slices": error_slices(baseline), "slices": error_slices(alternative)}, baseline, alternative


def write_report(reports: list[dict], output: Path) -> None:
    lines = ["# Beraberlik ve düşük skor modeli", "",
        "Dixon–Coles düzeltmesi 0–0, 0–1, 1–0 ve 1–1 skorlarının bağımlılığını modeller. "
        "Bütün gol ve maç sonucu olasılıkları aynı normalize edilmiş skor dağılımından türetilir.", "",
        "Takım gücü ve sıcaklık önceki doğrulama sezonunda seçilir. Ardından düşük skor katsayısı "
        "aynı doğrulama sezonunda, maç sonucu kaybını en aza indirirken tam skor kaybını kötüleştirmeme koşuluyla seçilir. "
        "Sıfır düzeltme her zaman adaydır. Test sonuçları seçimde kullanılmaz.", "",
        "Bu, mevcut takım gücü modeline bir dağılım eklentisidir; özgün makaledeki tüm regresyonun yeniden eğitimi değildir. "
        "[Yöntem: Dixon ve Coles (1997), denklem 4.2](https://doi.org/10.1111/1467-9876.00065).", "",
        "| Lig | Sezon | Maç | Katsayı | Mevcut maç sonucu kaybı | Yeni kayıp | Mevcut tam skor kaybı | Yeni kayıp |",
        "|---|---|---:|---:|---:|---:|---:|---:|"]
    for report in reports:
        for fold in report["folds"]:
            a, b = fold["baseline"], fold["low_score"]
            label = fold["test_season"] + (" (ara)" if fold["partial_season"] else "")
            lines.append(f"| {report['league']} | {label} | {a['matches']} | {fold['selected']['rho']:+.3f} | "
                         f"{a['log_loss']:.4f} | {b['log_loss']:.4f} | {a['score_log_loss']:.4f} | {b['score_log_loss']:.4f} |")
    for report in reports:
        lines += ["", f"## {report['league']}", "",
                  "| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |",
                  "|---|---|---|---:|---:|"]
        for fold in report["folds"]:
            intervals = fold["paired_intervals"]
            formatted = []
            for field in PRIMARY_FIELDS[:2]:
                interval = intervals[field]
                lo, hi = interval["ci_95"]
                formatted.append(f"{interval['mean_delta']:+.4f} [{lo:+.4f}, {hi:+.4f}]")
            lines.append(f"| {fold['test_season']} | {formatted[0]} | {formatted[1]} | "
                         f"{intervals['over_2_5_brier']['mean_delta']:+.5f} | {intervals['btts_brier']['mean_delta']:+.5f} |")
        current = report["folds"][-1]
        old, new = current["baseline_calibration"]["draw"], current["calibration"]["draw"]
        lines += ["", f"Son dönemde ortalama beraberlik olasılığı: mevcut %{100 * old['mean_probability']:.1f}, "
                  f"yeni %{100 * new['mean_probability']:.1f}; gerçekleşen %{100 * new['observed_rate']:.1f}.", ""]
        graph = f"{SLUGS[report['league']]}_current_calibration.png"
        if (output / graph).exists():
            lines += [f"![Yeni model kalibrasyonu]({graph})", ""]
    lines += ["", "## Kapsam ve yeniden üretim", "",
        "Negatif fark daha iyidir. Güven aralıkları aynı maçlardaki kayıp farklarını dört haftalık hareketli bloklarla yeniden örnekler.",
        "2026/27 devam eden sezonun ara değerlendirmesidir. Önceden incelenmiş geçmiş sonuçlarla yapılan bu karşılaştırma geriye dönüktür; "
        "yeni maçlar başlamadan kaydedilen tahminlerle ayrıca sınanmalıdır. Ana tahminlerde otomatik etkinleştirme yapılmaz.", "",
        "```powershell", "python scripts/train_low_score_model.py --league all --as-of 2026-10-28 --plots",
        "python -m unittest discover -s tests", "```", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=(*SLUGS, "all"), default="Süper Lig")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Europe/Istanbul")).date())
    parser.add_argument("--output", type=Path, default=ROOT / "reports/low_score_model")
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--plots", action="store_true")
    args = parser.parse_args()
    if args.bootstrap < 1:
        parser.error("--bootstrap must be positive")
    args.output.mkdir(parents=True, exist_ok=True)
    reports = []
    for league in SLUGS if args.league == "all" else (args.league,):
        matches, source = load_matches(league)
        folds, baseline, alternative = [], [], []
        for season in TEST_SEASONS:
            if not any(row["season"] == season and row["match_date"] <= args.as_of for row in matches):
                continue
            fold, old, new = compare_fold(matches, season, args.as_of, args.bootstrap)
            folds.append(fold)
            baseline.extend(old)
            alternative.extend(new)
        if not folds:
            parser.error("No evaluation matches before the requested date")
        report = {"model": "running_poisson_with_dixon_coles_v1", "league": league,
                  "as_of": str(args.as_of), "source": source, "rho_grid": RHO_GRID,
                  "code_sha256": {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
                      for name in ("train_low_score_model.py", "low_score_model.py", "evaluate_goal_model.py", "train_goal_model.py")},
                  "selection_rule": "Minimize validation outcome loss without worsening validation score loss; prefer rho=0 on ties",
                  "folds": folds, "baseline": metrics(baseline), "low_score": metrics(alternative),
                  "active_in_score_forecast": False,
                  "limitations": ["Retrospective comparison on already researched seasons.",
                      "No prospective accuracy or profitability claim; no player or xG features added."]}
        slug = SLUGS[league]
        (args.output / f"{slug}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_csv(args.output / f"{slug}_predictions.csv", alternative)
        if args.plots:
            plot_calibration({"league": f"{league} · düşük skor · {folds[-1]['test_season']}",
                              "calibration": folds[-1]["calibration"]}, args.output / f"{slug}_current_calibration.png")
        reports.append(report)
        print(json.dumps({"league": league, "folds": [{"season": f["test_season"], "rho": f["selected"]["rho"],
            "baseline": f["baseline"]["log_loss"], "low_score": f["low_score"]["log_loss"],
            "score_before": f["baseline"]["score_log_loss"], "score_after": f["low_score"]["score_log_loss"]}
            for f in folds]}, ensure_ascii=True), flush=True)
    write_report(reports, args.output)


if __name__ == "__main__":
    main()
