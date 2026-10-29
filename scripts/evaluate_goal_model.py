"""Nested chronological evaluation, error slices and probability reliability.

Uses the existing RunningLeague score model. Parameters are reselected per
league using only the season preceding each test season. Production artifacts
are not inputs to model selection and are never overwritten.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from train_goal_model import (ROOT, CURATED, LEAGUES, RunningLeague, brier,
                              calibrated_score_probabilities, log_loss,
                              outcome_index, read_matches, temperature_scale)

SLUGS = {"Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig",
         **{name: name.lower().replace(" ", "_") for name in LEAGUES}}
PRIOR_GRID = (5.0, 10.0, 20.0, 40.0)
HALF_LIFE_GRID = (180.0, 365.0, 730.0)
TEMPERATURE_GRID = (0.85, 0.95, 1.0, 1.05, 1.15, 1.30)
RESULTS = ("home", "draw", "away")
TEST_SEASONS = ("2023-24", "2024-25", "2025-26", "2026-27")
CURRENT_SEASON = "2026-27"


def load_matches(league: str) -> tuple[list[dict], dict]:
    slug = SLUGS[league]
    if not slug.startswith("tff_"):
        matches = [row for row in read_matches() if row["competition"] == league]
        source = CURATED
    else:
        source = ROOT / "data" / slug / "matches_verified.csv"
        audit = json.loads((source.parent / "quality_report.json").read_text(encoding="utf-8"))
        if hashlib.sha256(source.read_bytes()).hexdigest() != audit["verified_csv_sha256"]:
            raise ValueError("TFF table differs from its audit")
        with source.open(encoding="utf-8", newline="") as file:
            matches = [{**raw, "home_name": raw["home"], "away_name": raw["away"],
                        "home": raw["home_id"], "away": raw["away_id"],
                        "match_date": date.fromisoformat(raw["date"]),
                        "goals_home": int(raw["ft_home"]), "goals_away": int(raw["ft_away"]),
                        "source_id": f"tff-{raw['tff_match_id']}", "source_line": raw["source_url"]}
                       for raw in csv.DictReader(file) if raw["prediction_eligible"] == "1"]
    keys = [(row["date"], row["home"], row["away"]) for row in matches]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate eligible fixture")
    return sorted(matches, key=lambda row: (row["date"], row["home"], row["away"])), {
        "path": source.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}


def season_before(season: str) -> str:
    year = int(season[:4]) - 1
    return f"{year}-{(year + 1) % 100:02}"


def replay(matches: list[dict], prior: float, half_life: float,
           record_season: str) -> list[dict]:
    """Predict a whole date before updating, preserving the baseline's updates."""
    model = RunningLeague(prior, half_life)
    by_day = defaultdict(list)
    season_teams = defaultdict(set)
    for row in matches:
        by_day[row["match_date"]].append(row)
        season_teams[row["season"]].update((row["home"], row["away"]))
    appearances = Counter()
    season_appearances = Counter()
    predictions = []
    for day in sorted(by_day):
        daily = sorted(by_day[day], key=lambda row: (row["home"], row["away"]))
        for row in daily:
            probabilities, reference, home, away = model.predict(row)
            if row["season"] != record_season:
                continue
            previous_teams = season_teams[season_before(row["season"])]
            predictions.append({"competition": row["competition"], "season": row["season"],
                "date": row["date"], "home": row["home"], "away": row["away"],
                "home_name": row.get("home_name", row["home"]),
                "away_name": row.get("away_name", row["away"]),
                "goals_home": row["goals_home"], "goals_away": row["goals_away"],
                "outcome": outcome_index(row["goals_home"], row["goals_away"]),
                "raw_probabilities": probabilities, "reference_probabilities": reference,
                "expected_goals_home": home, "expected_goals_away": away,
                "prior_team_matches_min": min(appearances[row["home"]], appearances[row["away"]]),
                "season_team_matches_min": min(season_appearances[(row["season"], row["home"])],
                                                season_appearances[(row["season"], row["away"])]),
                "no_previous_season_history": row["home"] not in previous_teams or row["away"] not in previous_teams,
                "source_id": row["source_id"], "source_line": row["source_line"]})
        for row in daily:
            model.update(row)
            for team in (row["home"], row["away"]):
                appearances[team] += 1
                season_appearances[(row["season"], team)] += 1
    return predictions


