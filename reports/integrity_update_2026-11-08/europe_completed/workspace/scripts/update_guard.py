"""Reject forecasts across a daily-update publication or generation change."""

import hashlib
from pathlib import Path


def generation_token(root: Path) -> str:
    directory = root / "reports/daily_update"
    if (directory / "publishing.json").exists():
        raise ValueError("A validated data/model bundle is being published; retry shortly")
    path = directory / "generation.json"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "unmanaged"


def verify_generation(root: Path, previous: str) -> None:
    if generation_token(root) != previous:
        raise ValueError("Data/model generation changed during forecast creation; retry")
