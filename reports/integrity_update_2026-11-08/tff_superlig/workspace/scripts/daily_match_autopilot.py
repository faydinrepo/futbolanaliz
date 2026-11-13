"""Daily wrapper around guarded forecasts and audited archive settlement.

No fixture, score, odds or performance claim is fabricated by this wrapper.
UEFA and national competitions remain outside the supported eight-league flow.
"""
from __future__ import annotations
import argparse
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from evaluate_prematch_forecasts import evaluate, aggregate, write_report, atomic_text, AuditedResults

ROOT = Path(__file__).resolve().parents[1]
ISTANBUL = ZoneInfo("Europe/Istanbul")


def get_daily_fixtures(target_date: str) -> list[dict]:
    from batch_prematch_archive import load_fixtures
    day = date.fromisoformat(target_date)
    return load_fixtures(day, day)


def run_prematch_pipeline(target_date: str) -> Path:
    from batch_prematch_archive import batch_archive
    day = date.fromisoformat(target_date)
    if day < datetime.now(ISTANBUL).date():
        raise ValueError("Past dates cannot produce new prematch forecasts")
    summary = batch_archive(start_date=day, end_date=day, include_research=False, dry_run=False)
    output = ROOT / "reports/autopilot" / day.isoformat() / "prematch"
    output.mkdir(parents=True, exist_ok=True)
    summary["scope"] = "Eight supported leagues; guarded baseline only; UEFA/national tournaments excluded"
    atomic_text(output / "report.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    lines = [f"# Guarded prematch archive: {day}", "", summary["scope"], "",
             f"Archived: {summary['archived_baseline']}",
             f"Already archived: {summary['already_archived_count']}",
             f"Skipped: {summary['skipped_fixtures_count']}"]
    for row in summary.get("skipped_fixtures", []):
        lines.append(f"- {row['home']} - {row['away']}: {row['reason']}")
    atomic_text(output / "report.md", "\n".join(lines) + "\n")
    if summary["skipped_fixtures_count"]:
        raise ValueError(f"Some forecasts were blocked; inspect {output / 'report.json'}")
    return output / "report.md"


def run_postmatch_pipeline(target_date: str) -> Path:
    day = date.fromisoformat(target_date)
    now = datetime.now(ISTANBUL)
    if day > now.date():
        raise ValueError("Cannot settle a future fixture date")
    report = evaluate(ROOT / "data/prematch_forecasts", now, results=AuditedResults(ROOT))
    report["records"] = [r for r in report["records"] if r.get("date") == day.isoformat()]
    report["target_fixture_date"] = day.isoformat()
    report["summary"] = aggregate(report["records"])
    groups = defaultdict(list)
    for row in report["records"]:
        if row.get("horizon") and not (row["status"] == "excluded" and row.get("reason", "").startswith("Later duplicate")):
            groups[(row["league"], row["model"], row["model_sha256"], row["horizon"])].append(row)
    report["groups"] = [{"league": k[0], "model": k[1], "model_sha256": k[2], "horizon": k[3], **aggregate(v)}
                        for k, v in sorted(groups.items())]
    report["limitations"].append("Archive audit covers all dates; records and metrics are filtered to target_fixture_date. No automatic causal diagnosis or model adjustment.")
    output = ROOT / "reports/autopilot" / day.isoformat() / "postmatch"
    write_report(report, output)
    if report["summary"]["counts"]["data_error"]:
        raise ValueError(f"Audited settlement contains data errors; inspect {output / 'report.json'}")
    return output / "report.md"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("auto", "prematch", "postmatch"), default="auto")
    parser.add_argument("--date", type=date.fromisoformat)
    args = parser.parse_args()
    now = datetime.now(ISTANBUL)
    mode = args.mode if args.mode != "auto" else ("prematch" if 5 <= now.hour < 19 else "postmatch")
    day = args.date or (now.date() - timedelta(days=1) if mode == "postmatch" and now.hour < 5 else now.date())
    try:
        output = (run_prematch_pipeline if mode == "prematch" else run_postmatch_pipeline)(day.isoformat())
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"Autopilot blocked: {error}\n")
    print(output)


if __name__ == "__main__":
    main()
