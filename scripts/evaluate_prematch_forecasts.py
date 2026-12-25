"""Settle immutable prematch forecasts using audited 90-minute league results.

No predictions are refitted and no results are downloaded. Earliest valid
forecast per model family/fixture/lead-time bucket is selected before looking
at results, even when later snapshots have a different model hash.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import sys
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from content_hash import matches_pin

ROOT = Path(__file__).resolve().parents[1]
ISTANBUL = ZoneInfo("Europe/Istanbul")
TFF = {"Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig"}
EUROPE = ("Premier League", "Championship", "La Liga", "Bundesliga", "Serie A", "Ligue 1")
SCORE_FIELDS = ("result_log_loss", "result_brier", "score_log_loss", "over_2_5_brier", "btts_brier", "accuracy")
POLICY = "earliest_generated_at_per_model_family_fixture_lead_bucket_then_filename_v1"


def fixture_identity(row: dict) -> dict:
    return {key: row[key] for key in ("competition", "season", "date", "time", "home", "away",
             "home_id", "away_id", "tff_match_id") if row.get(key)}


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return parsed


def read_archive(directory: Path, as_of: datetime | None = None) -> tuple[list[dict], dict]:
    if not directory.is_dir():
        raise ValueError(f"Archive directory does not exist: {directory}")
    files = {}
    for path in sorted(directory.glob("*.json")):
        raw = path.read_bytes()
        try:
            value = json.loads(raw)
        except (ValueError, UnicodeError) as error:
            raise ValueError(f"Unreadable archive record {path.name}: {error}") from error
        if not isinstance(value, dict):
            raise ValueError(f"Archive record must be an object: {path.name}")
        files[path.name] = {"path": path, "snapshot": value, "sha256": hashlib.sha256(raw).hexdigest()}
    invalidated = set()
    invalidations = []
    ignored_invalidations = []
    unknown = []
    for name, item in files.items():
        record = item["snapshot"]
        if record.get("kind") == "forecast_invalidation":
            target = record.get("forecast_path")
            if (target not in files or not matches_pin(files[target]["path"].read_bytes(), record.get("forecast_sha256"))
                    or files[target]["snapshot"].get("kind") != "prospective_research_forecast"):
                raise ValueError(f"Invalidation does not match an original forecast: {name}")
            if not record.get("recorded_at"):
                raise ValueError(f"Invalidation needs an aware recorded_at timestamp: {name}")
            recorded = timestamp(record["recorded_at"])
            original = files[target]["snapshot"]
            if recorded < timestamp(original["generated_at"]):
                raise ValueError(f"Invalidation precedes the original forecast: {name}")
            late = (recorded >= timestamp(original["kickoff"]) if original.get("kickoff") else
                    recorded.astimezone(ISTANBUL).date() >= date.fromisoformat(original["date"]))
            if (as_of is not None and recorded > as_of) or late:
                ignored_invalidations.append({"file": name, "target": target,
                    "reason": "After evaluation cutoff" if as_of is not None and recorded > as_of else
                              "After kickoff; cannot retroactively remove a forecast"})
                continue
            invalidated.add(target)
            invalidations.append({"file": name, "target": target, "sha256": item["sha256"]})
        elif record.get("kind") != "prospective_research_forecast":
            unknown.append(name)
    forecasts = []
    for name, item in files.items():
        if item["snapshot"].get("kind") == "prospective_research_forecast":
            forecasts.append({**item, "file": name, "invalidated": name in invalidated})
    return forecasts, {"files": len(files), "forecast_records": len(forecasts),
        "invalidation_records": invalidations, "ignored_invalidation_records": ignored_invalidations,
        "unknown_record_files": unknown}


def season_for(day: date) -> str:
    year = day.year if day.month >= 7 else day.year - 1
    return f"{year}-{(year + 1) % 100:02}"


def validate_forecast(snapshot: dict, as_of: datetime) -> dict:
    for field in ("model", "model_sha256", "league", "home", "away", "date", "generated_at"):
        if not isinstance(snapshot.get(field), str) or not snapshot[field]:
            raise ValueError(f"Missing forecast identity: {field}")
    if snapshot["league"] not in (*TFF, *EUROPE):
        raise ValueError("Unsupported forecast league")
    if snapshot["home"] == snapshot["away"]:
        raise ValueError("Home and away teams must differ")
    fixture = snapshot.get("fixture", {})
    if not isinstance(fixture, dict):
        raise ValueError("Fixture identity must be an object")
    for key, field in (("competition", "league"), ("date", "date"), ("home", "home"), ("away", "away")):
        if fixture.get(key) and fixture[key] != snapshot[field]:
            raise ValueError("Captured fixture contradicts forecast identity")
    generated = timestamp(snapshot["generated_at"])
    day = date.fromisoformat(snapshot["date"])
    kickoff = timestamp(snapshot["kickoff"]) if snapshot.get("kickoff") else None
    if kickoff:
        if generated >= kickoff:
            raise ValueError("Forecast was not generated before kickoff")
        if kickoff.astimezone(ISTANBUL).date() != day:
            raise ValueError("Kickoff contradicts fixture date")
        hours = (kickoff - generated).total_seconds() / 3600
        bucket = "48h_plus" if hours >= 48 else "24_to_48h" if hours >= 24 else "6_to_24h" if hours >= 6 else "under_6h"
    else:
        if generated.astimezone(ISTANBUL).date() >= day:
            raise ValueError("Date-only forecast must precede the fixture day")
        bucket = "future_date_only"
    for field in ("latest_result", "mixture_observed_through"):
        if snapshot.get(field) and date.fromisoformat(snapshot[field]) >= day:
            raise ValueError("Forecast contains results from the target date or later")
        if snapshot.get(field) and date.fromisoformat(snapshot[field]) > generated.astimezone(ISTANBUL).date():
            raise ValueError("Training results postdate forecast generation")
    scores = snapshot.get("scores")
    if not isinstance(scores, list) or not scores:
        raise ValueError("Archived full score distribution is required")
    seen, clean = set(), []
    for cell in scores:
        if not isinstance(cell, (list, tuple)) or len(cell) != 3:
            raise ValueError("Invalid archived score cell")
        home, away, probability = cell
        if (type(home) is not int or type(away) is not int or min(home, away) < 0
                or type(probability) not in (int, float) or not math.isfinite(probability)
                or not 0 <= probability <= 1 or (home, away) in seen):
            raise ValueError("Invalid or duplicate archived score probability")
        seen.add((home, away))
        clean.append((home, away, float(probability)))
    if not math.isclose(sum(p for _, _, p in clean), 1, abs_tol=1e-8, rel_tol=0):
        raise ValueError("Archived score distribution must sum to one")
    outcomes = [sum(p for h, a, p in clean if (h > a, h == a, h < a)[i]) for i in range(3)]
    over = sum(p for h, a, p in clean if h + a >= 3)
    btts = sum(p for h, a, p in clean if h > 0 and a > 0)
    for name, probability in zip(("home_win", "draw", "away_win"), outcomes):
        supplied = snapshot.get("probabilities", {}).get(name)
        if supplied is None or not isinstance(supplied, (int, float)) or not math.isfinite(supplied) or abs(supplied - probability) > 1e-8:
            raise ValueError("Archived result probabilities contradict the score distribution")
    for field, probability in (("over_2_5", over), ("btts", btts)):
        if field in snapshot and (not isinstance(snapshot[field], (int, float)) or not math.isfinite(snapshot[field])
                                  or abs(snapshot[field] - probability) > 1e-8):
            raise ValueError(f"Archived {field} contradicts the score distribution")
    season = fixture.get("season") or snapshot.get("season") or season_for(day)
    if fixture.get("season") and snapshot.get("season") and fixture["season"] != snapshot["season"]:
        raise ValueError("Conflicting forecast seasons")
    identity = ("tff", fixture["tff_match_id"]) if fixture.get("tff_match_id") else ("exact_names", snapshot["date"], snapshot["home"], snapshot["away"])
    return {"generated": generated, "kickoff": kickoff, "day": day, "season": season,
            "horizon": bucket, "scores": clean, "outcomes": outcomes, "over": over, "btts": btts,
            "identity": identity, "outside_cutoff": generated > as_of}


class AuditedResults:
    def __init__(self, root: Path = ROOT) -> None:
        self.root = root
        self.cache = {}

    def load(self, league: str) -> tuple[list[dict], dict]:
        if league in TFF:
            source = self.root / "data" / TFF[league] / "matches_verified.csv"
            audit = source.parent / "quality_report.json"
            hash_field = "verified_csv_sha256"
            allowed_basis = "tff_display_regular_league"
        elif league in EUROPE:
            source = self.root / "data/matches_curated.csv"
            audit = self.root / "data/validation/openligadb/enrichment_report.json"
            hash_field, allowed_basis = "curated_sha256", "league_regular_time"
        else:
            raise ValueError("Unsupported result league")
        key = str(source)
        if key not in self.cache:
            raw, audit_raw = source.read_bytes(), audit.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if json.loads(audit_raw)[hash_field] != digest:
                raise ValueError("Current result table differs from its audit")
            self.cache[key] = (list(csv.DictReader(io.StringIO(raw.decode("utf-8")))), {
                "path": source.relative_to(self.root).as_posix(), "sha256": digest,
                "audit_path": audit.relative_to(self.root).as_posix(),
                "audit_sha256": hashlib.sha256(audit_raw).hexdigest()})
        rows, provenance = self.cache[key]
        return [row for row in rows if row["competition"] == league], {**provenance, "allowed_score_basis": allowed_basis}


def match_result(snapshot: dict, validated: dict, rows: list[dict]) -> tuple[dict | None, str]:
    captured = snapshot.get("fixture", {})
    candidates = [row for row in rows if row.get("competition") == snapshot["league"] and row.get("season") == validated["season"]]
    if captured.get("tff_match_id"):
        candidates = [row for row in candidates if row.get("tff_match_id") == captured["tff_match_id"]]
        basis = "tff_match_id"
    else:
        exact_date = [row for row in candidates if row.get("date") == snapshot["date"]
                      and row.get("home") == snapshot["home"] and row.get("away") == snapshot["away"]]
        if exact_date:
            candidates = exact_date
            basis = "legacy_exact_league_season_date_teams"
        else:
            same_teams = [row for row in candidates
                          if row.get("home") == snapshot["home"] and row.get("away") == snapshot["away"]
                          and row.get("date")]
            snap_day = date.fromisoformat(snapshot["date"])
            nearby = [row for row in same_teams if abs((date.fromisoformat(row["date"]) - snap_day).days) <= 7]
            candidates = nearby if len(same_teams) == 1 and len(nearby) == 1 else []
            basis = "legacy_exact_league_season_teams_rescheduled"
    if not candidates:
        raise ValueError("Fixture not found in the audited result source")
    if len(candidates) != 1:
        raise ValueError("Ambiguous or duplicate result identity")
    row = candidates[0]
    if captured.get("tff_match_id"):
        for side in ("home", "away"):
            stable = captured.get(side + "_id")
            if stable:
                if row.get(side + "_id") != stable:
                    raise ValueError("Stable team IDs contradict the result fixture")
            elif row.get(side) != snapshot[side]:
                raise ValueError("Team identity changed without captured stable IDs")
    return row, basis


def score_prediction(validated: dict, goals_home: int, goals_away: int) -> dict:
    actual = 0 if goals_home > goals_away else 1 if goals_home == goals_away else 2
    probabilities = validated["outcomes"]
    cell = next((p for h, a, p in validated["scores"] if h == goals_home and a == goals_away), 0.0)
    return {"result_log_loss": -math.log(max(probabilities[actual], 1e-12)),
            "result_brier": sum((p - int(i == actual)) ** 2 for i, p in enumerate(probabilities)),
            "score_log_loss": -math.log(max(cell, 1e-12)),
            "over_2_5_brier": (validated["over"] - int(goals_home + goals_away >= 3)) ** 2,
            "btts_brier": (validated["btts"] - int(goals_home > 0 and goals_away > 0)) ** 2,
            "accuracy": int(max(range(3), key=lambda i: probabilities[i]) == actual),
            "observed_score_probability": cell, "score_outside_support": cell == 0}


def settle(snapshot: dict, validated: dict, rows: list[dict], source: dict, as_of: datetime) -> dict:
    row, basis = match_result(snapshot, validated, rows)
    result = {"identity_basis": basis, "result_source": {**source,
              "source_id": row.get("tff_match_id") or row.get("source_id"),
              "source_line": row.get("source_url") or row.get("source_line"),
              "score_basis": row.get("score_basis"), "score_origin": row.get("score_origin"),
              "verification": row.get("verification")},
              "forecast_source_sha256": snapshot.get("source", {}).get("sha256")}
    flag = row.get("quality_flag", "").lower()
    if "postponed" in flag:
        return {**result, "status": "postponed", "reason": "Officially postponed fixture"}
    if any(word in flag for word in ("cancelled", "canceled", "abandoned")):
        return {**result, "status": "excluded", "reason": "Cancelled or abandoned fixture"}
    if row["date"] != snapshot["date"]:
        return {**result, "status": "excluded", "reason": "Rescheduled fixture; original forecast date no longer matches"}
    current_kickoff = validated["kickoff"]
    if snapshot["league"] in TFF and row.get("time"):
        current_kickoff = datetime.fromisoformat(f"{row['date']}T{row['time']}").replace(tzinfo=ISTANBUL)
        result["result_source"]["kickoff_at_evaluation"] = current_kickoff.isoformat()
        if validated["generated"] >= current_kickoff:
            return {**result, "status": "excluded", "reason": "Forecast is not prematch under the updated official kickoff"}
    home, away = row.get("ft_home", ""), row.get("ft_away", "")
    scored = home != "" and away != ""
    future = validated["day"] > as_of.astimezone(ISTANBUL).date() or (current_kickoff and current_kickoff > as_of)
    if future:
        if home != "" or away != "":
            raise ValueError("Result source contains a score before the evaluated fixture kickoff")
        return {**result, "status": "pending", "reason": "Awaiting kickoff"}
    if home == "" and away == "":
        return {**result, "status": "pending", "reason": "Awaiting an audited final result"}
    if not scored:
        raise ValueError("Result contains only one team's score")
    if row.get("prediction_eligible") != "1" or row.get("score_basis") != source["allowed_score_basis"]:
        return {**result, "status": "excluded", "reason": "Result is not eligible verified-format 90-minute league data"}
    if not str(home).isdigit() or not str(away).isdigit():
        raise ValueError("Final goals must be non-negative integers")
    gh, ga = int(home), int(away)
    return {**result, "status": "scored", "reason": "Audited 90-minute result matched",
            "goals_home": gh, "goals_away": ga, "metrics": score_prediction(validated, gh, ga)}


def aggregate(entries: list[dict]) -> dict:
    scored = [row["metrics"] for row in entries if row["status"] == "scored"]
    counts = Counter(row["status"] for row in entries)
    return {"forecasts": len(entries), "counts": {name: counts[name] for name in ("scored", "pending", "postponed", "excluded", "data_error")},
            "metrics": {field: sum(row[field] for row in scored) / len(scored) if scored else None for field in SCORE_FIELDS}}


def evaluate(directory: Path, as_of: datetime, results: AuditedResults | None = None) -> dict:
    if as_of.tzinfo is None:
        raise ValueError("Evaluation cutoff must include a timezone")
    forecasts, audit = read_archive(directory, as_of)
    results = results or AuditedResults()
    entries, prepared = [], []
    for item in forecasts:
        snapshot = item["snapshot"]
        record = {"file": item["file"], "forecast_sha256": item["sha256"],
            **{key: snapshot.get(key) for key in ("model", "model_sha256", "league", "home", "away", "date", "generated_at")}}
        if item["invalidated"]:
            entries.append({**record, "status": "excluded", "reason": "Invalidated by a hash-matched archive record"})
            continue
        try:
            validated = validate_forecast(snapshot, as_of)
            if validated["outside_cutoff"]:
                entries.append({**record, "status": "excluded", "reason": "Forecast generated after evaluation cutoff"})
                continue
            record.update({"season": validated["season"], "horizon": validated["horizon"]})
            group = (snapshot["league"], validated["season"], validated["identity"], snapshot["model"], validated["horizon"])
            prepared.append((validated["generated"], item["file"], group, item, record, validated))
        except (ValueError, TypeError, KeyError) as error:
            entries.append({**record, "status": "data_error", "reason": str(error)})
    selected = set()
    for _, _, key, item, record, validated in sorted(prepared, key=lambda value: (value[0], value[1])):
        if key in selected:
            entries.append({**record, "status": "excluded", "reason": "Later duplicate in the same model/fixture/lead-time group"})
            continue
        selected.add(key)
        try:
            rows, source = results.load(record["league"])
            entries.append({**record, **settle(item["snapshot"], validated, rows, source, as_of)})
        except (ValueError, TypeError, KeyError, OSError) as error:
            entries.append({**record, "status": "data_error", "reason": str(error)})
    groups = defaultdict(list)
    for entry in entries:
        if entry.get("horizon") and not (entry["status"] == "excluded" and entry["reason"].startswith("Later duplicate")):
            groups[(entry["league"], entry["model"], entry["model_sha256"], entry["horizon"])].append(entry)
    return {"schema_version": 1, "evaluation_id": uuid.uuid4().hex,
        "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "evaluated_at": datetime.now(ISTANBUL).isoformat(), "as_of": as_of.isoformat(),
        "policy": POLICY, "archive": audit, "summary": aggregate(entries),
        "groups": [{"league": league, "model": model, "model_sha256": digest, "horizon": horizon,
                    **aggregate(rows)} for (league, model, digest, horizon), rows in sorted(groups.items())],
        "records": sorted(entries, key=lambda entry: entry["file"]),
        "scope": "Archived distributions only. Current audited result snapshots are read; historical result availability is not reconstructed.",
        "limitations": ["Metrics across models and lead times are pooled descriptive totals; use matching groups for comparisons.",
            "One or few scored matches do not establish reliability or profitability.",
            "Legacy forecasts without captured IDs require an exact unique league/season/date/team-name match."]}


def atomic_text(path: Path, content: str) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_report(report: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    lines = ["# Maç öncesi tahminlerin sonuç değerlendirmesi", "",
        f"Değerlendirme zamanı: {report['evaluated_at']}", f"Kayıt sınırı: {report['as_of']}",
        f"Değerlendirme kimliği: `{report['evaluation_id']}`", "",
        "Yalnız maç başlamadan kaydedilmiş geçerli dağılımlar değerlendirilir. Eski tahminler yeniden hesaplanmaz.", "",
        "| Durum | Tahmin sayısı |", "|---|---:|"]
    names = {"scored": "Sonuçlanan ve ölçülen", "pending": "Bekleyen", "postponed": "Ertelenmiş", "excluded": "Dışlanan", "data_error": "Veri sorunu"}
    for name, count in report["summary"]["counts"].items():
        lines.append(f"| {names[name]} | {count} |")
    lines += ["", "| Ölçü | Değer |", "|---|---:|"]
    for field, value in report["summary"]["metrics"].items():
        lines.append(f"| {field} | {'Henüz ölçülemedi' if value is None else f'{value:.6f}'} |")
    lines += ["", "| Maç | Tarih | Durum | Açıklama |", "|---|---|---|---|"]
    for entry in report["records"]:
        text = lambda value: str(value or "").replace("|", "\\|").replace("\n", " ")
        reasons = {"Awaiting kickoff": "Maçın başlaması bekleniyor",
            "Awaiting an audited final result": "Denetimli kesin sonuç bekleniyor",
            "Invalidated by a hash-matched archive record": "Hash eşleşmesi doğrulanan geçersizlik kaydıyla dışlandı",
            "Audited 90-minute result matched": "Denetimli 90 dakika sonucu eşleşti",
            "Officially postponed fixture": "Resmî olarak ertelenmiş maç",
            "Later duplicate in the same model/fixture/lead-time group": "Aynı gruptaki daha geç oluşturulmuş yinelenen kayıt"}
        lines.append(f"| {text(entry.get('home'))} – {text(entry.get('away'))} | {text(entry.get('date'))} | "
                     f"{names[entry['status']]} | {text(reasons.get(entry['reason'], entry['reason']))} |")
    lines += ["", "## Değerlendirme kuralı", "",
        "Aynı lig, sezon, fikstür, model ailesi ve tahmin zamanı grubunda en erken oluşturulmuş geçerli kayıt seçilir; "
        "eşit zamanda dosya adı sırası kullanılır. Model sürümünün sonradan değişmesi aynı grupta ikinci kez sayılmaz.",
        "Tahmin zamanı grupları: 48 saat ve üzeri, 24–48 saat, 6–24 saat, 6 saatten az; saatsiz kayıtlarda ayrı tarih grubu.",
        "Maç başladıktan sonra oluşturulmuş geçersizlik kayıtları geçmiş tahmini başarı hesabından çıkaramaz; bunlar ayrıca raporlanır.",
        "Sonuçlar güncel denetimli kaynak anlık görüntülerinden alınır. Eski bir tarihte hangi sonucun ne zaman erişilebilir olduğu yeniden kurulmaz.",
        "JSON raporu kaynak ve denetim hash'lerini, model/sürüm/zaman gruplarını ve dışlama nedenlerini saklar. "
        "Farklı grupların toplam ölçüleri tek başına model karşılaştırması değildir. Az sayıda maç başarı kanıtı sayılmaz.", "",
        "```powershell", "python scripts/evaluate_prematch_forecasts.py", "```", ""]
    buffer = io.StringIO(newline="")
    fields = ("evaluation_id", "file", "forecast_sha256", "model", "model_sha256", "league", "season", "home", "away", "date", "generated_at", "horizon", "status", "reason", "identity_basis", "goals_home", "goals_away", "result_source", "metrics")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for entry in report["records"]:
        row = {"evaluation_id": report["evaluation_id"], **entry}
        writer.writerow({field: json.dumps(row[field], ensure_ascii=False) if isinstance(row.get(field), dict) else row.get(field) for field in fields})
    atomic_text(output / "report.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    atomic_text(output / "records.csv", buffer.getvalue())
    atomic_text(output / "report.md", "\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "data/prematch_forecasts")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/prematch_evaluation")
    parser.add_argument("--as-of", type=timestamp, default=datetime.now(ISTANBUL))
    args = parser.parse_args()
    try:
        report = evaluate(args.archive, args.as_of)
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    write_report(report, args.output)
    print(json.dumps({"output": str(args.output), **report["summary"]}, ensure_ascii=True))
    if report["summary"]["counts"]["data_error"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
