"""Three-way chronological comparison of baseline, fixed rho and daily mixture.

Each test season starts with an unobserved mixture; it only learns from earlier
test dates. Design constants are not optimized using any test results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from adaptive_score_model import AdaptiveScoreMixture, RHO_GRID
from evaluate_goal_model import (ROOT, SLUGS, TEST_SEASONS, CURRENT_SEASON, block_interval,
    error_slices, load_matches, metrics, plot_calibration, reliability, replay,
    season_before, select_parameters, write_csv)
from train_goal_model import brier, log_loss, run
from train_low_score_model import PRIMARY_FIELDS, correct, select_rho


def enrich_mixture(row: dict, temperature: float, forecast: dict) -> dict:
    base = correct(row, temperature, 0)
    base.pop("rho")  # A mixture has expert weights, not a single fixed rho.
    probabilities, scores = forecast["probabilities"], forecast["scores"]
    actual = next((p for h, a, p in scores if h == row["goals_home"] and a == row["goals_away"]), 0)
    over = sum(p for h, a, p in scores if h + a >= 3)
    btts = sum(p for h, a, p in scores if h > 0 and a > 0)
    maximum = max(probabilities)
    return {**base, "probabilities": probabilities, "over_2_5": over, "btts": btts,
        "log_loss": log_loss(probabilities, row["outcome"]), "brier": brier(probabilities, row["outcome"]),
        "score_log_loss": -math.log(max(actual, 1e-12)),
        "over_2_5_brier": (over - int(row["goals_home"] + row["goals_away"] >= 3)) ** 2,
        "btts_brier": (btts - int(row["goals_home"] > 0 and row["goals_away"] > 0)) ** 2,
        "favorite_correct": int(max(range(3), key=lambda i: probabilities[i]) == row["outcome"]),
        "favorite_confidence": maximum, "surprise": probabilities[row["outcome"]] < 0.2,
        "confidence_group": "below_45" if maximum < 0.45 else "45_to_60" if maximum < 0.6 else "60_plus",
        "expert_weights": forecast["weights"], "effective_games_before_match": forecast["effective_games"],
        "mean_rho": sum(w * rho for w, rho in zip(forecast["weights"], RHO_GRID))}


def replay_mixture(predictions: list[dict], temperature: float) -> tuple[list[dict], AdaptiveScoreMixture]:
    model = AdaptiveScoreMixture()
    groups = defaultdict(list)
    for row in predictions:
        groups[row["date"]].append(row)
    results = []
    for day_string in sorted(groups):
        day = date.fromisoformat(day_string)
        likelihoods = []
        for row in sorted(groups[day_string], key=lambda item: (item["home"], item["away"])):
            forecast = model.forecast(day, row["expected_goals_home"], row["expected_goals_away"], temperature)
            results.append(enrich_mixture(row, temperature, forecast))
            likelihoods.append([next((p for h, a, p in scores
                                if h == row["goals_home"] and a == row["goals_away"]), 0)
                                for scores in forecast["experts"]])
        model.observe_day(day, likelihoods)
    return results, model


def compare_fold(matches: list[dict], season: str, as_of: date, bootstrap: int = 1000) -> tuple[dict, list[dict], dict]:
    matches = [row for row in matches if row["match_date"] <= as_of]
    validation_season = season_before(season)
    development = [row for row in matches if row["season"] <= validation_season]
    testing = [row for row in matches if row["season"] == season]
    if not development or not testing:
        raise ValueError("Development and test matches are required")
    if max(row["match_date"] for row in development) >= min(row["match_date"] for row in testing):
        raise ValueError("Development and test dates overlap")
    selected = select_parameters(development, validation_season)
    validation = replay(development, selected["prior_goals"], selected["half_life_days"], validation_season)
    rho, _ = select_rho(validation, selected["temperature"])
    predictions = replay(development + testing, selected["prior_goals"], selected["half_life_days"], season)
    baseline = [correct(row, selected["temperature"], 0) for row in predictions]
    fixed = [correct(row, selected["temperature"], rho) for row in predictions]
    adaptive, mixture = replay_mixture(predictions, selected["temperature"])
    # Every comparator uses the identical fixture order.
    key = lambda row: (row["date"], row["home"], row["away"])
    if list(map(key, adaptive)) != list(map(key, baseline)):
        raise ValueError("Comparator fixtures differ")
    intervals = {}
    for name, comparator in (("baseline", baseline), ("fixed", fixed)):
        intervals[name] = {field: block_interval(
            [{"date": a["date"], "log_loss": a[field], "comparator": b[field]}
             for a, b in zip(adaptive, comparator)], "comparator", bootstrap) for field in PRIMARY_FIELDS}
    for row, old, constant in zip(adaptive, baseline, fixed):
        row["baseline_log_loss"] = old["log_loss"]
        row["fixed_log_loss"] = constant["log_loss"]
        row["baseline_score_log_loss"] = old["score_log_loss"]
        row["fixed_score_log_loss"] = constant["score_log_loss"]
    fold = {"test_season": season, "validation_season": validation_season,
        "partial_season": season == CURRENT_SEASON, "selected": {**selected, "fixed_rho": rho},
        "development_through": str(max(row["match_date"] for row in development)),
        "test_from": predictions[0]["date"], "test_through": predictions[-1]["date"],
        "baseline": metrics(baseline), "fixed": metrics(fixed), "adaptive": metrics(adaptive),
        "paired_intervals": intervals, "calibration": reliability(adaptive),
        "slices": error_slices(adaptive), "final_mixture_state": mixture.export(),
        "baseline_calibration": reliability(baseline), "fixed_calibration": reliability(fixed)}
    return fold, adaptive, mixture.export()


def write_report(reports: list[dict], output: Path) -> None:
    lines = ["# Güncellenen düşük skor birleşimi", "",
        "Sıfır düzeltme dahil yedi skor dağılımı birleştirildi. Her günün ağırlıkları o günün bütün maçlarından önce sabitlenir; "
        "gün tamamlandıktan sonra gerçekleşen tam skorların olasılıklarıyla güncellenir.", "",
        "Kurallar testler çalıştırılmadan sabitlendi: önsel ağırlığın %80'i mevcut modelde, kalanı diğer altı katsayıda; "
        "kanıtın yarı ömrü 90 gün; 30 etkili maçlık küçültme. Sezon başlangıcında birleşim mevcut modelle aynıdır. "
        "Bunlar tasarım tercihleridir; en iyi ayarlar oldukları gösterilmedi.", "",
        "Takım gücü, sıcaklık ve karşılaştırmadaki sabit katsayı yalnız önceki doğrulama sezonunda seçilir. "
        "Birleşim test sezonunda yalnız önceki günlerin sonuçlarından öğrenir. Her test sezonu sıfır gözlemle başlar.", "",
        "| Lig | Sezon | Maç | Mevcut sonuç kaybı | Sabit düzeltme | Güncellenen birleşim | Mevcut tam skor kaybı | Birleşim tam skor kaybı |",
        "|---|---|---:|---:|---:|---:|---:|---:|"]
    for report in reports:
        for fold in report["folds"]:
            base, fixed, new = fold["baseline"], fold["fixed"], fold["adaptive"]
            label = fold["test_season"] + (" (ara)" if fold["partial_season"] else "")
            lines.append(f"| {report['league']} | {label} | {base['matches']} | {base['log_loss']:.4f} | "
                f"{fixed['log_loss']:.4f} | {new['log_loss']:.4f} | {base['score_log_loss']:.4f} | {new['score_log_loss']:.4f} |")
    for report in reports:
        lines += ["", f"## {report['league']}", "",
            "| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |",
            "|---|---|---|"]
        for fold in report["folds"]:
            cells = []
            for name in ("baseline", "fixed"):
                interval = fold["paired_intervals"][name]["log_loss"]
                lo, hi = interval["ci_95"]
                cells.append(f"{interval['mean_delta']:+.5f} [{lo:+.5f}, {hi:+.5f}]")
            lines.append(f"| {fold['test_season']} | {cells[0]} | {cells[1]} |")
        graph = f"{SLUGS[report['league']]}_current_calibration.png"
        if (output / graph).exists():
            lines += ["", f"![Birleşim kalibrasyonu]({graph})"]
    lines += ["", "## Kapsam", "",
        "Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla hesaplanan yaklaşık belirsizlik ölçüleridir. "
        "2026/27 ara değerlendirmesi geriye dönüktür; daha önce incelenmiş sonuçlar yeni ileriye dönük kanıt sayılmaz.",
        "Ana model otomatik değiştirilmez. Gelecek tahminler için model ve veri sürümüyle maç öncesi arşivleme ayrıca desteklenir.", "",
        "```powershell", "python scripts/train_adaptive_score_model.py --league all --as-of 2026-10-28 --plots",
        "python -m unittest discover -s tests", "```", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=(*SLUGS, "all"), default="Süper Lig")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Europe/Istanbul")).date())
    parser.add_argument("--output", type=Path, default=ROOT / "reports/adaptive_score_model")
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--plots", action="store_true")
    args = parser.parse_args()
    if args.bootstrap < 1:
        parser.error("--bootstrap must be positive")
    args.output.mkdir(parents=True, exist_ok=True)
    reports = []
    for league in SLUGS if args.league == "all" else (args.league,):
        matches, source = load_matches(league)
        folds, predictions, final_state = [], [], None
        for season in TEST_SEASONS:
            if not any(row["season"] == season and row["match_date"] <= args.as_of for row in matches):
                continue
            fold, rows, final_state = compare_fold(matches, season, args.as_of, args.bootstrap)
            folds.append(fold)
            predictions.extend(rows)
        if not folds:
            parser.error("No evaluated matches before requested date")
        code = {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest() for name in (
            "adaptive_score_model.py", "train_adaptive_score_model.py", "low_score_model.py", "train_low_score_model.py",
            "evaluate_goal_model.py", "train_goal_model.py")}
        report = {"model": "daily_shrunk_score_mixture_v1", "league": league, "as_of": str(args.as_of),
            "source": source, "code_sha256": code, "folds": folds, "metrics": metrics(predictions),
            "active_in_score_forecast": False, "interpretation": "Retrospective prequential comparison; constants not tuned on test outcomes."}
        slug = SLUGS[league]
        (args.output / f"{slug}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_csv(args.output / f"{slug}_predictions.csv", predictions)
        # Export a reproducible research state only when the current season was evaluated.
        if folds[-1]["test_season"] == CURRENT_SEASON:
            chosen = folds[-1]["selected"]
            history = [row for row in matches if row["match_date"] <= args.as_of and row["season"] <= CURRENT_SEASON]
            _, leagues = run(history, chosen["prior_goals"], chosen["half_life_days"], (league,))
            artifact = {"model": report["model"], "league": league, "as_of": str(args.as_of), "source": source,
                "code_sha256": code, "temperature": chosen["temperature"], "state": leagues[league].export(),
                "mixture": final_state, "research_only": True, "evaluation": f"{slug}.json"}
            (args.output / f"{slug}_model.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.plots:
            plot_calibration({"league": f"{league} · birleşim · {folds[-1]['test_season']}",
                              "calibration": folds[-1]["calibration"]}, args.output / f"{slug}_current_calibration.png")
        reports.append(report)
        print(json.dumps({"league": league, "folds": [{"season": fold["test_season"],
            "baseline": fold["baseline"]["log_loss"], "fixed": fold["fixed"]["log_loss"],
            "adaptive": fold["adaptive"]["log_loss"]} for fold in folds]}, ensure_ascii=True), flush=True)
    write_report(reports, args.output)


if __name__ == "__main__":
    main()
