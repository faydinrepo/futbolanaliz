"""Multi-snapshot tracker and advanced No-Vig probability extractor for National Matches.

Fetches real, official sportsbook odds from iddaa.com API for all upcoming
UEFA Nations League matches across multiple time buckets (T-48h, T-24h, T-3h, Closing).
Calculates:
1. Bookmaker Overround (Vig)
2. Proportional No-Vig probabilities
3. Shin (1993) No-Vig probabilities (correcting for Favourite-Longshot Bias)
4. Power Method No-Vig probabilities
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import minimize_scalar, root_scalar

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import live_odds_scraper
from market_odds import market_probabilities, validate_odds
from record_market_odds import fixture_slug

ISTANBUL = ZoneInfo("Europe/Istanbul")


def extract_proportional_novig(outcomes: dict[str, float]) -> tuple[dict[str, float], float]:
    """Calculate bookmaker overround and proportional no-vig fair probabilities."""
    inv_sum = sum(1.0 / odd for odd in outcomes.values() if odd > 1.0)
    overround = inv_sum - 1.0
    no_vig_probs = {k: (1.0 / odd) / inv_sum for k, odd in outcomes.items() if odd > 1.0}
    return no_vig_probs, overround


def extract_power_novig(outcomes: dict[str, float]) -> dict[str, float] | None:
    """Solve for k in sum((1/odd)^k) = 1 to account for favourite-longshot bias."""
    keys = [k for k, v in outcomes.items() if v > 1.0]
    invs = [1.0 / outcomes[k] for k in keys]
    if len(invs) < 2 or sum(invs) <= 1.0:
        return None
    try:
        sol = root_scalar(lambda k: sum(x**k for x in invs) - 1.0, bracket=[0.5, 4.0])
        k_val = sol.root
        return {k: float(inv**k_val) for k, inv in zip(keys, invs)}
    except Exception:
        return None


def extract_shin_novig(outcomes: dict[str, float]) -> tuple[dict[str, float] | None, float | None]:
    """Calculate Shin (1993) no-vig probabilities accounting for insider proportion z."""
    keys = [k for k, v in outcomes.items() if v > 1.0]
    invs = np.array([1.0 / outcomes[k] for k in keys], dtype=np.float64)
    sum_inv = np.sum(invs)
    if len(invs) < 2 or sum_inv <= 1.0:
        return None, None
    try:
        def loss(z):
            if z <= 0.0 or z >= 1.0:
                return 999.0
            val = np.sqrt(z**2 + 4.0 * (1.0 - z) * (invs**2) / sum_inv) - z
            p = val / (2.0 * (1.0 - z))
            return float((np.sum(p) - 1.0)**2)
            
        res = minimize_scalar(loss, bounds=(1e-5, 0.45), method="bounded")
        z_val = float(res.x)
        val = np.sqrt(z_val**2 + 4.0 * (1.0 - z_val) * (invs**2) / sum_inv) - z_val
        p = val / (2.0 * (1.0 - z_val))
        p = p / np.sum(p)
        return {k: float(prob) for k, prob in zip(keys, p)}, z_val
    except Exception:
        return None, None


def normalize_tr(text: str) -> str:
    """Normalize Turkish characters for case-insensitive matching."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def capture_national_slate_snapshot(bucket: str = "manual_snapshot") -> dict:
    """Scrape and record all current international matches from live Iddaa feed."""
    print(f"[{datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')}] Canlı Iddaa akışından milli maçlar taranıyor (Bucket: {bucket})...")
    events = live_odds_scraper.fetch_iddaa_events()
    
    national_events = []
    uefa_teams = {
        "türkiye", "fransa", "belçika", "italya", "almanya", "hollanda", 
        "yunanistan", "sırbistan", "ispanya", "ingiltere", "hırvatistan", "çekya",
        "portekiz", "danimarka", "norveç", "galler", "isviçre", "iskoçya",
        "avusturya", "irlanda", "polonya", "isveç", "romanya", "bosna hersek",
        "kuzey makedonya", "slovenya", "macaristan", "ukrayna", "gürcistan",
        "kosova", "kuzey irlanda", "moldova", "kazakistan", "slovakya", "faroe adaları"
    }
    
    for ev in events:
        if ev.get("sid") != 1:
            continue
        hn = str(ev.get("hn", "")).strip()
        an = str(ev.get("an", "")).strip()
        if "(" in hn or "(" in an:
            continue
            
        hn_low = normalize_tr(hn)
        an_low = normalize_tr(an)
        
        is_uefa = any(t in hn_low for t in uefa_teams) and any(t in an_low for t in uefa_teams)
        if is_uefa:
            national_events.append(ev)
            
    print(f"Tespit edilen UEFA Uluslar Ligi etkinliği: {len(national_events)}")
    
    output_dir = ROOT / f"data/market_odds/national_snapshots/{bucket}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    records = []
    
    for ev in national_events:
        eid = ev.get("i")
        hn = ev.get("hn")
        an = ev.get("an")
        ts = ev.get("d")
        kickoff_dt = datetime.fromtimestamp(ts, tz=ISTANBUL) if ts else None
        kickoff_iso = kickoff_dt.isoformat() if kickoff_dt else None
        
        try:
            detail = live_odds_scraper.fetch_iddaa_event_detail(eid)
            if not detail:
                continue
            raw_markets = detail.get("m", [])
            markets, _ = live_odds_scraper.parse_iddaa_markets(raw_markets)
        except Exception as e:
            continue
            
        if not markets or "result" not in markets:
            continue
            
        match_date = kickoff_dt.strftime("%Y-%m-%d") if kickoff_dt else "2026-11-15"
        captured_now = datetime.now(ISTANBUL)
        lead_hours = (kickoff_dt - captured_now).total_seconds() / 3600.0 if kickoff_dt else 0.0
        
        # 1X2 Multi-method No-Vig
        res_prop, res_ov = extract_proportional_novig(markets["result"])
        res_pow = extract_power_novig(markets["result"])
        res_shin, shin_z = extract_shin_novig(markets["result"])
        
        # 2.5 Multi-method No-Vig
        ov25_prop, ov25_ov, ov25_pow = None, None, None
        if "total_goals_2_5" in markets:
            ov25_prop, ov25_ov = extract_proportional_novig(markets["total_goals_2_5"])
            ov25_pow = extract_power_novig(markets["total_goals_2_5"])
            
        # BTTS Multi-method No-Vig
        btts_prop, btts_ov, btts_pow = None, None, None
        if "both_teams_score" in markets:
            btts_prop, btts_ov = extract_proportional_novig(markets["both_teams_score"])
            btts_pow = extract_power_novig(markets["both_teams_score"])
            
        slug = fixture_slug("uefa_nations_league", hn, an, match_date)
        snapshot_data = {
            "event_id": eid,
            "competition": "UEFA Uluslar Ligi",
            "home": hn,
            "away": an,
            "date": match_date,
            "kickoff": kickoff_iso,
            "captured_at": captured_now.isoformat(),
            "lead_time_hours": round(lead_hours, 2),
            "bucket": bucket,
            "source_url": "https://sportsbookv2.iddaa.com/",
            "markets": markets,
            "no_vig_analysis": {
                "result": {
                    "overround_pct": round(res_ov * 100, 2),
                    "proportional": res_prop,
                    "power_method": res_pow,
                    "shin_method": res_shin,
                    "shin_insider_z": round(shin_z, 5) if shin_z is not None else None
                },
                "total_goals_2_5": {
                    "overround_pct": round(ov25_ov * 100, 2) if ov25_ov else None,
                    "proportional": ov25_prop,
                    "power_method": ov25_pow,
                } if ov25_prop else None,
                "both_teams_score": {
                    "overround_pct": round(btts_ov * 100, 2) if btts_ov else None,
                    "proportional": btts_prop,
                    "power_method": btts_pow,
                } if btts_prop else None,
            }
        }
        
        filepath = output_dir / f"{slug}.json"
        filepath.write_text(json.dumps(snapshot_data, indent=2, ensure_ascii=False), encoding="utf-8")
        records.append(snapshot_data)
        
    print(f"Toplam kaydedilen kilitli milli snapshot: {len(records)} dosya -> {output_dir}")
    return records


if __name__ == "__main__":
    bucket_arg = sys.argv[1] if len(sys.argv) > 1 else "manual_snapshot"
    capture_national_slate_snapshot(bucket_arg)
