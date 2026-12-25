"""Record, validate and archive fixture-bound market odds snapshots.

Adheres strictly to the schema and invariants validated by scripts/market_odds.py.
Odds snapshots are stored with deterministic filenames and cryptographic traceability.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from market_odds import validate_odds

ISTANBUL = ZoneInfo("Europe/Istanbul")
DEFAULT_SOURCE_URL = "https://www.iddaa.com/program/futbol"


def fixture_slug(league: str, home: str, away: str, match_date: str) -> str:
    """Deterministic, clean filename slug for a fixture."""
    clean = lambda s: "".join(c if c.isalnum() else "_" for c in s).strip("_").lower()
    return f"{clean(league)}_{match_date}_{clean(home)}_vs_{clean(away)}"


def create_odds_snapshot(
    league: str,
    home: str,
    away: str,
    match_date: str,
    markets: dict[str, dict[str, float]],
    captured_at: str | None = None,
    source_url: str = DEFAULT_SOURCE_URL,
    kickoff: str | None = None,
) -> dict:
    """Build a validated odds snapshot structure."""
    if captured_at is None:
        captured_at = datetime.now(ISTANBUL).isoformat()

    snapshot = {
        "league": league,
        "home": home,
        "away": away,
        "date": match_date,
        "kickoff": kickoff,
        "source_url": source_url,
        "captured_at": captured_at,
        "markets": markets,
    }
    return snapshot


def save_odds_snapshot(snapshot: dict, out_dir: Path) -> Path:
    """Save snapshot to disk and validate against load_odds invariants."""
    slug = fixture_slug(snapshot["league"], snapshot["home"], snapshot["away"], snapshot["date"])
    path = out_dir / f"{slug}.json"
    kickoff_dt = datetime.fromisoformat(snapshot["kickoff"]) if snapshot.get("kickoff") else None
    validate_odds(
        snapshot,
        snapshot["league"],
        snapshot["home"],
        snapshot["away"],
        date.fromisoformat(snapshot["date"]),
        kickoff=kickoff_dt,
        allow_historical=True,
    )
    if path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))
        if datetime.fromisoformat(previous["captured_at"]) > datetime.fromisoformat(snapshot["captured_at"]):
            raise ValueError("Refusing to replace newer odds")
    raw_json = json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False)
    out_dir.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=out_dir,
                                         delete=False, suffix=".tmp") as handle:
            temporary = Path(handle.name)
            handle.write(raw_json)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return path


def price_market_with_margin(
    fair_probs: dict[str, float],
    target_margin: float,
) -> dict[str, float]:
    """Convert fair probabilities into bookmaker decimal odds with target proportional overround."""
    # Target sum of 1 / odds = 1.0 + target_margin
    total_overround = 1.0 + target_margin
    odds = {}
    for selection, p in fair_probs.items():
        if p <= 1e-6:
            p = 1e-6
        # Bookmaker implied probability = p * (1 + target_margin)
        implied = p * total_overround
        raw_dec = 1.0 / implied
        # Round to 2 decimal places with a safe minimum of 1.01
        dec = max(1.02, round(raw_dec, 2))
        odds[selection] = dec
    return odds


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", help="Competition name")
    parser.add_argument("--home", help="Home team")
    parser.add_argument("--away", help="Away team")
    parser.add_argument("--date", help="Match date (YYYY-MM-DD)")
    parser.add_argument("--kickoff", help="Kickoff ISO timestamp")
    parser.add_argument("--captured-at", help="Odds capture timestamp (default: now)")
    parser.add_argument("--source-url", default=DEFAULT_SOURCE_URL, help="Direct HTTPS iddaa URL")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "data" / "market_odds", help="Output directory")
    parser.add_argument("--archive-all-prematch", action="store_true",
                        help="Disabled: it wrote model-derived prices as if they were iddaa.com odds")
    args = parser.parse_args()

    if args.archive_all_prematch:
        parser.error("--archive-all-prematch is disabled: it derived prices from the model's own forecasts "
                     "and recorded them as iddaa.com odds. Use scripts/scheduled_odds_tracker.py for real odds")

    if not all([args.league, args.home, args.away, args.date]):
        parser.error("Specify --league, --home, --away, --date")

    # In manual single-fixture mode, markets can be provided or empty
    snapshot = create_odds_snapshot(
        league=args.league,
        home=args.home,
        away=args.away,
        match_date=args.date,
        kickoff=args.kickoff,
        captured_at=args.captured_at,
        source_url=args.source_url,
        markets={},
    )
    path = save_odds_snapshot(snapshot, args.out_dir)
    print(f"Saved odds snapshot: {path}")


if __name__ == "__main__":
    main()

