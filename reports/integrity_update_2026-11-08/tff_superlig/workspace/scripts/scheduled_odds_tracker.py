"""Automated multi-stage odds tracker and cadence runner.

Automatically schedules and captures live market odds at:
  - T-24 hours before kickoff (T-24h)
  - T-4 hours before kickoff (T-4h)
  - T-1 hour before kickoff (T-1h)

Tracks line movements and odds drift over time, persisting validated snapshots
to data/market_odds/snapshots/{bucket}/ and an audit ledger to
data/market_odds/odds_tracking_audit.jsonl.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from live_odds_scraper import (
    fetch_iddaa_events,
    save_odds_snapshots,
    scrape_live_odds,
)
from record_market_odds import fixture_slug

ISTANBUL = ZoneInfo("Europe/Istanbul")
DEFAULT_FIXTURES_PATH = ROOT / "data" / "curated_daily_fixtures.json"
DEFAULT_ODDS_DIR = ROOT / "data" / "market_odds"
AUDIT_LOG_PATH = DEFAULT_ODDS_DIR / "odds_tracking_audit.jsonl"

logging.basicConfig(level=logging.INFO, format="[%(asctime)s][%(levelname)s] %(message)s")
logger = logging.getLogger("scheduled_odds_tracker")

# Interval definitions (hours before kickoff)
CADENCE_WINDOWS = {
    "24h": {"target_hours": 24.0, "min_hours": 21.0, "max_hours": 27.0},
    "4h": {"target_hours": 4.0, "min_hours": 3.0, "max_hours": 5.5},
    "1h": {"target_hours": 1.0, "min_hours": 0.5, "max_hours": 1.8},
}


def parse_kickoff(fixture: dict) -> datetime | None:
    """Extract localized Europe/Istanbul kickoff datetime from fixture dict."""
    if fixture.get("kickoff"):
        return datetime.fromisoformat(fixture["kickoff"])
    mdate = fixture.get("date")
    mtime = fixture.get("time")
    if mdate and mtime:
        return datetime.fromisoformat(f"{mdate}T{mtime}:00+03:00")
    return None


def determine_active_cadence_bucket(kickoff: datetime, now: datetime) -> str | None:
    """Return '24h', '4h', '1h' if current time falls within that window, else None."""
    delta = kickoff - now
    hours_left = delta.total_seconds() / 3600.0

    for bucket, window in CADENCE_WINDOWS.items():
        if window["min_hours"] <= hours_left <= window["max_hours"]:
            return bucket
    return None


def calculate_odds_movement(previous_snapshot: dict | None, current_snapshot: dict) -> dict:
    """Compute decimal odds movements between prior snapshot and current snapshot."""
    if not previous_snapshot:
        return {"status": "initial_snapshot", "drift": {}}

    drift = {}
    curr_mkts = current_snapshot.get("markets", {})
    prev_mkts = previous_snapshot.get("markets", {})

    for m_name in ["result", "total_goals_2_5", "both_teams_score"]:
        if m_name in curr_mkts and m_name in prev_mkts:
            curr_sel = curr_mkts[m_name]
            prev_sel = prev_mkts[m_name]
            for sel, curr_odd in curr_sel.items():
                if sel in prev_sel:
                    prev_odd = prev_sel[sel]
                    diff = round(curr_odd - prev_odd, 2)
                    drift[f"{m_name}.{sel}"] = {
                        "prior": prev_odd,
                        "current": curr_odd,
                        "drift": diff,
                    }

    return {"status": "line_movement_recorded", "drift": drift}


def record_audit_entry(
    fixture: dict,
    bucket: str,
    captured_at: str,
    snapshot_path: Path,
    snapshot_data: dict,
    movement: dict,
) -> dict:
    """Append structured tracking audit event to JSONL ledger."""
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "logged_at": datetime.now(ISTANBUL).isoformat(),
        "captured_at": captured_at,
        "lead_time_bucket": bucket,
        "league": fixture.get("competition", "Champions League"),
        "home": fixture.get("home"),
        "away": fixture.get("away"),
        "date": fixture.get("date"),
        "kickoff": fixture.get("kickoff") or (f"{fixture.get('date')}T{fixture.get('time')}:00+03:00" if fixture.get("time") else None),
        "snapshot_file": snapshot_path.name,
        "markets_captured": list(snapshot_data.get("markets", {}).keys()),
        "movement": movement,
    }
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def run_cadence_check(
    fixtures: list[dict],
    odds_dir: Path = DEFAULT_ODDS_DIR,
    now: datetime | None = None,
    force_bucket: str | None = None,
) -> list[dict]:
    """Inspect all fixtures and trigger odds pulls for active or forced cadence windows."""
    if now is None:
        now = datetime.now(ISTANBUL)

    actions_taken = []

    for fix in fixtures:
        kickoff = parse_kickoff(fix)
        if not kickoff:
            continue

        bucket = force_bucket or determine_active_cadence_bucket(kickoff, now)
        if not bucket:
            # Not currently in T-24h, T-4h, or T-1h window
            continue

        slug = fixture_slug(
            fix.get("competition", "Champions League"),
            fix["home"],
            fix["away"],
            fix["date"],
        )
        bucket_file = odds_dir / "snapshots" / bucket / f"{slug}.json"

        # Check if already captured in this bucket window (unless forced)
        if bucket_file.exists() and force_bucket is None:
            logger.info(f"Fixture {slug} already has snapshot for bucket {bucket}. Skipping.")
            continue

        # Check for previous snapshot to compare movement
        prev_data = None
        if bucket_file.exists():
            try:
                prev_data = json.loads(bucket_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        else:
            # Check other buckets or latest
            latest_file = odds_dir / "latest" / f"{slug}.json"
            if latest_file.exists():
                try:
                    prev_data = json.loads(latest_file.read_text(encoding="utf-8"))
                except Exception:
                    pass

        logger.info(
            f"Triggering [{bucket}] odds scrape for {fix['home']} vs {fix['away']} (Kickoff: {kickoff.strftime('%H:%M')})"
        )
        snapshots = scrape_live_odds([fix], captured_at=now.isoformat(), lead_time_bucket=bucket)
        if not snapshots:
            logger.warning(f"Failed to scrape odds for {fix['home']} vs {fix['away']}")
            continue

        saved_paths = save_odds_snapshots(snapshots, odds_dir)
        if saved_paths:
            snap = snapshots[0]
            movement = calculate_odds_movement(prev_data, snap)
            audit_entry = record_audit_entry(
                fixture=fix,
                bucket=bucket,
                captured_at=now.isoformat(),
                snapshot_path=saved_paths[0],
                snapshot_data=snap,
                movement=movement,
            )
            actions_taken.append(audit_entry)
            logger.info(
                f"Successfully archived [{bucket}] snapshot for {fix['home']} vs {fix['away']}: {saved_paths[0].name}"
            )

    return actions_taken


def daemon_loop(
    fixtures_path: Path,
    odds_dir: Path,
    interval_seconds: int = 300,
) -> None:
    """Continuously monitor match kickoffs and record odds at T-24h, T-4h, and T-1h."""
    logger.info(f"Starting automated odds daemon (poll interval: {interval_seconds}s)")
    try:
        while True:
            try:
                if fixtures_path.exists():
                    fixtures = json.loads(fixtures_path.read_text(encoding="utf-8")).get("fixtures", [])
                    now = datetime.now(ISTANBUL)
                    actions = run_cadence_check(fixtures, odds_dir=odds_dir, now=now)
                    if actions:
                        logger.info(f"Completed cadence run: {len(actions)} snapshot(s) updated.")
            except Exception as e:
                logger.error(f"Error in daemon cycle: {e}")
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        logger.info("Daemon stopped by user.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixtures",
        type=Path,
        default=DEFAULT_FIXTURES_PATH,
        help="Path to curated daily fixtures JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_ODDS_DIR,
        help="Output directory for snapshots",
    )
    parser.add_argument(
        "--force-bucket",
        choices=["24h", "4h", "1h"],
        default=None,
        help="Force capture for a specific lead-time bucket",
    )
    parser.add_argument(
        "--now",
        type=str,
        default=None,
        help="Simulated current Europe/Istanbul ISO timestamp (e.g. 2026-11-04T19:15:00+03:00)",
    )
    parser.add_argument(
        "--daemon",
        action="store_true",
        help="Run continuously as a background monitoring daemon",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Daemon sleep interval between checks in seconds (default: 300)",
    )
    args = parser.parse_args()

    fixtures_data = json.loads(args.fixtures.read_text(encoding="utf-8"))
    fixtures = fixtures_data.get("fixtures", [])

    if args.daemon:
        daemon_loop(args.fixtures, args.out, interval_seconds=args.interval)
    else:
        now_dt = datetime.fromisoformat(args.now) if args.now else datetime.now(ISTANBUL)
        logger.info(f"Executing cadence evaluation at {now_dt.isoformat()}")
        actions = run_cadence_check(
            fixtures,
            odds_dir=args.out,
            now=now_dt,
            force_bucket=args.force_bucket,
        )
        logger.info(f"Cadence check finished. Total actions: {len(actions)}")


if __name__ == "__main__":
    main()

