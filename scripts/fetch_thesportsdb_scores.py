"""Fetch missing 2026/27 league results from the public TheSportsDB API.

Only factual fixture/score fields are retained. The public API permits copying
its endpoint output; artwork and other third-party content are excluded.
"""

from __future__ import annotations

import csv
import argparse
import hashlib
import json
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/matches_curated.csv"
OUTPUT = ROOT / "data/validation/thesportsdb/scores_2026-10-25.json"
BASE = "https://www.thesportsdb.com/api/v1/json/123/searchevents.php"
# Broadcasters move weekend fixtures after the source calendar is published.
MAX_DATE_SHIFT_DAYS = 3
ACCEPTED = ("accepted", "accepted_moved")
EVENT_FIELDS = ("idEvent", "idLeague", "strLeague", "strSeason", "dateEvent", "strHomeTeam", "strAwayTeam",
                "intHomeScore", "intAwayScore", "strStatus", "strTimestamp", "strTime")
LEAGUES = {
    "Championship": ("4329", "English League Championship"),
    "Premier League": ("4328", "English Premier League"),
    "Serie A": ("4332", "Italian Serie A"),
    "La Liga": ("4335", "Spanish La Liga"),
    "Ligue 1": ("4334", "French Ligue 1"),
    "Bundesliga": ("4331", "German Bundesliga"),
}
ALIASES = {
    "AFC Bournemouth": "Bournemouth", "Brighton & Hove Albion FC": "Brighton and Hove Albion",
    "AC Monza": "Monza", "ACF Fiorentina": "Fiorentina", "AS Roma": "Roma",
    "Atalanta BC": "Atalanta", "Bologna FC 1909": "Bologna", "Cagliari Calcio": "Cagliari",
    "Como 1907": "Como", "FC Internazionale Milano": "Inter Milan",
    "Frosinone Calcio": "Frosinone", "Genoa CFC": "Genoa", "Juventus FC": "Juventus",
    "Parma Calcio 1913": "Parma", "SS Lazio": "Lazio", "SSC Napoli": "Napoli",
    "Torino FC": "Torino", "US Lecce": "Lecce", "US Sassuolo Calcio": "Sassuolo",
    "Udinese Calcio": "Udinese", "Venezia FC": "Venezia",
    "FC Barcelona": "Barcelona", "Getafe CF": "Getafe", "Levante UD": "Levante",
    "RC Celta de Vigo": "Celta Vigo", "Real Betis Balompié": "Real Betis",
    "Real Madrid CF": "Real Madrid", "Real Sociedad de Fútbol": "Real Sociedad",
    "Athletic Club": "Athletic Bilbao", "CA Osasuna": "Osasuna",
    "Club Atlético de Madrid": "Atlético Madrid", "Elche CF": "Elche",
    "Málaga CF": "Málaga", "RC Deportivo La Coruña": "Deportivo de A Coruña",
    "RCD Espanyol de Barcelona": "Espanyol", "Rayo Vallecano de Madrid": "Rayo Vallecano",
    "Real Racing Club de Santander": "Racing de Santander", "Sevilla FC": "Sevilla",
    "Valencia CF": "Valencia", "Villarreal CF": "Villarreal",
    "Racing Club de Lens": "Lens", "Olympique Lyonnais": "Lyon",
    "Lille OSC": "Lille", "Le Havre AC": "Le Havre",
    "Stade Brestois 29": "Brest", "Angers SCO": "Angers",
    "FC Lorient": "Lorient", "Paris FC": "Paris FC",
    "Paris Saint-Germain FC": "Paris Saint-Germain",
    "AS Monaco FC": "Monaco", "OGC Nice": "Nice",
    "RC Strasbourg Alsace": "Strasbourg", "Stade Rennais FC 1901": "Rennes",
    "AJ Auxerre": "Auxerre", "ES Troyes AC": "Troyes",
    "Olympique de Marseille": "Marseille",
    "1. FC Köln": "Köln", "1. FC Union Berlin": "Union Berlin",
    "1. FSV Mainz 05": "Mainz", "Bayer 04 Leverkusen": "Bayer Leverkusen",
    "FC Augsburg": "Augsburg", "FC Bayern München": "Bayern Munich",
    "FC Schalke 04": "Schalke 04", "Hamburger SV": "Hamburg",
    "SC Freiburg": "Freiburg", "SC Paderborn 07": "Paderborn",
    "SV 07 Elversberg": "Elversberg", "SV Werder Bremen": "Werder Bremen",
    "TSG 1899 Hoffenheim": "Hoffenheim", "VfB Stuttgart": "Stuttgart",
}


def alias(name: str) -> str:
    if name in ALIASES:
        return ALIASES[name]
    for suffix in (" FC", " AFC"):
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def norm(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value).lower() if c.isalnum())


def missing() -> list[dict]:
    with SOURCE.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if row["season"] == "2026-27" and
            row["competition"] in LEAGUES and row["date"] <= "2026-10-25" and
            not row["ft_home"]]


