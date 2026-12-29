"""Batch pre-match forecasting and idempotent prospective archiver.

Scans scheduled fixtures across all 8 supported leagues for a target date
range (default: 2026-10-30 through 2026-11-02), creates immutable prospective
forecast snapshots for baseline and ready research models, prevents duplicate
records, and reports skipped fixtures with reasons.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from evaluate_goal_model import ROOT
from unified_forecast import (
    archive_forecast,
    run_adaptive,
    run_baseline,
    run_joint,
    run_ensemble,
)
from update_guard import generation_token, verify_generation
from evaluate_prematch_forecasts import read_archive, validate_forecast

ISTANBUL = ZoneInfo("Europe/Istanbul")

SOURCES = (
    ROOT / "data/matches_curated.csv",
    ROOT / "data/tff_superlig/matches_verified.csv",
    ROOT / "data/tff_1lig/matches_verified.csv",
)

LEAGUES = {
    "Premier League", "Championship", "La Liga", "Bundesliga",
    "Serie A", "Ligue 1", "Süper Lig", "Türkiye 1. Lig"
}


def load_fixtures(start_date: date, end_date: date, league_filter: str | None = None,
                  root: Path | None = None) -> list[dict]:
    """Gather non-completed league fixtures in the specified date range."""
    sources = (
        (root / "data/matches_curated.csv",
         root / "data/tff_superlig/matches_verified.csv",
         root / "data/tff_1lig/matches_verified.csv")
        if root is not None else SOURCES
    )
    fixtures = []
    for source in sources:
        if not source.exists():
            raise ValueError(f"Required fixture source is missing: {source}")
        with source.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                comp = row["competition"]
                if comp not in LEAGUES or (league_filter and comp != league_filter):
                    continue
                if row["season"] != "2026-27":
                    continue
                if row.get("quality_flag") == "postponed":
                    continue
                if row.get("ft_home") and str(row["ft_home"]).strip() != "":
                    continue
                match_day = date.fromisoformat(row["date"])
                if start_date <= match_day <= end_date:
                    fixtures.append(row)
    return sorted(fixtures, key=lambda r: (r["date"], r.get("time", ""), r["competition"], r["home"]))


def archive_keys(fixture: dict, model_name: str) -> set[tuple]:
    keys = {("names", fixture["competition"], fixture["date"], fixture["home"], fixture["away"], model_name)}
    if fixture.get("tff_match_id"):
        keys.add(("tff", fixture["competition"], fixture["date"], str(fixture["tff_match_id"]), model_name))
    return keys


def get_existing_archive_keys(archive_dir: Path) -> set[tuple]:
    """Only valid, non-invalidated prematch records suppress a new forecast."""
    existing = set()
    if not archive_dir.exists():
        return existing
    now = datetime.now(ISTANBUL)
    records, _ = read_archive(archive_dir, now)
    for item in records:
        if item["invalidated"]:
            continue
        snapshot = item["snapshot"]
        try:
            checked = validate_forecast(snapshot, now)
        except (ValueError, TypeError, KeyError):
            continue
        if checked["outside_cutoff"]:
            continue
        fixture = {**snapshot.get("fixture", {}), "competition": snapshot["league"],
                   **{key: snapshot[key] for key in ("date", "home", "away")}}
        existing.update(archive_keys(fixture, snapshot["model"]))
    return existing


def is_already_archived(fixture: dict, model_name: str, existing_keys: set[tuple]) -> bool:
    return bool(archive_keys(fixture, model_name) & existing_keys)


def batch_archive(start_date: date, end_date: date, league_filter: str | None = None,
                  include_research: bool = True, dry_run: bool = False,
                  archive_dir: Path = ROOT / "data/prematch_forecasts",
                  root: Path | None = None) -> dict:
    """Archive each fixture/model once and expose every skipped model's reason."""
    if start_date > end_date:
        raise ValueError("Start date must not follow end date")
    base_root = root if root is not None else ROOT
    generation = generation_token(base_root)
    fixtures = (load_fixtures(start_date, end_date, league_filter, root=root)
                if root is not None else load_fixtures(start_date, end_date, league_filter))
    existing_keys = get_existing_archive_keys(archive_dir)
    results = {
        "generated_at": datetime.now(ISTANBUL).isoformat(), "dry_run": dry_run,
        "date_range": {"start": str(start_date), "end": str(end_date)},
        "total_fixtures_scanned": len(fixtures),
        "archived_baseline": 0, "archived_adaptive": 0, "archived_joint": 0, "archived_ensemble": 0,
        "planned_baseline": 0, "planned_adaptive": 0, "planned_joint": 0, "planned_ensemble": 0,
        "already_archived_count": 0, "skipped_fixtures_count": 0, "research_errors_count": 0,
        "by_league": defaultdict(lambda: {"scanned": 0, "baseline": 0, "adaptive": 0, "joint": 0, "ensemble": 0, "skipped": 0}),
        "archived_records": [], "skipped_fixtures": [], "research_outcomes": [],
    }

    def save(fix, baseline, candidate, selected):
        model_name = candidate["model"] if candidate else baseline["model"]
        outcome = {"league": fix["competition"], "date": fix["date"], "home": fix["home"],
                   "away": fix["away"], "model": selected, "model_name": model_name}
        if is_already_archived(fix, model_name, existing_keys):
            if selected == "baseline":
                results["already_archived_count"] += 1
            return {**outcome, "status": "already_archived"}
        if dry_run:
            results[f"planned_{selected}"] += 1
            existing_keys.update(archive_keys(fix, model_name))
            return {**outcome, "status": "planned"}
        path = archive_forecast(baseline, candidate, selected, baseline["corners"], generation, archive_dir)
        results[f"archived_{selected}"] += 1
        results["by_league"][fix["competition"]][selected] += 1
        results["archived_records"].append({**outcome, "archive_path": str(path)})
        existing_keys.update(archive_keys(fix, model_name))
        return {**outcome, "status": "archived"}

    for fix in fixtures:
        comp, home, away = fix["competition"], fix["home"], fix["away"]
        day = date.fromisoformat(fix["date"])
        results["by_league"][comp]["scanned"] += 1
        try:
            baseline = run_baseline(comp, home, away, day)
            save(fix, baseline, None, "baseline")
        except (ValueError, KeyError, TypeError, OSError) as error:
            results["skipped_fixtures_count"] += 1
            results["by_league"][comp]["skipped"] += 1
            results["skipped_fixtures"].append({"league": comp, "date": fix["date"],
                "home": home, "away": away, "reason": str(error)})
            continue
        if not include_research:
            continue
        cached_candidates = {}
        for selected, runner in (("adaptive", run_adaptive), ("joint", run_joint)):
            outcome = {"league": comp, "date": fix["date"], "home": home, "away": away, "model": selected}
            try:
                candidate = runner(comp, home, away, day, baseline)
                if not candidate or candidate.get("status") != "ready":
                    outcome.update({"status": "unavailable", "reason": (candidate or {}).get("reason", "No research artifact")})
                else:
                    cached_candidates[selected] = candidate
                    outcome = save(fix, baseline, candidate, selected)
                    if candidate.get("scope_note"):
                        outcome["scope_note"] = candidate["scope_note"]
            except (ValueError, KeyError, TypeError, OSError) as error:
                outcome.update({"status": "error", "reason": str(error)})
                results["research_errors_count"] += 1
            results["research_outcomes"].append(outcome)

        outcome = {"league": comp, "date": fix["date"], "home": home, "away": away, "model": "ensemble"}
        try:
            candidate = run_ensemble(
                comp, home, away, day, baseline,
                adaptive=cached_candidates.get("adaptive"),
                joint=cached_candidates.get("joint"),
            )
            if not candidate or candidate.get("status") != "ready":
                outcome.update({"status": "unavailable", "reason": (candidate or {}).get("reason", "No research artifact")})
            else:
                outcome = save(fix, baseline, candidate, "ensemble")
                if candidate.get("scope_note"):
                    outcome["scope_note"] = candidate["scope_note"]
        except (ValueError, KeyError, TypeError, OSError) as error:
            outcome.update({"status": "error", "reason": str(error)})
            results["research_errors_count"] += 1
        results["research_outcomes"].append(outcome)
    verify_generation(base_root, generation)
    return results


