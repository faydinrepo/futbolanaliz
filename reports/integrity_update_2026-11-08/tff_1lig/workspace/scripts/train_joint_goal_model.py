"""Evaluate joint attack/defense estimation and predictive uncertainty.

Hyperparameters and baseline blend are selected only on the preceding season.
Refits occur on the first scored date of each month, using strictly earlier
results. Baseline evaluation artifacts are checked and reused for comparability.
NumPy and SciPy are required; production artifacts are never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from evaluate_goal_model import (ROOT, SLUGS, CURRENT_SEASON, TEST_SEASONS, block_interval,
    enrich, error_slices as evaluation_slices, load_matches, metrics as evaluation_metrics,
    plot_calibration, reliability, replay, season_before, write_csv)
from joint_goal_model import JointGoalModel
from train_goal_model import GOAL_LIMIT, brier, log_loss, temperature_scale

HALF_LIVES = (180.0, 365.0, 730.0)
PRECISIONS = (5.0, 15.0, 40.0)
TEMPERATURES = (0.85, 1.0, 1.15)
BLENDS = (0.25, 0.5, 0.75, 1.0)


def metrics(rows: list[dict]) -> dict:
    measured = evaluation_metrics(rows)
    # A changed goal-rate model has no single "raw versus calibrated" baseline.
    for field in ("raw_log_loss", "calibration_delta_log_loss"):
        measured.pop(field, None)
    return measured


def error_slices(rows: list[dict]) -> dict:
    slices = evaluation_slices(rows)
    for groups in slices.values():
        for measured in groups.values():
            measured.pop("raw_log_loss", None)
            measured.pop("calibration_delta_log_loss", None)
    return slices


def features(matrix: np.ndarray, row: dict) -> dict:
    home, away = np.indices(matrix.shape)
    masks = (home > away, home == away, home < away)
    gh, ga = row["goals_home"], row["goals_away"]
    return {"outcomes": np.array([matrix[mask].sum() for mask in masks]),
            "cell": float(matrix[gh, ga]) if gh < matrix.shape[0] and ga < matrix.shape[1] else 0.0,
            "over_by_result": np.array([matrix[mask & (home + away >= 3)].sum() for mask in masks]),
            "btts_by_result": np.array([matrix[mask & (home > 0) & (away > 0)].sum() for mask in masks])}


def joint_replay(matches: list[dict], season: str, half_life: float, precision: float) -> list[dict]:
    groups = defaultdict(list)
    for row in matches:
        if row["season"] == season:
            groups[row["date"][:7]].append(row)
    output = []
    for month in sorted(groups):
        rows = sorted(groups[month], key=lambda row: (row["date"], row["home"], row["away"]))
        cutoff = rows[0]["match_date"]
        history = [row for row in matches if row["match_date"] < cutoff]
        model = JointGoalModel(half_life, precision).fit(history, cutoff)
        for row in rows:
            point = model.forecast(row["home"], row["away"], row["match_date"], False)
            uncertain = model.forecast(row["home"], row["away"], row["match_date"], True)
            output.append({"key": (row["date"], row["home"], row["away"]),
                "point": features(point["matrix"], row), "uncertain": features(uncertain["matrix"], row),
                "fitted_before": point["fitted_before"], "latest_training_result": point["latest_training_result"],
                "retained_mass": min(point["retained_mass"], uncertain["retained_mass"]),
                "log_rate_covariance": uncertain["log_rate_covariance"]})
    return output


def mixture_predictions(raw: list[dict], baseline: list[dict], setting: dict) -> list[dict]:
    if len(raw) != len(baseline):
        raise ValueError("Joint and baseline fixture counts differ")
    output = []
    weight, temperature = setting["blend"], setting["temperature"]
    if not math.isfinite(weight) or not 0 <= weight <= 1 or not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid joint mixture weight or temperature")
    variant = "uncertain" if setting["uncertainty"] else "point"
    for item, base in zip(raw, baseline):
        if item["key"] != (base["date"], base["home"], base["away"]):
            raise ValueError("Joint and baseline fixtures differ")
        if weight == 0:
            output.append({**base, "joint_blend": 0, "baseline_log_loss": base["log_loss"],
                           "baseline_score_log_loss": base["score_log_loss"],
                           "joint_fitted_before": None, "joint_latest_training_result": None,
                           "retained_joint_mass": None, "joint_temperature": None, "joint_uncertainty": None})
            continue
        feature = item[variant]
        outcomes = feature["outcomes"]
        calibrated = np.array(temperature_scale(outcomes.tolist(), temperature))
        multipliers = calibrated / outcomes
        base_p = np.array(base["probabilities"])
        probabilities = ((1 - weight) * base_p + weight * calibrated).tolist()
        baseline_cell = math.exp(-base["score_log_loss"]) if max(base["goals_home"], base["goals_away"]) <= GOAL_LIMIT else 0
        actual = ((1 - weight) * baseline_cell
                  + weight * feature["cell"] * multipliers[base["outcome"]])
        over = float((1 - weight) * base["over_2_5"] + weight * np.dot(feature["over_by_result"], multipliers))
        btts = float((1 - weight) * base["btts"] + weight * np.dot(feature["btts_by_result"], multipliers))
        confidence = max(probabilities)
        output.append({**base, "probabilities": probabilities, "over_2_5": over, "btts": btts,
            "log_loss": log_loss(probabilities, base["outcome"]), "brier": brier(probabilities, base["outcome"]),
            "score_log_loss": -math.log(max(actual, 1e-12)),
            "over_2_5_brier": (over - int(base["goals_home"] + base["goals_away"] >= 3)) ** 2,
            "btts_brier": (btts - int(base["goals_home"] > 0 and base["goals_away"] > 0)) ** 2,
            "favorite_correct": int(max(range(3), key=lambda i: probabilities[i]) == base["outcome"]),
            "favorite_confidence": confidence, "surprise": probabilities[base["outcome"]] < 0.2,
            "confidence_group": "below_45" if confidence < 0.45 else "45_to_60" if confidence < 0.6 else "60_plus",
            "joint_fitted_before": item["fitted_before"], "joint_latest_training_result": item["latest_training_result"],
            "retained_joint_mass": item["retained_mass"], "joint_blend": weight,
            "joint_temperature": temperature, "joint_uncertainty": setting["uncertainty"],
            "baseline_log_loss": base["log_loss"], "baseline_score_log_loss": base["score_log_loss"]})
    return output


def select_joint(development: list[dict], validation: str, baseline: list[dict]) -> tuple[dict, list[dict]]:
    if any(row["season"] > validation for row in development):
        raise ValueError("Joint selection received test-season data")
    if not baseline or any(row["season"] != validation for row in baseline):
        raise ValueError("Baseline must contain only validation predictions")
    base_metrics = metrics(baseline)
    null = {"half_life_days": 365.0, "team_precision": 15.0, "uncertainty": False,
            "temperature": 1.0, "blend": 0.0}
    candidates = [{**null, "validation": base_metrics, "eligible": True}]
    for half_life in HALF_LIVES:
        for precision in PRECISIONS:
            raw = joint_replay(development, validation, half_life, precision)
            for uncertainty in (False, True):
                for temperature in TEMPERATURES:
                    for weight in BLENDS:
                        setting = {"half_life_days": half_life, "team_precision": precision,
                                   "uncertainty": uncertainty, "temperature": temperature, "blend": weight}
                        measured = metrics(mixture_predictions(raw, baseline, setting))
                        eligible = measured["score_log_loss"] <= base_metrics["score_log_loss"] + 1e-12
                        candidates.append({**setting, "validation": measured, "eligible": eligible})
    chosen = min((item for item in candidates if item["eligible"]),
                 key=lambda item: (item["validation"]["log_loss"], item["blend"], item["uncertainty"]))
    return {key: chosen[key] for key in null}, candidates


def compare_fold(matches: list[dict], season: str, as_of: date, reference: dict, bootstrap: int):
    matches = [row for row in matches if row["match_date"] <= as_of]
    validation = season_before(season)
    development = [row for row in matches if row["season"] <= validation]
    testing = [row for row in matches if row["season"] == season]
    if not development or not testing or max(r["match_date"] for r in development) >= min(r["match_date"] for r in testing):
        raise ValueError("Invalid chronological development/test split")
    base_settings = reference["selected"]
    base_validation = [enrich(row, base_settings["temperature"]) for row in replay(
        development, base_settings["prior_goals"], base_settings["half_life_days"], validation)]
    chosen, candidates = select_joint(development, validation, base_validation)
    baseline = [enrich(row, base_settings["temperature"]) for row in replay(
        development + testing, base_settings["prior_goals"], base_settings["half_life_days"], season)]
    if abs(metrics(baseline)["log_loss"] - reference["metrics"]["log_loss"]) > 1e-10:
        raise ValueError("Baseline replay differs from the pinned evaluation")
    if chosen["blend"] == 0:
        raw = [{"key": (row["date"], row["home"], row["away"])} for row in baseline]
        predictions = mixture_predictions(raw, baseline, chosen)
    else:
        raw = joint_replay(development + testing, season, chosen["half_life_days"], chosen["team_precision"])
        predictions = mixture_predictions(raw, baseline, chosen)
    intervals = {field: block_interval([{"date": new["date"], "log_loss": new[field], "old": old[field]}
        for new, old in zip(predictions, baseline)], "old", bootstrap) for field in (
            "log_loss", "score_log_loss", "over_2_5_brier", "btts_brier")}
    return {"test_season": season, "validation_season": validation, "partial_season": season == CURRENT_SEASON,
            "baseline_settings": base_settings, "selected": chosen, "candidate_count": len(candidates),
            "validation_candidates": candidates, "baseline": metrics(baseline), "joint": metrics(predictions),
            "paired_intervals": intervals, "calibration": reliability(predictions),
            "slices": error_slices(predictions)}, predictions


def write_report(reports: list[dict], output: Path) -> None:
    lines = ["# Ortak hücum/savunma modeli ve belirsizlik", "",
        "Ev ve deplasman gol ortalamaları ortak, düzenlileştirilmiş Poisson olabilirliğiyle öğrenilir. "
        "Takım güçleri Gaussian önsellerle küçültülür; eski maçların ağırlığı zamanla azalır. "
        "Ters Hessian yerel parametre belirsizliğini yaklaşıklar; 3×3 Gauss–Hermite integrali bunu skor dağılımına taşır.", "",
        "Bu, tam Bayesçi örnekleme veya kusursuz tahmin iddiası değildir. "
        "[Hiyerarşik futbol modeli araştırması: Baio ve Blangiardo](https://doi.org/10.1080/02664760802684177). "
        "[Sayısal optimizasyon: SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html).", "",
        "Her test sezonunda ayarlar yalnız önceki doğrulama sezonunda seçildi. Sıfır birleşim her zaman adaydır. "
        "Aylık yeniden eğitim, o ayın ilk değerlendirilen maç tarihinden kesinlikle önceki sonuçları kullanır. "
        "Ay içinde yeni sonuçlar bir sonraki yeniden eğitime kadar modele eklenmez.", "",
        "| Lig | Sezon | Maç | Yeni model ağırlığı | Belirsizlik | Mevcut sonuç kaybı | Yeni sonuç kaybı | Mevcut tam skor | Yeni tam skor |",
        "|---|---|---:|---:|---|---:|---:|---:|---:|"]
    for report in reports:
        for fold in report["folds"]:
            a, b, chosen = fold["baseline"], fold["joint"], fold["selected"]
            label = fold["test_season"] + (" (ara)" if fold["partial_season"] else "")
            lines.append(f"| {report['league']} | {label} | {a['matches']} | {chosen['blend']:.2f} | "
                f"{'evet' if chosen['uncertainty'] else 'hayır'} | {a['log_loss']:.5f} | {b['log_loss']:.5f} | "
                f"{a['score_log_loss']:.5f} | {b['score_log_loss']:.5f} |")
    for report in reports:
        lines += ["", f"## {report['league']}", "",
            "| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |", "|---|---|---|"]
        for fold in report["folds"]:
            cells = []
            for field in ("log_loss", "score_log_loss"):
                interval = fold["paired_intervals"][field]
                cells.append(f"{interval['mean_delta']:+.5f} [{interval['ci_95'][0]:+.5f}, {interval['ci_95'][1]:+.5f}]")
            lines.append(f"| {fold['test_season']} | {cells[0]} | {cells[1]} |")
        graph = f"{SLUGS[report['league']]}_current_calibration.png"
        if (output / graph).exists():
            lines += ["", f"![Kalibrasyon]({graph})"]
    lines += ["", "Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla yaklaşık hesaplanır. "
        "Sezonlar daha önce incelendiği için sonuçlar geriye dönük araştırmadır; 2026/27 bir ara değerlendirmedir. "
        "Ölçülmemiş yeni maçlar için önceden kaydedilmiş tahminler ayrıca gerekir. Ana tahmin modeli otomatik değiştirilmez.", "",
        "```powershell", "python scripts/train_joint_goal_model.py --league all --as-of 2026-10-28 --plots",
        "python -m unittest discover -s tests", "```", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=(*SLUGS, "all"), default="Süper Lig")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Europe/Istanbul")).date())
    parser.add_argument("--output", type=Path, default=ROOT / "reports/joint_goal_model")
    parser.add_argument("--reference-directory", type=Path, default=ROOT / "reports/model_evaluation")
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--plots", action="store_true")
    args = parser.parse_args()
    if args.bootstrap < 1:
        parser.error("--bootstrap must be positive")
    args.output.mkdir(parents=True, exist_ok=True)
    reports = []
    for league in SLUGS if args.league == "all" else (args.league,):
        matches, source = load_matches(league)
        reference_path = args.reference_directory / f"{SLUGS[league]}.json"
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        if reference["source"] != source or reference["as_of"] != str(args.as_of):
            parser.error("Rebuild the reference evaluation for the same source and cutoff")
        for name, digest in reference["code_sha256"].items():
            if hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest() != digest:
                parser.error("Reference evaluation code changed; rebuild it")
        folds, predictions = [], []
        for old in reference["folds"]:
            fold, rows = compare_fold(matches, old["test_season"], args.as_of, old, args.bootstrap)
            folds.append(fold)
            predictions.extend(rows)
            print(json.dumps({"league": league, "season": fold["test_season"], "selected": fold["selected"],
                "baseline": fold["baseline"]["log_loss"], "joint": fold["joint"]["log_loss"],
                "score_before": fold["baseline"]["score_log_loss"], "score_after": fold["joint"]["score_log_loss"]}, ensure_ascii=True), flush=True)
        code = {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
                for name in ("joint_goal_model.py", "train_joint_goal_model.py", "evaluate_goal_model.py", "train_goal_model.py")}
        report = {"model": "joint_regularized_poisson_laplace_v1", "league": league, "as_of": str(args.as_of),
            "source": source, "code_sha256": code, "reference_sha256": hashlib.sha256(reference_path.read_bytes()).hexdigest(),
            "folds": folds, "metrics": metrics(predictions), "active_in_score_forecast": False,
            "grid": {"half_life_days": HALF_LIVES, "team_precision": PRECISIONS, "uncertainty": [False, True],
                     "temperature": TEMPERATURES, "blend": [0.0, *BLENDS]},
            "limitations": ["Gaussian Laplace approximation with 3x3 quadrature; no full posterior sampling.",
                "Monthly refits; no injuries, current xG or market prices.", "Retrospective selection on previously researched seasons."]}
        slug = SLUGS[league]
        (args.output / f"{slug}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_csv(args.output / f"{slug}_predictions.csv", predictions)
        if folds[-1]["test_season"] == CURRENT_SEASON:
            chosen = folds[-1]["selected"]
            history = [row for row in matches if row["match_date"] <= args.as_of]
            model = JointGoalModel(chosen["half_life_days"], chosen["team_precision"]).fit(history, args.as_of + timedelta(days=1))
            artifact = {"model": report["model"], "league": league, "source": source, "as_of": str(args.as_of),
                "code_sha256": code, "selected": chosen, "state": model.export(), "research_only": True,
                "baseline_settings": folds[-1]["baseline_settings"]}
            (args.output / f"{slug}_model.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.plots:
            plot_calibration({"league": f"{league} · ortak model · {folds[-1]['test_season']}",
                "calibration": folds[-1]["calibration"]}, args.output / f"{slug}_current_calibration.png")
        reports.append(report)
    write_report(reports, args.output)


if __name__ == "__main__":
    main()
