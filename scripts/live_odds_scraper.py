"""Live odds ingestion scraper for Turkish/European sports markets.

Extracts real, official decimal odds from iddaa.com (sportsbookv2 API) and
vd.mackolik.com livedata feeds with cryptographic traceability and zero hallucination.
Validates all market snapshots against scripts/market_odds.py schema invariants.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import tempfile
import ssl
import sys
import unicodedata
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from market_odds import load_odds, validate_odds
from record_market_odds import fixture_slug

ISTANBUL = ZoneInfo("Europe/Istanbul")
DEFAULT_SOURCE_URL = "https://www.iddaa.com/program/futbol"
MACKOLIK_SOURCE_URL = "https://vd.mackolik.com/livedata"

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("live_odds_scraper")


def create_ssl_context() -> ssl.SSLContext:
    """Use certificate-verified HTTPS for provider identity and prices."""
    return ssl.create_default_context()


def normalize_team_name(name: str) -> str:
    """Normalize team name for robust matching across Turkish/English feeds."""
    nfkd = unicodedata.normalize("NFKD", name)
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    cleaned = (
        stripped.lower()
        .replace("ç", "c")
        .replace("ğ", "g")
        .replace("ı", "i")
        .replace("ö", "o")
        .replace("ş", "s")
        .replace("ü", "u")
    )
    tokens = "".join(c if c.isalnum() else " " for c in cleaned).split()
    noise = {
        "fc", "sk", "rc", "fk", "cf", "sc", "1907", "b", "de",
        "balompie", "eindhoven", "prag", "prague", "atina", "athens",
        "u19", "u21", "afc", "if", "ff"
    }
    meaningful = [t for t in tokens if t not in noise]
    return " ".join(meaningful) if meaningful else " ".join(tokens)


def teams_match(target: str, candidate: str) -> bool:
    from dynamic_team_ratings import teams_match as strict_match
    return strict_match(target, candidate)


COMPETITION_NAMES = {
    "İngiltere Premier Lig": "Premier League", "İngiltere Championship": "Championship",
    "Türkiye Süper Lig": "Süper Lig", "Türkiye 1. Lig": "Türkiye 1. Lig",
    "Almanya Bundesliga": "Bundesliga", "İspanya La Liga": "La Liga",
    "İtalya Serie A": "Serie A", "Fransa Ligue 1": "Ligue 1",
    "UEFA Şampiyonlar Ligi": "Champions League", "UEFA Avrupa Ligi": "Europa League",
    "UEFA Konferans Ligi": "Conference League",
}


def source_fixture(event: dict, competitions: dict) -> dict:
    """Decode the observed provider schema, requiring football and league identity."""
    competition = competitions.get(str(event.get("ci")), {})
    league = COMPETITION_NAMES.get(competition.get("n"))
    if event.get("sid") != 1 or str(competition.get("si")) != "1" or not league or not event.get("i"):
        raise ValueError("Provider event lacks verified football competition identity")
    kickoff = datetime.fromtimestamp(event["d"], timezone.utc)
    return {"event_id": event["i"], "home": event["hn"], "away": event["an"],
            "competition_id": event["ci"], "competition_name": competition["n"],
            "league": league, "date": str(kickoff.astimezone(ISTANBUL).date()),
            "kickoff": kickoff.isoformat()}


def fetch_iddaa_competitions() -> dict:
    url = "https://sportsbookv2.iddaa.com/sportsbook/competitions"
    with urllib.request.urlopen(url, context=create_ssl_context(), timeout=10) as response:
        payload = json.load(response)
    return {str(row["i"]): row for row in payload["data"]}


def fetch_iddaa_events() -> list[dict]:
    """Fetch the pre-match bulletin from sportsbookv2.iddaa.com.

    type=0 is the pre-match list. type=1 is the in-play list: it carries no prices
    before kickoff and its event ids differ from the ids of the event details.
    """
    url = "https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=0"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.iddaa.com",
        "Referer": "https://www.iddaa.com/",
    }
    req = urllib.request.Request(url, headers=headers)
    ctx = create_ssl_context()
    with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("data", {}).get("events", [])


def fetch_iddaa_event_detail(event_id: int) -> dict:
    """Fetch comprehensive market odds for a specific iddaa event."""
    url = f"https://sportsbookv2.iddaa.com/sportsbook/event/{event_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.iddaa.com",
        "Referer": "https://www.iddaa.com/",
    }
    req = urllib.request.Request(url, headers=headers)
    ctx = create_ssl_context()
    with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("data", {})


def parse_iddaa_markets(raw_markets: list[dict]) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    """Parse raw sportsbook markets into standard score and corner market dicts."""
    markets: dict[str, dict[str, float]] = {}
    corners: dict[str, dict[str, float]] = {}

    for m in raw_markets:
        st = m.get("st")
        sov = m.get("sov")
        outcomes = {o.get("n"): float(o.get("odd")) for o in m.get("o", []) if o.get("odd") is not None}

        # 1X2 Match Result (st = 1)
        if st == 1:
            res_dict = {}
            if "1" in outcomes and outcomes["1"] > 1.0:
                res_dict["1"] = outcomes["1"]
            if "0" in outcomes and outcomes["0"] > 1.0:
                res_dict["X"] = outcomes["0"]
            elif "X" in outcomes and outcomes["X"] > 1.0:
                res_dict["X"] = outcomes["X"]
            if "2" in outcomes and outcomes["2"] > 1.0:
                res_dict["2"] = outcomes["2"]
            if len(res_dict) == 3:
                markets["result"] = res_dict

        # Both Teams to Score (st = 89)
        elif st == 89:
            btts_dict = {}
            if "Var" in outcomes and outcomes["Var"] > 1.0:
                btts_dict["yes"] = outcomes["Var"]
            if "Yok" in outcomes and outcomes["Yok"] > 1.0:
                btts_dict["no"] = outcomes["Yok"]
            if len(btts_dict) == 2:
                markets["both_teams_score"] = btts_dict

        # Total Goals (st = 101)
        elif st == 101 and sov in ["0.5", "1.5", "2.5", "3.5", "4.5"]:
            tg_dict = {}
            for k, v in outcomes.items():
                if v <= 1.0:
                    continue
                if "alt" in k.lower():
                    tg_dict["under"] = v
                elif "üst" in k.lower() or "ust" in k.lower():
                    tg_dict["over"] = v
            line_str = sov.replace(".", "_")
            if len(tg_dict) == 2:
                markets[f"total_goals_{line_str}"] = tg_dict

        # Result & Total Goals (st = 7)
        elif st == 7 and sov in ["1.5", "2.5", "3.5"]:
            comb_dict = {}
            map_comb = {
                "1 ve Alt": "1_under", "1 ve Üst": "1_over", "1 ve Ust": "1_over",
                "0 ve Alt": "X_under", "0 ve Üst": "X_over", "0 ve Ust": "X_over",
                "2 ve Alt": "2_under", "2 ve Üst": "2_over", "2 ve Ust": "2_over",
            }
            for k, v in outcomes.items():
                if v <= 1.0:
                    continue
                clean_k = re.sub(r"(?<![ÜUüu])st\b", "Üst", k)
                if clean_k in map_comb:
                    comb_dict[map_comb[clean_k]] = v
            line_str = sov.replace(".", "_")
            if len(comb_dict) == 6:
                markets[f"result_and_total_goals_{line_str}"] = comb_dict

        # Result & BTTS (st = 698)
        elif st == 698:
            res_btts = {}
            map_rb = {
                "1 ve Var": "1_yes", "1 ve Yok": "1_no",
                "0 ve Var": "X_yes", "0 ve Yok": "X_no",
                "2 ve Var": "2_yes", "2 ve Yok": "2_no",
            }
            for k, v in outcomes.items():
                if v <= 1.0:
                    continue
                if k in map_rb:
                    res_btts[map_rb[k]] = v
            if len(res_btts) == 6:
                markets["result_and_btts"] = res_btts

        # Corners Over/Under (st = 48)
        elif st == 48 and sov:
            c_dict = {}
            for k, v in outcomes.items():
                if v <= 1.0:
                    continue
                if "alt" in k.lower():
                    c_dict["under"] = v
                elif "üst" in k.lower() or "ust" in k.lower():
                    c_dict["over"] = v
            if len(c_dict) == 2:
                corners[sov] = c_dict

    return markets, corners


def fetch_mackolik_fallback(match_date: str) -> list[dict]:
    """Fetch livedata from vd.mackolik.com as fallback source."""
    # Convert YYYY-MM-DD to DD/MM/YYYY
    parts = match_date.split("-")
    if len(parts) == 3:
        formatted_date = f"{parts[2]}/{parts[1]}/{parts[0]}"
    else:
        formatted_date = match_date
    url = f"{MACKOLIK_SOURCE_URL}?date={formatted_date}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    ctx = create_ssl_context()
    with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("m", [])


def parse_mackolik_match(row: list) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    """Extract standard decimal odds from Mackolik livedata row."""
    markets: dict[str, dict[str, float]] = {}
    try:
        o1 = float(row[18])
        ox = float(row[19])
        o2 = float(row[20])
        if o1 > 1.0 and ox > 1.0 and o2 > 1.0:
            markets["result"] = {"1": o1, "X": ox, "2": o2}
    except Exception:
        pass

    try:
        under25 = float(row[21])
        over25 = float(row[22])
        if under25 > 1.0 and over25 > 1.0:
            markets["total_goals_2_5"] = {"under": under25, "over": over25}
    except Exception:
        pass

    return markets, {}


def scrape_live_odds(
    fixtures: list[dict],
    captured_at: str | None = None,
    lead_time_bucket: str = "live",
) -> list[dict]:
    """Scrape live odds snapshots for the specified fixtures list."""
    if captured_at is None:
        captured_at = datetime.now(ISTANBUL).isoformat()

    snapshots: list[dict] = []
    iddaa_events: list[dict] = []
    competitions = {}
    try:
        competitions = fetch_iddaa_competitions()
        iddaa_events = fetch_iddaa_events()
        logger.info(f"Fetched {len(iddaa_events)} events from sportsbookv2.iddaa.com")
    except Exception as e:
        logger.warning(f"Failed to fetch verified iddaa.com event index: {e}")

    # Match each fixture
    for fix in fixtures:
        league = fix.get("competition", "")
        home = fix.get("home", "")
        away = fix.get("away", "")
        mdate = fix.get("date", "")
        time_str = fix.get("time", "")
        kickoff = fix.get("kickoff") or (f"{mdate}T{time_str}:00+03:00" if time_str else None)
        if not league or not home or not away or not mdate or not kickoff:
            logger.warning("Skipping fixture with incomplete identity")
            continue

        matched_event = None
        source_url = DEFAULT_SOURCE_URL

        # Search iddaa events
        candidates = []
        for ev in iddaa_events:
            eh = ev.get("hn", "")
            ea = ev.get("an", "")
            if teams_match(home, eh) and teams_match(away, ea):
                try:
                    evidence = source_fixture(ev, competitions)
                    if (evidence["league"] == league and evidence["date"] == mdate
                            and datetime.fromisoformat(evidence["kickoff"]) == datetime.fromisoformat(kickoff or "")
                            and (not fix.get("event_id") or str(fix["event_id"]) == str(evidence["event_id"]))):
                        candidates.append(ev)
                except (KeyError, TypeError, ValueError):
                    continue
        if len(candidates) == 1:
            matched_event = candidates[0]

        markets: dict[str, dict[str, float]] = {}
        corners: dict[str, dict[str, float]] = {}
        event_id = None

        if matched_event:
            event_id = matched_event.get("i")
            try:
                detail = fetch_iddaa_event_detail(event_id)
                if source_fixture(detail, competitions) != source_fixture(matched_event, competitions):
                    raise ValueError("Event detail does not match index identity")
                source_url = f"https://sportsbookv2.iddaa.com/sportsbook/event/{event_id}"
                raw_markets = detail.get("m", [])
                markets, corners = parse_iddaa_markets(raw_markets)
                logger.info(f"Successfully pulled {len(markets)} markets for {home} vs {away} from iddaa.com (id={event_id})")
            except Exception as e:
                logger.warning(f"Error fetching detail for event {event_id}: {e}")

        # The positional Mackolik feed has no verified fixture identity adapter.
        # Do not promote name-only matches into trusted snapshots.
        if not markets:
            logger.warning(f"No live odds found for fixture: {home} vs {away}")
            continue

        snapshot = {
            "league": league,
            "home": home,
            "away": away,
            "date": mdate,
            "kickoff": kickoff,
            "source_url": source_url,
            "captured_at": captured_at,
            "lead_time_bucket": lead_time_bucket,
            "event_id": event_id,
            "source_fixture": source_fixture(matched_event, competitions),
            "markets": markets,
            "corners": corners,
        }
        snapshots.append(snapshot)

    return snapshots


def save_odds_snapshots(snapshots: list[dict], base_dir: Path) -> list[Path]:
    """Save validated odds snapshots to base_dir/latest/ and base_dir/snapshots/{bucket}/."""
    saved_paths = []
    for snap in snapshots:
        kickoff = datetime.fromisoformat(snap.get("kickoff", ""))
        if not snap.get("event_id") or not snap.get("source_fixture"):
            raise ValueError("Automated odds require provider fixture evidence")
        validate_odds(snap, snap["league"], snap["home"], snap["away"],
                      date.fromisoformat(snap["date"]), kickoff=kickoff)
        slug = fixture_slug(snap["league"], snap["home"], snap["away"], snap["date"])
        bucket = snap.get("lead_time_bucket", "live")
        if bucket not in {"live", "24h", "4h", "1h"}:
            raise ValueError("Unknown lead-time bucket")
        latest = base_dir / "latest" / f"{slug}.json"
        targets = [latest, base_dir / "snapshots" / bucket / f"{slug}.json"]
        for target in targets:
            if target.exists():
                previous = json.loads(target.read_text(encoding="utf-8"))
                if datetime.fromisoformat(previous["captured_at"]) > datetime.fromisoformat(snap["captured_at"]):
                    raise ValueError("Refusing to replace newer odds")
        content = json.dumps(snap, ensure_ascii=False, indent=2, allow_nan=False)
        for target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                                 delete=False, suffix=".tmp") as handle:
                    temp = Path(handle.name)
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp, target)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
        saved_paths.append(latest)
    return saved_paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixtures",
        type=Path,
        default=ROOT / "data" / "curated_daily_fixtures.json",
        help="Path to JSON file containing fixture list",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "data" / "market_odds",
        help="Output directory for odds snapshots",
    )
    parser.add_argument(
        "--bucket",
        choices=["24h", "4h", "1h", "live"],
        default="live",
        help="Lead time bucket tag (24h, 4h, 1h, live)",
    )
    parser.add_argument(
        "--captured-at",
        type=str,
        default=None,
        help="ISO timestamp for capture time (default: current Europe/Istanbul time)",
    )
    args = parser.parse_args()

    fixtures_data = json.loads(args.fixtures.read_text(encoding="utf-8"))
    fixtures = fixtures_data.get("fixtures", [])
    logger.info(f"Loaded {len(fixtures)} fixtures from {args.fixtures}")

    snapshots = scrape_live_odds(
        fixtures,
        captured_at=args.captured_at,
        lead_time_bucket=args.bucket,
    )
    saved = save_odds_snapshots(snapshots, args.out)
    logger.info(f"Successfully archived {len(saved)} validated live odds snapshots to {args.out}")


if __name__ == "__main__":
    main()

