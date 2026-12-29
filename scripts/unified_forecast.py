"""Unified pre-match forecasting CLI and prospective archiver (Phase 3).

Unifies the production baseline model, research models (adaptive score mixture
and regularized joint attack/defense Poisson), descriptive corner expectations,
and yellow-card models into a single pipeline. Enforces fixture validity,
freshness, and strict pre-match kickoff checks.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from adaptive_score_model import AdaptiveScoreMixture, RHO_GRID
from corner_stats import calculate_corner_expectation
from evaluate_goal_model import ROOT, SLUGS
from evaluate_prematch_forecasts import fixture_identity, validate_forecast
from joint_goal_model import JointGoalModel
from predict_goal import restore_state
from train_goal_model import temperature_scale
from update_guard import generation_token, verify_generation

ISTANBUL = ZoneInfo("Europe/Istanbul")


def validate_prematch_kickoff(fixture: dict, generated: datetime, kickoff: datetime | None) -> None:
    if fixture.get("quality_flag") in ("postponed", "cancelled", "abandoned"):
        raise ValueError("Fixture is marked as postponed or cancelled")
    ft_h = fixture.get("ft_home")
    ft_a = fixture.get("ft_away")
    if ft_h is not None and str(ft_h).strip() != "":
        raise ValueError("Completed matches cannot be archived as prospective forecasts")
    if ft_a is not None and str(ft_a).strip() != "":
        raise ValueError("Completed matches cannot be archived as prospective forecasts")
    if kickoff is not None:
        if kickoff.tzinfo is None or kickoff <= generated:
            raise ValueError("Kickoff must be verified and strictly in the future")
        if kickoff.astimezone(ISTANBUL).date() != date.fromisoformat(fixture["date"]):
            raise ValueError("Kickoff contradicts fixture date")
    elif date.fromisoformat(fixture["date"]) <= generated.date():
        raise ValueError("Same-day forecasts require a verified future kickoff")


def run_baseline(league: str, home: str, away: str, match_date: date,
                 team_news: Path | None = None) -> dict:
    """Run baseline forecast with complete integrity and freshness checks."""
    cmd = [
        sys.executable, str(ROOT / "scripts/predict_goal.py"),
        "--league", league, "--home", home, "--away", away,
        "--date", str(match_date), "--mode", "comprehensive", "--format", "json",
        "--include-distribution"
    ]
    if team_news is not None:
        cmd.extend(["--team-news", str(team_news)])
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise ValueError(f"Baseline forecast rejected fixture: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def run_adaptive(league: str, home: str, away: str, match_date: date, baseline: dict) -> dict | None:
    """Compute adaptive score mixture if the research artifact exists for the league."""
    slug = SLUGS.get(league)
    if not slug:
        return None
    model_path = ROOT / "reports/adaptive_score_model" / f"{slug}_model.json"
    if not model_path.exists():
        return {"status": "unavailable", "reason": "Adaptive model artifact does not exist"}

    model_bytes = model_path.read_bytes()
    artifact = json.loads(model_bytes)
    if artifact.get("league") != league or not artifact.get("research_only"):
        raise ValueError("Artifact is not a matching research model")
    if date.fromisoformat(artifact["as_of"]) > datetime.now(ISTANBUL).date():
        raise ValueError("Artifact was trained with a later data cutoff")

    source = (ROOT / artifact["source"]["path"]).resolve()
    if not source.is_relative_to(ROOT.resolve()):
        raise ValueError("Research source must be inside this workspace")
    if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest() != artifact["source"]["sha256"]:
        return {"status": "unavailable", "reason": "Research model source data version differs"}

    for name, digest in artifact["code_sha256"].items():
        code_file = (ROOT / "scripts" / name).resolve()
        if code_file.parent != (ROOT / "scripts").resolve():
            raise ValueError("Research code must be inside scripts")
        if not code_file.exists() or hashlib.sha256(code_file.read_bytes()).hexdigest() != digest:
            return {"status": "unavailable", "reason": "Research model code changed"}

    model = restore_state(artifact["state"])
    latest_result = str(model.last_date)
    if model.last_date > datetime.now(ISTANBUL).date():
        raise ValueError("Research training results postdate forecast generation")
    if match_date <= model.last_date or ((match_date - model.last_date).days > 14 and not baseline.get("scheduled_break")):
        return {"status": "unavailable", "reason": "Research strength state is stale"}

    with source.open(encoding="utf-8", newline="") as file:
        fixtures = [row for row in csv.DictReader(file) if row["competition"] == league
                    and row["season"] == "2026-27" and row["date"] == str(match_date)
                    and row["home"] == home and row["away"] == away]
    if len(fixtures) != 1:
        return {"status": "unavailable", "reason": "A unique research fixture is required"}
    fixture = fixtures[0]

    h_id = fixture.get("home_id") or home
    a_id = fixture.get("away_id") or away
    if h_id not in model.teams or a_id not in model.teams:
        return {"status": "unavailable", "reason": "Research model lacks history for a team"}

    _, _, home_rate, away_rate = model.predict({"match_date": match_date, "home": h_id, "away": a_id})
    mixture = AdaptiveScoreMixture.restore(artifact["mixture"])
    if mixture.observed_through and mixture.observed_through > datetime.now(ISTANBUL).date():
        raise ValueError("Research mixture contains future observations")
    forecast = mixture.forecast(match_date, home_rate, away_rate, artifact["temperature"])
    scores = forecast["scores"]

    return {
        "status": "ready",
        "model": artifact["model"],
        "model_path": f"reports/adaptive_score_model/{slug}_model.json",
        "model_sha256": hashlib.sha256(model_bytes).hexdigest(),
        "latest_result": latest_result,
        "mixture_observed_through": str(mixture.observed_through) if mixture.observed_through else None,
        "goal_rate_inputs": {"home": home_rate, "away": away_rate},
        "expected_goals": {"home": round(home_rate, 3), "away": round(away_rate, 3)},
        "probabilities": dict(zip(("home_win", "draw", "away_win"),
                                  [round(p, 4) for p in forecast["probabilities"]])),
        "over_2_5": round(sum(p for h, a, p in scores if h + a >= 3), 4),
        "btts": round(sum(p for h, a, p in scores if h > 0 and a > 0), 4),
        "top_scores": [{"home": h, "away": a, "probability": round(p, 4)}
                       for h, a, p in sorted(scores, key=lambda item: item[2], reverse=True)[:5]],
        "weights": forecast["weights"],
        "effective_games": forecast["effective_games"],
        "raw_scores": scores,
        "artifact": artifact,
        "fixture": fixture,
    }


def run_joint(league: str, home: str, away: str, match_date: date, baseline: dict,
              apply_selection: bool = True) -> dict | None:
    """Compute regularized joint attack/defense Poisson forecast if artifact exists.

    When apply_selection=True (default), applies the validation-selected mixture
    weight (blend with baseline), temperature scaling, and monthly retraining
    protocol. When False, produces the raw joint model output.
    """
    slug = SLUGS.get(league)
    if not slug:
        return None
    model_path = ROOT / "reports/joint_goal_model" / f"{slug}_model.json"
    if not model_path.exists():
        return {"status": "unavailable", "reason": "Joint model artifact does not exist"}

    model_bytes = model_path.read_bytes()
    artifact = json.loads(model_bytes)
    if artifact.get("league") != league or not artifact.get("research_only"):
        raise ValueError("Artifact is not a matching research model")
    if date.fromisoformat(artifact["as_of"]) > datetime.now(ISTANBUL).date():
        raise ValueError("Joint artifact has a future training cutoff")
    source = (ROOT / artifact["source"]["path"]).resolve()
    if not source.is_relative_to(ROOT.resolve()):
        raise ValueError("Research source must be inside this workspace")
    if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest() != artifact["source"]["sha256"]:
        return {"status": "unavailable", "reason": "Joint model source data version differs"}

    for name, digest in artifact["code_sha256"].items():
        code_file = (ROOT / "scripts" / name).resolve()
        if code_file.parent != (ROOT / "scripts").resolve():
            raise ValueError("Research code must be inside scripts")
        if not code_file.exists() or hashlib.sha256(code_file.read_bytes()).hexdigest() != digest:
            return {"status": "unavailable", "reason": "Joint model code changed"}

    model = JointGoalModel.restore(artifact["state"])
    if model.latest_training_result > datetime.now(ISTANBUL).date():
        raise ValueError("Joint training results postdate forecast generation")
    if (match_date - model.latest_training_result).days > 35 and not baseline.get("scheduled_break"):
        return {"status": "unavailable", "reason": "Joint training state is stale (>35 days from scheduled refit)"}
    is_tff = league in ("Süper Lig", "Türkiye 1. Lig")

    with source.open(encoding="utf-8", newline="") as file:
        fixtures = [row for row in csv.DictReader(file) if row["competition"] == league
                    and row["season"] == "2026-27" and row["date"] == str(match_date)
                    and row["home"] == home and row["away"] == away]
    if len(fixtures) != 1:
        return {"status": "unavailable", "reason": "A unique joint fixture is required"}
    fixture = fixtures[0]

    h_key = fixture.get("home_id") if is_tff and fixture.get("home_id") else home
    a_key = fixture.get("away_id") if is_tff and fixture.get("away_id") else away
    if h_key not in model.teams or a_key not in model.teams:
        return {"status": "unavailable", "reason": "Joint model lacks history for a team"}

    sel = artifact["selected"]
    fc = model.forecast(h_key, a_key, match_date, uncertainty=sel["uncertainty"])
    raw_matrix = fc["matrix"]

    limit = min(raw_matrix.shape[0] - 1, raw_matrix.shape[1] - 1, 12)
    raw_scores_dict = {}
    for r in range(limit + 1):
        for c in range(limit + 1):
            raw_scores_dict[(r, c)] = float(raw_matrix[r, c])
    raw_total_mass = sum(raw_scores_dict.values())
    raw_scores_dict = {k: v / raw_total_mass for k, v in raw_scores_dict.items()}

    raw_hw = sum(p for (h, a), p in raw_scores_dict.items() if h > a)
    raw_dr = sum(p for (h, a), p in raw_scores_dict.items() if h == a)
    raw_aw = sum(p for (h, a), p in raw_scores_dict.items() if h < a)

    if not apply_selection:
        scores_list = [[h, a, p] for (h, a), p in sorted(raw_scores_dict.items())]
        clean_hw, clean_dr, clean_aw = raw_hw, raw_dr, raw_aw
        clean_over = sum(p for (h, a), p in raw_scores_dict.items() if h + a >= 3)
        clean_btts = sum(p for (h, a), p in raw_scores_dict.items() if h > 0 and a > 0)
        top_scores = [{"home": h, "away": a, "probability": round(p, 4)}
                      for h, a, p in sorted(scores_list, key=lambda cell: cell[2], reverse=True)[:5]]
        return {
            "status": "ready",
            "model": "joint_regularized_poisson_laplace_v1",
            "model_path": f"reports/joint_goal_model/{slug}_model.json",
            "model_sha256": hashlib.sha256(model_bytes).hexdigest(),
            "selection_applied": False,
            "scope_note": "Ham ortak model araştırmasıdır; seçilmiş karışım/sıcaklık uygulanmaz ve aylık yeniden eğitim takvimiyle eşdeğer değildir.",
            "latest_result": str(model.latest_training_result or baseline.get("latest_result")),
            "expected_goals": {"home": round(float(fc["expected_goals"][0]), 3),
                               "away": round(float(fc["expected_goals"][1]), 3)},
            "probabilities": {"home_win": round(clean_hw, 4), "draw": round(clean_dr, 4), "away_win": round(clean_aw, 4)},
            "over_2_5": round(clean_over, 4),
            "btts": round(clean_btts, 4),
            "top_scores": top_scores,
            "selected_hyperparameters": sel,
            "raw_scores": scores_list,
            "exact_probabilities": {"home_win": clean_hw, "draw": clean_dr, "away_win": clean_aw},
            "exact_over_2_5": clean_over,
            "exact_btts": clean_btts,
            "artifact": artifact,
            "fixture": fixture,
        }

    # Selected mixture & temperature scaling
    blend = float(sel.get("blend", 0.0))
    temperature = float(sel.get("temperature", 1.0))

    calibrated_outcomes = temperature_scale([raw_hw, raw_dr, raw_aw], temperature)
    multipliers = [calibrated_outcomes[i] / max([raw_hw, raw_dr, raw_aw][i], 1e-12) for i in range(3)]

    calibrated_joint_scores = {}
    for (h, a), p in raw_scores_dict.items():
        idx = 0 if h > a else (1 if h == a else 2)
        calibrated_joint_scores[(h, a)] = p * multipliers[idx]

    base_scores_list = baseline.get("score_distribution") or baseline.get("raw_scores") or baseline.get("scores") or []
    baseline_scores_dict = {(int(h), int(a)): float(p) for h, a, p in base_scores_list if h <= limit and a <= limit}
    base_mass = sum(baseline_scores_dict.values())
    if base_mass > 0:
        baseline_scores_dict = {k: v / base_mass for k, v in baseline_scores_dict.items()}
    else:
        baseline_scores_dict = calibrated_joint_scores

    blended_scores_dict = {}
    for r in range(limit + 1):
        for c in range(limit + 1):
            p_base = baseline_scores_dict.get((r, c), 0.0)
            p_joint = calibrated_joint_scores.get((r, c), 0.0)
            blended_scores_dict[(r, c)] = (1.0 - blend) * p_base + blend * p_joint
    total_blended_mass = sum(blended_scores_dict.values())
    if total_blended_mass > 0:
        blended_scores_dict = {k: v / total_blended_mass for k, v in blended_scores_dict.items()}

    clean_hw = sum(p for (h, a), p in blended_scores_dict.items() if h > a)
    clean_dr = sum(p for (h, a), p in blended_scores_dict.items() if h == a)
    clean_aw = sum(p for (h, a), p in blended_scores_dict.items() if h < a)
    clean_over = sum(p for (h, a), p in blended_scores_dict.items() if h + a >= 3)
    clean_btts = sum(p for (h, a), p in blended_scores_dict.items() if h > 0 and a > 0)
    eg_home = sum(h * p for (h, a), p in blended_scores_dict.items())
    eg_away = sum(a * p for (h, a), p in blended_scores_dict.items())

    scores_list = [[h, a, p] for (h, a), p in sorted(blended_scores_dict.items())]
    top_scores = [{"home": h, "away": a, "probability": round(p, 4)}
                  for h, a, p in sorted(scores_list, key=lambda cell: cell[2], reverse=True)[:5]]

    model_name = "joint_regularized_poisson_laplace_selected_v1"
    note = (f"Doğrulama sezonunda seçilen karışım (ağırlık: {blend:.2f}), sıcaklık ({temperature:.2f}) "
            f"ve aylık eğitim takvimi protokolü uygulanmıştır.") if blend > 0 else (
            f"Doğrulama sezonunda seçilen karışım ağırlığı 0.0'dır; referans Poisson dağılımı korunmuştur.")

    return {
        "status": "ready",
        "model": model_name,
        "model_path": f"reports/joint_goal_model/{slug}_model.json",
        "model_sha256": hashlib.sha256(model_bytes).hexdigest(),
        "selection_applied": True,
        "scope_note": note,
        "latest_result": str(model.latest_training_result or baseline.get("latest_result")),
        "expected_goals": {"home": round(eg_home, 3), "away": round(eg_away, 3)},
        "probabilities": {"home_win": round(clean_hw, 4), "draw": round(clean_dr, 4), "away_win": round(clean_aw, 4)},
        "over_2_5": round(clean_over, 4),
        "btts": round(clean_btts, 4),
        "top_scores": top_scores,
        "selected_hyperparameters": sel,
        "raw_scores": scores_list,
        "exact_probabilities": {"home_win": clean_hw, "draw": clean_dr, "away_win": clean_aw},
        "exact_over_2_5": clean_over,
        "exact_btts": clean_btts,
        "raw_joint": {
            "expected_goals": {"home": round(float(fc["expected_goals"][0]), 3),
                               "away": round(float(fc["expected_goals"][1]), 3)},
            "probabilities": {"home_win": round(raw_hw, 4), "draw": round(raw_dr, 4), "away_win": round(raw_aw, 4)},
        },
        "artifact": artifact,
        "fixture": fixture,
    }


def run_ensemble(league: str, home: str, away: str, match_date: date, baseline: dict,
                 adaptive: dict | None = None, joint: dict | None = None,
                 weight_adaptive: float = 0.5) -> dict | None:
    """Compute blended ensemble forecast from adaptive mixture and regularized joint model."""
    if adaptive is None:
        adaptive = run_adaptive(league, home, away, match_date, baseline)
    if joint is None:
        joint = run_joint(league, home, away, match_date, baseline, apply_selection=True)

    if not adaptive or adaptive.get("status") != "ready":
        reason = (adaptive or {}).get("reason", "Uyarlamalı model kullanılamıyor")
        return {"status": "unavailable", "reason": f"Topluluk oluşturulamadı: {reason}"}
    if not joint or joint.get("status") != "ready":
        reason = (joint or {}).get("reason", "Ortak model kullanılamıyor")
        return {"status": "unavailable", "reason": f"Topluluk oluşturulamadı: {reason}"}

    ad_scores = {(int(h), int(a)): float(p) for h, a, p in adaptive["raw_scores"]}
    jt_scores = {(int(h), int(a)): float(p) for h, a, p in joint["raw_scores"]}

    limit = 12
    w_ad = float(weight_adaptive)
    w_jt = 1.0 - w_ad
    blended = {}
    for r in range(limit + 1):
        for c in range(limit + 1):
            blended[(r, c)] = w_ad * ad_scores.get((r, c), 0.0) + w_jt * jt_scores.get((r, c), 0.0)

    total_mass = sum(blended.values())
    if total_mass > 0:
        blended = {k: v / total_mass for k, v in blended.items()}

    clean_hw = sum(p for (h, a), p in blended.items() if h > a)
    clean_dr = sum(p for (h, a), p in blended.items() if h == a)
    clean_aw = sum(p for (h, a), p in blended.items() if h < a)
    clean_over = sum(p for (h, a), p in blended.items() if h + a >= 3)
    clean_btts = sum(p for (h, a), p in blended.items() if h > 0 and a > 0)
    eg_home = sum(h * p for (h, a), p in blended.items())
    eg_away = sum(a * p for (h, a), p in blended.items())

    scores_list = [[h, a, p] for (h, a), p in sorted(blended.items())]
    top_scores = [{"home": h, "away": a, "probability": round(p, 4)}
                  for h, a, p in sorted(scores_list, key=lambda cell: cell[2], reverse=True)[:5]]

    model_name = "blended_ensemble_score_mixture_joint_v1"
    note = (f"Doğrulanmış uyarlamalı skor karışımı (%{w_ad*100:.0f}) ve ortak Poisson-Laplace "
            f"(%{w_jt*100:.0f}) modellerinin harmanlanmış topluluk tahminidir.")

    return {
        "status": "ready",
        "model": model_name,
        "model_path": adaptive["model_path"],
        "model_sha256": adaptive["model_sha256"],
        "selection_applied": True,
        "scope_note": note,
        "latest_result": adaptive.get("latest_result") or baseline.get("latest_result"),
        "expected_goals": {"home": round(eg_home, 3), "away": round(eg_away, 3)},
        "probabilities": {"home_win": round(clean_hw, 4), "draw": round(clean_dr, 4), "away_win": round(clean_aw, 4)},
        "over_2_5": round(clean_over, 4),
        "btts": round(clean_btts, 4),
        "top_scores": top_scores,
        "raw_scores": scores_list,
        "exact_probabilities": {"home_win": clean_hw, "draw": clean_dr, "away_win": clean_aw},
        "exact_over_2_5": clean_over,
        "exact_btts": clean_btts,
        "artifact": adaptive["artifact"],
        "joint_artifact": joint["artifact"],
        "fixture": adaptive["fixture"],
        "ensemble_weights": {"adaptive": w_ad, "joint": w_jt},
    }


def archive_forecast(baseline: dict, adaptive: dict | None, selected: str,
                     corners: dict, generation: str, archive_directory: Path) -> Path:
    """Validate pinned inputs and the exact score distribution before saving."""
    if selected not in ("baseline", "adaptive", "joint", "ensemble"):
        raise ValueError(f"Unknown archive model {selected}")
    candidate = None if selected == "baseline" else adaptive
    if selected != "baseline" and (not candidate or candidate.get("status") != "ready"):
        raise ValueError(f"Requested {selected} archive model is unavailable")
    if candidate:
        artifact = candidate["artifact"]
        provenance = {
            "model_sha256": candidate["model_sha256"], "model_path": candidate["model_path"],
            "model_snapshot": artifact, "source": artifact["source"],
            "model_code_sha256": artifact["code_sha256"],
            "model_source_code": {name: (ROOT / "scripts" / name).read_text(encoding="utf-8")
                                  for name in artifact["code_sha256"]},
        }
        fixture = candidate["fixture"]
        scores = candidate["raw_scores"]
    else:
        provenance = baseline["model_provenance"]
        artifact = provenance["model_snapshot"]
        fixture = baseline.get("fixture")
        scores = baseline["score_distribution"]
    if not fixture:
        raise ValueError("A unique pinned fixture is required for archiving")
    for field, expected in (("competition", baseline["league"]), ("date", baseline["date"]),
                            ("home", baseline["home"]), ("away", baseline["away"])):
        if fixture.get(field) != expected:
            raise ValueError("Archive fixture contradicts baseline identity")
    source = ROOT / provenance["source"]["path"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != provenance["source"]["sha256"]:
        raise ValueError("Source changed during forecast creation; retry")
    if hashlib.sha256((ROOT / provenance["model_path"]).read_bytes()).hexdigest() != provenance["model_sha256"]:
        raise ValueError("Model changed during forecast creation; retry")
    for name, digest in provenance["model_code_sha256"].items():
        code = (ROOT / "scripts" / name).resolve()
        if code.parent != (ROOT / "scripts").resolve() or hashlib.sha256(code.read_bytes()).hexdigest() != digest:
            raise ValueError("Model code changed during forecast creation; retry")
    kickoff = datetime.fromisoformat(baseline["scheduled_kickoff"]) if baseline.get("scheduled_kickoff") else None
    payload = {
        "kind": "prospective_research_forecast", "model": (candidate or {}).get("model", artifact["model"]),
        **{key: baseline[key] for key in ("league", "home", "away", "date")},
        "season": fixture["season"], "fixture": fixture_identity(fixture),
        "kickoff": kickoff.isoformat() if kickoff else None,
        "kickoff_basis": "verified_timestamp" if kickoff else "future_fixture_date",
        **provenance, "latest_result": (candidate or baseline)["latest_result"],
        "forecast_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "forecast_source_code": Path(__file__).read_text(encoding="utf-8"),
        "probabilities": {name: sum(p for h, a, p in scores if predicate(h, a))
                          for name, predicate in (("home_win", lambda h, a: h > a),
                                                  ("draw", lambda h, a: h == a),
                                                  ("away_win", lambda h, a: h < a))},
        "over_2_5": sum(p for h, a, p in scores if h + a >= 3),
        "btts": sum(p for h, a, p in scores if h > 0 and a > 0), "scores": scores,
        "corners": corners, "pending_prior_fixtures": baseline["pending_prior_fixtures"],
        "research_only": True, "note": "Archived via unified forecast workflow before kickoff.",
    }
    if selected == "adaptive":
        payload.update({"temperature": artifact["temperature"], "rho_grid": RHO_GRID,
                        "mixture_observed_through": candidate["mixture_observed_through"],
                        "expert_weights": candidate["weights"], "effective_games": candidate["effective_games"],
                        "goal_rate_inputs": candidate["goal_rate_inputs"]})
    elif selected == "joint":
        payload.update({"selection_applied": candidate.get("selection_applied", True),
                        "refit_policy": "monthly_refit_scheduled_protocol",
                        "selected_hyperparameters": candidate.get("selected_hyperparameters"),
                        "scope_note": candidate.get("scope_note", "")})
    elif selected == "ensemble":
        payload.update({"ensemble_weights": candidate.get("ensemble_weights"),
                        "scope_note": candidate.get("scope_note", "")})
    verify_generation(ROOT, generation)
    now = datetime.now(ISTANBUL)
    validate_prematch_kickoff(fixture, now, kickoff)
    payload["generated_at"] = now.isoformat()
    validate_forecast(payload, now)
    archive_directory.mkdir(parents=True, exist_ok=True)
    path = archive_directory / f"{uuid.uuid4().hex}.json"
    with path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return path


def format_text_output(output: dict) -> str:
    lines = []
    lines.append(f"{output['league']} | {output['date']} | {output['home']} - {output['away']}")
    lines.append("=" * 65)

    b = output["baseline"]
    lines.append("[1] SKOR VE MAÇ SONUCU TAHMİNLERİ")
    lines.append(f"  Referans Model: {b['model']}")
    lines.append(f"  Beklenen Gol : {output['home']} {b['expected_goals']['home']:.2f} - "
                 f"{output['away']} {b['expected_goals']['away']:.2f} (Toplam {sum(b['expected_goals'].values()):.2f})")
    lines.append(f"  1-X-2        : 1 %{b['probabilities']['home_win']*100:.1f} | "
                 f"X %{b['probabilities']['draw']*100:.1f} | 2 %{b['probabilities']['away_win']*100:.1f}")
    lines.append(f"  2,5 Üst / KG : 2,5 Üst %{b['total_goals']['over_2_5']*100:.1f} | "
                 f"KG Var %{b['both_teams_score']*100:.1f}")
    top3 = ", ".join(f"{s['home']}-{s['away']} (%{s['probability']*100:.1f})" for s in b["top_scores"][:3])
    lines.append(f"  Olası Skorlar: {top3}")

    jt = output.get("joint")
    if jt and jt.get("status") == "ready":
        lines.append("")
        jt_title = "Ortak Model (Seçilmiş Karışım)" if jt.get("selection_applied") else "Ham Ortak Hücum/Savunma"
        lines.append(f"  Araştırma Modeli 1 ({jt_title}):")
        lines.append(f"  Beklenen Gol : {output['home']} {jt['expected_goals']['home']:.2f} - "
                     f"{output['away']} {jt['expected_goals']['away']:.2f}")
        lines.append(f"  1-X-2        : 1 %{jt['probabilities']['home_win']*100:.1f} | "
                     f"X %{jt['probabilities']['draw']*100:.1f} | 2 %{jt['probabilities']['away_win']*100:.1f}")
        lines.append(f"  2,5 Üst / KG : 2,5 Üst %{jt['over_2_5']*100:.1f} | KG Var %{jt['btts']*100:.1f}")
        lines.append(f"  {jt['scope_note']}")
    elif jt:
        lines.append(f"  Ortak model kullanılamıyor: {jt.get('reason', 'Veri yok')}")

    ad = output.get("adaptive")
    if ad and ad.get("status") == "ready":
        lines.append("")
        lines.append("  Araştırma Modeli 2 (Uyarlamalı Skor Karışımı):")
        lines.append(f"  1-X-2        : 1 %{ad['probabilities']['home_win']*100:.1f} | "
                     f"X %{ad['probabilities']['draw']*100:.1f} | 2 %{ad['probabilities']['away_win']*100:.1f}")
        lines.append(f"  2,5 Üst / KG : 2,5 Üst %{ad['over_2_5']*100:.1f} | KG Var %{ad['btts']*100:.1f}")
    elif ad:
        lines.append(f"  Uyarlamalı model kullanılamıyor: {ad.get('reason', 'Veri yok')}")

    ens = output.get("ensemble")
    if ens and ens.get("status") == "ready":
        lines.append("")
        lines.append("  Topluluk Modeli (Ensemble: %50 Uyarlamalı + %50 Ortak):")
        lines.append(f"  Beklenen Gol : {output['home']} {ens['expected_goals']['home']:.2f} - "
                     f"{output['away']} {ens['expected_goals']['away']:.2f}")
        lines.append(f"  1-X-2        : 1 %{ens['probabilities']['home_win']*100:.1f} | "
                     f"X %{ens['probabilities']['draw']*100:.1f} | 2 %{ens['probabilities']['away_win']*100:.1f}")
        lines.append(f"  2,5 Üst / KG : 2,5 Üst %{ens['over_2_5']*100:.1f} | KG Var %{ens['btts']*100:.1f}")
        top3 = ", ".join(f"{s['home']}-{s['away']} (%{s['probability']*100:.1f})" for s in ens["top_scores"][:3])
        lines.append(f"  Olası Skorlar: {top3}")

    corners = output.get("corners", {})
    if corners:
        lines.append("")
        lines.append("[2] KORNER İSTATİSTİKİ BEKLENTİSİ")
        lines.append(f"  {corners['summary_text']}")
        lines.append(f"  Detay        : {output['home']} ~{corners['expected_corners']['home']:.1f} | "
                     f"{output['away']} ~{corners['expected_corners']['away']:.1f}")
        lines.append(f"  Barajlar     : 8,5 Üst %{corners['total_corners']['over_8_5']*100:.1f} | "
                     f"9,5 Üst %{corners['total_corners']['over_9_5']*100:.1f} | "
                     f"10,5 Üst %{corners['total_corners']['over_10_5']*100:.1f}")
        lines.append(f"  Not          : {corners['scope_note']}")

    cards = b.get("yellow_cards", {})
    if cards.get("status") == "research_model":
        lines.append("")
        lines.append("[3] SARI KART ARAŞTIRMA MODELİ")
        ey = cards["expected_yellow"]
        lines.append(f"  Beklenen Kart: {ey['home']:.2f} + {ey['away']:.2f} = {ey['total']:.2f}; "
                     f"4,5 Üst %{cards['total_yellow']['over_4_5']*100:.1f}")

    news = b.get("team_news")
    if news and news.get("status") == "provided":
        lines.append("")
        lines.append("[4] KADRO VE EKSİK OYUNCU HABERLERİ")
        for entry in news.get("entries", []):
            lines.append(f"  • {entry['team']} - {entry['player']}: {entry['status']} ({entry.get('source_url', '')})")
        scenario = news.get("scenario")
        if scenario:
            lines.append(f"  Senaryo Beklenen Gol: Ev {scenario['expected_goals']['home']:.2f} - Dep {scenario['expected_goals']['away']:.2f}")

    if output.get("archived_path"):
        lines.append("")
        lines.append(f"[KAYIT] Maç öncesi tahmin arşive eklendi ({output.get('archived_model')}): {output['archived_path']}")

    return "\n".join(lines)


def format_markdown_output(output: dict) -> str:
    lines = []
    lines.append(f"# {output['league']} — {output['home']} vs {output['away']}")
    lines.append(f"**Tarih:** {output['date']}")
    lines.append("")
    lines.append("## 1. Skor ve Maç Sonucu Dağılımı")
    b = output["baseline"]
    lines.append(f"- **Beklenen Gol:** {output['home']} **{b['expected_goals']['home']:.2f}** — "
                 f"{output['away']} **{b['expected_goals']['away']:.2f}**")
    lines.append(f"- **1-X-2 Olasılıkları:** Ev: **%{b['probabilities']['home_win']*100:.1f}** | "
                 f"Beraberlik: **%{b['probabilities']['draw']*100:.1f}** | "
                 f"Dep: **%{b['probabilities']['away_win']*100:.1f}**")
    lines.append(f"- **Toplam Gol & KG:** 2,5 Üst **%{b['total_goals']['over_2_5']*100:.1f}** | "
                 f"KG Var **%{b['both_teams_score']*100:.1f}**")
    top_scores = ", ".join(f"`{s['home']}-{s['away']}` (%{s['probability']*100:.1f})" for s in b["top_scores"][:5])
    lines.append(f"- **Öne Çıkan Skorlar:** {top_scores}")

    jt = output.get("joint")
    if jt and jt.get("status") == "ready":
        lines.append("")
        jt_title = "Ortak Hücum/Savunma Modeli (Seçilmiş Karışım)" if jt.get("selection_applied") else "Ham Ortak Hücum/Savunma Araştırma Modeli"
        lines.append(f"### {jt_title}")
        lines.append(f"- Beklenen Gol: Ev {jt['expected_goals']['home']:.2f} — Dep {jt['expected_goals']['away']:.2f}")
        lines.append(f"- 1-X-2: Ev %{jt['probabilities']['home_win']*100:.1f} | "
                     f"X %{jt['probabilities']['draw']*100:.1f} | Dep %{jt['probabilities']['away_win']*100:.1f}")
        lines.append(f"- 2,5 Üst: %{jt['over_2_5']*100:.1f} | KG Var: %{jt['btts']*100:.1f}")
        lines.append(jt["scope_note"])
    elif jt:
        lines.append(f"Ortak model kullanılamıyor: {jt.get('reason', 'Veri yok')}")

    ad = output.get("adaptive")
    if ad and ad.get("status") == "ready":
        lines.append("")
        lines.append("### Uyarlamalı Araştırma Modeli Karşılaştırması")
        lines.append(f"- 1-X-2: Ev %{ad['probabilities']['home_win']*100:.1f} | "
                     f"X %{ad['probabilities']['draw']*100:.1f} | Dep %{ad['probabilities']['away_win']*100:.1f}")
        lines.append(f"- 2,5 Üst: %{ad['over_2_5']*100:.1f} | KG Var: %{ad['btts']*100:.1f}")
    elif ad:
        lines.append(f"Uyarlamalı model kullanılamıyor: {ad.get('reason', 'Veri yok')}")

    ens = output.get("ensemble")
    if ens and ens.get("status") == "ready":
        lines.append("")
        lines.append("### Harmanlanmış Topluluk Modeli (Ensemble: %50 Uyarlamalı + %50 Ortak)")
        lines.append(f"- Beklenen Gol: Ev {ens['expected_goals']['home']:.2f} — Dep {ens['expected_goals']['away']:.2f}")
        lines.append(f"- 1-X-2: Ev %{ens['probabilities']['home_win']*100:.1f} | "
                     f"X %{ens['probabilities']['draw']*100:.1f} | Dep %{ens['probabilities']['away_win']*100:.1f}")
        lines.append(f"- 2,5 Üst: %{ens['over_2_5']*100:.1f} | KG Var: %{ens['btts']*100:.1f}")
        top3 = ", ".join(f"{s['home']}-{s['away']} (%{s['probability']*100:.1f})" for s in ens["top_scores"][:3])
        lines.append(f"- En olası skorlar: {top3}")
    elif ens:
        lines.append(f"Topluluk modeli kullanılamıyor: {ens.get('reason', 'Veri yok')}")

    corners = output.get("corners", {})
    if corners:
        exp = corners["expected_corners"]
        lines.append("")
        lines.append("## 2. Korner İstatistiki Beklentisi")
        lines.append(f"- **Beklenen Toplam Korner:** **~{exp['rounded_estimate']}** "
                     f"({output['home']} ~{exp['home']:.1f} + {output['away']} ~{exp['away']:.1f} = {exp['total']:.1f})")
        lines.append(f"- **Baraj Olasılıkları:** 8,5 Üst: **%{corners['total_corners']['over_8_5']*100:.1f}** | "
                     f"9,5 Üst: **%{corners['total_corners']['over_9_5']*100:.1f}** | "
                     f"10,5 Üst: **%{corners['total_corners']['over_10_5']*100:.1f}**")
        lines.append(f"> [!NOTE]\n> {corners['scope_note']}")

    cards = b.get("yellow_cards", {})
    if cards.get("status") == "research_model":
        lines.append("")
        lines.append("## 3. Sarı Kart Beklentisi")
        ey = cards["expected_yellow"]
        lines.append(f"- Toplam beklenen sarı kart: **{ey['total']:.2f}** (4,5 Üst: %{cards['total_yellow']['over_4_5']*100:.1f})")

    news = b.get("team_news")
    if news and news.get("status") == "provided":
        lines.append("")
        lines.append("## 4. Kadro ve Eksik Oyuncu Haberleri")
        for entry in news.get("entries", []):
            lines.append(f"- **{entry['team']}** — {entry['player']}: `{entry['status']}` ([Kaynak]({entry.get('source_url', '')}))")
        scenario = news.get("scenario")
        if scenario:
            lines.append(f"- **Senaryo Beklenen Gol:** Ev **{scenario['expected_goals']['home']:.2f}** — Dep **{scenario['expected_goals']['away']:.2f}**")

    if output.get("archived_path"):
        lines.append("")
        lines.append(f"**Arşiv Kaydı ({output.get('archived_model')}):** `{output['archived_path']}`")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", choices=tuple(SLUGS), required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--away", required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--model", choices=("baseline", "adaptive", "joint", "ensemble", "all"), default="all")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    parser.add_argument("--team-news", type=Path, default=None, help="Verified pre-match HTTPS team news JSON file")
    parser.add_argument("--archive", action="store_true", help="Archive pre-match forecast")
    parser.add_argument("--archive-model", choices=("baseline", "adaptive", "joint", "ensemble"), default=None)
    args = parser.parse_args()

    if args.archive and args.archive_model and args.model != "all" and args.archive_model != args.model:
        parser.error("--archive-model must be included in --model")
    try:
        generation = generation_token(ROOT)
        baseline = run_baseline(args.league, args.home, args.away, args.date, team_news=args.team_news)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    adaptive = None
    joint = None
    ensemble = None

    candidates = {}
    for selected, runner in (("adaptive", run_adaptive), ("joint", run_joint)):
        if args.model in (selected, "ensemble", "all"):
            try:
                candidates[selected] = runner(args.league, args.home, args.away, args.date, baseline)
            except (ValueError, OSError, KeyError, TypeError) as error:
                candidates[selected] = {"status": "unavailable", "reason": str(error)}
            candidate = candidates[selected]
            if args.model == selected and (not candidate or candidate.get("status") != "ready"):
                parser.error(f"Requested {selected} model is unavailable: " + (candidate or {}).get("reason", "No artifact"))
    adaptive, joint = candidates.get("adaptive"), candidates.get("joint")

    if args.model in ("ensemble", "all"):
        try:
            ensemble = run_ensemble(args.league, args.home, args.away, args.date, baseline, adaptive=adaptive, joint=joint)
        except (ValueError, OSError, KeyError, TypeError) as error:
            ensemble = {"status": "unavailable", "reason": str(error)}
        if args.model == "ensemble" and (not ensemble or ensemble.get("status") != "ready"):
            parser.error("Requested ensemble model is unavailable: " + (ensemble or {}).get("reason", "No artifact"))

    if "corners" in baseline and baseline["corners"]:
        corners = baseline["corners"]
    elif "expected_goals" in baseline:
        corners = calculate_corner_expectation(
            args.league, args.home, args.away,
            baseline["expected_goals"]["home"], baseline["expected_goals"]["away"]
        )
    else:
        corners = calculate_corner_expectation(args.league, args.home, args.away, 1.35, 1.35)

    output = {
        "league": args.league,
        "home": args.home,
        "away": args.away,
        "date": str(args.date),
        "baseline": baseline,
        "adaptive": adaptive,
        "joint": joint,
        "ensemble": ensemble,
        "corners": corners,
        "archived_path": None,
        "archived_model": None,
    }

    if args.archive:
        # Select archive model: if explicitly requested use it; else if model is baseline use baseline;
        # otherwise prefer ensemble or adaptive if ready, fallback to baseline.
        target_model = args.archive_model
        if target_model is None:
            if args.model == "baseline":
                target_model = "baseline"
            elif args.model == "joint":
                target_model = "joint"
            elif args.model == "adaptive":
                target_model = "adaptive"
            elif args.model == "ensemble":
                target_model = "ensemble"
            elif ensemble and ensemble.get("status") == "ready":
                target_model = "ensemble"
            elif adaptive and adaptive.get("status") == "ready":
                target_model = "adaptive"
            else:
                target_model = "baseline"

        target_candidate = {"joint": joint, "adaptive": adaptive, "ensemble": ensemble}.get(target_model)
        try:
            path = archive_forecast(baseline, target_candidate,
                                    target_model, corners, generation, ROOT / "data/prematch_forecasts")
        except (ValueError, KeyError, OSError, TypeError) as error:
            parser.error(str(error))
        output["archived_path"] = str(path)
        output["archived_model"] = target_model

    try:
        verify_generation(ROOT, generation)
    except ValueError as error:
        parser.error(str(error))
    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "json":
        clean_out = {}
        for k, v in output.items():
            if k in ("adaptive", "joint", "ensemble") and v and isinstance(v, dict):
                clean_out[k] = {vk: vv for vk, vv in v.items() if vk not in ("raw_scores", "artifact", "joint_artifact", "fixture", "exact_probabilities")}
            elif k == "baseline" and v and isinstance(v, dict):
                clean_out[k] = {vk: vv for vk, vv in v.items() if vk not in ("score_distribution", "model_provenance")}
            else:
                clean_out[k] = v
        print(json.dumps(clean_out, ensure_ascii=False, indent=2))
    elif args.format == "markdown":
        print(format_markdown_output(output))
    else:
        print(format_text_output(output))


if __name__ == "__main__":
    main()
