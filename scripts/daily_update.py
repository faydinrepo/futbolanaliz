"""Update eight leagues, publish validated bundles, then settle prematch forecasts.

Run manually after a match day, or daily through log_iddaa_odds.py --update. Network is used for overdue missing
results and for the official dates and kickoff times of the coming TFF rounds.
Production goals/context models are maintained; optional research experiments
are reported separately and are not automatically activated or retrained here.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from evaluate_prematch_forecasts import AuditedResults, ISTANBUL, ROOT, TFF, EUROPE, evaluate, write_report as write_settlement

GROUPS = ("europe", "tff_superlig", "tff_1lig")
UPCOMING_DAYS = 7


def now() -> str:
    return datetime.now(ISTANBUL).isoformat()


def digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_json(path: Path, value: dict) -> None:
    atomic_bytes(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def source_path(root: Path, group: str) -> Path:
    return root / ("data/matches_curated.csv" if group == "europe" else f"data/{group}/matches_verified.csv")


def leagues(group: str) -> tuple[str, ...]:
    return EUROPE if group == "europe" else tuple(name for name, slug in TFF.items() if slug == group)


def missing_results(root: Path, group: str, through: date) -> list[dict]:
    return [row for row in rows(source_path(root, group)) if row["competition"] in leagues(group)
            and row["season"] == "2026-27" and row["date"] <= str(through)
            and (not row["ft_home"] or not row["ft_away"]) and row.get("quality_flag") != "postponed"]


def bounded(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise ValueError("Path escaped the update workspace")
    return path


def seed_workspace(root: Path, stage: Path, group: str) -> dict[str, str]:
    """Copy only dependencies; match-event HTML and large unrelated data stay out."""
    paths = set((root / "scripts").glob("*.py"))
    paths.update(path for path in (root / "data").glob("*") if path.is_file())
    paths.update(path for path in (root / "data/model").glob("*") if path.is_file())
    if group == "europe":
        for folder in ("data/validation/openligadb", "data/validation/thesportsdb"):
            paths.update(path for path in (root / folder).rglob("*") if path.is_file())
        paths.update(path for path in (root / "data/validation").glob("*") if path.is_file())
    elif group in GROUPS:
        paths.update(path for path in (root / "data" / group).glob("*") if path.is_file())
        paths.update((root / "data" / group / "raw").glob("*/week*.html"))
        status = read_json(root / "data" / group / "status_report.json")
        if status:
            paths.add(root / "data" / group / "raw/detail" / f"{status['match_id']}.html")
        for folder in ("data/tff_cup", "data/uefa_history", "data/national_workload"):
            paths.update(path for path in (root / folder).glob("*") if path.is_file())
    baseline = {}
    for path in sorted(paths):
        relative = path.relative_to(root).as_posix()
        destination = bounded(stage, relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        baseline[relative] = digest(path)
    return baseline


def owned(group: str, relative: str) -> bool:
    if group == "europe":
        return relative in ("data/matches_curated.csv", "data/validation/openligadb/enrichment_report.json",
                            "data/validation/openligadb/score_crosscheck.csv") or relative.startswith("data/validation/thesportsdb/") or relative.startswith("data/model/") and Path(relative).name in {
                            "goal_model.json", "metrics.json", "backtest_predictions.csv", "bivariate_negative_binomial_experiment.json",
                            *(name.lower().replace(" ", "_") + "_schedule.json" for name in EUROPE)}
    if group in TFF.values():
        return relative.startswith(f"data/{group}/") or relative.startswith(f"data/model/{group}_") and "/" not in relative[len("data/model/"):]
    return group == "markets" and relative == "data/model/market_backtest.json"


def recover_transaction(root: Path, job: Path) -> None:
    journal_path = job / "transaction.json"
    journal = read_json(journal_path)
    if not journal:
        return
    if journal["status"] in ("committed", "rolled_back"):
        marker = root / "reports/daily_update/publishing.json"
        if marker.exists() and read_json(marker).get("job") == str(job.resolve()):
            marker.unlink()
        return
    # Refuse to overwrite changes made outside this transaction.
    for entry in journal["files"]:
        current = digest(bounded(root, entry["path"]))
        if current not in (entry["old_sha256"], entry["new_sha256"]):
            raise ValueError(f"Concurrent edit prevents recovery: {entry['path']}")
        if entry["old_sha256"] is not None and digest(bounded(job / "backup", entry["path"])) != entry["old_sha256"]:
            raise ValueError(f"Backup hash prevents recovery: {entry['path']}")
    for entry in reversed(journal["files"]):
        target = bounded(root, entry["path"])
        if entry["old_sha256"] is None:
            if target.exists():
                target.unlink()
        else:
            atomic_bytes(target, bounded(job / "backup", entry["path"]).read_bytes())
    journal["status"] = "rolled_back"
    write_json(journal_path, journal)
    marker = root / "reports/daily_update/publishing.json"
    if marker.exists() and read_json(marker).get("job") == str(job.resolve()):
        marker.unlink()


def publish(root: Path, stage: Path, job: Path, group: str, baseline: dict[str, str]) -> int:
    for relative, original_hash in baseline.items():
        if digest(bounded(root, relative)) != original_hash:
            raise ValueError(f"Input changed during update: {relative}")
    changes = []
    for path in sorted((stage / "data").rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(stage).as_posix()
        if not owned(group, relative):
            continue
        target = bounded(root, relative)
        old, new = digest(target), digest(path)
        if old == new:
            continue
        if relative not in baseline and target.exists():
            raise ValueError(f"New output collides with an existing unseeded file: {relative}")
        if target.exists():
            backup = bounded(job / "backup", relative)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        changes.append({"path": relative, "old_sha256": old, "new_sha256": new})
    if not changes:
        return 0
    journal_path = job / "transaction.json"
    journal = {"status": "prepared", "group": group, "files": changes}
    write_json(journal_path, journal)
    marker = root / "reports/daily_update/publishing.json"
    if marker.exists():
        raise ValueError("Another unfinished publication must be recovered first")
    write_json(marker, {"job": str(job.resolve()), "group": group, "started_at": now()})
    try:
        journal["status"] = "publishing"
        write_json(journal_path, journal)
        for entry in changes:
            atomic_bytes(bounded(root, entry["path"]), bounded(stage, entry["path"]).read_bytes())
        for entry in changes:
            if digest(bounded(root, entry["path"])) != entry["new_sha256"]:
                raise ValueError("Published bundle failed its hash check")
        write_json(root / "reports/daily_update/generation.json", {"id": uuid.uuid4().hex, "group": group, "published_at": now()})
        journal["status"] = "committed"
        write_json(journal_path, journal)
        marker.unlink()
    except BaseException:
        recover_transaction(root, job)
        raise
    return len(changes)


def execute(stage: Path, arguments: list[str], log: Path) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    print("RUN " + " ".join(arguments), flush=True)
    with log.open("w", encoding="utf-8") as file:
        result = subprocess.run([sys.executable, *arguments], cwd=stage, stdout=file, stderr=subprocess.STDOUT)
    if result.returncode:
        tail = log.read_text(encoding="utf-8", errors="replace")[-1800:]
        raise RuntimeError(f"Command failed ({result.returncode}); log {log}: {tail}")


def component_specs(group: str) -> list[dict]:
    source = "data/matches_curated.csv" if group == "europe" else f"data/{group}/matches_verified.csv"
    if group == "europe":
        specifications = [{"name": "goals", "command": ["scripts/train_goal_model.py"], "inputs": [source, "data/validation/openligadb/enrichment_report.json"],
            "code": ["train_goal_model.py"], "outputs": ["data/model/goal_model.json", "data/model/metrics.json", "data/model/backtest_predictions.csv"]}]
        model = "data/model/goal_model.json"
    else:
        competition = "superlig" if group == "tff_superlig" else "1lig"
        specifications = [{"name": "goals", "command": [f"scripts/train_{group}.py"],
            "inputs": [source, f"data/{group}/quality_report.json"], "code": ["train_goal_model.py", "train_tff_1lig.py", "train_tff_superlig.py"],
            "outputs": [f"data/model/{group}_model.json", f"data/model/{group}_metrics.json", f"data/model/{group}_backtest.csv"]}]
        model = f"data/model/{group}_model.json"
    for league in leagues(group):
        slug = TFF.get(league, league.lower().replace(" ", "_"))
        specifications.append({"name": "schedule_" + slug, "command": ["scripts/train_schedule_context.py", "--league", league],
            "inputs": [source, model], "code": ["train_schedule_context.py", "train_goal_model.py", "train_match_context.py"],
            "outputs": [f"data/model/{slug}_schedule.json"]})
    if group != "europe":
        league = leagues(group)[0]
        auxiliary = [source, model]
        lineup_inputs = [f"data/{group}/{kind}_{season}{suffix}" for season in ("2025-26", "2026-27")
                        for kind, suffix in (("lineups", ".csv"), ("lineups", "_report.json"), ("events", "_players.csv"))]
        for name, script, args, inputs, code in (
            ("context", "train_match_context.py", ["--competition", competition], auxiliary, ["train_match_context.py", "train_goal_model.py"]),
            ("multi_comp_schedule", "train_multi_comp_schedule_context.py", ["--league", league], auxiliary + ["data/tff_cup", "data/uefa_history"], ["train_multi_comp_schedule_context.py", "train_schedule_context.py", "train_goal_model.py"]),
            ("lineup_impact", "train_lineup_impact.py", ["--competition", competition], auxiliary + lineup_inputs, ["train_lineup_impact.py", "train_goal_model.py"]),
            ("player_context", "train_player_context.py", ["--competition", competition], auxiliary + lineup_inputs, ["train_player_context.py", "train_lineup_impact.py", "train_goal_model.py"]),
            ("national_workload", "train_national_workload.py", ["--competition", competition], auxiliary + lineup_inputs + ["data/national_workload"], ["train_national_workload.py", "national_workload.py", "train_lineup_impact.py", "train_goal_model.py"]),
        ):
            specifications.append({"name": name, "command": ["scripts/" + script, *args], "inputs": inputs,
                "code": code, "outputs": [f"data/model/{group}_{name}.json"]})
    else:
        specifications.append({"name": "bivariate", "command": ["scripts/test_bivariate_negative_binomial.py"],
            "inputs": [source, model], "code": ["test_bivariate_negative_binomial.py", "train_goal_model.py"],
            "outputs": ["data/model/bivariate_negative_binomial_experiment.json"]})
    return specifications


def fingerprint(stage: Path, spec: dict) -> str:
    values = {}
    for name in [*spec["inputs"], *("scripts/" + name for name in spec["code"])]:
        path = bounded(stage, name)
        if path.is_dir():
            # Only the direct CSV/JSON sources are used by these experiments.
            for child in sorted(path.glob("*")):
                if child.is_file():
                    values[child.relative_to(stage).as_posix()] = digest(child)
        else:
            if not path.exists():
                raise ValueError(f"Missing component input: {name}")
            values[name] = digest(path)
    return hashlib.sha256(json.dumps({"command": spec["command"], "inputs": values}, sort_keys=True).encode()).hexdigest()


def current_stamp(stage: Path, spec: dict, stamp: dict | None) -> bool:
    return bool(stamp and stamp.get("fingerprint") == fingerprint(stage, spec)
                and all(digest(bounded(stage, name)) == stamp.get("outputs", {}).get(name) and digest(bounded(stage, name)) is not None for name in spec["outputs"]))


def refresh_europe(stage: Path, through: date, offline: bool, job: Path, state: dict) -> dict:
    from fetch_thesportsdb_scores import ACCEPTED, fetch, fetch_moved
    missing = missing_results(stage, "europe", through)
    result = {"checked": len(missing), "new_results": 0, "moved_dates": 0, "errors": [], "offline": offline}
    path = stage / "data/validation/thesportsdb/rolling_results.json"
    snapshot = read_json(path, {"source": "TheSportsDB free v1 API", "terms_url": "https://www.thesportsdb.com/docs_terms_of_use.php", "results": []})
    identity = lambda row: tuple(row[field] for field in ("competition", "season", "date", "home", "away"))
    index = {identity(item): item for item in snapshot["results"]}
    if len(index) != len(snapshot["results"]):
        raise ValueError("Duplicate rolling result identities")
    ready = False
    for row in missing:
        if index.get(identity(row), {}).get("status") in ACCEPTED:
            ready = True
            continue
        if offline:
            continue
        try:
            answer = fetch(row)
            if answer["status"] == "no_event":
                time.sleep(5)
                answer = fetch_moved(row, through)
            index[identity(row)] = answer
            result["new_results"] += answer["status"] in ACCEPTED
            result["moved_dates"] += answer["status"] == "accepted_moved"
            ready |= answer["status"] in ACCEPTED
            snapshot["results"] = list(index.values())
            write_json(path, snapshot)
        except Exception as error:
            result["errors"].append({"league": row["competition"], "fixture": identity(row), "error": str(error)})
        time.sleep(5)
    if ready or (stage / "data/validation/official_results.json").exists():
        execute(stage, ["scripts/enrich_openligadb.py"], job / "logs/enrich.log")
    return result


def upcoming_rounds(root: Path, group: str, through: date) -> list[int]:
    """TFF rounds with a match in the coming week; during a break, the next round alone."""
    waiting = sorted((row["date"], int(row["round"])) for row in rows(source_path(root, group))
                     if row["season"] == "2026-27" and row["date"] > str(through)
                     and not row["ft_home"] and row.get("quality_flag") != "postponed")
    horizon = str(through + timedelta(days=UPCOMING_DAYS))
    return sorted({number for day, number in waiting if day <= horizon} or {number for _, number in waiting[:1]})


def postponed_rounds(root: Path, group: str) -> list[int]:
    """TFF rounds in the current season that still carry an unresolved postponement."""
    return sorted({int(row["round"]) for row in rows(source_path(root, group))
                   if row["season"] == "2026-27" and row.get("quality_flag") == "postponed"})


def check_tff_schedule(root: Path, group: str, through: date) -> dict:
    """Compare official dates, kickoff times and scores of coming and postponed rounds.

    TFF announces kickoff times shortly before a round, and a forecast needs them.
    Checking unresolved postponed rounds also detects rescheduled matches once played.
    Reading the page first keeps unchanged days free of a rebuild. A failed check is
    reported but never holds back finished results.
    """
    from fetch_tff_1lig import SEASONS, SUPER_SEASONS, fetch, parse_week
    page = (SUPER_SEASONS if group == "tff_superlig" else SEASONS)["2026-27"][0]
    schedule = lambda items: {row["tff_match_id"]: tuple(row[field] for field in ("date", "time", "home_id", "away_id", "ft_home", "ft_away")) for row in items}
    table = [row for row in rows(source_path(root, group)) if row["season"] == "2026-27"]
    rounds_to_inspect = sorted(set(upcoming_rounds(root, group, through)) | set(postponed_rounds(root, group)))
    result = {"rounds": rounds_to_inspect, "changed": [], "errors": []}
    for number, week in enumerate(result["rounds"]):
        if number:
            time.sleep(1.05)
        url = f"https://www.tff.org/Default.aspx?pageID={page}&hafta={week}"
        try:
            official = schedule(parse_week(fetch(url), "2026-27", week, url, leagues(group)[0]))
        except Exception as error:
            result["errors"].append({"round": week, "error": str(error)})
            continue
        if official != schedule(row for row in table if int(row["round"]) == week):
            result["changed"].append(week)
    return result


def refresh_tff(stage: Path, group: str, through: date, offline: bool, job: Path, changed: tuple | list = ()) -> dict:
    rounds = sorted({int(row["round"]) for row in missing_results(stage, group, through)} | set(changed))
    result = {"rounds_to_check": rounds, "offline": offline}
    if rounds and not offline:
        competition = "superlig" if group == "tff_superlig" else "1lig"
        for week in rounds:
            execute(stage, ["scripts/fetch_tff_1lig.py", "--competition", competition, "--season", "2026-27", "--refresh-round", str(week)], job / f"logs/fetch_round_{week}.log")
        execute(stage, ["scripts/audit_tff_superlig.py" if group == "tff_superlig" else "scripts/audit_tff_1lig.py"], job / "logs/audit.log")
    return result


def verify_bundle(root: Path, group: str) -> dict:
    source_hash = digest(source_path(root, group))
    table = rows(source_path(root, group))
    audited = AuditedResults(root)
    for league in leagues(group):
        audited.load(league)
    prefix = "" if group == "europe" else group + "_"
    model_path = root / "data/model" / ("goal_model.json" if group == "europe" else f"{group}_model.json")
    artifact = read_json(model_path)
    report = read_json(root / "data/model" / ("metrics.json" if group == "europe" else f"{group}_metrics.json"))
    if artifact["data_sha256"] != source_hash or artifact["model"] != report["model"]:
        raise ValueError("Goal model, data and metrics do not describe the same bundle")
    selected = report["selected_on_validation"]
    if any(selected[key] != artifact[key] for key in ("prior_goals", "half_life_days", "temperature")):
        raise ValueError("Goal model and validation parameters differ")
    backtest = rows(root / "data/model" / ("backtest_predictions.csv" if group == "europe" else f"{group}_backtest.csv"))
    for league in leagues(group):
        expected = [row for row in table if row["competition"] == league and row["prediction_eligible"] == "1"]
        state = artifact["leagues"][league] if group == "europe" else artifact["state"]
        if state["last_date"] != max(row["date"] for row in expected):
            raise ValueError("Goal model does not reach the latest eligible result")
        for season in ("2024-25", "2025-26"):
            key = lambda row: (row["date"], row["home_id"] if group != "europe" else row["home"], row["away_id"] if group != "europe" else row["away"], row["ft_home"], row["ft_away"])
            actual = [(row["date"], row["home"], row["away"], row["goals_home"], row["goals_away"]) for row in backtest if row["competition"] == league and row["season"] == season]
            if sorted(map(key, (row for row in expected if row["season"] == season))) != sorted(actual):
                raise ValueError("Backtest fixtures differ from the eligible source")
        schedule_slug = TFF.get(league, league.lower().replace(" ", "_"))
        if read_json(root / f"data/model/{schedule_slug}_schedule.json")["source_data_sha256"] != source_hash:
            raise ValueError("Schedule context is stale")
    if group != "europe":
        for name in ("context", "multi_comp_schedule", "lineup_impact", "player_context", "national_workload"):
            item = read_json(root / f"data/model/{group}_{name}.json")
            if item.get("score_data_sha256", item.get("source_data_sha256")) != source_hash:
                raise ValueError(f"Stale dependent context: {name}")
    return {"source_sha256": source_hash, "model_sha256": digest(model_path)}


def component_update(stage: Path, spec: dict, stamps: dict, job: Path, job_state: dict, force: bool) -> bool:
    stamp = job_state["components"].get(spec["name"], stamps.get(spec["name"]))
    if not force and current_stamp(stage, spec, stamp):
        job_state["components"][spec["name"]] = stamp
        return False
    execute(stage, spec["command"], job / f"logs/{spec['name']}.log")
    # Refreshing descriptive experiments must never promote a new numeric effect.
    for relative in spec["outputs"]:
        path = bounded(stage, relative)
        if not path.exists():
            raise ValueError(f"Expected builder output missing: {relative}")
        if path.suffix == ".json" and "active_in_score_forecast" in (value := read_json(path)):
            original = read_json(job / "originals" / relative, {})
            if value["active_in_score_forecast"] and not original.get("active_in_score_forecast"):
                value["active_in_score_forecast"] = False
                value["activation_withheld_by_daily_update"] = True
                write_json(path, value)
    job_state["components"][spec["name"]] = {"fingerprint": fingerprint(stage, spec),
        "outputs": {name: digest(bounded(stage, name)) for name in spec["outputs"]}}
    write_json(job / "job.json", job_state)
    return True


def update_group(root: Path, group: str, through: date, offline: bool, force: bool, job: Path, previous: dict) -> dict:
    recover_transaction(root, job)
    stage = job / "workspace"
    state = read_json(job / "job.json")
    if state and (state["through"] != str(through) or state["offline"] != offline):
        raise ValueError("Resume requires the original cutoff and offline mode")
    journal = read_json(job / "transaction.json")
    if journal and journal["status"] == "committed":
        if any(digest(bounded(root, item["path"])) != item["new_sha256"] for item in journal["files"]):
            raise ValueError("A newer or external version replaced this committed run")
        return {"status": "updated", "components": state["components"], "rebuilt": state["rebuilt"],
                "published_files": len(journal["files"]), "refresh": state["refresh"], **verify_bundle(root, group)}
    if not state:
        # Fast path: no network work and every managed production component agrees.
        needed = missing_results(root, group, through)
        upcoming = check_tff_schedule(root, group, through) if group != "europe" and not offline else None
        specs = component_specs(group)
        if not force and not needed and not (upcoming and upcoming["changed"]) and all(current_stamp(root, spec, previous.get("components", {}).get(spec["name"])) for spec in specs):
            return {"status": "unchanged", "components": previous["components"], "rebuilt": [], "published_files": 0,
                    "refresh": {"checked": 0, "offline": offline, "upcoming": upcoming}, **verify_bundle(root, group)}
        baseline = seed_workspace(root, stage, group)
        for spec in specs:
            for relative in spec["outputs"]:
                if (root / relative).exists():
                    path = job / "originals" / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(root / relative, path)
        state = {"through": str(through), "offline": offline, "baseline": baseline, "upcoming": upcoming,
                 "components": {}, "refresh_complete": False, "rebuilt": []}
        write_json(job / "job.json", state)
    if not state["refresh_complete"]:
        if group == "europe":
            state["refresh"] = refresh_europe(stage, through, offline, job, state)
        else:
            upcoming = state.get("upcoming")
            state["refresh"] = {**refresh_tff(stage, group, through, offline, job, (upcoming or {}).get("changed", ())), "upcoming": upcoming}
        state["refresh_complete"] = True
        write_json(job / "job.json", state)
    for spec in component_specs(group):
        if component_update(stage, spec, previous.get("components", {}), job, state, force):
            state["rebuilt"].append(spec["name"])
            write_json(job / "job.json", state)
    verified = verify_bundle(stage, group)
    published = publish(root, stage, job, group, state["baseline"])
    return {"status": "updated" if published else "unchanged", "components": state["components"],
            "rebuilt": state["rebuilt"], "published_files": published, "refresh": state["refresh"], **verified}


def league_status(root: Path, group: str, result: dict, through: date) -> list[dict]:
    if result["status"] == "failed":
        return [{"league": league, "status": "failed", "error": result["error"]} for league in leagues(group)]
    table = rows(source_path(root, group))
    missing = missing_results(root, group, through)
    output = []
    for league in leagues(group):
        selected = [row for row in table if row["competition"] == league and row["season"] == "2026-27"]
        pending = sum(row["competition"] == league for row in missing)
        completed = [row["date"] for row in selected if row["prediction_eligible"] == "1"]
        research = []
        for folder in ("reports/adaptive_score_model", "reports/joint_goal_model"):
            slug = TFF.get(league, league.lower().replace(" ", "_"))
            try:
                item = read_json(root / folder / f"{slug}_model.json")
                stale = bool(item and item["source"]["sha256"] != result["source_sha256"])
            except (ValueError, KeyError):
                stale = True
            if stale:
                research.append(folder)
        output.append({"league": league, "status": "incomplete" if pending else result["status"],
            "overdue_missing_results": pending, "postponed": sum(row.get("quality_flag") == "postponed" for row in selected),
            "latest_result": max(completed) if completed else None,
            "production_model_matches_source": True, "production_model_ready": pending == 0,
            "research_models_requiring_separate_rebuild": research})
    return output


def update_markets(root: Path, run_dir: Path, previous: dict) -> dict:
    stage, job = run_dir / "markets/workspace", run_dir / "markets"
    recover_transaction(root, job)
    spec = {"name": "markets", "command": ["scripts/backtest_markets.py"],
        "inputs": ["data/model/goal_model.json", "data/model/backtest_predictions.csv",
                   "data/model/tff_superlig_model.json", "data/model/tff_superlig_backtest.csv",
                   "data/model/tff_1lig_model.json", "data/model/tff_1lig_backtest.csv"],
        "code": ["backtest_markets.py", "market_odds.py", "train_goal_model.py"],
        "outputs": ["data/model/market_backtest.json"]}
    if current_stamp(root, spec, previous):
        return {"status": "unchanged", "stamp": previous}
    inputs = [*spec["inputs"], *("scripts/" + name for name in spec["code"]), *spec["outputs"]]
    baseline = {}
    for relative in inputs:
        source = bounded(root, relative)
        if source.exists():
            target = bounded(stage, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            baseline[relative] = digest(source)
    execute(stage, spec["command"], job / "logs/markets.log")
    result = read_json(stage / spec["outputs"][0])
    for item in result["sources"]:
        if digest(stage / item["model_file"]) != item["model_sha256"] or digest(stage / item["backtest_file"]) != item["backtest_sha256"]:
            raise ValueError("Market backtest inputs differ")
    stamp = {"fingerprint": fingerprint(stage, spec), "outputs": {name: digest(stage / name) for name in spec["outputs"]}}
    publish(root, stage, job, "markets", baseline)
    return {"status": "updated", "stamp": stamp}


def write_status(report: dict, folder: Path) -> None:
    write_json(folder / "report.json", report)
    lines = ["# Sekiz lig günlük işletim raporu", "", f"Çalışma: `{report['run_id']}`", f"Zaman: {report['finished_at']}",
        f"Eksik sonuç kontrol tarihi: {report['through']}", f"Çevrimdışı: {report['offline']}", "",
        "| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |", "|---|---|---|---:|---:|"]
    for item in report["leagues"]:
        lines.append(f"| {item['league']} | {item['status']} | {item.get('latest_result', '—')} | {item.get('overdue_missing_results', '—')} | {item.get('postponed', '—')} |")
    lines += ["", "## İşlem ayrıntıları", ""]
    for group, item in report["groups"].items():
        lines.append(f"- {group}: {item['status']}; yeniden eğitilen: {', '.join(item.get('rebuilt', [])) or 'yok'}; yayımlanan dosya: {item.get('published_files', 0)}")
        if item.get("error"):
            lines.append("  Hata: " + item["error"].replace("\n", " "))
        upcoming = item.get("refresh", {}).get("upcoming")
        if upcoming:
            listed = lambda values: ", ".join(map(str, values)) or "yok"
            lines.append(f"  Sıradaki hafta denetimi: {listed(upcoming['rounds'])}; tarihi/saati değişen: {listed(upcoming['changed'])}; "
                         f"okunamayan: {listed(error['round'] for error in upcoming['errors'])}")
    lines += ["", f"Pazar raporu: {report['markets']['status']}", f"Tahmin arşivi değerlendirmesi: {report['settlement']['status']}", "",
        "Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. "
        "Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.",
        "Avrupa liglerinde listedeki gününde bulunamayan maç tarihsiz de aranır; lig, sezon ve iki takım aynıysa en fazla 3 gün kaymış bitmiş maçın sonucu ve gerçek tarihi alınır.",
        "Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.",
        "Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.", "",
        "```powershell", "python scripts/daily_update.py", "python scripts/daily_update.py --offline", "```", ""]
    atomic_bytes(folder / "report.md", "\n".join(lines).encode("utf-8"))


def process_alive(pid: int) -> bool:
    if type(pid) is not int or pid <= 0:
        raise ValueError("Invalid update-lock process ID")
    if os.name == "nt":
        # Do not use os.kill on Windows: only query a process handle.
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.GetExitCodeProcess.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() not in (87, 1168)
        try:
            code = wintypes.DWORD()
            return not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=date.fromisoformat)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--force-models", action="store_true")
    parser.add_argument("--with-research", action="store_true",
                        help="Also rebuild stale research evaluation/model artifacts")
    parser.add_argument("--resume", help="Run ID from a previous report; preserve its cutoff and offline mode")
    args = parser.parse_args()
    folder = ROOT / "reports/daily_update"
    folder.mkdir(parents=True, exist_ok=True)
    if args.resume and (Path(args.resume).name != args.resume or not all(c in "0123456789abcdef" for c in args.resume) or len(args.resume) != 32):
        parser.error("--resume must be a 32-character run ID")
    run_id = args.resume or uuid.uuid4().hex
    run_dir = folder / "runs" / run_id
    if args.resume and not (run_dir / "run.json").exists():
        parser.error("Unknown run ID")
    original = read_json(run_dir / "run.json")
    through = args.through or (date.fromisoformat(original["through"]) if original else datetime.now(ISTANBUL).date() - timedelta(days=1))
    offline = args.offline or bool(original and original["offline"])
    if original and (str(through) != original["through"] or offline != original["offline"]):
        parser.error("Resume must preserve the original date and offline mode")
    if through >= datetime.now(ISTANBUL).date():
        parser.error("Only earlier match dates may be queried")
    lock = folder / "update.lock"
    if lock.exists():
        owner = read_json(lock)
        if not process_alive(owner["pid"]):
            if not args.resume or owner["run_id"] != run_id:
                parser.error(f"Interrupted run must be resumed first: {owner['run_id']}")
            lock.unlink()
        else:
            parser.error(f"Another update process owns the lock: {owner['run_id']}")
    # Save resumable metadata before claiming the lock, including on a first run.
    write_json(run_dir / "run.json", {"through": str(through), "offline": offline, "run_id": run_id})
    with lock.open("x", encoding="utf-8") as file:
        json.dump({"pid": os.getpid(), "run_id": run_id}, file)
    report = {"run_id": run_id, "started_at": now(), "through": str(through), "offline": offline, "groups": {}, "leagues": []}
    try:
        managed = read_json(folder / "state.json", {"groups": {}})
        marker = read_json(folder / "publishing.json")
        if marker:
            interrupted_job = Path(marker["job"]).resolve()
            if not interrupted_job.is_relative_to(run_dir.resolve()):
                raise ValueError("A different interrupted run needs recovery")
            recover_transaction(ROOT, interrupted_job)
        for group in GROUPS:
            print(f"GROUP {group}", flush=True)
            try:
                result = update_group(ROOT, group, through, offline, args.force_models, run_dir / group, managed["groups"].get(group, {}))
                managed["groups"][group] = result
                write_json(folder / "state.json", managed)
            except Exception as error:
                result = {"status": "failed", "error": str(error)}
            report["groups"][group] = result
            report["leagues"].extend(league_status(ROOT, group, result, through))
        try:
            report["markets"] = update_markets(ROOT, run_dir, managed.get("markets"))
            managed["markets"] = report["markets"]["stamp"]
            write_json(folder / "state.json", managed)
        except Exception as error:
            report["markets"] = {"status": "failed", "error": str(error)}
        if args.with_research:
            try:
                from refresh_research_models import refresh_research_models
                report["research_models"] = refresh_research_models(as_of=through, root=ROOT)
            except Exception as error:
                report["research_models"] = {"status": "failed", "error": str(error)}
        if not offline and ROOT.resolve() == Path(__file__).resolve().parents[1] and all(
            (ROOT / rel).exists() for rel in ("data/matches_curated.csv", "data/tff_superlig/matches_verified.csv", "data/tff_1lig/matches_verified.csv")
        ):
            try:
                from batch_prematch_archive import batch_archive, write_reports as write_archive_reports
                today_ist = datetime.now(ISTANBUL).date()
                arch = batch_archive(today_ist, today_ist + timedelta(days=3),
                                     include_research=True, archive_dir=ROOT / "data/prematch_forecasts", root=ROOT)
                write_archive_reports(arch, ROOT / "reports/prematch_evaluation")
                report["prematch_archive"] = {
                    "status": "completed",
                    "scanned": arch["total_fixtures_scanned"],
                    "archived": {k: arch[f"archived_{k}"] for k in ("baseline", "adaptive", "joint", "ensemble")},
                    "already_archived": arch["already_archived_count"],
                    "skipped": arch["skipped_fixtures_count"],
                }
            except Exception as error:
                report["prematch_archive"] = {"status": "failed", "error": str(error)}
        try:
            settlement = evaluate(ROOT / "data/prematch_forecasts", datetime.now(ISTANBUL))
            write_settlement(settlement, ROOT / "reports/prematch_evaluation")
            report["settlement"] = {"status": "failed" if settlement["summary"]["counts"]["data_error"] else "completed", **settlement["summary"]}
        except Exception as error:
            report["settlement"] = {"status": "failed", "error": str(error)}
        try:
            from evaluate_corner_model import run_evaluation as run_corner_evaluation
            run_corner_evaluation(ROOT / "reports/corner_model")
            report["corner_calibration"] = {"status": "completed", "output": str(ROOT / "reports/corner_model")}
        except Exception as error:
            report["corner_calibration"] = {"status": "failed", "error": str(error)}
        try:
            from dashboard import generate_dashboard
            generate_dashboard(ROOT, ROOT / "data/prematch_forecasts", ROOT / "reports/dashboard")
            report["dashboard"] = {"status": "completed", "output": str(ROOT / "reports/dashboard")}
        except Exception as error:
            report["dashboard"] = {"status": "failed", "error": str(error)}
        report["finished_at"] = now()
        write_status(report, run_dir)
        write_status(report, folder)
        print(json.dumps({"run_id": run_id, "leagues": report["leagues"], "settlement": report["settlement"]}, ensure_ascii=True))
    finally:
        if lock.exists() and read_json(lock).get("run_id") == run_id:
            lock.unlink()
    if any(item["status"] in ("failed", "incomplete") for item in report["leagues"]) or report["markets"]["status"] == "failed" or report["settlement"]["status"] == "failed":
        sys.exit(2)


if __name__ == "__main__":
    main()