def write_reports(summary: dict, output_dir: Path = ROOT / "reports/prematch_evaluation") -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "batch_archive_report.json"
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        "# Hafta Sonu Maç Havuzu Toplu Arşivleme Raporu",
        f"**Tarih Aralığı:** {summary['date_range']['start']} — {summary['date_range']['end']}",
        f"**İşlem Zamanı:** {summary['generated_at']}",
        "",
        "## Özet İstatistikler",
        f"- **Taranan Toplam Fikstür:** {summary['total_fixtures_scanned']}",
        f"- **Arşivlenen Referans (Baseline) Tahmin:** {summary['archived_baseline']}",
        f"- **Arşivlenen Araştırma — Uyarlamalı Model:** {summary['archived_adaptive']}",
        f"- **Arşivlenen Araştırma — Ortak Model (Joint):** {summary['archived_joint']}",
        f"- **Arşivlenen Araştırma — Harmanlanmış Topluluk (Ensemble):** {summary.get('archived_ensemble', 0)}",
        f"- **Önceden Kayıtlı Olduğu İçin Atlanan:** {summary['already_archived_count']}",
        f"- **Kural Denetiminden Geçemeyen / Atlanan:** {summary['skipped_fixtures_count']}",
        f"- **Araştırma Modeli Hataları:** {summary['research_errors_count']}",
        "",
        "## Lig Bazında Dağılım",
        "| Lig | Taranan | Referans Arşiv | Uyarlamalı Arşiv | Ortak Model Arşiv | Topluluk Arşiv | Atlanan |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for league, stats in sorted(summary["by_league"].items()):
        md_lines.append(f"| {league} | {stats['scanned']} | {stats['baseline']} | {stats['adaptive']} | {stats['joint']} | {stats.get('ensemble', 0)} | {stats['skipped']} |")
    md_lines.extend(["", "Ortak model kayıtlarında doğrulama sezonunda seçilen karışım (blend), sıcaklık ve aylık yeniden eğitim takvimi protokolü; topluluk modelinde ise uyarlamalı skor karışımı ve Laplace kestirim belirsizliğini harmanlayan ensemble v1 uygulanmıştır."])

    if summary["skipped_fixtures"]:
        md_lines.extend([
            "",
            "## Atlanan Maçlar ve Nedenleri",
            "| Lig | Tarih | Maç | Neden |",
            "|---|---|---|---|",
        ])
        for item in summary["skipped_fixtures"]:
            md_lines.append(f"| {item['league']} | {item['date']} | {item['home']} - {item['away']} | {item['reason']} |")

    unavailable = [item for item in summary["research_outcomes"] if item["status"] in ("unavailable", "error")]
    if unavailable:
        md_lines.extend(["", "## Araştırma Modellerinin Durumu", "",
                         "| Lig | Tarih | Maç | Model | Durum | Neden |", "|---|---|---|---|---|---|"])
        for item in unavailable:
            md_lines.append(f"| {item['league']} | {item['date']} | {item['home']} - {item['away']} | {item['model']} | {item['status']} | {item['reason']} |")
    md_path = output_dir / "batch_archive_report.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", type=date.fromisoformat, default=None,
                        help="Window start date (default: today in Europe/Istanbul)")
    parser.add_argument("--end-date", type=date.fromisoformat, default=None,
                        help="Window end date (default: start-date + --days)")
    parser.add_argument("--days", type=int, default=3,
                        help="Rolling days ahead when --end-date is omitted (default: 3)")
    parser.add_argument("--league", choices=tuple(LEAGUES), default=None)
    parser.add_argument("--no-research", action="store_true", help="Skip research models")
    parser.add_argument("--dry-run", action="store_true", help="Simulate without writing files")
    parser.add_argument("--allow-skips", action="store_true",
                        help="Exit 0 when fixtures are skipped (e.g. started same-day games)")
    args = parser.parse_args()

    if args.days < 0:
        parser.error("--days must be non-negative")
    start_date = args.start_date or datetime.now(ISTANBUL).date()
    end_date = args.end_date or (start_date + timedelta(days=args.days))
    print(f"Toplu arşivleme başlıyor: {start_date} — {end_date}...")
    if start_date > end_date:
        parser.error("Start date must not follow end date")
    summary = batch_archive(
        start_date=start_date,
        end_date=end_date,
        league_filter=args.league,
        include_research=not args.no_research,
        dry_run=args.dry_run,
    )
    if not args.dry_run:
        write_reports(summary)

    print("\n" + "=" * 60)
    print("TOPLU ARŞİVLEME ÖZETİ" + (" — DENEME, DOSYA YAZILMADI" if args.dry_run else ""))
    if args.dry_run:
        print(f"Planlanan kayıtlar: referans {summary['planned_baseline']}, uyarlamalı {summary['planned_adaptive']}, ortak {summary['planned_joint']}, topluluk {summary.get('planned_ensemble', 0)}")
    print(f"Taranan Fikstür       : {summary['total_fixtures_scanned']}")
    print(f"Referans Arşivlendi   : {summary['archived_baseline']}")
    print(f"Uyarlamalı Arşivlendi : {summary['archived_adaptive']}")
    print(f"Ortak Model Arşivlendi: {summary['archived_joint']}")
    print(f"Topluluk Arşivlendi   : {summary.get('archived_ensemble', 0)}")
    print(f"Önceden Kayıtlı       : {summary['already_archived_count']}")
    print(f"Atlanan/Reddedilen    : {summary['skipped_fixtures_count']}")
    print("=" * 60)
    for league, stats in sorted(summary["by_league"].items()):
        print(f"{league:18}: {stats['scanned']} taranan | {stats['baseline']} ref | {stats['adaptive']} adap | {stats['joint']} joint | {stats.get('ensemble', 0)} ens | {stats['skipped']} atlanan")
    print("=" * 60)
    if summary["research_errors_count"] or (summary["skipped_fixtures_count"] and not args.allow_skips):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

