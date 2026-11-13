"""Expose historical event-model coverage without implying current xG data."""

import csv
import hashlib
import json

from train_goal_model import ROOT


def event_model_context(league):
    path = ROOT / "data/model/wyscout_event_models.json"
    if not path.exists():
        return {"status": "unavailable", "reason": "No event model artifact"}
    model = json.loads(path.read_text(encoding="utf-8"))
    if league not in model["test_by_league"]:
        return {"status": "unavailable", "reason": "No complete event dataset for this league"}
    features = ROOT / "data/wyscout/event_features.csv"
    if hashlib.sha256(features.read_bytes()).hexdigest() != model["event_features_sha256"]:
        raise ValueError("Event features differ from their tested model")
    with features.open(encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["competition"] == league]
    return {"status": "historical_research_only", "source": "Wyscout open data, CC BY 4.0",
            "attribution": "Pappalardo & Massucco (2019), doi:10.6084/m9.figshare.c.4415000",
            "season": "2017-18", "verified_event_matches": len(rows),
            "latest_event_date": max(r["date"] for r in rows),
            "metrics": ["derived_xg", "shots", "corners"],
            "xg_definition": "Independent distance-angle logistic shot model; not provider xG",
            "heldout_goal_test": model["test_by_league"][league],
            "active_in_current_score_forecast": False,
            "reason": "No matching current-season event feed; historical counts are not current estimates"}
