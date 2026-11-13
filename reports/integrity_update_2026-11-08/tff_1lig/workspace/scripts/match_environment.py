"""Validate as-of weather forecasts and pitch metadata for match reports."""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]


def _timestamp(value: str, label: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError(f"{label} must include a timezone")
    return parsed


def _https(value: str, label: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"{label} must be an HTTPS URL")


def _number(value: object, low: float, high: float, label: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return float(value)


def load_environment(path: Path, league: str, home: str, away: str,
                     match_date: date, kickoff: datetime | None) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("league"), data.get("date"), data.get("home"), data.get("away")) != (
            league, str(match_date), home, away):
        raise ValueError("Environment file does not match the fixture")
    as_of = _timestamp(data["as_of"], "as_of")
    if as_of > datetime.now(timezone.utc):
        raise ValueError("Environment observation is dated in the future")
    if as_of.date() > match_date or (match_date - as_of.date()).days > 3:
        raise ValueError("Environment observation is outside the three-day match window")
    if kickoff is not None and as_of >= kickoff:
        raise ValueError("Environment observation must predate kickoff")
    weather = data.get("weather", {})
    _https(weather["source_url"], "Weather source")
    observed = _timestamp(weather["source_observed_at"], "Weather source observation")
    valid = _timestamp(weather["valid_at"], "Weather valid_at")
    if observed > as_of:
        raise ValueError("Weather source was observed after as_of")
    if kickoff is not None and abs((valid - kickoff).total_seconds()) > 5400:
        raise ValueError("Weather forecast must be within 90 minutes of kickoff")
    if valid.astimezone(ZoneInfo("Europe/Istanbul")).date() != match_date:
        raise ValueError("Weather valid_at date differs from match date")
    _number(weather["latitude"], -90, 90, "Latitude")
    _number(weather["longitude"], -180, 180, "Longitude")
    _https(weather["coordinate_source_url"], "Coordinate source")
    _number(weather["temperature_c"], -50, 60, "Temperature")
    _number(weather["precipitation_mm"], 0, 200, "Precipitation")
    _number(weather["wind_kmh"], 0, 200, "Wind speed")
    _number(weather["relative_humidity_pct"], 0, 100, "Humidity")
    if weather.get("raw_path"):
        raw_path = (ROOT / weather["raw_path"]).resolve()
        if not raw_path.is_relative_to(ROOT.resolve()):
            raise ValueError("Weather raw path escapes the workspace")
        import hashlib
        if hashlib.sha256(raw_path.read_bytes()).hexdigest() != weather.get("source_sha256"):
            raise ValueError("Weather source differs from its recorded hash")
    pitch = data.get("pitch")
    if pitch:
        if pitch.get("surface") not in ("grass", "hybrid", "artificial", "unknown"):
            raise ValueError("Pitch surface is not recognized")
        if pitch.get("condition") not in ("dry", "wet", "waterlogged", "snowy", "unknown"):
            raise ValueError("Pitch condition is not recognized")
        _https(pitch["source_url"], "Pitch source")
        pitch_observed = _timestamp(pitch["source_observed_at"], "Pitch source observation")
        if pitch_observed > as_of:
            raise ValueError("Pitch source observation must predate as_of")
    return {"status": "source_bound_observation", "as_of": data["as_of"],
            "stadium": data.get("stadium"), "licence": data.get("licence"),
            "weather": weather, "pitch": pitch or {"surface": "unknown", "condition": "unknown"},
            "forecast_note": "Weather is a forecast at the stated coordinates, not a stadium measurement",
            "model_note": "No weather or pitch coefficient is active without historical validation"}
