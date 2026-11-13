"""Build a local attributed UEFA overlay without rewriting the ODbL evidence.

Raw responses and the derived bulk table stay local under SportScore's terms.
Run offline by default; --fetch-missing queries only configured missing pages.
"""
import argparse
import csv
import hashlib
import json
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/validation/sportscore"
ATTRIBUTION = '<a href="https://sportscore.com/" rel="dofollow" title="Sports data by SportScore">Powered by SportScore</a>'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validated_score(match, target, names, observed_at):
    expected_comp = ("UEFA Europa Conference League" if target["competition"] == "UEFA Conference League"
                     else target["competition"])
    if (match.get("home"), match.get("away")) != tuple(names):
        raise ValueError("SportScore team identity mismatch")
    if match.get("competition") != expected_comp or match.get("status") != "finished":
        raise ValueError("SportScore competition/finish status mismatch")
    kickoff = datetime.fromisoformat(match["time"])
    if kickoff.utcoffset() is None or kickoff > datetime.fromisoformat(observed_at):
        raise ValueError("Unverified timezone or future result")
    if kickoff.astimezone(timezone.utc).date().isoformat() != target["date_utc"]:
        raise ValueError("SportScore fixture date mismatch")
    goals = (match.get("home_score"), match.get("away_score"))
    if any(not isinstance(v, (str, int)) or isinstance(v, bool) or not str(v).isdecimal()
           or not 0 <= int(v) <= 20 for v in goals):
        raise ValueError("Invalid or incomplete goal score")
    return tuple(str(v) for v in goals), kickoff.astimezone(timezone.utc).strftime("%H:%M")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-missing", action="store_true")
    args = parser.parse_args()
    source = ROOT / "data/uefa_current.csv"
    source_report = json.loads((ROOT / "data/uefa_current_report.json").read_text(encoding="utf-8"))
    if digest(source) != source_report["output_sha256"]:
        raise ValueError("UEFA base source differs from its audit")
    with source.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    index = {row["source_match_id"]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError("Duplicate UEFA fixture ID")
    configs = json.loads((FOLDER / "targets.json").read_text(encoding="utf-8"))["targets"]
    for row in rows:
        row.update(verification="single_source", score_source="OpenLigaDB" if row["ft_home"] else "",
                   score_licence="ODbL" if row["ft_home"] else "",
                   score_terms_url="https://www.openligadb.de/" if row["ft_home"] else "",
                   corroboration_url="", corroboration_sha256="")
    checks, statuses, dates = [], Counter(), [source_report["as_of_utc_date"]]
    for ident, config in configs.items():
        row = index[ident]
        if config["base_identity"] != {key: row[key] for key in ("competition", "date_utc", "home", "away")}:
            raise ValueError("Configured UEFA fixture identity changed")
        manifest = FOLDER / f"uefa_{ident}.manifest.json"
        if not manifest.exists():
            if not args.fetch_missing:
                raise ValueError(f"Missing source snapshot: {ident}; use --fetch-missing")
            raw = urllib.request.urlopen(urllib.request.Request(config["url"], headers={
                "User-Agent": "FootballResearch/1.0"}), timeout=25).read()
            json.loads(raw)
            sha = hashlib.sha256(raw).hexdigest()
            (FOLDER / f"uefa_{ident}-{sha}.json").write_bytes(raw)
            manifest.write_text(json.dumps({"url": config["url"], "sha256": sha,
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "terms_url": "https://sportscore.com/developers/terms/"}, indent=2), encoding="utf-8")
            time.sleep(1)
        meta = json.loads(manifest.read_text(encoding="utf-8"))
        path = FOLDER / f"uefa_{ident}-{meta['sha256']}.json"
        if digest(path) != meta["sha256"] or meta["url"] != config["url"]:
            raise ValueError("SportScore snapshot/URL differs from its manifest")
        body = json.loads(path.read_bytes())
        if body.get("sport") != "football":
            raise ValueError("Wrong source sport")
        goals, kickoff = validated_score(body["match"], row, config["names"], meta["retrieved_utc"])
        old = (row["ft_home"], row["ft_away"])
        if row["status"] == "finished" and old != goals:
            raise ValueError(f"Unresolved source score conflict: {ident}")
        status = "agreement" if old == goals else "conflict_resolved" if row["status"] == "score_conflict" else "filled"
        reported = []
        if status == "conflict_resolved":
            anomaly = next(x for x in source_report["anomalies"] if str(x["match_id"]) == ident)
            reported = anomaly["reported_finals"]
            if list(map(int, goals)) not in reported:
                raise ValueError("New score agrees with none of the conflicting reports")
        checks.append({"match_id": ident, "status": status, "reported_finals": reported,
                       "accepted_score": goals, "previous_kickoff_utc": row["time_utc"],
                       "source_kickoff_utc": kickoff, "source_url": meta["url"], "source_sha256": meta["sha256"]})
        row.update(ft_home=goals[0], ft_away=goals[1], score_basis="after_90_minutes", status="finished",
                   verification=status, score_source="SportScore", corroboration_url=meta["url"],
                   corroboration_sha256=meta["sha256"], score_licence="SportScore API terms; attributed local research",
                   score_terms_url="https://sportscore.com/developers/terms/")
        statuses[status] += 1
        dates.append(meta["retrieved_utc"][:10])
    output = ROOT / "data/uefa_curated.csv"
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    report = {"as_of_utc_date": max(dates), "base_sha256": digest(source), "output_sha256": digest(output),
              "targets_sha256": digest(FOLDER / "targets.json"), "fixtures": len(rows),
              "finished": sum(r["status"] == "finished" for r in rows), "overlay": dict(statuses),
              "checks": checks, "attribution_html": ATTRIBUTION,
              "licence": "ODbL base + SportScore attributed local personal research; no bulk redistribution",
              "overdue_unscored": sum(r["date_utc"] < max(dates) and r["status"] != "finished" for r in rows),
              "limitations": ["Unqueried base scores remain single-source; upstream independence is not established",
                              "Only league-phase scores; no automatic UEFA score-model activation",
                              "Kickoff differences are recorded, not silently substituted"]}
    (ROOT / "data/uefa_curated_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("fixtures", "finished", "overlay", "overdue_unscored")}))


if __name__ == "__main__":
    main()
