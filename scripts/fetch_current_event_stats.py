"""Collect a bounded current-event statistics pilot from the permitted free API.
Partial API responses never imply complete corner/xG coverage.
"""
import argparse,csv,hashlib,json,time,urllib.request
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/"data/validation/free_event_pilot"
def sha(raw): return hashlib.sha256(raw).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-events",type=int,default=5)
    parser.add_argument("--per-league",type=int,help="Select up to this many recent events from each represented league")
    args=parser.parse_args()
    if not 1<=args.max_events<=20: parser.error("Use 1–20 events per pilot run")
    if args.per_league is not None and not 1<=args.per_league<=5: parser.error("Use 1–5 samples per league")
    sources=[ROOT/"data/validation/thesportsdb"/name for name in
             ("rolling_results.json","scores_2026-10-25.json","ligue1_2026-10-26.json")]
    by_id={}
    for source in sources:
        for row in json.loads(source.read_text(encoding="utf-8"))["results"]:
            if row["status"]!="accepted": continue
            previous=by_id.get(row["idEvent"])
            if previous and any(previous[k]!=row[k] for k in ("competition","date","home","away","intHomeScore","intAwayScore")):
                raise ValueError("Conflicting event identity in source snapshots")
            by_id[row["idEvent"]]=row
    candidates=list(by_id.values())
    candidates.sort(key=lambda r:(r["date"],r["idEvent"]),reverse=True)
    selected=[];counts={}
    for row in candidates:
        league=row["competition"]
        if args.per_league and counts.get(league,0)>=args.per_league: continue
        selected.append(row);counts[league]=counts.get(league,0)+1
        if len(selected)>=args.max_events: break
    selected_ids={r["idEvent"] for r in selected}
    # A smaller sampling run must not erase previously acquired observations.
    targets=[r for r in candidates if r["idEvent"] in selected_ids or
             (FOLDER/("stats_"+r["idEvent"]+".manifest.json")).exists()]
    if len({r["idEvent"] for r in targets})!=len(targets): raise ValueError("Duplicate event identity")
    FOLDER.mkdir(parents=True,exist_ok=True)
    output=[];coverage=[]
    for event in targets:
        identity=event["idEvent"]; name="stats_"+identity
        manifest=FOLDER/(name+".manifest.json")
        if manifest.exists():
            meta=json.loads(manifest.read_text(encoding="utf-8"))
            raw=(FOLDER/(name+"-"+meta["sha256"]+".json")).read_bytes()
            if sha(raw)!=meta["sha256"]: raise ValueError("Statistics hash changed")
        else:
            url="https://www.thesportsdb.com/api/v1/json/123/lookupeventstats.php?id="+identity
            raw=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"FootballResearch/1.0"}),timeout=30).read()
            json.loads(raw)
            meta={"url":url,"sha256":sha(raw),"retrieved_utc":datetime.now(timezone.utc).isoformat(),"terms_url":"https://www.thesportsdb.com/docs_terms_of_use.php"}
            (FOLDER/(name+"-"+meta["sha256"]+".json")).write_bytes(raw)
            manifest.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
            time.sleep(5)
        stats=json.loads(raw).get("eventstats") or []
        seen=set();available=set()
        for row in stats:
            if str(row.get("idEvent"))!=identity: raise ValueError("Statistics event ID mismatch")
            if row["strStat"] in seen: raise ValueError("Duplicate statistic label")
            seen.add(row["strStat"])
            if row.get("intHome") not in (None,"") and row.get("intAway") not in (None,""):
                available.add(row["strStat"])
            output.append({"competition":event["competition"],"date":event["date"],"home":event["home"],"away":event["away"],"idEvent":identity,"statistic":row["strStat"],"home_value":row.get("intHome"),"away_value":row.get("intAway"),"source_url":meta["url"],"source_sha256":meta["sha256"]})
        coverage.append({"idEvent":identity,"competition":event["competition"],"date":event["date"],"statistics":sorted(seen),"field_count":len(stats),"possibly_truncated":len(stats)>=5,"xg_available":any("expected" in x.lower() or "xg" in x.lower() for x in available),"corners_available":any("corner" in x.lower() for x in available)})
    fields=["competition","date","home","away","idEvent","statistic","home_value","away_value","source_url","source_sha256"]
    path=FOLDER/"current_statistics.csv"
    with path.open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=fields);writer.writeheader();writer.writerows(output)
    report={"source":"TheSportsDB free v1 API","terms_url":"https://www.thesportsdb.com/docs_terms_of_use.php","documentation":"https://api.thesportsdb.com/documentation","event_sources_sha256":{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sources},"output_sha256":sha(path.read_bytes()),"events":len(targets),"statistic_rows":len(output),"coverage":coverage,"active_in_score_model":False,"xg_method":"Provider expected_goals field; calculation method and upstream origin unknown; not assumed comparable to StatsBomb/Wyscout", "limitation":"Free event statistics endpoint documents a five-field limit. Missing values are unknown; partial fields do not constitute a full match feed."}
    (FOLDER/"quality_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"events":len(targets),"statistic_rows":len(output),"xg_events":sum(r["xg_available"] for r in coverage),"corner_events":sum(r["corners_available"] for r in coverage)}))
if __name__=="__main__": main()