def select_parameters(development: list[dict], validation_season: str) -> dict:
    if any(row["season"] > validation_season for row in development):
        raise ValueError("Parameter selection received a future season")
    if not any(row["season"] < validation_season for row in development):
        raise ValueError("At least one training season is required")
    candidates = []
    for prior in PRIOR_GRID:
        for half_life in HALF_LIFE_GRID:
            rows = replay(development, prior, half_life, validation_season)
            if not rows:
                raise ValueError("Validation season has no matches")
            for temperature in TEMPERATURE_GRID:
                loss = sum(log_loss(temperature_scale(row["raw_probabilities"], temperature),
                                    row["outcome"]) for row in rows) / len(rows)
                candidates.append((loss, prior, half_life, temperature))
    loss, prior, half_life, temperature = min(candidates)
    return {"prior_goals": prior, "half_life_days": half_life,
            "temperature": temperature, "validation_log_loss": loss,
            "candidates": len(candidates)}


def enrich(row: dict, temperature: float) -> dict:
    probabilities, scores = calibrated_score_probabilities(
        row["expected_goals_home"], row["expected_goals_away"], temperature)
    outcome = row["outcome"]
    raw = row["raw_probabilities"]
    reference = row["reference_probabilities"]
    observed_score = next((p for h, a, p in scores
                           if h == row["goals_home"] and a == row["goals_away"]), 0.0)
    over = sum(p for h, a, p in scores if h + a >= 3)
    btts = sum(p for h, a, p in scores if h > 0 and a > 0)
    favorite = max(range(3), key=lambda index: probabilities[index])
    total = row["goals_home"] + row["goals_away"]
    return {**row, "temperature": temperature, "probabilities": probabilities,
            "over_2_5": over, "btts": btts,
            "log_loss": log_loss(probabilities, outcome),
            # T=1 is the identical law; avoid machine-epsilon bootstrap effects.
            "raw_log_loss": log_loss(probabilities if temperature == 1.0 else raw, outcome),
            "reference_log_loss": log_loss(reference, outcome),
            "brier": brier(probabilities, outcome), "reference_brier": brier(reference, outcome),
            "score_log_loss": -math.log(max(observed_score, 1e-12)),
            "over_2_5_brier": (over - int(total >= 3)) ** 2,
            "btts_brier": (btts - int(row["goals_home"] > 0 and row["goals_away"] > 0)) ** 2,
            "favorite_correct": int(favorite == outcome),
            "favorite_confidence": max(probabilities),
            "actual_result": RESULTS[outcome],
            "realized_total": "0-1" if total <= 1 else "2-3" if total <= 3 else "4+",
            "surprise": probabilities[outcome] < 0.2,
            "confidence_group": "below_45" if max(probabilities) < 0.45 else (
                "45_to_60" if max(probabilities) < 0.6 else "60_plus"),
            "history_group": "0-4" if row["prior_team_matches_min"] < 5 else (
                "5-19" if row["prior_team_matches_min"] < 20 else "20+"),
            "season_stage": "first_five_team_games" if row["season_team_matches_min"] < 5 else "later"}


def metrics(rows: list[dict]) -> dict:
    if not rows:
        return {"matches": 0}
    fields = ("log_loss", "raw_log_loss", "reference_log_loss", "brier", "reference_brier",
              "score_log_loss", "over_2_5_brier", "btts_brier", "favorite_correct")
    return {"matches": len(rows), **{field: sum(row[field] for row in rows) / len(rows) for field in fields},
            "calibration_delta_log_loss": sum(row["log_loss"] - row["raw_log_loss"] for row in rows) / len(rows)}


