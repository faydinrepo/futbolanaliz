"""Capture one pre-kickoff Open-Meteo forecast for a TFF stadium coordinate.

Coordinates require a cited source; no geocoding or guessed stadium location is
performed. Forecast values are descriptive until a historical as-of backtest
establishes a useful weather effect.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from match_environment import load_environment
from train_goal_model import ROOT


API = "https://api.open-meteo.com/v1/forecast"
HOURLY = "temperature_2m,precipitation,wind_speed_10m,relative_humidity_2m"


def capture(league: str, home: str, away: str, match_date: date,
            latitude: float, longitude: float, coordinate_source_url: str,
            stadium: str, surface: str = "unknown", pitch_source_url: str | None = None,
            output: Path | None = None) -> dict:
    slug = {"Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig"}[league]
    if (not math.isfinite(latitude) or not math.isfinite(longitude)
            or not -90 <= latitude <= 90 or not -180 <= longitude <= 180):
        raise ValueError("Stadium coordinates are invalid")
    if not coordinate_source_url.startswith("https://"):
        raise ValueError("Coordinate source must be HTTPS")
    if not stadium.strip():
        raise ValueError("Stadium name is required")
    if surface != "unknown" and not pitch_source_url:
        raise ValueError("A known surface requires a pitch source URL")
    source = ROOT / "data" / slug / "matches_verified.csv"
    artifact = json.loads((ROOT / "data/model" / f"{slug}_model.json").read_text(encoding="utf-8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != artifact["data_sha256"]:
        raise ValueError("Fixture source and score model differ")
    with source.open(encoding="utf-8", newline="") as file:
        fixture = [row for row in csv.DictReader(file)
                   if row["date"] == str(match_date) and row["home"] == home
                   and row["away"] == away and row["competition"] == league]
    if len(fixture) != 1 or fixture[0]["ft_home"] or not fixture[0]["time"]:
        raise ValueError("Exactly one unscored fixture with a kickoff time is required")
    match = fixture[0]
    kickoff = datetime.fromisoformat(f"{match_date}T{match['time']}").replace(
        tzinfo=ZoneInfo("Europe/Istanbul"))
    if datetime.now(ZoneInfo("Europe/Istanbul")) >= kickoff:
        raise ValueError("Kickoff has passed")
    params = {"latitude": latitude, "longitude": longitude, "hourly": HOURLY,
              "timezone": "Europe/Istanbul", "timeformat": "unixtime",
              "start_date": str(match_date), "end_date": str(match_date)}
    url = API + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (local non-commercial analysis)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read()
    observed = datetime.now(ZoneInfo("Europe/Istanbul"))
    if observed >= kickoff:
        raise ValueError("Kickoff passed during weather retrieval")
    forecast = json.loads(raw)
    hourly = forecast["hourly"]
    index = min(range(len(hourly["time"])),
                key=lambda i: abs(hourly["time"][i] - kickoff.timestamp()))
    valid = datetime.fromtimestamp(hourly["time"][index], timezone.utc)
    if abs((valid - kickoff).total_seconds()) > 5400:
        raise ValueError("No hourly forecast within 90 minutes of kickoff")
    digest = hashlib.sha256(raw).hexdigest()
    raw_path = ROOT / "data/environment/raw" / f"{match['tff_match_id']}_{digest[:16]}.json"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if not raw_path.exists():
        raw_path.write_bytes(raw)
    data = {"league": league, "date": str(match_date), "home": home, "away": away,
            "as_of": observed.isoformat(), "stadium": stadium,
            "weather": {"valid_at": valid.isoformat(),
                        "source_observed_at": observed.isoformat(),
                        "source_url": url, "source_sha256": digest,
                        "raw_path": str(raw_path.relative_to(ROOT)),
                        "latitude": latitude, "longitude": longitude,
                        "coordinate_source_url": coordinate_source_url,
                        "temperature_c": hourly["temperature_2m"][index],
                        "precipitation_mm": hourly["precipitation"][index],
                        "wind_kmh": hourly["wind_speed_10m"][index],
                        "relative_humidity_pct": hourly["relative_humidity_2m"][index]},
            "pitch": {"surface": surface, "condition": "unknown",
                      "source_url": pitch_source_url,
                      "source_observed_at": observed.isoformat()} if pitch_source_url else None,
            "licence": "Open-Meteo forecast: CC-BY 4.0, non-commercial free API"}
    path = output or ROOT / "data/environment" / f"{match['tff_match_id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".validation.tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        load_environment(temporary, league, home, away, match_date, kickoff)
        path.write_bytes(temporary.read_bytes())
    finally:
        temporary.unlink(missing_ok=True)
    return {"output": str(path), "observed_at": observed.isoformat(),
            "valid_at": valid.isoformat(), "source_sha256": digest}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=("Süper Lig", "Türkiye 1. Lig"), required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--away", required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    parser.add_argument("--coordinate-source-url", required=True)
    parser.add_argument("--stadium", required=True)
    parser.add_argument("--surface", choices=("grass", "hybrid", "artificial", "unknown"), default="unknown")
    parser.add_argument("--pitch-source-url")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(capture(args.league, args.home, args.away, args.date,
                             args.latitude, args.longitude, args.coordinate_source_url,
                             args.stadium, args.surface, args.pitch_source_url,
                             args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