def search(row: dict, **extra: str) -> tuple[str, bytes]:
    home, away = alias(row["home"]), alias(row["away"])
    params = urllib.parse.urlencode({"e": f"{home} vs {away}", "s": "2026-2027", **extra})
    url = f"{BASE}?{params}"
    for attempt in range(12):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "football-research/1.0"}), timeout=25) as response:
                raw = response.read()
            break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            if attempt == 11:
                raise
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
                print("Public API rate limit reached; waiting 65 seconds", flush=True)
                time.sleep(65)
            else:
                time.sleep(5 * (attempt + 1))
    return url, raw


def same_fixture(event: dict, row: dict) -> bool:
    """League, season and both clubs in the same home/away order; the date is checked separately."""
    league_id, league_name = LEAGUES[row["competition"]]
    return (str(event.get("idLeague")) == league_id and event.get("strLeague") == league_name and
            event.get("strSeason") == "2026-2027" and
            norm(event.get("strHomeTeam") or "") == norm(alias(row["home"])) and
            norm(event.get("strAwayTeam") or "") == norm(alias(row["away"])))


def has_final_score(event: dict) -> bool:
    return (event.get("strStatus") == "FT" and
            str(event.get("intHomeScore") if event.get("intHomeScore") is not None else "").isdecimal() and
            str(event.get("intAwayScore") if event.get("intAwayScore") is not None else "").isdecimal())


def empty_result(row: dict, url: str, raw: bytes) -> dict:
    return {"competition": row["competition"], "season": row["season"],
            "date": row["date"], "home": row["home"], "away": row["away"],
            "api_url": url, "response_sha256": hashlib.sha256(raw).hexdigest(),
            "retrieved_utc": datetime.now(timezone.utc).isoformat(), "status": "no_event"}


def fetch(row: dict) -> dict:
    url, raw = search(row, d=row["date"])
    matches = json.loads(raw).get("event") or []
    result = empty_result(row, url, raw)
    if len(matches) != 1:
        result["status"] = "ambiguous_response" if matches else "no_event"
        return result
    event = matches[0]
    result.update({key: event.get(key) for key in EVENT_FIELDS})
    if not same_fixture(event, row) or event.get("dateEvent") != row["date"]:
        result["status"] = "identity_mismatch"
    else:
        result["status"] = "accepted" if has_final_score(event) else "not_final"
    return result


def fetch_moved(row: dict, through: date) -> dict:
    """Look a fixture up without its date, after the dated lookup found nothing.

    A home/away pairing occurs once per league season, so league, season and both
    clubs identify the match. A final score is accepted only when the match was
    played by `through` and at most three days from its listed date.
    """
    url, raw = search(row)
    matches = [event for event in json.loads(raw).get("event") or [] if same_fixture(event, row)]
    result = empty_result(row, url, raw)
    if len(matches) != 1:
        result["status"] = "ambiguous_response" if matches else "no_event"
        return result
    event = matches[0]
    result.update({key: event.get(key) for key in EVENT_FIELDS})
    if not event.get("dateEvent"):
        result["status"] = "identity_mismatch"
        return result
    played = date.fromisoformat(event["dateEvent"])
    shift = (played - date.fromisoformat(row["date"])).days
    result["date_shift_days"] = shift
    if abs(shift) > MAX_DATE_SHIFT_DAYS:
        result["status"] = "date_shift_too_large"
    elif played > through or not has_final_score(event):
        result["status"] = "not_final"
    else:
        result["status"] = "accepted_moved" if shift else "accepted"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry-unresolved", action="store_true")
    args = parser.parse_args()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {"results": []}
    expected = missing()
    if not expected and len(state["results"]) == 103:
        # Replaying after enrichment is a no-op unless unresolved lookups are retried.
        expected = [{key: item[key] for key in ("competition", "season", "date", "home", "away")}
                    for item in state["results"]]
    if len(expected) != 103 or len({(row["competition"], row["date"], row["home"], row["away"])
                                   for row in expected}) != 103:
        raise ValueError(f"Expected 103 distinct target fixtures, found {len(expected)}")
    if args.retry_unresolved:
        state["results"] = [item for item in state["results"] if item["status"] == "accepted"]
        OUTPUT.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    done = {(r["competition"], r["date"], r["home"], r["away"]) for r in state["results"]}
    for index, row in enumerate(expected, 1):
        key = (row["competition"], row["date"], row["home"], row["away"])
        if key in done:
            continue
        result = fetch(row)
        state["results"].append(result)
        state["source"] = "TheSportsDB free v1 API"
        state["terms_url"] = "https://www.thesportsdb.com/docs_terms_of_use.php"
        state.setdefault("source_sha256", hashlib.sha256(SOURCE.read_bytes()).hexdigest())
        OUTPUT.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{index}/103 {result['status']} {row['competition']} {row['home']} - {row['away']}", flush=True)
        time.sleep(5)  # stay well below the public 30 requests/minute limit


if __name__ == "__main__":
    main()