def reliability(rows: list[dict]) -> dict:
    result = {}
    for name in (*RESULTS, "over_2_5", "btts"):
        bins = [[] for _ in range(10)]
        for row in rows:
            if name in RESULTS:
                index = RESULTS.index(name)
                probability, observed = row["probabilities"][index], int(row["outcome"] == index)
            elif name == "over_2_5":
                probability = row[name]
                observed = int(row["goals_home"] + row["goals_away"] >= 3)
            else:
                probability = row[name]
                observed = int(row["goals_home"] > 0 and row["goals_away"] > 0)
            bins[min(9, int(probability * 10))].append((probability, observed))
        summaries = []
        for index, items in enumerate(bins):
            count = len(items)
            mean = sum(p for p, _ in items) / count if count else None
            rate = sum(y for _, y in items) / count if count else None
            summaries.append({"lower": index / 10, "upper": (index + 1) / 10,
                              "matches": count, "mean_probability": mean, "observed_rate": rate,
                              "gap": rate - mean if count else None, "small_sample": count < 30})
        result[name] = {"bins": summaries,
            "mean_probability": sum(item["matches"] * item["mean_probability"]
                                    for item in summaries if item["matches"]) / len(rows) if rows else None,
            "observed_rate": sum(item["matches"] * item["observed_rate"]
                                  for item in summaries if item["matches"]) / len(rows) if rows else None,
            "ece": sum(
            item["matches"] * abs(item["gap"]) for item in summaries if item["matches"]) / len(rows) if rows else None}
    return result


def error_slices(rows: list[dict]) -> dict:
    result = {}
    for field in ("confidence_group", "history_group", "season_stage", "no_previous_season_history",
                  "actual_result", "realized_total", "surprise"):
        groups = defaultdict(list)
        for row in rows:
            groups[str(row[field])].append(row)
        result[field] = {name: {**metrics(items), "small_sample": len(items) < 30,
                               "known_before_kickoff": field not in ("actual_result", "realized_total", "surprise")}
                         for name, items in sorted(groups.items())}
    return result


def block_interval(rows: list[dict], comparator: str, repetitions: int = 1000,
                   seed: int = 20261028, block_weeks: int = 4) -> dict:
    """Paired moving-week-block bootstrap; same fixtures in both models."""
    if not rows or repetitions < 1 or block_weeks < 1:
        raise ValueError("Rows, repetitions and block length must be positive")
    weeks = defaultdict(lambda: [0.0, 0])
    for row in rows:
        day = date.fromisoformat(row["date"])
        week = day - timedelta(days=day.weekday())
        weeks[week][0] += row["log_loss"] - row[comparator]
        weeks[week][1] += 1
    start, end = min(weeks), max(weeks)
    populated_weeks = len(weeks)
    values = []
    while start <= end:
        values.append(weeks[start])
        start += timedelta(days=7)
    length = min(block_weeks, len(values))
    rng = random.Random(seed)
    samples = []
    # Empty off-season blocks are legitimate; skip draws containing no matches.
    attempts = 0
    while len(samples) < repetitions and attempts < repetitions * 20:
        sampled = []
        while len(sampled) < len(values):
            offset = rng.randrange(len(values) - length + 1)
            sampled.extend(values[offset:offset + length])
        sampled = sampled[:len(values)]
        count = sum(item[1] for item in sampled)
        if count:
            samples.append(sum(item[0] for item in sampled) / count)
        attempts += 1
    if not samples:
        raise ValueError("No populated bootstrap samples")
    samples.sort()
    return {"mean_delta": sum(row["log_loss"] - row[comparator] for row in rows) / len(rows),
            "ci_95": [samples[int((len(samples) - 1) * q)] for q in (0.025, 0.975)],
            "method": "paired_moving_week_blocks", "block_weeks": length,
            "populated_weeks": populated_weeks,
            "repetitions": len(samples), "seed": seed}


