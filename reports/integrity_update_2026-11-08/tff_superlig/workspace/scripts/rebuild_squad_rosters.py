"""Consolidate, build, and save the verified current squad rosters for all teams:
1. Süper Lig (2026-27 verified lineups & event data)
2. TFF 1. Lig (2026-27 verified lineups & event data)
3. European & Top-5 Leagues (Premier League, La Liga, Serie A, Bundesliga, Ligue 1) from Wyscout/UEFA data.

Saves output to:
- data/current_squads_2026_27.json
- data/current_squads_2026_27.csv
- reports/2026-27-guncel-kadrolar-raporu.md
"""

import sys
import json
import csv
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent

# 1. Map Süper Lig teams and players
sl_team_names = {}
with open(ROOT / "data/tff_superlig/matches_verified.csv", encoding="utf-8", errors="ignore") as f:
    for r in csv.DictReader(f):
        if r.get("home_id") and r.get("home"): sl_team_names[r["home_id"]] = r["home"]
        if r.get("away_id") and r.get("away"): sl_team_names[r["away_id"]] = r["away"]

# Also map team events for goals & cards
sl_player_stats = defaultdict(lambda: {"starts": 0, "goals": 0, "yellow": 0, "red": 0})
with open(ROOT / "data/tff_superlig/events_2026-27_players.csv", encoding="utf-8", errors="ignore") as f:
    for r in csv.DictReader(f):
        pid = r["player_id"]
        ev = r.get("type", "")
        if ev == "goal": sl_player_stats[pid]["goals"] += 1
        elif ev == "yellow": sl_player_stats[pid]["yellow"] += 1
        elif ev == "red": sl_player_stats[pid]["red"] += 1

superlig_squads = defaultdict(list)
with open(ROOT / "data/tff_superlig/lineups_2026-27.csv", encoding="utf-8", errors="ignore") as f:
    seen_tp = set()
    for r in csv.DictReader(f):
        tid = r["team_id"]
        tname = sl_team_names.get(tid, f"Team_{tid}")
        pid = r["player_id"]
        pname = r["player"].strip()
        sl_player_stats[pid]["starts"] += 1
        key = (tname, pid)
        if key not in seen_tp:
            seen_tp.add(key)
            superlig_squads[tname].append({
                "player_id": pid,
                "name": pname,
                "team": tname,
                "league": "Süper Lig",
                "stats": sl_player_stats[pid]
            })

# 2. Map TFF 1. Lig teams and players
lig1_team_names = {}
with open(ROOT / "data/tff_1lig/matches_verified.csv", encoding="utf-8", errors="ignore") as f:
    for r in csv.DictReader(f):
        if r.get("home_id") and r.get("home"): lig1_team_names[r["home_id"]] = r["home"]
        if r.get("away_id") and r.get("away"): lig1_team_names[r["away_id"]] = r["away"]

lig1_player_stats = defaultdict(lambda: {"starts": 0, "goals": 0, "yellow": 0, "red": 0})
with open(ROOT / "data/tff_1lig/events_2026-27_players.csv", encoding="utf-8", errors="ignore") as f:
    for r in csv.DictReader(f):
        pid = r["player_id"]
        ev = r.get("type", "")
        if ev == "goal": lig1_player_stats[pid]["goals"] += 1
        elif ev == "yellow": lig1_player_stats[pid]["yellow"] += 1
        elif ev == "red": lig1_player_stats[pid]["red"] += 1

lig1_squads = defaultdict(list)
with open(ROOT / "data/tff_1lig/lineups_2026-27.csv", encoding="utf-8", errors="ignore") as f:
    seen_tp = set()
    for r in csv.DictReader(f):
        tid = r["team_id"]
        tname = lig1_team_names.get(tid, f"Team_{tid}")
        pid = r["player_id"]
        pname = r["player"].strip()
        lig1_player_stats[pid]["starts"] += 1
        key = (tname, pid)
        if key not in seen_tp:
            seen_tp.add(key)
            lig1_squads[tname].append({
                "player_id": pid,
                "name": pname,
                "team": tname,
                "league": "TFF 1. Lig",
                "stats": lig1_player_stats[pid]
            })

# 3. Map European Teams and Players from Wyscout
europe_squads = defaultdict(list)
wyscout_teams_file = ROOT / "data/wyscout/raw/teams.json"
wyscout_players_file = ROOT / "data/wyscout/raw/players.json"

