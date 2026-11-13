"""Generate and archive a research mixture forecast before fixture kickoff.

Runs the existing forecast CLI first to enforce its fixture, freshness and
kickoff checks, then uses the separately evaluated research strength state.
No completed match can be archived as a prospective prediction.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from adaptive_score_model import AdaptiveScoreMixture, RHO_GRID
from evaluate_goal_model import ROOT, SLUGS
from evaluate_prematch_forecasts import fixture_identity
from predict_goal import restore_state


def save_snapshot(payload: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid.uuid4().hex}.json"
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return path


def valid_snapshots(directory: Path) -> list[tuple[Path, dict]]:
    """Honor append-only invalidations without deleting the original evidence."""
    records = {path.name: (path, json.loads(path.read_text(encoding="utf-8")))
               for path in directory.glob("*.json")}
    invalidated = set()
    for _, record in records.values():
        if record.get("kind") != "forecast_invalidation":
            continue
        name = record["forecast_path"]
        if name not in records or hashlib.sha256(records[name][0].read_bytes()).hexdigest() != record["forecast_sha256"]:
            raise ValueError("Invalidation does not match its original forecast")
        invalidated.add(name)
    return [(path, record) for name, (path, record) in records.items()
            if name not in invalidated and record.get("kind") == "prospective_research_forecast"]


def validate_prematch(fixture: dict, generated: datetime, kickoff: datetime | None) -> None:
    if fixture.get("ft_home") or fixture.get("ft_away"):
        raise ValueError("Completed matches cannot be archived as prospective forecasts")
    if kickoff is not None:
        if kickoff.tzinfo is None or kickoff <= generated:
            raise ValueError("Kickoff must be verified and strictly in the future")
    elif date.fromisoformat(fixture["date"]) <= generated.date():
        raise ValueError("Same-day forecasts require a verified future kickoff")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=tuple(SLUGS), required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--away", required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--model-directory", type=Path, default=ROOT / "reports/adaptive_score_model")
    parser.add_argument("--archive-directory", type=Path, default=ROOT / "data/prematch_forecasts")
    args = parser.parse_args()
    # Arguments are passed directly, never through a shell. There is no stale-data bypass.
    guard = subprocess.run([sys.executable, str(ROOT / "scripts/predict_goal.py"),
        "--league", args.league, "--home", args.home, "--away", args.away,
        "--date", str(args.date)], capture_output=True, text=True, encoding="utf-8")
    if guard.returncode:
        parser.error("Existing forecast checks rejected this fixture: " + guard.stderr.strip())
    baseline_guard = json.loads(guard.stdout)
    model_path = args.model_directory / f"{SLUGS[args.league]}_model.json"
    if not model_path.exists():
        parser.error("Train the adaptive research artifact before forecasting")
    model_bytes = model_path.read_bytes()
    artifact = json.loads(model_bytes)
    if artifact["league"] != args.league or not artifact.get("research_only"):
        parser.error("Artifact is not a matching research model")
    for name, digest in artifact["code_sha256"].items():
        path = (ROOT / "scripts" / name).resolve()
        if path.parent != (ROOT / "scripts").resolve() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            parser.error("Research model code changed; rebuild the artifact")
    source = (ROOT / artifact["source"]["path"]).resolve()
    if not source.is_relative_to(ROOT.resolve()):
        parser.error("Model source must be inside this workspace")
    if hashlib.sha256(source.read_bytes()).hexdigest() != artifact["source"]["sha256"]:
        parser.error("Research model and source data versions differ; rebuild the artifact")
    with source.open(encoding="utf-8", newline="") as file:
        fixtures = [row for row in csv.DictReader(file) if row["competition"] == args.league
                    and row["season"] == "2026-27" and row["date"] == str(args.date)
                    and row["home"] == args.home and row["away"] == args.away]
    if len(fixtures) != 1:
        parser.error("A unique pinned fixture is required")
    fixture = fixtures[0]
    generated = datetime.now(ZoneInfo("Europe/Istanbul"))
    if date.fromisoformat(artifact["as_of"]) > generated.date():
        parser.error("Artifact was trained with a later data cutoff")
    kickoff = None
    if args.league in ("Süper Lig", "Türkiye 1. Lig") and fixture.get("time"):
        kickoff = datetime.fromisoformat(f"{fixture['date']}T{fixture['time']}").replace(tzinfo=ZoneInfo("Europe/Istanbul"))
    elif baseline_guard.get("kickoff_verification"):
        kickoff = datetime.fromisoformat(baseline_guard["kickoff_verification"]["kickoff_utc"])
    elif args.league == "Ligue 1" and fixture.get("fixture_date_origin") == "Ligue 1 official" and fixture.get("time"):
        kickoff = datetime.fromisoformat(f"{fixture['date']}T{fixture['time']}").replace(tzinfo=ZoneInfo("Europe/Paris"))
    try:
        validate_prematch(fixture, generated, kickoff)
        model = restore_state(artifact["state"])
        if args.date <= model.last_date or (args.date - model.last_date).days > 14:
            raise ValueError("Research strength state must be recent and precede the fixture")
        latest_result = model.last_date
        home = fixture.get("home_id") or args.home
        away = fixture.get("away_id") or args.away
        if home not in model.teams or away not in model.teams:
            raise ValueError("Research model has no history for a fixture team")
        _, _, home_rate, away_rate = model.predict({"match_date": args.date, "home": home, "away": away})
        mixture = AdaptiveScoreMixture.restore(artifact["mixture"])
        forecast = mixture.forecast(args.date, home_rate, away_rate, artifact["temperature"])
    except ValueError as error:
        parser.error(str(error))
    scores = forecast["scores"]
    payload = {"kind": "prospective_research_forecast", "model": artifact["model"],
        "league": args.league, "home": args.home, "away": args.away, "date": str(args.date),
        "season": fixture["season"], "fixture": fixture_identity(fixture),
        "generated_at": generated.isoformat(), "kickoff": kickoff.isoformat() if kickoff else None,
        "kickoff_basis": "verified_timestamp" if kickoff else "future_fixture_date",
        "model_sha256": hashlib.sha256(model_bytes).hexdigest(), "source": artifact["source"],
        "model_snapshot": artifact,
        "model_source_code": {name: (ROOT / "scripts" / name).read_text(encoding="utf-8")
                              for name in artifact["code_sha256"]},
        "model_code_sha256": artifact["code_sha256"],
        "forecast_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "forecast_source_code": Path(__file__).read_text(encoding="utf-8"),
        "latest_result": str(latest_result), "mixture_observed_through": str(mixture.observed_through),
        "temperature": artifact["temperature"], "rho_grid": RHO_GRID,
        "expert_weights": forecast["weights"], "effective_games": forecast["effective_games"],
        "goal_rate_inputs": {"home": home_rate, "away": away_rate},
        "probabilities": dict(zip(("home_win", "draw", "away_win"), forecast["probabilities"])),
        "over_2_5": sum(p for h, a, p in scores if h + a >= 3),
        "btts": sum(p for h, a, p in scores if h > 0 and a > 0),
        "scores": scores, "pending_prior_fixtures": baseline_guard["pending_prior_fixtures"],
        "research_only": True, "note": "Archived before kickoff; no prospective performance has yet been established."}
    # Recheck after model computation as kickoff may be close.
    archived_at = datetime.now(ZoneInfo("Europe/Istanbul"))
    try:
        validate_prematch(fixture, archived_at, kickoff)
    except ValueError as error:
        parser.error(str(error))
    payload["generated_at"] = archived_at.isoformat()
    path = save_snapshot(payload, args.archive_directory)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps({**payload, "archive_path": str(path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