def evaluate_fold(matches: list[dict], test_season: str, bootstrap: int = 1000,
                  as_of: date | None = None) -> tuple[dict, list[dict]]:
    if as_of is not None:
        matches = [row for row in matches if row["match_date"] <= as_of]
    validation_season = season_before(test_season)
    development = [row for row in matches if row["season"] <= validation_season]
    testing = [row for row in matches if row["season"] == test_season]
    if not testing or not development:
        raise ValueError("Fold has no development or test matches")
    if max(row["match_date"] for row in development) >= min(row["match_date"] for row in testing):
        raise ValueError("Development and test dates overlap")
    selected = select_parameters(development, validation_season)
    rows = replay(development + testing, selected["prior_goals"], selected["half_life_days"], test_season)
    rows = [enrich(row, selected["temperature"]) for row in rows]
    return {"test_season": test_season, "validation_season": validation_season,
            "partial_season": test_season == CURRENT_SEASON,
            "as_of": str(as_of) if as_of is not None else None,
            "train_seasons": sorted({row["season"] for row in development if row["season"] < validation_season}),
            "development_through": str(max(row["match_date"] for row in development)),
            "test_from": str(min(row["match_date"] for row in testing)),
            "test_through": str(max(row["match_date"] for row in testing)),
            "selected": selected, "metrics": metrics(rows), "calibration": reliability(rows),
            "slices": error_slices(rows),
            "model_minus_reference": block_interval(rows, "reference_log_loss", bootstrap),
            "calibrated_minus_raw": block_interval(rows, "raw_log_loss", bootstrap)}, rows


def plot_calibration(report: dict, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 5, figsize=(18, 4), constrained_layout=True)
    titles = ("Ev sahibi", "Beraberlik", "Deplasman", "2,5 üst", "Karşılıklı gol")
    for ax, name, title in zip(axes, (*RESULTS, "over_2_5", "btts"), titles):
        bins = [item for item in report["calibration"][name]["bins"] if item["matches"]]
        ax.plot([0, 1], [0, 1], "--", color="#8b98a8", linewidth=1)
        # Small groups remain visible but are marked with open circles.
        ax.plot([item["mean_probability"] for item in bins], [item["observed_rate"] for item in bins],
                color="#2264ac", alpha=0.5)
        for item in bins:
            ax.scatter(item["mean_probability"], item["observed_rate"],
                       s=20 + min(item["matches"], 300) / 3,
                       facecolors="none" if item["small_sample"] else "#2264ac", edgecolors="#2264ac")
        ax.set(title=title, xlim=(0, 1), ylim=(0, 1), xlabel="Model olasılığı")
        ax.grid(alpha=0.15)
    axes[0].set_ylabel("Gerçekleşme oranı")
    fig.suptitle(f"{report['league']} · dönem dışı tahminler · boş daire: 30'dan az maç")
    fig.savefig(output, dpi=160)
    plt.close(fig)


def write_csv(path: Path, rows: list[dict]) -> None:
    # JSON cells preserve probability vectors without losing precision.
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows({key: json.dumps(value) if isinstance(value, list) else value
                          for key, value in row.items()} for row in rows)


