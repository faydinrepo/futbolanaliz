"""Download and audit historical football-data.co.uk CSVs across 7 target leagues (2021-22 to 2025-26).

Saves raw CSVs under data/validation/football_data_co_uk/{season}_{code}.csv,
records SHA-256 hashes in manifest.json, audits League x Season x Column coverage,
and verifies team-name & date matching against reports/joint_goal_model/*_predictions.csv.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

try:
    import pandas as pd
except ImportError:  # pragma: no cover - stdlib callers only need _norm_key
    pd = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dynamic_team_ratings import normalize_text, team_key

FD_DIR = ROOT / "data" / "validation" / "football_data_co_uk"
MANIFEST_PATH = FD_DIR / "manifest.json"
REPORTS_DIR = ROOT / "reports" / "large_sample_evaluation"
JOINT_DIR = ROOT / "reports" / "joint_goal_model"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

LEAGUES: dict[str, dict[str, str]] = {
    "Premier League": {"code": "E0", "slug": "premier_league"},
    "Championship": {"code": "E1", "slug": "championship"},
    "La Liga": {"code": "SP1", "slug": "la_liga"},
    "Bundesliga": {"code": "D1", "slug": "bundesliga"},
    "Serie A": {"code": "I1", "slug": "serie_a"},
    "Ligue 1": {"code": "F1", "slug": "ligue_1"},
    "Süper Lig": {"code": "T1", "slug": "tff_superlig"},
}

SEASONS: dict[str, str] = {
    "2122": "2021-22",
    "2223": "2022-23",
    "2324": "2023-24",
    "2425": "2024-25",
    "2526": "2025-26",
}

EVAL_SEASONS = ("2023-24", "2024-25", "2025-26")

# Deterministic mapping from normalized football-data.co.uk names -> canonical normalized tokens / names
FD_TEAM_MAP: dict[str, str] = {
    # Premier League / Championship
    "man city": "Manchester City FC",
    "man united": "Manchester United FC",
    "nott'm forest": "Nottingham Forest FC",
    "nottm forest": "Nottingham Forest FC",
    "wolves": "Wolverhampton Wanderers FC",
    "sheffield united": "Sheffield United FC",
    "sheffield weds": "Sheffield Wednesday FC",
    "west brom": "West Bromwich Albion FC",
    "qpr": "Queens Park Rangers FC",
    "mk dons": "Milton Keynes Dons FC",
    "afc wimbledon": "AFC Wimbledon",
    "newcastle": "Newcastle United FC",
    "leeds": "Leeds United FC",
    "leicester": "Leicester City FC",
    "luton": "Luton Town FC",
    "ipswich": "Ipswich Town FC",
    "norwich": "Norwich City FC",
    "preston": "Preston North End FC",
    "blackburn": "Blackburn Rovers FC",
    "cardiff": "Cardiff City FC",
    "coventry": "Coventry City FC",
    "huddersfield": "Huddersfield Town AFC",
    "hull": "Hull City AFC",
    "middlesbrough": "Middlesbrough FC",
    "millwall": "Millwall FC",
    "plymouth": "Plymouth Argyle FC",
    "portsmouth": "Portsmouth FC",
    "rotherham": "Rotherham United FC",
    "stoke": "Stoke City FC",
    "sunderland": "Sunderland AFC",
    "swansea": "Swansea City AFC",
    "watford": "Watford FC",
    "birmingham": "Birmingham City FC",
    "bristol city": "Bristol City FC",
    "burnley": "Burnley FC",
    "charlton": "Charlton Athletic FC",
    "derby": "Derby County FC",
    "oxford": "Oxford United FC",
    "reading": "Reading FC",
    "wigan": "Wigan Athletic FC",
    "blackpool": "Blackpool FC",
    "peterborough": "Peterborough United FC",
    "barnsley": "Barnsley FC",
    "wrexham": "Wrexham AFC",
    # La Liga
    "alaves": "Deportivo Alavés",
    "ath bilbao": "Athletic Club",
    "ath madrid": "Club Atlético de Madrid",
    "betis": "Real Betis Balompié",
    "celta": "RC Celta de Vigo",
    "espanol": "RCD Espanyol de Barcelona",
    "espanyol": "RCD Espanyol de Barcelona",
    "la coruna": "RC Deportivo La Coruña",
    "real madrid": "Real Madrid CF",
    "sociedad": "Real Sociedad de Fútbol",
    "vallecano": "Rayo Vallecano de Madrid",
    "valladolid": "Real Valladolid CF",
    "granada": "Granada CF",
    "almeria": "UD Almería",
    "cadiz": "Cádiz CF",
    "las palmas": "UD Las Palmas",
    "leganes": "CD Leganés",
    "oviedo": "Real Oviedo",
    # Bundesliga
    "bayern munich": "FC Bayern München",
    "dortmund": "Borussia Dortmund",
    "m'gladbach": "Borussia Mönchengladbach",
    "mgladbach": "Borussia Mönchengladbach",
    "ein frankfurt": "Eintracht Frankfurt",
    "leverkusen": "Bayer 04 Leverkusen",
    "hoffenheim": "TSG 1899 Hoffenheim",
    "mainz": "1. FSV Mainz 05",
    "fc koln": "1. FC Köln",
    "koln": "1. FC Köln",
    "st pauli": "FC St. Pauli 1910",
    "holstein kiel": "Holstein Kiel",
    "heidenheim": "1. FC Heidenheim 1846",
    "stuttgart": "VfB Stuttgart",
    "werder bremen": "SV Werder Bremen",
    "augsburg": "FC Augsburg",
    "bochum": "VfL Bochum 1848",
    "darmstadt": "SV Darmstadt 98",
    "freiburg": "SC Freiburg",
    "union berlin": "1. FC Union Berlin",
    "wolfsburg": "VfL Wolfsburg",
    "hertha": "Hertha BSC",
    "schalke 04": "FC Schalke 04",
    "bielefeld": "DSC Arminia Bielefeld",
    "greuther furth": "SpVgg Greuther Fürth",
    "hamburg": "Hamburger SV",
    # Serie A
    "inter": "FC Internazionale Milano",
    "milan": "AC Milan",
    "roma": "AS Roma",
    "verona": "Hellas Verona FC",
    "spal": "SPAL",
    # Ligue 1
    "paris sg": "Paris Saint-Germain FC",
    "st etienne": "AS Saint-Étienne",
    "clermont": "Clermont Foot 63",
    # Süper Lig
    "ad. demirspor": "ADANA DEMİRSPOR A.Ş.",
    "adana demirspor": "ADANA DEMİRSPOR A.Ş.",
    "alanyaspor": "CORENDON ALANYASPOR",
    "ankaragucu": "MKE ANKARAGÜCÜ",
    "antalyaspor": "ANTALYASPOR A.Ş.",
    "basaksehir": "İSTANBUL BAŞAKŞEHİR FK",
    "besiktas": "BEŞİKTAŞ A.Ş.",
    "bodrumspor": "SİPAY BODRUM FK",
    "buyuksehir bld": "BÜYÜKŞEHİR BELEDİYE ERZURUMSPOR",
    "caykur rizespor": "ÇAYKUR RİZESPOR A.Ş.",
    "rizespor": "ÇAYKUR RİZESPOR A.Ş.",
    "eyupspor": "EYÜPSPOR",
    "fenerbahce": "FENERBAHÇE A.Ş.",
    "galatasaray": "GALATASARAY A.Ş.",
    "gaziantep": "GAZİANTEP FUTBOL KULÜBÜ A.Ş.",
    "genclerbirligi": "GENÇLERBİRLİĞİ",
    "giresunspor": "GİRESUNSPOR",
    "goztepe": "GÖZTEPE A.Ş.",
    "hatayspor": "ATAKAŞ HATAYSPOR",
    "istanbulspor": "İSTANBULSPOR A.Ş.",
    "karagumruk": "FATİH KARAGÜMRÜK A.Ş.",
    "kasimpasa": "KASIMPAŞA A.Ş.",
    "kayserispor": "KAYSERİSPOR FUTBOL A.Ş.",
    "kocaelispor": "KOCAELİSPOR",
    "konyaspor": "TÜMOSAN KONYASPOR",
    "pendikspor": "PENDİKSPOR FUTBOL A.Ş.",
    "samsunspor": "SAMSUNSPOR A.Ş.",
    "sivasspor": "NET GLOBAL SİVASSPOR",
    "trabzonspor": "TRABZONSPOR A.Ş.",
    "umraniyespor": "ÜMRANİYESPOR",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_fd_date(raw: str) -> str | None:
    s = (raw or "").strip()
    if not s:
        return None
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _norm_key(name: str) -> str:
    s = normalize_text(name).strip()
    mapped = FD_TEAM_MAP.get(s)
    if mapped:
        return team_key(mapped)
    return team_key(name)


def _float_valid(val: Any, min_val: float = 1.0) -> bool:
    if val is None:
        return False
    s = str(val).strip()
    if not s:
        return False
    try:
        return float(s) > min_val
    except ValueError:
        return False


def _int_valid(val: Any) -> bool:
    if val is None:
        return False
    s = str(val).strip()
    if not s:
        return False
    try:
        int(float(s))
        return True
    except ValueError:
        return False


def fetch_or_load_csv(season_code: str, league_code: str, offline: bool, refresh: bool) -> tuple[Path, bytes]:
    FD_DIR.mkdir(parents=True, exist_ok=True)
    path = FD_DIR / f"{season_code}_{league_code}.csv"
    if path.exists() and (offline or not refresh):
        return path, path.read_bytes()
    if offline:
        raise FileNotFoundError(f"Missing cached file in offline mode: {path}")
    url = f"https://www.football-data.co.uk/mmz4281/{season_code}/{league_code}.csv"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    path.write_bytes(data)
    return path, data


def parse_csv_rows(data: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    raw_rows = [r for r in reader if r and any(c.strip() for c in r)]
    if not raw_rows:
        return [], []
    header = [c.strip().upper() for c in raw_rows[0]]
    records: list[dict[str, str]] = []
    for r in raw_rows[1:]:
        row_dict = {header[i]: (r[i].strip() if i < len(r) else "") for i in range(len(header)) if header[i]}
        if row_dict.get("HOMETEAM") and row_dict.get("AWAYTEAM"):
            records.append(row_dict)
    return header, records


def audit_coverage_and_matching(offline: bool = False, refresh: bool = False) -> dict[str, Any]:
    manifest_files: dict[str, Any] = {}
    coverage_rows: list[dict[str, Any]] = []
    fd_records_by_league_season: dict[tuple[str, str], list[dict[str, str]]] = {}

    for league_name, info in LEAGUES.items():
        code = info["code"]
        for s_code, s_label in SEASONS.items():
            path, data = fetch_or_load_csv(s_code, code, offline=offline, refresh=refresh)
            url = f"https://www.football-data.co.uk/mmz4281/{s_code}/{code}.csv"
            manifest_files[path.name] = {
                "league": league_name,
                "code": code,
                "season": s_label,
                "url": url,
                "sha256": sha256_bytes(data),
                "bytes": len(data),
            }
            header, rows = parse_csv_rows(data)
            n = len(rows)
            ft_ok = sum(1 for r in rows if _int_valid(r.get("FTHG")) and _int_valid(r.get("FTAG")))
            psc_ok = sum(
                1
                for r in rows
                if _float_valid(r.get("PSCH")) and _float_valid(r.get("PSCD")) and _float_valid(r.get("PSCA"))
            )
            ps_ok = sum(
                1
                for r in rows
                if _float_valid(r.get("PSH")) and _float_valid(r.get("PSD")) and _float_valid(r.get("PSA"))
            )
            shots_ok = sum(
                1
                for r in rows
                if _int_valid(r.get("HS"))
                and _int_valid(r.get("AS"))
                and _int_valid(r.get("HST"))
                and _int_valid(r.get("AST"))
            )
            coverage_rows.append(
                {
                    "league": league_name,
                    "code": code,
                    "season": s_label,
                    "total_matches": n,
                    "ft_filled": ft_ok,
                    "ft_pct": round(ft_ok / max(1, n) * 100.0, 1),
                    "psc_filled": psc_ok,
                    "psc_pct": round(psc_ok / max(1, n) * 100.0, 1),
                    "ps_filled": ps_ok,
                    "ps_pct": round(ps_ok / max(1, n) * 100.0, 1),
                    "shots_filled": shots_ok,
                    "shots_pct": round(shots_ok / max(1, n) * 100.0, 1),
                }
            )
            fd_records_by_league_season[(league_name, s_label)] = rows

    MANIFEST_PATH.write_text(
        json.dumps(
            {
                "generated_at": datetime.now().isoformat(),
                "source": "https://www.football-data.co.uk/data.php",
                "files": manifest_files,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Verify matching against reports/joint_goal_model/{slug}_predictions.csv for EVAL_SEASONS
    matching_rows: list[dict[str, Any]] = []
    unmatched_samples: list[dict[str, Any]] = []

    for league_name, info in LEAGUES.items():
        slug = info["slug"]
        pred_df = pd.read_csv(JOINT_DIR / f"{slug}_predictions.csv")
        for s_label in EVAL_SEASONS:
            sub = pred_df[pred_df["season"] == s_label]
            fd_rows = fd_records_by_league_season.get((league_name, s_label), [])
            # Index fd_rows by (home_key, away_key)
            fd_by_pair: dict[tuple[str, str], list[dict[str, Any]]] = {}
            for r in fd_rows:
                d_iso = parse_fd_date(r.get("DATE", ""))
                if not d_iso or not (_int_valid(r.get("FTHG")) and _int_valid(r.get("FTAG"))):
                    continue
                hk = _norm_key(r["HOMETEAM"])
                ak = _norm_key(r["AWAYTEAM"])
                fd_by_pair.setdefault((hk, ak), []).append(
                    {
                        "date": d_iso,
                        "hg": int(float(r["FTHG"])),
                        "ag": int(float(r["FTAG"])),
                        "has_psc": _float_valid(r.get("PSCH")) and _float_valid(r.get("PSCD")) and _float_valid(r.get("PSCA")),
                        "raw_home": r["HOMETEAM"],
                        "raw_away": r["AWAYTEAM"],
                    }
                )

            matched = 0
            matched_with_psc = 0
            date_offset_matches = 0
            score_mismatch = 0
            unmatched = 0

            for _, pr in sub.iterrows():
                p_date = datetime.strptime(str(pr["date"]), "%Y-%m-%d").date()
                hk = _norm_key(str(pr["home_name"]))
                ak = _norm_key(str(pr["away_name"]))
                gh = int(pr["goals_home"])
                ga = int(pr["goals_away"])
                candidates = fd_by_pair.get((hk, ak), [])
                hit = None
                for cand in candidates:
                    c_date = datetime.strptime(cand["date"], "%Y-%m-%d").date()
                    if abs((c_date - p_date).days) <= 2 and cand["hg"] == gh and cand["ag"] == ga:
                        hit = cand
                        if c_date != p_date:
                            date_offset_matches += 1
                        break
                if hit is None:
                    # Check if pair matched but score differed
                    for cand in candidates:
                        c_date = datetime.strptime(cand["date"], "%Y-%m-%d").date()
                        if abs((c_date - p_date).days) <= 2:
                            score_mismatch += 1
                            break
                    unmatched += 1
                    if len(unmatched_samples) < 40:
                        unmatched_samples.append(
                            {
                                "league": league_name,
                                "season": s_label,
                                "date": str(pr["date"]),
                                "home": str(pr["home_name"]),
                                "away": str(pr["away_name"]),
                                "score": f"{gh}-{ga}",
                                "home_key": hk,
                                "away_key": ak,
                            }
                        )
                else:
                    matched += 1
                    if hit["has_psc"]:
                        matched_with_psc += 1

            total_eval = len(sub)
            matching_rows.append(
                {
                    "league": league_name,
                    "season": s_label,
                    "model_matches": total_eval,
                    "matched": matched,
                    "matched_with_psc": matched_with_psc,
                    "match_pct": round(matched / max(1, total_eval) * 100.0, 2),
                    "psc_match_pct": round(matched_with_psc / max(1, total_eval) * 100.0, 2),
                    "date_offset_matches": date_offset_matches,
                    "score_mismatch": score_mismatch,
                    "unmatched": unmatched,
                }
            )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "generated_at": datetime.now().isoformat(),
        "coverage": coverage_rows,
        "matching": matching_rows,
        "unmatched_samples": unmatched_samples,
    }
    (REPORTS_DIR / "coverage_audit.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    lines = [
        "# Football-Data.co.uk Kapsam ve Eşleştirme Denetimi",
        "",
        f"**Oluşturulma:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
        "**Not:** `PSH/PSD/PSA` sütunları gerçek açılış değil maç öncesi anlık görüntüdür; `PSCH/PSCD/PSCA` Pinnacle kapanış oranlarıdır.",
        "",
        "## 1. Lig × Sezon × Sütun Kapsamı",
        "",
        "| Lig | Kod | Sezon | Maç | FT (%) | PSC Kapanış (%) | PS Snapshot (%) | Şut/İsabetli (%) |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in coverage_rows:
        lines.append(
            f"| {r['league']} | {r['code']} | {r['season']} | {r['total_matches']} | "
            f"{r['ft_pct']:.1f}% | {r['psc_pct']:.1f}% | {r['ps_pct']:.1f}% | {r['shots_pct']:.1f}% |"
        )

    lines.extend(
        [
            "",
            "## 2. `joint_goal_model` Walk-Forward Tahminleriyle Eşleşme (2023-24 .. 2025-26)",
            "",
            "| Lig | Sezon | Model Maç | Eşleşen | PSC Dolu Eşleşen | Eşleşme (%) | PSC Eşleşme (%) | ±2g Tarih Farkı | Eşleşmeyen |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    tot_m = sum(r["model_matches"] for r in matching_rows)
    tot_hit = sum(r["matched"] for r in matching_rows)
    tot_psc = sum(r["matched_with_psc"] for r in matching_rows)
    for r in matching_rows:
        lines.append(
            f"| {r['league']} | {r['season']} | {r['model_matches']} | {r['matched']} | "
            f"{r['matched_with_psc']} | {r['match_pct']:.2f}% | {r['psc_match_pct']:.2f}% | "
            f"{r['date_offset_matches']} | {r['unmatched']} |"
        )
    lines.append(
        f"| **TOPLAM** | **2023-26** | **{tot_m}** | **{tot_hit}** | **{tot_psc}** | "
        f"**{tot_hit/max(1,tot_m)*100:.2f}%** | **{tot_psc/max(1,tot_m)*100:.2f}%** | — | **{tot_m - tot_hit}** |"
    )
    if unmatched_samples:
        lines.extend(["", "## 3. Eşleşmeyen Örnek Kayıtlar (İlk 40)", ""])
        for u in unmatched_samples:
            lines.append(
                f"- `{u['league']} {u['season']}` {u['date']}: {u['home']} (`{u['home_key']}`) vs "
                f"{u['away']} (`{u['away_key']}`) [{u['score']}]"
            )

    (REPORTS_DIR / "coverage_audit.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Use cached CSVs only")
    parser.add_argument("--refresh", action="store_true", help="Re-download existing CSVs")
    args = parser.parse_args()
    summary = audit_coverage_and_matching(offline=args.offline, refresh=args.refresh)
    tot_m = sum(r["model_matches"] for r in summary["matching"])
    tot_hit = sum(r["matched"] for r in summary["matching"])
    tot_psc = sum(r["matched_with_psc"] for r in summary["matching"])
    print(f"Downloaded/audited 35 CSVs. Eval match: {tot_hit}/{tot_m} ({tot_hit/tot_m*100:.2f}%), with PSC: {tot_psc} ({tot_psc/tot_m*100:.2f}%).")
    for r in summary["matching"]:
        if r["match_pct"] < 98.0:
            print(f"  WARN low match: {r['league']} {r['season']} -> {r['matched']}/{r['model_matches']} ({r['match_pct']}%)")


if __name__ == "__main__":
    main()
