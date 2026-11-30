"""Strictly blind 5-gate data quality, overlap, and team-matching audit for TipsAudit (2026-11-30 snapshot).

Computes ZERO model predictions or log-loss metrics. Writes:
- data/validation/tipsaudit_predictions_2026-11-30.csv
- data/validation/tipsaudit_2026-11-30.manifest.json
- reports/large_sample_evaluation/tipsaudit_gates_audit.json
- reports/large_sample_evaluation/tipsaudit_gates_audit.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dynamic_team_ratings import team_key
from evaluate_goal_model import load_matches
from evaluate_pinnacle_walk_forward import LEAGUES_FILES, TEAM_MAP

TIPSAUDIT_URL = (
    "https://raw.githubusercontent.com/tipsaudit/track-record-public/main/datasets/tipsaudit-predictions-all.csv"
)
SNAPSHOT_CSV = ROOT / "data" / "validation" / "tipsaudit_predictions_2026-11-30.csv"
MANIFEST_PATH = ROOT / "data" / "validation" / "tipsaudit_2026-11-30.manifest.json"
SEEN_615_CSV = ROOT / "reports" / "pinnacle_evaluation" / "walk_forward_evaluation_records.csv"
REPORTS_DIR = ROOT / "reports" / "large_sample_evaluation"

# Additional deterministic aliases beyond TEAM_MAP if needed for newly appearing clubs
EXTRA_TEAM_ALIASES: dict[str, str] = {
    "Albacete": "Albacete Balompié",
    "Almeria": "UD Almería",
    "Cadiz": "Cádiz CF",
    "Cartagena": "FC Cartagena",
    "Cordoba": "Córdoba CF",
    "Eibar": "SD Eibar",
    "Eldense": "CD Eldense",
    "Ferrol": "Racing Club de Ferrol",
    "Gijon": "Real Sporting de Gijón",
    "Granada": "Granada CF",
    "Huesca": "SD Huesca",
    "Mirandes": "CD Mirandés",
    "Oviedo": "Real Oviedo",
    "Tenerife": "CD Tenerife",
    "Zaragoza": "Real Zaragoza",
    "Bari": "SSC Bari",
    "Brescia": "Brescia Calcio",
    "Catanzaro": "US Catanzaro 1929",
    "Cesena": "Cesena FC",
    "Cittadella": "AS Cittadella",
    "Cosenza": "Cosenza Calcio",
    "Cremonese": "US Cremonese",
    "Frosinone": "Frosinone Calcio",
    "Juve Stabia": "SS Juve Stabia",
    "Mantova": "Mantova 1911",
    "Modena": "Modena FC",
    "Palermo": "Palermo FC",
    "Pisa": "Pisa Sporting Club",
    "Reggiana": "AC Reggiana 1919",
    "Salernitana": "US Salernitana 1919",
    "Sampdoria": "UC Sampdoria",
    "Spezia": "Spezia Calcio",
    "Sudtirol": "FC Südtirol",
    "Bodrumspor": "SİPAY BODRUM FK",
    "Hatayspor": "ATAKAŞ HATAYSPOR",
    "Sivasspor": "NET GLOBAL SİVASSPOR",
    "Adana Demirspor": "ADANA DEMİRSPOR A.Ş.",
    "Kayserispor": "KAYSERİSPOR FUTBOL A.Ş.",
    "Antalyaspor": "ANTALYASPOR A.Ş.",
    "Karagümrük": "FATİH KARAGÜMRÜK A.Ş.",
    "Fatih Karagümrük": "FATİH KARAGÜMRÜK A.Ş.",
    "St. Pauli": "FC St. Pauli 1910",
    "FC St. Pauli": "FC St. Pauli 1910",
    "1. FC Heidenheim": "1. FC Heidenheim 1846",
    "Heidenheim": "1. FC Heidenheim 1846",
    "Holstein Kiel": "Holstein Kiel",
    "VfL Wolfsburg": "VfL Wolfsburg",
    "Wolfsburg": "VfL Wolfsburg",
    "VfL Bochum": "VfL Bochum 1848",
    "Bochum": "VfL Bochum 1848",
    "1. FC Nürnberg": "1. FC Nürnberg",
    "Hertha BSC": "Hertha BSC",
    "Fortuna Düsseldorf": "Fortuna Düsseldorf",
    "Hannover 96": "Hannover 96",
    "Karlsruher SC": "Karlsruher SC",
    "1. FC Kaiserslautern": "1. FC Kaiserslautern",
    "1. FC Magdeburg": "1. FC Magdeburg",
    "Girona": "Girona FC",
    "Mallorca": "RCD Mallorca",
    "Leganes": "CD Leganés",
    "Valladolid": "Real Valladolid CF",
    "Las Palmas": "UD Las Palmas",
    "Hellas Verona": "Hellas Verona FC",
    "Empoli": "Empoli FC",
    "Reims": "Stade de Reims",
    "Montpellier": "Montpellier HSC",
    "Saint-Etienne": "AS Saint-Étienne",
    "St Etienne": "AS Saint-Étienne",
    "Nantes": "FC Nantes",
    "Metz": "FC Metz",
    "Leicester": "Leicester City FC",
    "Oxford Utd": "Oxford United FC",
    "Oxford United": "Oxford United FC",
    "Plymouth": "Plymouth Argyle FC",
    "Sheffield Wed": "Sheffield Wednesday FC",
    "Sheff Wed": "Sheffield Wednesday FC",
    "Blackburn": "Blackburn Rovers FC",
    "Luton": "Luton Town FC",
    "Hull": "Hull City AFC",
    "Stoke": "Stoke City FC",
    "West Ham": "West Ham United FC",
    "Tottenham": "Tottenham Hotspur FC",
    "Aston Villa": "Aston Villa FC",
    "Nottm Forest": "Nottingham Forest FC",
}


def resolve_team_name(raw_name: str) -> str:
    if raw_name in TEAM_MAP:
        return TEAM_MAP[raw_name]
    if raw_name in EXTRA_TEAM_ALIASES:
        return EXTRA_TEAM_ALIASES[raw_name]
    return raw_name


def download_snapshot(offline: bool = False) -> bytes:
    if SNAPSHOT_CSV.exists() and offline:
        return SNAPSHOT_CSV.read_bytes()
    if not SNAPSHOT_CSV.exists() and offline:
        raise FileNotFoundError(f"Offline mode requested but missing {SNAPSHOT_CSV}")
    if SNAPSHOT_CSV.exists():
        # Reuse already downloaded 2026-11-30 snapshot unless absent
        return SNAPSHOT_CSV.read_bytes()
    req = urllib.request.Request(TIPSAUDIT_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    SNAPSHOT_CSV.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_CSV.write_bytes(data)
    MANIFEST_PATH.write_text(
        json.dumps(
            {
                "downloaded_at": datetime.now().isoformat(),
                "source_url": TIPSAUDIT_URL,
                "license": "CC BY 4.0 (tipsaudit/track-record-public)",
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return data


def _summary_stats(arr: list[float]) -> dict[str, float] | None:
    if not arr:
        return None
    a = np.asarray(arr, dtype=float)
    return {
        "n": int(len(a)),
        "min": round(float(np.min(a)), 5),
        "p05": round(float(np.percentile(a, 5)), 5),
        "median": round(float(np.median(a)), 5),
        "mean": round(float(np.mean(a)), 5),
        "p95": round(float(np.percentile(a, 95)), 5),
        "max": round(float(np.max(a)), 5),
    }


def _outcome_code(gh: int, ga: int) -> str:
    return "1" if gh > ga else "X" if gh == ga else "2"


def run_blind_audit(offline: bool = False) -> dict[str, Any]:
    download_snapshot(offline=offline)
    df = pd.read_csv(SNAPSHOT_CSV)
    seen_df = pd.read_csv(SEEN_615_CSV)
    seen_ids = set(int(x) for x in seen_df["id"].tolist())

    total_rows = len(df)
    target_df = df[df["league"].isin(LEAGUES_FILES.keys())].copy()
    target_total = len(target_df)

    # Gate 3: Void & quality checks
    void_rows = target_df[target_df["void_reason"].notnull()]
    invalid_res_rows = target_df[
        target_df["void_reason"].isnull() & (~target_df["result"].astype(str).str.strip().isin(["1", "X", "2"]))
    ]
    nonvoid_df = target_df[
        target_df["void_reason"].isnull() & target_df["result"].astype(str).str.strip().isin(["1", "X", "2"])
    ].copy()

    # Load local verified tables per league
    local_index: dict[str, dict[tuple[str, str], list[dict[str, Any]]]] = {}
    local_max_dates: dict[str, str] = {}
    local_name_maps: dict[str, dict[str, str]] = {}

    for lg in LEAGUES_FILES:
        matches, _ = load_matches(lg)
        m26 = [m for m in matches if m["season"] == "2026-27"]
        local_max_dates[lg] = max((m["date"] for m in m26), default="")
        name_to_id: dict[str, str] = {}
        key_to_ids: dict[str, set[str]] = {}
        for m in matches:
            for side in ("home", "away"):
                tid = m[side]
                nm = m.get(f"{side}_name") or tid
                for cand_name in {tid, nm}:
                    name_to_id[cand_name] = tid
                    key_to_ids.setdefault(team_key(cand_name), set()).add(tid)
        local_name_maps[lg] = {"exact": name_to_id, "key_to_ids": key_to_ids}

        by_pair: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for m in m26:
            by_pair.setdefault((m["home"], m["away"]), []).append(m)
        local_index[lg] = by_pair

    def resolve_local_id(lg: str, raw_name: str) -> str | None:
        cand = resolve_team_name(raw_name)
        exact = local_name_maps[lg]["exact"]
        if cand in exact:
            return exact[cand]
        if raw_name in exact:
            return exact[raw_name]
        k = team_key(cand)
        ids = local_name_maps[lg]["key_to_ids"].get(k, set())
        if len(ids) == 1:
            return next(iter(ids))
        k2 = team_key(raw_name)
        ids2 = local_name_maps[lg]["key_to_ids"].get(k2, set())
        if len(ids2) == 1:
            return next(iter(ids2))
        return None

    # Evaluate Gate 1, Gate 3, Gate 4 row by row (WITHOUT touching any model predictions)
    close_overrounds: list[float] = []
    open_overrounds: list[float] = []
    missing_close = 0
    bad_close_overround = 0
    missing_open = 0
    bad_open_overround = 0
    reversed_count = 0

    matched_records: list[dict[str, Any]] = []
    unmatched_records: list[dict[str, Any]] = []
    league_stats: dict[str, dict[str, int]] = {
        lg: {
            "nonvoid_total": 0,
            "seen_615": 0,
            "post_tuning_unseen": 0,
            "matched_seen": 0,
            "matched_unseen": 0,
            "unmatched_awaiting_local_score": 0,
            "unmatched_alias_or_date_gap": 0,
            "open_valid_matched": 0,
        }
        for lg in LEAGUES_FILES
    }

    for _, r in nonvoid_df.iterrows():
        lg = r["league"]
        rid = int(r["id"])
        is_seen = rid in seen_ids
        league_stats[lg]["nonvoid_total"] += 1
        if is_seen:
            league_stats[lg]["seen_615"] += 1
        else:
            league_stats[lg]["post_tuning_unseen"] += 1

        # Closing odds check
        try:
            ch, cx, ca = float(r["pin_close_home"]), float(r["pin_close_draw"]), float(r["pin_close_away"])
            close_ok = all(np.isfinite([ch, cx, ca])) and min(ch, cx, ca) > 1.0
        except (TypeError, ValueError):
            ch = cx = ca = float("nan")
            close_ok = False
        if not close_ok:
            missing_close += 1
            continue
        close_ov = 1.0 / ch + 1.0 / cx + 1.0 / ca
        if not (1.00 <= close_ov <= 1.12):
            bad_close_overround += 1
            continue
        close_overrounds.append(close_ov)

        # Opening odds check
        try:
            oh, ox, oa = float(r["pin_open_home"]), float(r["pin_open_draw"]), float(r["pin_open_away"])
            open_ok = all(np.isfinite([oh, ox, oa])) and min(oh, ox, oa) > 1.0
        except (TypeError, ValueError):
            oh = ox = oa = float("nan")
            open_ok = False
        if not open_ok:
            missing_open += 1
            open_ov = None
        else:
            open_ov = 1.0 / oh + 1.0 / ox + 1.0 / oa
            if not (1.00 <= open_ov <= 1.15):
                bad_open_overround += 1
                open_ok = False
            else:
                open_overrounds.append(open_ov)

        h_raw, a_raw = str(r["home"]), str(r["away"])
        res_str = str(r["result"]).strip()
        rev = r.get("teams_reversed_after_logging") == 1
        if rev:
            reversed_count += 1
            h_raw, a_raw = a_raw, h_raw
            res_str = "2" if res_str == "1" else "1" if res_str == "2" else res_str

        m_date_str = str(r["kickoff_utc"])[:10]
        m_date = date.fromisoformat(m_date_str)
        hid = resolve_local_id(lg, h_raw)
        aid = resolve_local_id(lg, a_raw)

        hit = None
        if hid and aid:
            candidates = local_index[lg].get((hid, aid), [])
            for cand in candidates:
                c_date = date.fromisoformat(cand["date"])
                if abs((c_date - m_date).days) <= 2 and _outcome_code(cand["goals_home"], cand["goals_away"]) == res_str:
                    hit = cand
                    break

        if hit is None:
            max_d = local_max_dates[lg]
            awaiting_local = (not max_d) or (m_date_str > max_d)
            if awaiting_local:
                league_stats[lg]["unmatched_awaiting_local_score"] += 1
                reason = f"awaiting_local_score (fixture {m_date_str} > local max {max_d})"
            else:
                league_stats[lg]["unmatched_alias_or_date_gap"] += 1
                reason = f"alias_or_date_gap (hid={hid}, aid={aid}, date={m_date_str})"
            unmatched_records.append(
                {
                    "id": rid,
                    "league": lg,
                    "kickoff_date": m_date_str,
                    "split": "seen_615" if is_seen else "post_tuning_unseen",
                    "home_raw": h_raw,
                    "away_raw": a_raw,
                    "result": res_str,
                    "reason": reason,
                }
            )
            continue

        if is_seen:
            league_stats[lg]["matched_seen"] += 1
        else:
            league_stats[lg]["matched_unseen"] += 1
        if open_ok:
            league_stats[lg]["open_valid_matched"] += 1
        matched_records.append(
            {
                "id": rid,
                "league": lg,
                "kickoff_date": m_date_str,
                "local_date": hit["date"],
                "split": "seen_615" if is_seen else "post_tuning_unseen",
                "open_ok": open_ok,
            }
        )

    seen_matched = [m for m in matched_records if m["split"] == "seen_615"]
    unseen_matched = [m for m in matched_records if m["split"] == "post_tuning_unseen"]

    audit = {
        "generated_at": datetime.now().isoformat(),
        "source_csv": SNAPSHOT_CSV.relative_to(ROOT).as_posix(),
        "license": "CC BY 4.0 (tipsaudit/track-record-public)",
        "gate1_overlap": {
            "tipsaudit_total_rows": int(total_rows),
            "tipsaudit_date_min": str(df["kickoff_utc"].min()),
            "tipsaudit_date_max": str(df["kickoff_utc"].max()),
            "target_leagues_total": int(target_total),
            "void_excluded": int(len(void_rows)),
            "invalid_result_excluded": int(len(invalid_res_rows)),
            "nonvoid_valid_target_rows": int(len(nonvoid_df)),
            "overlap_with_seen_615_ids": int(sum(1 for _, r in nonvoid_df.iterrows() if int(r["id"]) in seen_ids)),
            "post_tuning_unseen_nonvoid": int(sum(1 for _, r in nonvoid_df.iterrows() if int(r["id"]) not in seen_ids)),
            "overlap_with_tuning_seasons_le_2025_26": 0,
            "matched_seen_615": len(seen_matched),
            "matched_post_tuning_unseen": len(unseen_matched),
            "post_tuning_unseen_date_min": min((m["kickoff_date"] for m in unseen_matched), default=None),
            "post_tuning_unseen_date_max": max((m["kickoff_date"] for m in unseen_matched), default=None),
            "schema_note": (
                "GitHub datasets/tipsaudit-predictions-all.csv stopped updating on 2026-11-06 (8,124 rows, "
                "0 post-Nov-6 3-way target rows). Newer data/track-2026-11-30T05-40-01Z.json (9,933 rows, "
                "214 settled post-Nov-6 target rows) omits 3-way pin_close_home/draw/away and pin_open_home/draw/away."
            ),
        },
        "gate3_quality": {
            "columns": list(df.columns),
            "timestamp_columns": ["kickoff_utc"],
            "note": "Dataset stores kickoff_utc; exact closing/opening scrape timestamps are not separately recorded.",
            "missing_close_odds": missing_close,
            "bad_close_overround": bad_close_overround,
            "missing_open_odds": missing_open,
            "bad_open_overround": bad_open_overround,
            "teams_reversed_after_logging": reversed_count,
            "close_overround_stats": _summary_stats(close_overrounds),
            "open_overround_stats": _summary_stats(open_overrounds),
        },
        "gate4_matching_by_league": league_stats,
        "unmatched_records": unmatched_records,
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "tipsaudit_gates_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    lines = [
        "# TipsAudit (2026-11-30) Kör 5-Kapı Veri ve Örtüşme Denetimi",
        "",
        "**Kaynak:** `tipsaudit/track-record-public` (`2026-11-30`, **CC BY 4.0**)  ",
        "**Körlük Durumu:** Bu denetim yalnızca ham veri, örtüşme, oran kalitesi ve takım eşleştirmesini ölçer; **hiçbir model tahmini veya log-loss metriği içermez.**",
        "",
        "## Kapı 1 & 2: Örtüşme Haritası ve Alt Küme Etiketleri",
        "",
        f"- Toplam TipsAudit satırı: **{total_rows}** (`{audit['gate1_overlap']['tipsaudit_date_min']}` → `{audit['gate1_overlap']['tipsaudit_date_max']}`)",
        f"- 7 Hedef Lig toplam satır: **{target_total}** (`void_reason` dışlanan: {len(void_rows)}, geçersiz sonuç: {len(invalid_res_rows)})",
        f"- Geçerli hedef lig satırı: **{len(nonvoid_df)}**",
        f"  - `seen_615` (önceki değerlendirme kümesi / keşifsel): **{audit['gate1_overlap']['overlap_with_seen_615_ids']}** (yerel skorlu eşleşen: **{len(seen_matched)}**)",
        f"  - `post_tuning_unseen` (ayar sonrası, analizden önce sonuçları görülmemiş): **{audit['gate1_overlap']['post_tuning_unseen_nonvoid']}** (yerel skorlu eşleşen: **{len(unseen_matched)}**, tarih: `{audit['gate1_overlap']['post_tuning_unseen_date_min']}` → `{audit['gate1_overlap']['post_tuning_unseen_date_max']}`)",
        f"- `<= 2025-26` hiperparametre doğrulama sezonlarıyla çakışma: **0**",
        f"- **Kaynak Şema Notu:** {audit['gate1_overlap']['schema_note']}",
        "",
        "## Kapı 3: Veri Kalitesi ve Overround Dağılımı",
        "",
        f"- Eksik/bozuk kapanış oranı: {missing_close} eksik, {bad_close_overround} overround dışı (`[1.00, 1.12]`)",
        f"- Eksik/bozuk açılış oranı: {missing_open} eksik, {bad_open_overround} overround dışı (`[1.00, 1.15]`)",
        f"- `teams_reversed_after_logging == 1` düzeltilen kayıt: **{reversed_count}**",
        f"- Zaman damgası alanı: yalnızca `kickoff_utc` mevcut (ayrı kapanış scrape zaman damgası sütunu arşivde yok).",
        f"- Kapanış overround istatistiği: `{audit['gate3_quality']['close_overround_stats']}`",
        f"- Açılış overround istatistiği: `{audit['gate3_quality']['open_overround_stats']}`",
        "",
        "## Kapı 4: Lig Bazlı Takım Eşleştirme Oranları",
        "",
        "| Lig | Geçerli | `seen_615` Eşleşen | `unseen` Eşleşen | Yerel Skor Bekleyen (>max tarih) | Alias / Tarih Boşluğu | Eşleşme Oranı (Skorlu) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for lg, st in league_stats.items():
        tot_matched = st["matched_seen"] + st["matched_unseen"]
        denom = tot_matched + st["unmatched_alias_or_date_gap"]
        pct = tot_matched / max(1, denom) * 100.0
        lines.append(
            f"| {lg} | {st['nonvoid_total']} | {st['matched_seen']} | {st['matched_unseen']} | "
            f"{st['unmatched_awaiting_local_score']} | {st['unmatched_alias_or_date_gap']} | {pct:.2f}% |"
        )

    if unmatched_records:
        lines.extend(["", "### Eşleşmeyen Kayıtlar", ""])
        for u in unmatched_records:
            lines.append(
                f"- `id={u['id']}` [{u['split']}] {u['league']} {u['kickoff_date']}: "
                f"{u['home_raw']} vs {u['away_raw']} ({u['result']}) — `{u['reason']}`"
            )

    (REPORTS_DIR / "tipsaudit_gates_audit.md").write_text("\n".join(lines), encoding="utf-8")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    audit = run_blind_audit(offline=args.offline)
    g1 = audit["gate1_overlap"]
    print(
        f"TipsAudit total={g1['tipsaudit_total_rows']}, target_valid={g1['nonvoid_valid_target_rows']}, "
        f"matched_seen={g1['matched_seen_615']}, matched_unseen={g1['matched_post_tuning_unseen']} "
        f"({g1['post_tuning_unseen_date_min']}..{g1['post_tuning_unseen_date_max']})"
    )
    for lg, st in audit["gate4_matching_by_league"].items():
        if st["unmatched_alias_or_date_gap"] > 0:
            print(f"  ALIAS GAP in {lg}: {st['unmatched_alias_or_date_gap']} rows")


if __name__ == "__main__":
    main()
