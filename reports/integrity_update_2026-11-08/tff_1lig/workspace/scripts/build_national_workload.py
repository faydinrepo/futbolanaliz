"""Extract Turkey senior internationals and nominal player minutes from TFF.

TFF IDs join domestic lineups without name matching. Added time is excluded;
uncertain timelines fail validation rather than becoming zero minutes.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html.parser
import http.cookiejar
import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone

from train_goal_model import ROOT

OUT = ROOT / "data/national_workload"
INDEX = "https://www.tff.org/default.aspx?pageID=493"
ELEMENT = re.compile(r"grdTakim([12])_rpt(Kadrolar|Yedekler|Girenler|Cikanlar|Kartlar)_ctl(\d+)_(\w+)")


def cache_bytes(path, raw):
    if path.exists() and path.read_bytes() != raw:
        old = path.read_bytes()
        archive = path.parent / "archive"
        archive.mkdir(exist_ok=True)
        (archive / f"{path.stem}_{hashlib.sha256(old).hexdigest()[:16]}.html").write_bytes(old)
    path.write_bytes(raw)


class IndexParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.hidden, self.next_target = [], {}, None
        self.page_targets, self.anchor = {}, None
        self.cells = None
        self.cell = None
        self.match_id = None

    def handle_starttag(self, tag, attrs):
        p = dict(attrs)
        if tag == "input" and p.get("type") == "hidden" and p.get("name"):
            self.hidden[p["name"]] = p.get("value", "")
        if tag == "a" and p.get("title") == "Next page":
            m = re.search(r"__doPostBack\('([^']+)'", p.get("href", ""))
            if m:
                self.next_target = m.group(1)
        if tag == "a":
            m = re.search(r"__doPostBack\('([^']+)'", p.get("href", ""))
            if m:
                self.anchor = (m.group(1), [])
        if tag == "tr" and any(c in p.get("class", "") for c in ("GridRow", "GridAltRow")):
            self.cells, self.match_id = [], None
        if self.cells is not None and tag == "td":
            self.cell = []
        if self.cells is not None and tag == "a":
            m = re.search(r"macID=(\d+)", p.get("href", ""), re.I)
            if m:
                self.match_id = m.group(1)

    def handle_data(self, text):
        if self.anchor is not None:
            self.anchor[1].append(text)
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            label = "".join(self.anchor[1]).strip()
            if label.isdecimal():
                self.page_targets[int(label)] = self.anchor[0]
            self.anchor = None
        if tag == "td" and self.cell is not None:
            self.cells.append(" ".join("".join(self.cell).split()))
            self.cell = None
        if tag == "tr" and self.cells is not None:
            if self.match_id and len(self.cells) == 6:
                h, score, a, day, competition, category = self.cells
                parsed = datetime.strptime(day, "%d.%m.%Y").date()
                if category != "A National Team" or "TURKEY" not in (h, a):
                    raise ValueError("Unexpected national fixture category")
                self.rows.append({"match_id": self.match_id, "date": str(parsed), "home": h,
                                  "away": a, "score": score, "competition": competition,
                                  "turkey_side": "1" if h == "TURKEY" else "2"})
            self.cells = None


class TimelineParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.values, self.icons, self.current = {}, {}, None

    def handle_starttag(self, tag, attrs):
        p = dict(attrs)
        m = ELEMENT.search(p.get("id", ""))
        if not m:
            return
        key = m.groups()
        if tag in ("a", "span"):
            self.current = (tag, key, p.get("href", ""), [])
        if tag == "img" and key[1] == "Kartlar":
            self.icons[key[:3]] = (p.get("alt", "") + " " + p.get("src", "")).lower()

    def handle_data(self, text):
        if self.current:
            self.current[3].append(text)

    def handle_endtag(self, tag):
        if self.current and tag == self.current[0]:
            _, key, href, chunks = self.current
            self.values[key] = {"text": " ".join("".join(chunks).split()), "href": href}
            self.current = None


def minute(text: str) -> int:
    m = re.fullmatch(r"(\d+)(?:\s*\+\s*\d+)?\s*\.\s*dk", text)
    if not m or int(m.group(1)) > 90:
        raise ValueError(f"Unverified regulation-time minute: {text}")
    return min(90, int(m.group(1)))


def parse_minutes(raw: bytes, fixture: dict) -> list[dict]:
    p = TimelineParser()
    p.feed(raw.decode("windows-1254"))
    side = fixture["turkey_side"]
    players, incoming, outgoing, reds, yellows = {}, {}, {}, {}, {}
    for key, item in p.values.items():
        team, section, index, field = key
        if team != side:
            continue
        if section in ("Kadrolar", "Yedekler") and field == "lnkOyuncu":
            m = re.search(r"kisiId=(\d+)", item["href"], re.I)
            if not m:
                raise ValueError("National lineup lacks a stable TFF player ID")
            player_id = m.group(1)
            if player_id in players:
                raise ValueError("Duplicate national squad player")
            label = re.fullmatch(r"(.+?)\s*\(\s*(.*?)\s*\)", item["text"])
            players[player_id] = {"player": label.group(1).strip() if label else item["text"],
                                  "club_at_match": label.group(2).strip() if label else "",
                                  "starter": section == "Kadrolar"}
        elif section in ("Girenler", "Cikanlar", "Kartlar") and field in ("lblGiren", "lblCikan", "lblKart"):
            m = re.search(r"kisiId=(\d+)", item["href"], re.I)
            if not m:
                raise ValueError("National timeline lacks a stable TFF player ID")
            player_id = m.group(1)
            time_field = "og" if section == "Girenler" else "oc" if section == "Cikanlar" else "d"
            when = minute(p.values[team, section, index, time_field]["text"])
            if section in ("Girenler", "Cikanlar"):
                target = incoming if section == "Girenler" else outgoing
                if player_id in target:
                    raise ValueError("Duplicate national substitution")
                target[player_id] = when
            else:
                icon = p.icons.get(key[:3], "")
                if any(word in icon for word in ("red", "kirmizi", "kırmızı")):
                    reds[player_id] = min(reds.get(player_id, 90), when)
                elif any(word in icon for word in ("yellow", "sari", "sarı")):
                    yellows.setdefault(player_id, []).append(when)
                else:
                    raise ValueError("Unknown national card icon")
    if sum(item["starter"] for item in players.values()) != 11:
        raise ValueError("National lineup does not have 11 distinct starters")
    if sorted(incoming.values()) != sorted(outgoing.values()):
        raise ValueError("National substitution minutes do not balance")
    for player, times in yellows.items():
        if len(times) >= 2:
            reds[player] = min(reds.get(player, 90), sorted(times)[1])
    if not (set(incoming) | set(outgoing) | set(reds)) <= set(players):
        raise ValueError("Timeline player absent from national squad")
    rows = []
    for player_id, player in players.items():
        entered = 0 if player["starter"] else incoming.get(player_id)
        if player["starter"] and player_id in incoming:
            raise ValueError("Starter re-entered the match")
        left = min(outgoing.get(player_id, 90), reds.get(player_id, 90))
        if entered is None:
            played = 0
        elif left < entered:
            raise ValueError("National player exited before entering")
        else:
            played = left - entered
        rows.append({"match_id": fixture["match_id"], "date": fixture["date"],
                     "national_team": "Turkey", "player_id": player_id,
                     **player, "entered_minute": entered if entered is not None else "",
                     "left_minute": left if entered is not None else "", "minutes": played,
                     "minute_basis": "nominal_90_excluding_added_time",
                     "date_basis": "tff_reported_match_date",
                     "source_url": f"https://www.tff.org/Default.aspx?pageID=528&macID={fixture['match_id']}",
                     "source_sha256": hashlib.sha256(raw).hexdigest()})
    expected = 990 - sum(90 - when for when in reds.values())
    if sum(row["minutes"] for row in rows) != expected:
        raise ValueError("National player-minute total does not balance")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--since", type=date.fromisoformat, default=date(2021, 7, 1))
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    cache = OUT / "raw"
    cache.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    fixtures, sources, previous = [], [], None
    for page in range(1, 16):
        path = cache / f"index_{page}.html"
        cached = path.read_bytes() if path.exists() else None
        correct_page = cached and f"CurrentPageIndex:{page - 1}," in cached.decode("windows-1254")
        if correct_page and not args.refresh:
            raw = path.read_bytes()
        else:
            data = None
            if previous:
                target = previous.page_targets.get(page) or previous.next_target
                if not target:
                    break
                data = urllib.parse.urlencode({**previous.hidden, "__EVENTTARGET": target,
                                               "__EVENTARGUMENT": ""}).encode()
            request = urllib.request.Request(INDEX, data=data, headers={"User-Agent": "FootballResearch/0.1 (personal research)"})
            with opener.open(request, timeout=30) as response:
                raw = response.read()
            cache_bytes(path, raw)
            time.sleep(1)
        p = IndexParser()
        p.feed(raw.decode("windows-1254"))
        if not p.rows:
            raise ValueError(f"National archive page {page} has no parsed rows")
        fixtures += [r for r in p.rows if r["date"] >= str(args.since)]
        sources.append({"page": page, "url": INDEX, "sha256": hashlib.sha256(raw).hexdigest()})
        if min(r["date"] for r in p.rows) < str(args.since):
            break
        previous = p
    if len({r["match_id"] for r in fixtures}) != len(fixtures):
        raise ValueError("Duplicate archive pages or national fixtures")
    rows, failures, detail_sources = [], [], []
    for number, fixture in enumerate(fixtures, 1):
        path = cache / f"{fixture['match_id']}.html"
        url = f"https://www.tff.org/Default.aspx?pageID=528&macID={fixture['match_id']}"
        if path.exists() and not args.refresh:
            raw = path.read_bytes()
        else:
            with opener.open(urllib.request.Request(url, headers={"User-Agent": "FootballResearch/0.1 (personal research)"}), timeout=30) as response:
                raw = response.read()
            cache_bytes(path, raw)
            time.sleep(1)
        digest = hashlib.sha256(raw).hexdigest()
        try:
            rows += parse_minutes(raw, fixture)
        except (ValueError, KeyError) as error:
            failures.append({"match_id": fixture["match_id"], "date": fixture["date"], "reason": str(error)})
        detail_sources.append({"match_id": fixture["match_id"], "url": url, "sha256": digest})
        print(f"{number}/{len(fixtures)} {fixture['date']} {fixture['home']}-{fixture['away']}", flush=True)
    output = OUT / "player_minutes.csv"
    if not rows:
        raise ValueError("No verified national player minutes")
    rows.sort(key=lambda r: (r["date"], r["player_id"]))
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "fixtures.json").write_text(json.dumps(fixtures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {"source": "TFF Turkey senior national team official match details",
              "terms_url": "https://www.tff.org/Default.aspx?pageID=179",
              "use": "attributed personal non-commercial research", "national_teams": ["Turkey"],
              "since": str(args.since), "through": max(r["date"] for r in fixtures),
              "index_snapshot_utc": datetime.fromtimestamp((cache / "index_1.html").stat().st_mtime, timezone.utc).isoformat(),
              "fixtures": len(fixtures), "verified_matches": len({r["match_id"] for r in rows}),
              "player_rows": len(rows), "distinct_players": len({r["player_id"] for r in rows}),
              "minute_basis": "nominal_90_excluding_added_time", "failures": failures,
              "csv_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
              "sources": sources, "detail_sources": detail_sources,
              "limitations": ["Turkey senior internationals only; foreign national teams absent",
                              "No added-time or travel measurement; match dates follow TFF venue dates",
                              "Partial workload must not be interpreted as total player fatigue"]}
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("sources", "detail_sources")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