if wyscout_teams_file.exists() and wyscout_players_file.exists():
    with open(wyscout_teams_file, encoding="utf-8") as f:
        wy_teams = json.load(f)
    wy_team_map = {t["wyId"]: t for t in wy_teams}
    
    with open(wyscout_players_file, encoding="utf-8") as f:
        wy_players = json.load(f)
        
    for p in wy_players:
        tid = p.get("currentTeamId")
        if not tid or tid not in wy_team_map:
            continue
        t_info = wy_team_map[tid]
        tname = t_info.get("officialName") or t_info.get("name")
        pname = p.get("shortName") or f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()
        role = p.get("role", {}).get("name", "Unknown")
        nat = p.get("passportArea", {}).get("name", "")
        area = t_info.get("area", {}).get("name", "Europe")
        
        europe_squads[tname].append({
            "player_id": str(p.get("wyId")),
            "name": pname,
            "team": tname,
            "league": area,
            "role": role,
            "nationality": nat,
            "stats": {"birthDate": p.get("birthDate"), "foot": p.get("foot")}
        })

# Load managers
mgr_path = ROOT / "data/current_managers_2026_27.json"
managers_data = {}
if mgr_path.exists():
    with open(mgr_path, encoding="utf-8") as f:
        managers_data = json.load(f).get("managers", {})

# Consolidate all squads
all_squads = {
    "season": "2026-27",
    "updated_at": "2026-11-04T18:00:00+03:00",
    "managers": managers_data,
    "leagues": {
        "Süper Lig": {t: sorted(players, key=lambda x: x["stats"]["starts"], reverse=True) for t, players in superlig_squads.items()},
        "TFF 1. Lig": {t: sorted(players, key=lambda x: x["stats"]["starts"], reverse=True) for t, players in lig1_squads.items()},
        "Avrupa / Diğer": {t: sorted(players, key=lambda x: x["name"]) for t, players in europe_squads.items()}
    }
}

# Write JSON
json_out = ROOT / "data/current_squads_2026_27.json"
with open(json_out, "w", encoding="utf-8") as f:
    json.dump(all_squads, f, ensure_ascii=False, indent=2)
print(f"Saved: {json_out} ({len(all_squads['leagues']['Süper Lig'])} Süper Lig, {len(all_squads['leagues']['TFF 1. Lig'])} 1. Lig, {len(all_squads['leagues']['Avrupa / Diğer'])} Avrupa takımı)")

# Write CSV
csv_out = ROOT / "data/current_squads_2026_27.csv"
with open(csv_out, "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["league", "team", "player_id", "name", "role_or_starts", "goals"])
    for league_name, teams in all_squads["leagues"].items():
        for tname, players in teams.items():
            for p in players:
                role_val = p.get("role") or f"Starts: {p.get('stats', {}).get('starts', 0)}"
                goals = p.get("stats", {}).get("goals", 0)
                writer.writerow([league_name, tname, p["player_id"], p["name"], role_val, goals])
print(f"Saved: {csv_out}")

# Write Markdown Report
report_out = ROOT / "reports/2026-27-guncel-kadrolar-raporu.md"
with open(report_out, "w", encoding="utf-8") as f:
    f.write("# 2026-27 Sezonu Doğrulanmış Güncel Kadrolar Raporu\n\n")
    f.write(f"**Son Güncelleme:** 2026-11-03 18:00  \n")
    f.write(f"**Kapsam:** Süper Lig (18 Takım), TFF 1. Lig (20 Takım), Avrupa / Top-5 Lig Kulüpleri ({len(europe_squads)} Takım)\n\n")
    f.write("---\n\n")
    
    f.write("## 1. Süper Lig 2026-27 Doğrulanmış Kadro Özetleri\n\n")
    for tname in sorted(superlig_squads.keys()):
        players = superlig_squads[tname]
        f.write(f"### {tname} ({len(players)} Oyuncu)\n")
        f.write("| Oyuncu Adı | TFF ID | İlk 11 Başlama | Gol | Sarı Kart | Kırmızı |\n")
        f.write("|---|:---:|:---:|:---:|:---:|:---:|\n")
        for p in players:
            st = p["stats"]
            f.write(f"| **{p['name']}** | {p['player_id']} | {st.get('starts', 0)} | {st.get('goals', 0)} | {st.get('yellow', 0)} | {st.get('red', 0)} |\n")
        f.write("\n")

print(f"Saved: {report_out}")