def write_markdown(reports: list[dict], output: Path) -> None:
    lines = ["# Dönemsel test, hata analizi ve kalibrasyon", "",
        "Her ligde parametreler her test sezonundan önce yeniden seçildi. Eğitim, doğrulama ve test tarih sırası korunur.",
        "Avrupa liglerinde mevcut üretimin ortak parametreleri yerine lig bazında seçim yapılır; bu rapor yeniden eğitim yöntemini ölçer.",
        "Değerlendirmeler geriye dönüktür. 2026/27 sezonu sürmekte olduğundan yalnız kayıtlı ve değerlendirme tarihine kadar tamamlanmış maçlarla ara değerlendirme yapılır.",
        "Geçmişte incelenmiş maçlar yeni ileriye dönük kanıt sayılmaz. Güncel sezonun sonuçları, o sezonun parametrelerini seçmekte kullanılmaz.", "",
        "Model log kaybı ve tam skor kaybında düşük değer daha iyidir. Referans, yalnız önceki sonuçlarla güncellenen lig sonucu sıklığıdır.",
        "Kalibrasyon farkı = kalibre edilmiş model kaybı − ham model kaybı; pozitif fark kalibrasyonun bu dönemde kötüleştirdiğini gösterir.", "",
        "| Lig | Test sezonu | Maç | Model kaybı | Referans kaybı | Tam skor kaybı | Kalibrasyon farkı |",
        "|---|---|---:|---:|---:|---:|---:|"]
    total_matches = sum(report["metrics"]["matches"] for report in reports)
    current_matches = sum(report["current_season_metrics"]["matches"] for report in reports)
    lines[2:2] = [f"{len(reports)} lig, {sum(len(report['folds']) for report in reports)} dönem ve {total_matches:,} ayrı test maçı değerlendirildi.",
                  f"Değerlendirme tarihi: {reports[0]['as_of']} (Europe/Istanbul). 2026/27 ara değerlendirmesi: {current_matches:,} maç.", ""]
    for report in reports:
        for fold in report["folds"]:
            m = fold["metrics"]
            season_label = fold['test_season'] + (" (ara)" if fold['partial_season'] else "")
            lines.append(f"| {report['league']} | {season_label} | {m['matches']} | {m['log_loss']:.4f} | "
                         f"{m['reference_log_loss']:.4f} | {m['score_log_loss']:.4f} | {m['calibration_delta_log_loss']:+.4f} |")
    for report in reports:
        lines += ["", f"## {report['league']}", ""]
        latest = report["folds"][-1]
        draw = latest["calibration"]["draw"]
        lines += [f"{latest['test_season']} döneminde ortalama beraberlik olasılığı %{100 * draw['mean_probability']:.1f}; "
                  f"gerçekleşen beraberlik oranı %{100 * draw['observed_rate']:.1f}. "
                  "Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.", ""]
        plot_name = f"{SLUGS[report['league']]}_calibration.png"
        if (output / plot_name).exists():
            lines += ["Tamamlanmış test sezonları (2023/24–2025/26):", "", f"![Geçmiş kalibrasyon]({plot_name})", ""]
        current_plot = f"{SLUGS[report['league']]}_2026_27_calibration.png"
        if report["current_season_metrics"]["matches"] and (output / current_plot).exists():
            lines += ["2026/27 ara değerlendirmesi:", "", f"![2026/27 kalibrasyon]({current_plot})", ""]
        lines += [
                  "| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |",
                  "|---|---:|---:|"]
        for fold in report["folds"]:
            a, b = fold["model_minus_reference"]["ci_95"], fold["calibrated_minus_raw"]["ci_95"]
            lines.append(f"| {fold['test_season']} | [{a[0]:+.4f}, {a[1]:+.4f}] | [{b[0]:+.4f}, {b[1]:+.4f}] |")
        lines += ["", "Beraberlik olasılıklarının dönemlere göre kontrolü:", "",
                  "| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |", "|---|---:|---:|"]
        for fold in report["folds"]:
            draw = fold["calibration"]["draw"]
            lines.append(f"| {fold['test_season']} | %{100 * draw['mean_probability']:.1f} | %{100 * draw['observed_rate']:.1f} |")
        lines += ["", "Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):", "",
                  "| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |", "|---|---|---:|---:|---:|---|"]
        for field, groups in report["folds"][-1]["slices"].items():
            for value, m in groups.items():
                label = {"confidence_group": "Favori olasılığı", "history_group": "En az takım geçmişi (maç)",
                         "season_stage": "Sezon aşaması", "no_previous_season_history": "Önceki sezon kaydı eksik takım",
                         "actual_result": "Gerçekleşen sonuç", "realized_total": "Gerçekleşen toplam gol",
                         "surprise": "Gerçek sonuca %20 altı olasılık"}[field]
                value_label = {"below_45": "%45 altı", "45_to_60": "%45–60", "60_plus": "%60 ve üzeri",
                               "first_five_team_games": "İlk 5 takım maçı", "later": "Sonraki maçlar",
                               "True": "Evet", "False": "Hayır", "home": "Ev sahibi", "draw": "Beraberlik", "away": "Deplasman"}.get(value, value)
                lines.append(f"| {label} | {value_label} | {m['matches']} | {m['log_loss']:.4f} | "
                             f"{m['reference_log_loss']:.4f} | {'evet' if m['small_sample'] else 'hayır'} |")
    lines += ["", "## Yorumlama ve yeniden üretim", "",
        "- Güven aralıkları, aynı maçlardaki kayıp farklarını dört haftalık hareketli bloklarla yeniden örnekler; yaklaşık belirsizlik ölçüsüdür.",
        "- Geçmiş kalibrasyon çizimleri üç tamamlanmış test sezonunu birleştirir; 2026/27 ayrı çizilir. Boş kutular sıfır başarı diye gösterilmez.",
        "- Kaynak tabloda bulunmayan sonuçlar bu komutla indirilmez. Yeni sonuçlar kaynaklara eklendikten sonra aynı komut raporu günceller; otomatik zamanlama kurulmaz.",
        "- actual_result, realized_total ve surprise maç sonrasında bilinir; yalnız teşhis içindir, tahmin özelliği değildir.",
        "- no_previous_season_history, önceki sezon bu ligde kaydı olmayan takım göstergesidir; yükselme durumunun doğrulanmış etiketi değildir.",
        "- Teknik direktör değişimi, maç öncesi sakatlık ve kadro değişimi etiketleri bu veri kapsamıyla ölçülmez.",
        "- Aday modeli seçmek için bu hata dilimlerine tekrar tekrar uyum sağlamak yeni bir seçim yanlılığı oluşturabilir; sonuçlar keşif amaçlıdır.",
        "- Ana model dosyaları ve tahmin katsayıları değiştirilmez. Yeni, maç öncesinde kilitlenmiş tahmin dönemi ayrıca gereklidir.", "",
        "```powershell", "python scripts/evaluate_goal_model.py --league all --plots", "python -m unittest discover -s tests", "```", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=(*SLUGS, "all"), default="Süper Lig")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/model_evaluation")
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--through-season", choices=TEST_SEASONS, default=CURRENT_SEASON)
    parser.add_argument("--as-of", type=date.fromisoformat,
                        default=datetime.now(ZoneInfo("Europe/Istanbul")).date(),
                        help="Exclude scored matches dated after this date (Istanbul calendar)")
    parser.add_argument("--plots", action="store_true", help="Requires matplotlib; numerical evaluation uses only the standard library")
    args = parser.parse_args()
    if args.bootstrap < 1:
        parser.error("--bootstrap must be positive")
    args.output.mkdir(parents=True, exist_ok=True)
    reports = []
    for league in SLUGS if args.league == "all" else (args.league,):
        matches, source = load_matches(league)
        folds, rows = [], []
        for season in TEST_SEASONS:
            if season > args.through_season:
                continue
            if not any(row["season"] == season and row["match_date"] <= args.as_of for row in matches):
                continue
            fold, predictions = evaluate_fold(matches, season, args.bootstrap, as_of=args.as_of)
            folds.append(fold)
            rows.extend(predictions)
        if not rows:
            parser.error(f"No evaluation matches before {args.as_of} for {league}")
        historical_rows = [row for row in rows if row["season"] < CURRENT_SEASON]
        current_rows = [row for row in rows if row["season"] == CURRENT_SEASON]
        report = {"protocol": "per_league_nested_season_evaluation_v2", "league": league,
                  "as_of": str(args.as_of), "through_season": args.through_season,
                  "source": source, "code_sha256": {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
                      for name in ("evaluate_goal_model.py", "train_goal_model.py")},
                  "grid": {"prior_goals": PRIOR_GRID, "half_life_days": HALF_LIFE_GRID, "temperature": TEMPERATURE_GRID},
                  "folds": folds, "metrics": metrics(rows), "calibration": reliability(rows),
                  "historical_metrics": metrics(historical_rows), "historical_calibration": reliability(historical_rows),
                  "current_season_metrics": metrics(current_rows), "current_season_calibration": reliability(current_rows),
                  "slices": error_slices(rows), "active_in_score_forecast": False,
                  "interpretation": "Retrospective evaluation of a training procedure; not prospective validation or betting profitability."}
        slug = SLUGS[league]
        (args.output / f"{slug}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_csv(args.output / f"{slug}_predictions.csv", rows)
        if args.plots:
            if historical_rows:
                plot_calibration({"league": f"{league} · 2023/24–2025/26", "calibration": report["historical_calibration"]},
                                 args.output / f"{slug}_calibration.png")
            if current_rows:
                plot_calibration({"league": f"{league} · 2026/27 ara", "calibration": report["current_season_calibration"]},
                                 args.output / f"{slug}_2026_27_calibration.png")
        reports.append(report)
        print(json.dumps({"league": league, "folds": [
            {"season": fold["test_season"], **fold["metrics"]} for fold in folds]}, ensure_ascii=True), flush=True)
    write_markdown(reports, args.output)


if __name__ == "__main__":
    main()
