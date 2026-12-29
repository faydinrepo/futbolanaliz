"""Synchronize all 8 leagues' research evaluation and model artifacts with current data.

Checks source CSV SHA-256 and pinned script SHA-256 across:
  1) reports/model_evaluation/{slug}.json
  2) reports/adaptive_score_model/{slug}_model.json
  3) reports/joint_goal_model/{slug}_model.json

When everything is already current (and --force is not passed), exits immediately
with status "unchanged". Otherwise rebuilds all 3 stages in dependency order.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ISTANBUL = ZoneInfo("Europe/Istanbul")

LEAGUE_SOURCES = {
    "Premier League": ("premier_league", "data/matches_curated.csv"),
    "Championship": ("championship", "data/matches_curated.csv"),
    "La Liga": ("la_liga", "data/matches_curated.csv"),
    "Bundesliga": ("bundesliga", "data/matches_curated.csv"),
    "Serie A": ("serie_a", "data/matches_curated.csv"),
    "Ligue 1": ("ligue_1", "data/matches_curated.csv"),
    "Süper Lig": ("tff_superlig", "data/tff_superlig/matches_verified.csv"),
    "Türkiye 1. Lig": ("tff_1lig", "data/tff_1lig/matches_verified.csv"),
}

STAGES = (
    ("model_evaluation", "scripts/evaluate_goal_model.py", "{slug}.json"),
    ("adaptive_score_model", "scripts/train_adaptive_score_model.py", "{slug}_model.json"),
    ("joint_goal_model", "scripts/train_joint_goal_model.py", "{slug}_model.json"),
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stale_artifacts(root: Path = ROOT) -> dict[str, list[str]]:
    """Return mapping of stage folder -> list of stale or missing league names."""
    source_hashes = {rel: _sha256(root / rel) for _, rel in LEAGUE_SOURCES.values()}
    stale: dict[str, list[str]] = {}
    for stage, _, pattern in STAGES:
        missing_or_stale: list[str] = []
        for league, (slug, rel) in LEAGUE_SOURCES.items():
            path = root / "reports" / stage / pattern.format(slug=slug)
            if not path.exists():
                missing_or_stale.append(league)
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                src_ok = data.get("source", {}).get("sha256") == source_hashes[rel]
                code_ok = all(
                    (root / "scripts" / name).exists()
                    and _sha256(root / "scripts" / name) == digest
                    for name, digest in (data.get("code_sha256") or {}).items()
                )
            except (ValueError, KeyError, OSError, TypeError):
                src_ok = code_ok = False
            if not (src_ok and code_ok):
                missing_or_stale.append(league)
        if missing_or_stale:
            stale[stage] = missing_or_stale
    return stale


def refresh_research_models(
    as_of: date | None = None,
    bootstrap: int = 1000,
    plots: bool = True,
    force: bool = False,
    root: Path = ROOT,
) -> dict:
    """Rebuild all 8 leagues' research models only when stale or forced."""
    cutoff = as_of or (datetime.now(ISTANBUL).date() - timedelta(days=1))
    before = stale_artifacts(root)
    if not force and not before:
        return {"status": "unchanged", "as_of": str(cutoff), "rebuilt": [], "stale_before": {}}

    rebuilt: list[str] = []
    for stage, script, _ in STAGES:
        cmd = [
            sys.executable,
            str(root / script),
            "--league", "all",
            "--as-of", str(cutoff),
            "--bootstrap", str(bootstrap),
        ]
        if plots:
            cmd.append("--plots")
        print(f"RUN {' '.join(cmd)}", flush=True)
        proc = subprocess.run(cmd, cwd=root)
        if proc.returncode != 0:
            raise RuntimeError(f"Stage {stage} failed with exit code {proc.returncode}")
        rebuilt.append(stage)

    after = stale_artifacts(root)
    if after:
        raise RuntimeError(f"Research artifacts remain stale after rebuild: {after}")
    return {"status": "updated", "as_of": str(cutoff), "rebuilt": rebuilt, "stale_before": before}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat,
                        default=datetime.now(ISTANBUL).date() - timedelta(days=1),
                        help="Data cutoff date (default: yesterday in Europe/Istanbul so today's matches follow fitted_before)")
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--no-plots", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    summary = refresh_research_models(
        as_of=args.as_of,
        bootstrap=args.bootstrap,
        plots=not args.no_plots,
        force=args.force,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
