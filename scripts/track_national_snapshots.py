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


import unicodedata

def canonical_name(s: str) -> str:
    """Canonical normalization: fold dotted/undotted I/i, strip diacritics via NFKD."""
    s = s.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def capture_national_slate_snapshot(bucket: str = "manual_snapshot") -> dict:
    """Scrape and record all current international matches from live Iddaa feed."""
    print(f"[{datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')}] Canlı Iddaa akışından milli maçlar taranıyor (Bucket: {bucket})...")
    events = live_odds_scraper.fetch_iddaa_events()
    
    national_events = []
    uefa_teams_raw = [
        "türkiye", "fransa", "belçika", "italya", "almanya", "hollanda", 
        "yunanistan", "sırbistan", "ispanya", "ingiltere", "hırvatistan", "çekya",
        "portekiz", "danimarka", "norveç", "galler", "isviçre", "iskoçya",
        "avusturya", "irlanda", "polonya", "isveç", "romanya", "bosna hersek",
        "kuzey makedonya", "slovenya", "macaristan", "ukrayna", "gürcistan",
        "kosova", "kuzey irlanda", "moldova", "kazakistan", "slovakya", "faroe adaları"
    ]
    uefa_teams_canonical = {canonical_name(t) for t in uefa_teams_raw}
    
    for ev in events:
        if ev.get("sid") != 1:
            continue
        hn = str(ev.get("hn", "")).strip()
        an = str(ev.get("an", "")).strip()
        # Exclude youth, women, and esports which contain parentheses like (U21), (K), (E-spor)
        if "(" in hn or "(" in an:
            continue
            
        hn_c = canonical_name(hn)
        an_c = canonical_name(an)
        
        is_uefa = any(t in hn_c for t in uefa_teams_canonical) and any(t in an_c for t in uefa_teams_canonical)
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

    print(f"\n==================================================================================")
    print(f"📊 SNAPSHOT KAYIT RAPORU (Bucket: {bucket})")
    print(f"==================================================================================")
    print(f"Toplam kaydedilen UEFA maçı: {len(records)} dosya -> {output_dir}")
    print(f"{'Tarih / Saat':16s} | {'Maç':35s} | {'1X2 Oranları':18s} | {'2.5 Ü/A':12s} | {'KG V/Y':12s}")
    print("-" * 102)
    for r in sorted(records, key=lambda x: (x.get("date", ""), x.get("kickoff", ""))):
        m = r.get("markets", {})
        res = m.get("result", {})
        res_str = f"{res.get('1', '-')}/{res.get('X', '-')}/{res.get('2', '-')}"
        ou = m.get("total_goals_2_5", {})
        ou_str = f"{ou.get('over', '-')}/{ou.get('under', '-')}"
        btts = m.get("both_teams_score", {})
        btts_str = f"{btts.get('yes', '-')}/{btts.get('no', '-')}"
        ko = r.get("kickoff", "")[:16].replace("T", " ")
        lbl = f"{r.get('home')} vs {r.get('away')}"
        print(f"{ko:16s} | {lbl[:35]:35s} | {res_str:18s} | {ou_str:12s} | {btts_str:12s}")

    # Bütünlük Kontrolü (Integrity Check against locked predictions)
    locked_path = ROOT / "reports" / "national_evaluation" / "pre_kickoff_predictions_locked.json"
    if locked_path.exists():
        try:
            locked_data = json.loads(locked_path.read_text(encoding="utf-8"))
            captured_names = {canonical_name(r.get("home", "")) + " vs " + canonical_name(r.get("away", "")) for r in records}
            # Also check individual team occurrences
            captured_teams = {canonical_name(r.get("home", "")) for r in records} | {canonical_name(r.get("away", "")) for r in records}
            
            missing_locked_active = []
            today_str = datetime.now(ISTANBUL).strftime("%Y-%m-%d")
            now_dt = datetime.now(ISTANBUL)
            for fix in locked_data.get("fixtures", []):
                fix_date = fix.get("date", "")
                ko_iso = fix.get("kickoff_iso", "")
                ko_dt = datetime.fromisoformat(ko_iso) if ko_iso else None
                h_c = canonical_name(fix.get("home_team", ""))
                a_c = canonical_name(fix.get("away_team", ""))
                
                # Check if match is upcoming (kickoff in the future or within 10 minutes of start)
                is_upcoming_today = (fix_date == today_str) and (ko_dt is None or ko_dt > now_dt)
                if is_upcoming_today:
                    h_found = any(h_c in t or t in h_c for t in captured_teams)
                    a_found = any(a_c in t or t in a_c for t in captured_teams)
                    if not (h_found and a_found):
                        missing_locked_active.append(f"{fix_date} | {fix.get('home_team')} vs {fix.get('away_team')}")

            if missing_locked_active:
                print("\n❌ [KRİTİK BÜTÜNLÜK HATASI] Bugün oynanacak aşağıdaki kilitli maçlar bültende bulunamadı:")
                for m_fix in missing_locked_active:
                    print(f"   - {m_fix}")
                
                # Sesli ve dosya tabanlı uyarı mekanizması
                try:
                    import winsound
                    winsound.MessageBeep(winsound.MB_ICONHAND)
                    winsound.Beep(1000, 1000)
                except Exception:
                    pass
                
                alert_file = ROOT / "SNAPSHOT_ALERT.txt"
                alert_msg = (
                    f"[{datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')}] KRİTİK BÜTÜNLÜK UYARISI\n"
                    f"Bucket: {bucket}\n"
                    f"Eksik Maçlar:\n" + "\n".join(f" - {m}" for m in missing_locked_active) + "\n"
                )
                alert_file.write_text(alert_msg, encoding="utf-8")
                
                print(f"Task Scheduler sıfır olmayan çıkış koduyla uyarılacak (exit code 2). Uyarı dosyası yazıldı: {alert_file}")
                sys.exit(2)
            else:
                print("\n✅ [BÜTÜNLÜK DOĞRULANDI] Bugün oynanacak tüm kilitli maçlar snapshot'ta mevcuttur.")
        except Exception as e:
            print(f"Bütünlük kontrolü sırasında hata: {e}")

    return records


if __name__ == "__main__":
    bucket_arg = sys.argv[1] if len(sys.argv) > 1 else "manual_snapshot"
    capture_national_slate_snapshot(bucket_arg)
