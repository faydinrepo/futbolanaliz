"""Inspect match forecasts from tested domestic league models.

The command refuses stale data by default. The score model covers goals and
results; TFF leagues also have a separate research yellow-card model and
source-backed player rankings. Corners are an unvalidated heuristic context;
individual player probabilities remain unavailable.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from train_goal_model import RunningLeague, calibrated_score_probabilities
from train_tff_cards import RunningCards, poisson_at_least
from match_context import match_context
from match_environment import load_environment
from team_news import availability_scenario, load_team_news
from player_context import load_experiment, player_lineup_scenario
from market_odds import compare_odds, load_odds, market_probabilities
from fixture_kickoffs import verified_kickoff, verified_odds_log_kickoff, verified_provider_kickoff
from event_data_context import event_model_context
from content_hash import matches_pin
from update_guard import generation_token, verify_generation
from corner_stats import calculate_corner_expectation


ROOT = Path(__file__).resolve().parents[1]
SCORER_MANIFEST = ROOT / "data/tff_scorer_leaders_2026-10-26.json"
LATEST_SCORER_MANIFEST = ROOT / "data/tff_scorer_leaders_latest.json"
MARKET_BACKTEST = ROOT / "data/model/market_backtest.json"


def restore_state(data: dict) -> RunningLeague:
    model = RunningLeague(data["prior_goals"], data["half_life_days"])
    model.last_date = date.fromisoformat(data["last_date"])
    model.home_goals = data["home_goals"]
    model.away_goals = data["away_goals"]
    model.games = data["games"]
    model.results = data["results"]
    model.teams = {name: {**state, "last_date": date.fromisoformat(state["last_date"])}
                   for name, state in data["teams"].items()}
    return model


def market_test_evidence(league: str, model_path: Path) -> dict:
    """Use market tests only while their model and prediction sources match."""
    if not MARKET_BACKTEST.exists():
        return {"status": "unavailable", "reason": "Market backtest has not been run"}
    report = json.loads(MARKET_BACKTEST.read_text(encoding="utf-8"))
    model_name = model_path.relative_to(ROOT).as_posix()
    source = next((item for item in report["sources"]
                   if item["model_file"] == model_name), None)
    if source is None or not matches_pin(model_path.read_bytes(), source["model_sha256"]):
        return {"status": "unavailable", "reason": "Market backtest model version differs"}
    backtest = ROOT / source["backtest_file"]
    if not matches_pin(backtest.read_bytes(), source["backtest_sha256"]):
        return {"status": "unavailable", "reason": "Market backtest prediction source differs"}
    return {"status": "held_out_2025_26", "markets": report["markets"][league],
            "baseline": report["baseline"]}


def comprehensive_details(scores: list[tuple[int, int, float]], metrics: dict) -> dict:
    """Derive every extra view from the same calibrated full-time score distribution."""
    def chance(predicate) -> float:
        return round(sum(prob for home, away, prob in scores if predicate(home, away)), 4)

    def goal_counts(side: str) -> dict:
        goal = (lambda home, away: home) if side == "home" else (lambda home, away: away)
        return {**{str(count): chance(lambda home, away, n=count: goal(home, away) == n)
                   for count in range(5)},
                "5_plus": chance(lambda home, away: goal(home, away) >= 5)}

    result = {"home_win": lambda home, away: home > away,
              "draw": lambda home, away: home == away,
              "away_win": lambda home, away: home < away}
    both_score = {"yes": lambda home, away: home > 0 and away > 0,
                  "no": lambda home, away: home == 0 or away == 0}
    return {
        "team_goals": {
            side: {"exact": goal_counts(side),
                   "over_0_5": chance(lambda home, away, s=side: (home if s == "home" else away) >= 1),
                   "over_1_5": chance(lambda home, away, s=side: (home if s == "home" else away) >= 2),
                   "over_2_5": chance(lambda home, away, s=side: (home if s == "home" else away) >= 3)}
            for side in ("home", "away")},
        "exact_total_goals": {**{str(count): chance(lambda home, away, n=count: home + away == n)
                                 for count in range(6)},
                              "6_plus": chance(lambda home, away: home + away >= 6)},
        "winning_margin": {
            "away_by_3_plus": chance(lambda home, away: away - home >= 3),
            "away_by_2": chance(lambda home, away: away - home == 2),
            "away_by_1": chance(lambda home, away: away - home == 1),
            "draw": chance(lambda home, away: home == away),
            "home_by_1": chance(lambda home, away: home - away == 1),
            "home_by_2": chance(lambda home, away: home - away == 2),
            "home_by_3_plus": chance(lambda home, away: home - away >= 3)},
        "result_and_both_teams_score": {
            outcome: {answer: chance(lambda home, away, r=condition, b=btts: r(home, away) and b(home, away))
                      for answer, btts in both_score.items()}
            for outcome, condition in result.items()},
        "combination_markets": {
            market: {selection: round(probability, 4)
                     for selection, probability in market_probabilities(scores, market).items()}
            for market in ("result_and_total_goals_2_5", "total_goals_2_5_and_btts")},
        "historical_test": {
            "season": metrics["test_season"],
            "matches": metrics["matches"],
            "one_x_two_log_loss": round(metrics["log_loss"], 4),
            "baseline_log_loss": round(metrics["baseline_log_loss"], 4),
            "over_2_5_brier": round(metrics["over_2_5_brier"], 4),
            "both_teams_score_brier": round(metrics["both_teams_score_brier"], 4)},
        "unavailable": ["corners", "shots", "xG", "player_goal_probabilities",
                        "player_card_probabilities", "injuries", "lineups"],
        "scope_note": "90-minute full-time score model; detailed views are derived, not separately validated markets"
    }


def apply_validated_player_forecast(output: dict, home_rate: float, away_rate: float,
                                    temperature: float, metrics: dict) -> None:
    """Replace all score-derived markets together when a player model is validated."""
    output["baseline_without_player_context"] = {
        "expected_goals": output["expected_goals"],
        "probabilities": output["probabilities"],
        "both_teams_score": output["both_teams_score"]}
    probabilities, scores = calibrated_score_probabilities(home_rate, away_rate, temperature)
    chance = lambda predicate: round(sum(p for h, a, p in scores if predicate(h, a)), 4)
    output["expected_goals"] = {"home": round(home_rate, 3), "away": round(away_rate, 3)}
    output["probabilities"] = {"home_win": round(probabilities[0], 4),
                               "draw": round(probabilities[1], 4),
                               "away_win": round(probabilities[2], 4)}
    output["double_chance"] = {
        "home_or_draw": round(probabilities[0] + probabilities[1], 4),
        "away_or_draw": round(probabilities[1] + probabilities[2], 4),
        "either_team_wins": round(probabilities[0] + probabilities[2], 4)}
    output["total_goals"] = {
        f"over_{line}_5": chance(lambda h, a, threshold=line: h + a >= threshold + 1)
        for line in (0, 1, 2, 3)}
    output["both_teams_score"] = chance(lambda h, a: h > 0 and a > 0)
    output["clean_sheet"] = {"home": chance(lambda h, a: a == 0),
                             "away": chance(lambda h, a: h == 0)}
    output["win_by_two_or_more"] = {"home": chance(lambda h, a: h - a >= 2),
                                    "away": chance(lambda h, a: a - h >= 2)}
    output["top_scores"] = [{"home": h, "away": a, "probability": round(p, 4)}
                            for h, a, p in sorted(scores, key=lambda item: item[2], reverse=True)[:10]]
    provenance = output["comprehensive"].get("provenance", {})
    output["comprehensive"] = comprehensive_details(scores, metrics)
    output["comprehensive"]["provenance"] = provenance
    output["player_adjustment_status"] = "validated_confirmed_lineups_applied"


def scorer_candidates(league: str, home: str, away: str, match_date: date,
                      on_scheduled_break: bool = False) -> dict:
    """Show source-backed candidate names without inventing player probabilities."""
    if league not in ("Süper Lig", "Türkiye 1. Lig"):
        return {"status": "unavailable", "reason": "No current player scoring source for this league"}
    max_age = 28 if on_scheduled_break else 7
    chosen: tuple[int, Path, dict] | None = None
    any_manifest = False
    for manifest_path in (LATEST_SCORER_MANIFEST, SCORER_MANIFEST):
        if not manifest_path.exists():
            continue
        any_manifest = True
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        snapshot_date = date.fromisoformat(manifest["snapshot_utc"][:10])
        age = (match_date - snapshot_date).days
        if 0 <= age <= max_age and (chosen is None or age < chosen[0]):
            chosen = (age, manifest_path, manifest)
    if not any_manifest:
        return {"status": "unavailable", "reason": "No current player scoring source for this league"}
    if chosen is None:
        return {"status": "unavailable", "reason": f"Player leaderboard is outside its {max_age}-day window"}
    _, manifest_path, manifest = chosen
    source = manifest_path.parent / manifest["csv"]
    if not matches_pin(source.read_bytes(), manifest["sha256"]):
        raise ValueError("TFF scorer snapshot differs from its pinned manifest")
    with source.open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file)
                if row["league"] == league and row["season"] == manifest["season"]]
    candidates = {}
    for side, team in (("home", home), ("away", away)):
        selected = sorted((row for row in rows if row["team"] == team),
                          key=lambda row: (-int(row["goals"]), row["player"]))[:3]
        candidates[side] = [{"player": row["player"], "season_goals": int(row["goals"])}
                            for row in selected]
    if not all(candidates.values()):
        return {"status": "unavailable", "reason": "No exact team match in the TFF scorer snapshot"}
    return {"status": "candidate_ranking", "home": candidates["home"],
            "away": candidates["away"], "as_of": manifest["snapshot_utc"],
            "source_url": manifest["source_urls"][league],
            "method": "Current-season official scorer leaderboard, ordered by goals",
            "caveat": "Lineups and availability unverified; no player scoring probabilities or backtest"}


def card_forecast(league: str, home_id: str, away_id: str, match_date: date,
                  on_scheduled_break: bool = False) -> dict:
    """Use only a fresh, source-pinned, held-out-tested card artifact."""
    slug = {"Süper Lig": "tff_superlig", "Türkiye 1. Lig": "tff_1lig"}.get(league)
    if not slug:
        return {"status": "unavailable", "reason": "No card model for this league"}
    path = ROOT / "data/model" / f"{slug}_cards.json"
    if not path.exists():
        return {"status": "unavailable", "reason": "Card event training and backtest are not complete"}
    artifact = json.loads(path.read_text(encoding="utf-8"))
    folder = ROOT / "data" / slug
    for season, key in (("2025-26", "historical_event_sha256"),
                        ("2026-27", "current_event_sha256")):
        if not matches_pin((folder / f"events_{season}.csv").read_bytes(), artifact[key]):
            raise ValueError("Card model and event source versions differ; rebuild the card model")
    players_path = folder / "events_2026-27_players.csv"
    if not matches_pin(players_path.read_bytes(), artifact["current_player_event_sha256"]):
        raise ValueError("Card player events differ from the pinned card model")
    model = RunningCards.restore(artifact["state"])
    age = (match_date - model.last_date).days
    max_age = 35 if on_scheduled_break else 14
    if not 1 <= age <= max_age:
        return {"status": "unavailable", "reason": "Card result data are too old or not before kickoff"}
    test = artifact["test"]
    if test["matches"] < 50:
        return {"status": "unavailable", "reason": "Held-out card test has too few matches"}
    home, away, _ = model.predict(home_id, away_id)
    total = home + away
    with (folder / "events_2026-27.csv").open(encoding="utf-8", newline="") as file:
        match_teams = {row["tff_match_id"]: (row["home_id"], row["away_id"])
                       for row in csv.DictReader(file) if row["status"] == "complete"}
    card_counts: Counter[tuple[str, str, str]] = Counter()
    with players_path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            teams = match_teams.get(row["tff_match_id"])
            if teams and row["type"] == "yellow" and row["player_id"]:
                team_id = teams[0] if row["side"] == "home" else teams[1]
                card_counts[team_id, row["player_id"], row["player"]] += 1
    card_candidates = {}
    for side, team_id in (("home", home_id), ("away", away_id)):
        ranked = sorted(((name, count) for (team, _, name), count in card_counts.items()
                         if team == team_id), key=lambda item: (-item[1], item[0]))[:3]
        card_candidates[side] = [{"player": name, "season_yellow": count}
                                 for name, count in ranked]
    detail_gaps = sum(count for status, count in artifact["current_coverage"].items()
                      if status != "complete")
    return {"status": "research_model", "expected_yellow": {
                "home": round(home, 2), "away": round(away, 2), "total": round(total, 2)},
            "total_yellow": {f"over_{line}_5": round(poisson_at_least(total, line + 1), 4)
                             for line in (2, 3, 4, 5)},
            "latest_card_result": str(model.last_date), "staleness_days": age,
            "current_season_detail_gaps": detail_gaps,
            "historical_test": {"matches": test["matches"],
                                "poisson_log_loss": round(test["poisson_log_loss"], 4),
                                "baseline_log_loss": round(test["baseline_log_loss"], 4),
                                "over_4_5_brier": round(test["over_4_5_brier"], 4)},
            "player_candidates": card_candidates,
            "player_candidate_note": "Season yellow-card ranking only; no lineup or player-card probability",
            "scope_note": "Unvalidated market forecast; no referee, lineup or player card features"}


def format_forecast_text(output: dict) -> str:
    """Render the supported markets as a readable match report."""
    pct = lambda value: f"%{100 * value:.1f}"
    scores = output["top_scores"][:3]
    score_list = ", ".join(f"{item['home']}-{item['away']} ({pct(item['probability'])})"
                           for item in scores)
    p = output["probabilities"]
    lines = [f"{output['league']} | {output['date']} | {output['home']} - {output['away']}",
             f"En olası tekil skorlar: {score_list}",
             (f"Beklenen gol: {output['home']} {output['expected_goals']['home']:.2f}, "
              f"{output['away']} {output['expected_goals']['away']:.2f}; "
              f"toplam {sum(output['expected_goals'].values()):.2f}"),
             (f"Maç sonucu: 1 {pct(p['home_win'])} | X {pct(p['draw'])} | "
              f"2 {pct(p['away_win'])}"),
             (f"Toplam gol: 1,5 üst {pct(output['total_goals']['over_1_5'])} | "
              f"2,5 üst {pct(output['total_goals']['over_2_5'])} | "
              f"3,5 üst {pct(output['total_goals']['over_3_5'])}"),
             (f"KG: Var {pct(output['both_teams_score'])} | "
              f"Yok {pct(1 - output['both_teams_score'])}")]
    if output.get("pending_prior_fixtures"):
        lines.append(f"Üretim anında arada oynanmayı bekleyen {output['pending_prior_fixtures']} "
                     "lig maçı var; sonuçlar geldikten sonra tahmin yenilenmelidir.")
    comparison = output.get("market_comparison")
    if comparison:
        lines.append(f"iddaa oran görüntüsü: {comparison['captured_at']} | {comparison['source_url']}")
        for market, group in comparison["markets"].items():
            margin = group["bookmaker_overround"]
            lines.append(f"{market}: " + (f"tam piyasa, marj {pct(margin)}"
                                          if margin is not None else "kısmi oran listesi"))
            backtest = output.get("comprehensive", {}).get("market_backtest", {})
            if backtest.get("status") == "held_out_2025_26" and market in backtest["markets"]:
                observed = backtest["markets"][market]
                lines.append(f"  2025/26 ileri test log kaybı: model "
                             f"{observed['model_log_loss']:.3f}, basit referans "
                             f"{observed['baseline_log_loss']:.3f} "
                             f"({observed['test_matches']} maç).")
            for selection, item in group["selections"].items():
                lines.append(f"  {selection}: oran {item['decimal_odds']:.2f}; "
                             f"model {pct(item['model_probability'])}; "
                             f"başabaş {pct(item['break_even_probability'])}; "
                             f"model farkı {pct(item['model_minus_break_even'])}")
        lines.append("Oran karşılaştırması araştırma amaçlıdır; piyasa karşısında üstünlük doğrulanmadı.")
    candidates = output.get("scorer_candidates", {})
    if candidates.get("status") == "candidate_ranking":
        for side, team in (("home", output["home"]), ("away", output["away"])):
            names = ", ".join(f"{row['player']} ({row['season_goals']} gol"
                              f"{' ; ilk 11' if row.get('confirmed_starter') else ''})"
                              for row in candidates[side]) or "kaynaklı uygun aday yok"
            lines.append(f"Golcü adayları — {team}: {names}")
        lines.append("Golcü listesi sezon gol sıralamasıdır; kadro ve gol atma olasılığı doğrulanmadı.")
    else:
        lines.append(f"Golcü adayları: üretilemedi ({candidates.get('reason', 'veri yok')}).")
    cards = output.get("yellow_cards", {})
    if cards.get("status") == "research_model":
        expected = cards["expected_yellow"]
        lines.append(f"Sarı kart: beklenen {expected['home']:.2f} + {expected['away']:.2f} "
                     f"= {expected['total']:.2f}; 4,5 üst {pct(cards['total_yellow']['over_4_5'])}.")
        for side, team in (("home", output["home"]), ("away", output["away"])):
            ranked = cards["player_candidates"][side]
            if ranked:
                names = ", ".join(f"{row['player']} ({row['season_yellow']} sarı"
                                  f"{' ; ilk 11' if row.get('confirmed_starter') else ''})"
                                  for row in ranked)
                lines.append(f"Kart adayları — {team}: {names}")
        lines.append("Kart modeli araştırma düzeyindedir; hakem ve kadro etkisi yok, bahis üstünlüğü test edilmedi.")
        lines.append(f"Kart verisi: son tamamlanan detay {cards['latest_card_result']}; "
                     f"güncel sezonda eksik olay detayı {cards['current_season_detail_gaps']}.")
    else:
        lines.append(f"Sarı kart: tahmin üretilemedi ({cards.get('reason', 'veri yok')}).")
    corners = output.get("corners", {})
    if corners.get("status") == "statistical_context":
        lines.append(corners["summary_text"])
        lines.append(corners["scope_note"])
    context = output.get("match_context")
    if context:
        home_form = context["home_last_8_home"]
        away_form = context["away_last_8_away"]
        meetings = context["head_to_head_last_5"]
        lines.append(f"İç saha geçmişi: son {home_form['matches']} maçta "
                     f"{home_form['wins']}G {home_form['draws']}B {home_form['losses']}M; "
                     f"gol {home_form['goals_for']}-{home_form['goals_against']}.")
        lines.append(f"Deplasman geçmişi: son {away_form['matches']} maçta "
                     f"{away_form['wins']}G {away_form['draws']}B {away_form['losses']}M; "
                     f"gol {away_form['goals_for']}-{away_form['goals_against']}.")
        if meetings:
            shown = ", ".join(f"{row['date']} {row['home']} {row['score']} {row['away']}"
                              for row in meetings[:3])
            lines.append(f"Son karşılaşmalar: {shown}.")
        else:
            lines.append("Önceki karşılaşma: doğrulanmış geçmişte yok.")
        schedule = context.get("schedule")
        if schedule:
            home_rest = schedule["home_rest_days"]
            away_rest = schedule["away_rest_days"]
            lines.append("Lig takvimi: son lig maçından bu yana "
                         f"{output['home']} {home_rest if home_rest is not None else 'bilinmiyor'} gün, "
                         f"{output['away']} {away_rest if away_rest is not None else 'bilinmiyor'} gün; "
                         "son 14 günde kayıtlı lig maçı "
                         f"{schedule['home_league_matches_14d']}-"
                         f"{schedule['away_league_matches_14d']}.")
            expanded = context.get("all_competition_schedule", {})
            mapped = any(expanded.get(side, {}).get("status") in ("partial", "uncertain")
                         for side in ("home", "away"))
            if mapped:
                for side, team in (("home", output["home"]), ("away", output["away"])):
                    record = expanded.get(side, {})
                    if record.get("status") in ("partial", "uncertain"):
                        parts = ["Lig"]
                        if record.get("uefa_alias_status") == "mapped":
                            parts.append("UEFA")
                        if expanded.get("cup_status") == "partial_current_season":
                            parts.append("Türkiye Kupası")
                        days = record["days_since_last_completed"]
                        lines.append(f"{' + '.join(parts)} kaydı — {team}: son tamamlanan maç "
                                     f"{record['last_completed_match']}; aradan "
                                     f"{days if days is not None else 'belirsiz'} gün; "
                                     f"son 14 günde en az {record['completed_matches_14d_min']} maç.")
                        if record["unresolved_continental_fixtures_14d"]:
                            lines.append(f"{team}: skoru doğrulanmamış eski UEFA fikstürü var; "
                                         "dinlenme süresi kesin değil.")
                        if record.get("unresolved_cup_fixtures_14d"):
                            lines.append(f"{team}: skoru doğrulanmamış eski kupa fikstürü var; "
                                         "dinlenme süresi kesin değil.")
                lines.append("UEFA sonuçlarının tümü bağımsız doğrulanmış değildir; kupa kapsamı mevcut sezonla sınırlıdır. "
                             "Sayısal yorgunluk düzeltmesi uygulanmıyor.")
            else:
                lines.append("Kupa, Avrupa ve millî maçlar bu yük hesabında yok; "
                             "sayısal yorgunluk düzeltmesi uygulanmıyor.")
        lines.extend(national_workload_lines(output))
        test = context.get("tested_adjustment")
        if test and not test["active_in_score_forecast"]:
            lines.append("Önceki karşılaşma ve saha formu ek ağırlığı tarihsel testte iyileşmedi; "
                         "skor yüzdeleri bu gözleme göre değiştirilmedi.")
        lineup_test = context.get("official_lineup_test")
        if lineup_test and not lineup_test["active_in_score_forecast"]:
            lines.append("Resmî ilk 11'in geçmiş oyuncu gollerinden türetilen basit etkisi "
                         "doğrulamada fayda sağlamadı; temel skor yüzdelerine uygulanmıyor.")
        player_test = context.get("player_context_test")
        if player_test and not player_test["active_in_score_forecast"]:
            lines.append("Oyuncuların önceki maç gol farkıyla ilişkisi de doğrulamada sıfır "
                         "ağırlık seçti; sakatlık ve ilk 11 için otomatik skor çarpanı kapalı.")
    news = output.get("team_news")
    if news and news.get("status") == "provided":
        lines.append("Kadro kaynak bağlantıları dosyadan alındı; içerikleri otomatik doğrulanmadı.")
        for entry in news["entries"]:
            lines.append(f"Kadro bilgisi — {entry['team']}: {entry['player']} "
                         f"({entry['status']}); kaynak {entry['source_url']}.")
        scenario = news.get("scenario")
        if scenario:
            p = scenario["probabilities"]
            lines.append(f"Kadro varsayımı senaryosu (test edilmemiş): "
                         f"1 {pct(p['home_win'])} | X {pct(p['draw'])} | 2 {pct(p['away_win'])}; "
                         f"KG {pct(scenario['both_teams_score'])}.")
        player_model = news.get("player_model", {})
        if player_model.get("status") == "not_validated":
            lines.append("Kaynaklı ilk 11 eşleşti, fakat oyuncu modeli ileri testten geçmedi; "
                         "sayısal oyuncu etkisi uygulanmadı.")
        elif player_model.get("status") in ("incomplete_lineup", "missing_player_ids",
                                            "insufficient_player_history", "invalid_lineup",
                                            "unverified_confirmed_source"):
            lines.append("Oyuncu etkisi hesaplanamadı: " + player_model.get("reason", "yeterli oyuncu geçmişi yok"))
        elif player_model.get("status") == "validated_conditional_forecast":
            if player_model["apply_to_main_forecast"]:
                lines.append("Doğrulanmış ilk 11 oyuncu düzeltmesi ana yüzdelere uygulandı.")
            else:
                p = player_model["probabilities"]
                lines.append(f"Beklenen ilk 11 koşullu senaryosu: 1 {pct(p['home_win'])} | "
                             f"X {pct(p['draw'])} | 2 {pct(p['away_win'])}; "
                             "ana yüzdeler doğrulanmış kadro gelene kadar değişmedi.")
    else:
        lines.append("Sakatlık, ceza ve beklenen ilk 11: kaynaklı maç önü girişi yok.")
    environment = output.get("environment", {})
    if environment.get("status") == "source_bound_observation":
        weather = environment["weather"]
        pitch = environment["pitch"]
        surface = {"grass": "çim", "hybrid": "hibrit çim", "artificial": "suni",
                   "unknown": "bilinmiyor"}.get(pitch["surface"], "bilinmiyor")
        condition = {"dry": "kuru", "wet": "ıslak", "waterlogged": "su birikmiş",
                     "snowy": "karlı", "unknown": "bilinmiyor"}.get(pitch["condition"], "bilinmiyor")
        lines.append(f"Maç saati hava tahmini: {weather['temperature_c']:.1f}°C, "
                     f"yağış {weather['precipitation_mm']:.1f} mm/saat, "
                     f"rüzgâr {weather['wind_kmh']:.1f} km/saat; "
                     f"zemin {surface}, saha durumu {condition}.")
        lines.append("Hava stadyum ölçümü değildir; test edilmiş hava/zemin gol düzeltmesi yok.")
    else:
        lines.append("Hava ve saha koşulu: kaynaklı maç önü gözlem dosyası yok.")
    events = output.get("event_data", {})
    if events.get("status") == "historical_research_only":
        lines.append(f"xG, şut ve korner: {events['season']} için {events['verified_event_matches']} "
                     "doğrulanmış olay maçı ve tarihsel modeller var; güncel sezon verisi yok.")
    else:
        lines.append("Şut ve xG: bu lig için tam olay kaynağı ve test edilmiş model yok.")
    lines.append(f"Veri: son skor {output['latest_result']}; önceki skorsuz fikstür "
                 f"{output['earlier_fixtures_without_scores']}.")
    test = output.get("comprehensive", {}).get("historical_test")
    if test:
        lines.append(f"Skor modeli testi ({test['season']}, {test['matches']} maç): "
                     f"1-X-2 log kaybı {test['one_x_two_log_loss']:.3f}; "
                     f"lig referansı {test['baseline_log_loss']:.3f}.")
    if cards.get("status") == "research_model":
        test = cards["historical_test"]
        lines.append(f"Kart modeli testi ({test['matches']} maç): log kaybı "
                     f"{test['poisson_log_loss']:.3f}; lig referansı "
                     f"{test['baseline_log_loss']:.3f}.")
    if "research demonstration only" in output["warning"]:
        lines.append("Uyarı: eksik veya eski veri nedeniyle yalnız araştırma gösterimi.")
    credit = output.get("match_context", {}).get("all_competition_schedule", {}).get("attribution_html")
    if credit:
        lines.append(credit)
    return "\n".join(lines)


def national_workload_lines(output: dict) -> list[str]:
    record = output.get("match_context", {}).get("national_player_workload", {})
    if record.get("status") != "partial_observed_player_workload":
        return []
    lines = []
    for side in ("home", "away"):
        team = record.get(side, {})
        if "lineup_date" not in team:
            continue
        lines.append(f"Millî maç yükü — {output[side]}: {team['lineup_date']} tarihli kayıtlı ilk 11'de "
                     f"Türkiye A Millî Takımı için gözlenen süre son 14 günde {team['observed_minutes_14d']}, "
                     f"son 28 günde {team['observed_minutes_28d']} oyuncu-dakika. "
                     f"{team['players_without_national_coverage']} oyuncunun millî yükü kapsam dışında.")
        for player in team["observed_players"]:
            if player["national_minutes_28d"]:
                lines.append(f"  {player['player']}: son 14/28 gün "
                             f"{player['national_minutes_14d']}/{player['national_minutes_28d']} dakika; "
                             f"son millî maç {player['last_national_appearance']}.")
    lines.append("Millî yük yalnız Türkiye A maçlarında, 90 dakika üzerinden duraklama süreleri hariç ölçüldü; "
                 "gelecek ilk 11 ve diğer ülkelerdeki oyuncu yükü doğrulanmadı.")
    return lines


def format_forecast_markdown(output: dict) -> str:
    """Create an evidence-bound narrative from the forecast JSON."""
    pct = lambda value: f"%{100 * value:.1f}"
    p = output["probabilities"]
    scores = ", ".join(f"{row['home']}-{row['away']} ({pct(row['probability'])})"
                       for row in output["top_scores"][:3])
    lines = [f"# {output['home']} – {output['away']}",
             f"**{output['league']} · {output['date']} · 90 dakika tahmini**", "",
             "## Sayısal tahmin", "",
             "| Gösterge | Değer |", "| --- | ---: |",
             f"| Ev sahibi / beraberlik / deplasman | {pct(p['home_win'])} / {pct(p['draw'])} / {pct(p['away_win'])} |",
             f"| Beklenen gol | {output['expected_goals']['home']:.2f} – {output['expected_goals']['away']:.2f} |",
             f"| 2,5 gol üstü | {pct(output['total_goals']['over_2_5'])} |",
             f"| KG Var | {pct(output['both_teams_score'])} |",
             f"| En olası tekil skorlar | {scores} |", "",
             "## Maç bağlamı", ""]
    if output.get("pending_prior_fixtures"):
        lines.append(f"- Üretim anında arada oynanmayı bekleyen {output['pending_prior_fixtures']} "
                     "lig maçı var; sonuçlar geldikten sonra tahmin yenilenmelidir.")
    comparison = output.get("market_comparison")
    if comparison:
        market_lines = ["## iddaa oran karşılaştırması", "",
                        f"[Kaynak]({comparison['source_url']}) · {comparison['captured_at']}", "",
                        "| Piyasa | Seçim | Oran | Model | Başabaş | Model farkı |",
                        "| --- | --- | ---: | ---: | ---: | ---: |"]
        for market, group in comparison["markets"].items():
            for selection, item in group["selections"].items():
                market_lines.append(
                    f"| {market} | {selection} | {item['decimal_odds']:.2f} | "
                    f"{pct(item['model_probability'])} | "
                    f"{pct(item['break_even_probability'])} | "
                    f"{pct(item['model_minus_break_even'])} |")
        market_lines.extend(["", "Model farkı bahis getirisi kanıtı değildir; "
                             "oranlar ve kadro haberleri değişebilir.", ""])
        backtest = output.get("comprehensive", {}).get("market_backtest", {})
        if backtest.get("status") == "held_out_2025_26":
            for market in comparison["markets"]:
                if market not in backtest["markets"]:
                    continue
                observed = backtest["markets"][market]
                market_lines.append(
                    f"{market}: 2025/26 ileri test log kaybı "
                    f"{observed['model_log_loss']:.3f} (model) / "
                    f"{observed['baseline_log_loss']:.3f} (basit referans), "
                    f"{observed['test_matches']} maç.  ")
            market_lines.append("")
        lines[-2:-2] = market_lines
    context = output.get("match_context", {})
    if context:
        home_form = context["home_last_8_home"]
        away_form = context["away_last_8_away"]
        lines.append(f"- Son {home_form['matches']} iç saha maçında {output['home']}: "
                     f"{home_form['wins']} galibiyet, {home_form['draws']} beraberlik, "
                     f"{home_form['losses']} mağlubiyet; gol {home_form['goals_for']}-{home_form['goals_against']}.")
        lines.append(f"- Son {away_form['matches']} deplasman maçında {output['away']}: "
                     f"{away_form['wins']} galibiyet, {away_form['draws']} beraberlik, "
                     f"{away_form['losses']} mağlubiyet; gol {away_form['goals_for']}-{away_form['goals_against']}.")
        meetings = context["head_to_head_last_5"]
        if meetings:
            prior = "; ".join(f"{row['date']} {row['home']} {row['score']} {row['away']}"
                              for row in meetings[:3])
            lines.append(f"- Son karşılaşmalardan üçü: {prior}")
        expanded = context.get("all_competition_schedule", {})
        if expanded.get("status") == "partial_current_season":
            for side, team in (("home", output["home"]), ("away", output["away"])):
                record = expanded.get(side, {})
                if record.get("status") in ("partial", "uncertain"):
                    parts = ["lig"]
                    if record.get("uefa_alias_status") == "mapped":
                        parts.append("UEFA")
                    if expanded.get("cup_status") == "partial_current_season":
                        parts.append("Türkiye Kupası")
                    rest = record["days_since_last_completed"]
                    lines.append(f"- {team}: {' + '.join(parts)} kayıtlarında son tamamlanan maç "
                                 f"{record['last_completed_match']}; "
                                 f"{rest if rest is not None else 'belirsiz'} gün önce. "
                                 f"Son 14 günde en az {record['completed_matches_14d_min']} maç.")
            lines.append("- UEFA sonuçlarının tümü bağımsız doğrulanmış değildir; kupa kapsamı mevcut sezonla sınırlıdır. "
                         "Sayısal yorgunluk düzeltmesi kapalıdır.")
        lines.extend("- " + line.strip() for line in national_workload_lines(output))
    corners = output.get("corners", {})
    if corners.get("status") == "statistical_context":
        exp = corners["expected_corners"]
        lines.append(f"- **Korner (İstatistiki Beklenti):** Toplam ~{exp['rounded_estimate']} korner "
                     f"(Ev {exp['home']:.1f} + Dep {exp['away']:.1f} = {exp['total']:.1f}). "
                     f"9,5 Üst olasılığı %{corners['total_corners']['over_9_5']*100:.1f}.")
        lines.append(f"  *{corners['scope_note']}*")
    events = output.get("event_data", {})
    if events.get("status") == "historical_research_only":
        lines.append(f"- xG, şut ve korner için {events['season']} tarihli "
                     f"{events['verified_event_matches']} doğrulanmış olay maçı ve araştırma modeli var. "
                     "Güncel sezon olay verisi olmadığı için bu maça olay tahmini eklenmedi.")
    news = output.get("team_news", {})
    if news.get("status") == "provided":
        for team in (output["home"], output["away"]):
            starters = [entry["player"] for entry in news["entries"]
                        if entry["team"] == team and entry["status"] == "confirmed_starter"]
            if starters:
                lines.append(f"- {team} doğrulanmış ilk 11: {', '.join(starters)}.")
            expected = [entry["player"] for entry in news["entries"]
                        if entry["team"] == team and entry["status"] == "expected_starter"]
            if expected:
                lines.append(f"- {team} kaynaklı beklenen ilk 11: {', '.join(expected)}.")
        for entry in news["entries"]:
            if entry["status"] in ("injured", "suspended", "doubtful"):
                lines.append(f"- {entry['team']}: {entry['player']} — {entry['status']} "
                             f"([kaynak]({entry['source_url']})).")
    else:
        lines.append("- Sakatlık, ceza ve beklenen ilk 11 için kaynaklı maç önü girişi bulunmuyor.")
    environment = output.get("environment", {})
    if environment.get("status") == "source_bound_observation":
        weather = environment["weather"]
        lines.append(f"- [Hava tahmini]({weather['source_url']}) "
                     f"({environment['as_of']} gözlemi): "
                     f"{weather['temperature_c']:.1f}°C, "
                     f"{weather['precipitation_mm']:.1f} mm/saat yağış, "
                     f"{weather['wind_kmh']:.1f} km/saat rüzgâr. "
                     "Bu, stadyum içi ölçüm değildir.")
        if environment.get("licence"):
            lines.append(f"- Hava verisi lisansı: {environment['licence']}.")
        pitch = environment["pitch"]
        if pitch.get("source_url"):
            surface = {"grass": "çim", "hybrid": "hibrit çim", "artificial": "suni",
                       "unknown": "bilinmiyor"}.get(pitch["surface"], "bilinmiyor")
            condition = {"dry": "kuru", "wet": "ıslak", "waterlogged": "su birikmiş",
                         "snowy": "karlı", "unknown": "bilinmiyor"}.get(pitch["condition"], "bilinmiyor")
            lines.append(f"- [Zemin kaynağı]({pitch['source_url']}): "
                         f"tür {surface}; maç anındaki durum {condition}.")
    lines.extend(["", "## Modelin sınırları", "",
                  "Geçmiş karşılaşma, dinlenme ve hava bilgisi bağlam olarak gösterilir. "
                  "Bunların sayısal gol etkisi mevcut tarihsel testlerle doğrulanmadığı için "
                  "temel skor yüzdelerine eklenmedi."])
    test = output.get("comprehensive", {}).get("historical_test")
    if test:
        lines.append(f"Skor modelinin {test['season']} ileri testinde "
                     f"{test['matches']} maç için 1-X-2 log kaybı "
                     f"{test['one_x_two_log_loss']:.3f}; lig referansı "
                     f"{test['baseline_log_loss']:.3f}.")
    cards = output.get("yellow_cards", {})
    if cards.get("status") == "research_model":
        lines.append(f"Sarı kart araştırma modeli toplam {cards['expected_yellow']['total']:.2f} "
                     f"kart bekliyor; 4,5 üst olasılığı "
                     f"{pct(cards['total_yellow']['over_4_5'])}. "
                     "Oyuncu, hakem ve kadro etkisi bu sayısal kart hesabında yok.")
    if news.get("scenario"):
        scenario = news["scenario"]["probabilities"]
        lines.append(f"Kadro etki varsayımı ayrıca bir senaryo üretir: "
                     f"1/X/2 {pct(scenario['home_win'])} / {pct(scenario['draw'])} / "
                     f"{pct(scenario['away_win'])}. Bu varsayımsal katsayılar test edilmedi.")
    player_test = context.get("player_context_test", {})
    if player_test and not player_test["active_in_score_forecast"]:
        lines.append("Oyuncu gol katkısı ve ilk 11 gol farkı deneyleri ileri testte "
                     "güvenilir iyileşme göstermedi; sayısal oyuncu düzeltmesi kapalı.")
    player_model = news.get("player_model", {})
    if player_model.get("status") == "not_validated":
        lines.append("Kaynaklı ilk 11 alındı, ancak oyuncu modeli doğrulanmadığı için "
                     "ana olasılıklar değiştirilmedi.")
    credit = output.get("match_context", {}).get("all_competition_schedule", {}).get("attribution_html")
    if credit:
        lines.extend(["", credit])
    return "\n".join(lines) + "\n"


def prior_fixture_gaps(fixtures: list[dict], forecast_date: date,
                       today: date, target: dict | None = None) -> tuple[int, int, int]:
    """Separate overdue score gaps from games still pending at forecast creation.

    A forecast made today cannot contain the results of intervening future
    fixtures. Date-only checks treat today's fixtures as pending, just as the
    same-day forecast path does; target kickoff verification remains separate.
    """
    missing = pending = postponed = 0
    for row in fixtures:
        if target is not None and (row.get("date"), row.get("home"), row.get("away")) == (
                target.get("date"), target.get("home"), target.get("away")):
            continue
        if row["date"] >= str(forecast_date):
            continue
        if row.get("quality_flag") == "postponed":
            postponed += 1
        elif not row["ft_home"]:
            if row["date"] < str(today):
                missing += 1
            else:
                pending += 1
    return missing, pending, postponed


def is_scheduled_break(fixtures: list[dict], target: dict | None, latest: date,
                       forecast_date: date, today: date, missing_prior: int) -> bool:
    """Allow >14-day gaps only across official calendar breaks when no earlier scores are missing."""
    if target is None or missing_prior > 0:
        return False
    unplayed = [
        date.fromisoformat(row["date"])
        for row in fixtures
        if not row["ft_home"] and row.get("quality_flag") != "postponed"
    ]
    if not unplayed:
        return False
    first_unplayed = min(unplayed)
    target_listed_date = date.fromisoformat(target["date"])
    if first_unplayed <= latest:
        return False
    if first_unplayed < today and first_unplayed != target_listed_date:
        return False
    return 0 <= (forecast_date - first_unplayed).days <= 14


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--away", required=True)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--mode", choices=("basic", "comprehensive"), default="basic",
                        help="comprehensive adds score-derived distributions and historical test evidence")
    parser.add_argument("--format", choices=("json", "text", "markdown"), default="json",
                        help="text or markdown renders a readable comprehensive report")
    parser.add_argument("--allow-stale", action="store_true",
                        help="Research only: show a forecast even when current-season results are missing")
    parser.add_argument("--team-news", type=Path,
                        help="Timestamped, sourced lineup/injury/suspension JSON for a separate scenario")
    parser.add_argument("--environment-file", type=Path,
                        help="Timestamped weather forecast and pitch metadata JSON")
    parser.add_argument("--odds-file", type=Path,
                        help="Fresh fixture-bound iddaa.com decimal odds snapshot JSON")
    parser.add_argument("--include-distribution", action="store_true",
                        help="Include exact score probabilities and provenance for archiving")
    parser.add_argument("--kickoff-evidence", type=Path,
                        help="Validated pre-match provider snapshot JSON proving future kickoff")
    args = parser.parse_args()
    try:
        data_generation = generation_token(ROOT)
    except ValueError as error:
        parser.error(str(error))
    full = (args.mode == "comprehensive" or args.format in ("text", "markdown")
            or args.team_news is not None or args.environment_file is not None
            or args.odds_file is not None)
    is_tff = args.league in ("Türkiye 1. Lig", "Süper Lig")
    if is_tff:
        tff_slug = "tff_1lig" if args.league == "Türkiye 1. Lig" else "tff_superlig"
        model_path = ROOT / "data/model" / f"{tff_slug}_model.json"
        model_bytes = model_path.read_bytes()
        artifact = json.loads(model_bytes)
        source = ROOT / "data" / tff_slug / "matches_verified.csv"
        state = artifact["state"]
        metrics_path = ROOT / "data/model" / f"{tff_slug}_metrics.json"
    else:
        model_path = ROOT / "data/model/goal_model.json"
        model_bytes = model_path.read_bytes()
        artifact = json.loads(model_bytes)
        source = ROOT / "data/matches_curated.csv"
        if args.league not in artifact["leagues"]:
            parser.error("This league has no tested model in the current artifact")
        state = artifact["leagues"][args.league]
        metrics_path = ROOT / "data/model/metrics.json"
    if hashlib.sha256(source.read_bytes()).hexdigest() != artifact["data_sha256"]:
        parser.error("Model and source data versions differ; rebuild the model first")
    with source.open(encoding="utf-8", newline="") as file:
        league_fixtures = [row for row in csv.DictReader(file)
                           if row["competition"] == args.league and row["season"] == "2026-27"]
    fixture = [row for row in league_fixtures
               if row["date"] == str(args.date) and row["home"] == args.home
               and row["away"] == args.away]
    if is_tff and not fixture:
        parser.error("TFF fixture is not in the pinned 2026/27 source; a stable club ID is required")
    if not fixture and not args.allow_stale:
        parser.error("Fixture is not in the pinned 2026/27 source; verify date and team names")
    if fixture and fixture[0]["ft_home"]:
        parser.error("Fixture already has a recorded result")
    kickoff_passed = False
    scheduled = None
    kickoff_evidence = None
    if args.kickoff_evidence is not None and fixture:
        try:
            raw_ev = json.loads(args.kickoff_evidence.read_text(encoding="utf-8"))
            kickoff_evidence = verified_provider_kickoff(raw_ev, fixture[0])
        except (ValueError, KeyError, OSError) as error:
            parser.error(f"Invalid kickoff evidence: {error}")
        scheduled = datetime.fromisoformat(kickoff_evidence["kickoff_utc"])
        kickoff_passed = scheduled <= datetime.now(ZoneInfo("UTC"))
        if kickoff_passed and not args.allow_stale:
            parser.error("Fixture kickoff has passed or its timezone is unverified")
    elif fixture and not is_tff and args.date <= datetime.now(ZoneInfo("Europe/Istanbul")).date():
        try:
            kickoff_evidence = verified_kickoff(fixture[0])
            if kickoff_evidence is None:
                kickoff_evidence = verified_odds_log_kickoff(fixture[0])
        except ValueError as error:
            parser.error(str(error))
        if kickoff_evidence:
            scheduled = datetime.fromisoformat(kickoff_evidence["kickoff_utc"])
            kickoff_passed = scheduled <= datetime.now(ZoneInfo("UTC"))
        elif (args.league == "Ligue 1" and fixture[0]["fixture_date_origin"] == "Ligue 1 official"
                and fixture[0]["time"]):
            scheduled = datetime.fromisoformat(f"{fixture[0]['date']}T{fixture[0]['time']}").replace(
                tzinfo=ZoneInfo("Europe/Paris"))
            kickoff_passed = scheduled <= datetime.now(ZoneInfo("Europe/Paris"))
        else:
            # OpenFootball's time field has no verified timezone.
            kickoff_passed = True
        if kickoff_passed and not args.allow_stale:
            parser.error("Fixture kickoff has passed or its timezone is unverified")
    if is_tff and fixture:
        kickoff = fixture[0].get("time", "")
        if not kickoff and not args.allow_stale:
            parser.error("TFF fixture has no verified kickoff time")
        if kickoff:
            scheduled = datetime.fromisoformat(f"{fixture[0]['date']}T{kickoff}").replace(
                tzinfo=ZoneInfo("Europe/Istanbul"))
            kickoff_passed = scheduled <= datetime.now(ZoneInfo("Europe/Istanbul"))
            if kickoff_passed and not args.allow_stale:
                parser.error("TFF kickoff time has passed; wait for the official result")
    if is_tff and fixture and not fixture[0]["home_id"]:
        parser.error("TFF fixture lacks a stable club ID")
    latest = date.fromisoformat(state["last_date"])
    effective_date = (scheduled.astimezone(ZoneInfo("Europe/Istanbul")).date()
                      if (scheduled and not is_tff) else args.date)
    if effective_date <= latest:
        parser.error(f"Forecast date must follow the model's latest result date ({latest}); "
                     "same-day kickoff order is not verified")
    age = (effective_date - latest).days
    generated_at = datetime.now(ZoneInfo("Europe/Istanbul"))
    target_row = fixture[0] if fixture else None
    missing_prior, pending_prior, postponed_prior = prior_fixture_gaps(
        league_fixtures, effective_date, generated_at.date(), target=target_row)
    if missing_prior and not args.allow_stale:
        parser.error(f"{missing_prior} earlier 2026/27 fixtures have no scores in the source; update data first. "
                     "Use --allow-stale only for a research demonstration")
    on_scheduled_break = is_scheduled_break(
        league_fixtures, target_row, latest, effective_date, generated_at.date(), missing_prior)
    stale_gap = age > 14 and not on_scheduled_break
    if stale_gap and not args.allow_stale:
        parser.error(f"Latest result is {age} days old ({latest}); update current-season data first. "
                     "Use --allow-stale only for a research demonstration")
    model = restore_state(state)
    model_home = fixture[0]["home_id"] if is_tff and fixture else args.home
    model_away = fixture[0]["away_id"] if is_tff and fixture else args.away
    unknown = [name for name, key in ((args.home, model_home), (args.away, model_away))
               if key not in model.teams]
    if unknown and not args.allow_stale:
        parser.error(f"No historical team state for {unknown}; research mode is required")
    row = {"match_date": effective_date, "home": model_home, "away": model_away}
    probabilities, _, expected_home, expected_away = model.predict(row)
    probabilities, scores = calibrated_score_probabilities(expected_home, expected_away,
                                                            artifact["temperature"])
    def chance(predicate) -> float:
        return round(sum(prob for home, away, prob in scores if predicate(home, away)), 4)
    totals = {f"over_{line}_5": chance(lambda home, away, threshold=line: home + away >= threshold + 1)
              for line in (0, 1, 2, 3)}
    output = {"league": args.league, "date": str(args.date), "home": args.home, "away": args.away,
              "model": artifact["model"], "latest_result": str(latest),
              "fixture_date_origin": ("TFF official" if is_tff else fixture[0]["fixture_date_origin"])
                                     if fixture else "unverified",
              "staleness_days": age, "unknown_teams": unknown,
              "earlier_fixtures_without_scores": missing_prior,
              "forecast_generated_at": generated_at.isoformat(),
              "pending_prior_fixtures": pending_prior,
              "earlier_officially_postponed_fixtures": postponed_prior,
              "expected_goals": {"home": round(expected_home, 3), "away": round(expected_away, 3)},
              "probabilities": {"home_win": round(probabilities[0], 4),
                                "draw": round(probabilities[1], 4),
                                "away_win": round(probabilities[2], 4)},
              "double_chance": {"home_or_draw": round(probabilities[0] + probabilities[1], 4),
                                "away_or_draw": round(probabilities[1] + probabilities[2], 4),
                                "either_team_wins": round(probabilities[0] + probabilities[2], 4)},
              "total_goals": totals,
              "both_teams_score": chance(lambda home, away: home > 0 and away > 0),
              "clean_sheet": {"home": chance(lambda home, away: away == 0),
                              "away": chance(lambda home, away: home == 0)},
              "win_by_two_or_more": {"home": chance(lambda home, away: home - away >= 2),
                                     "away": chance(lambda home, away: away - home >= 2)},
              "top_scores": [{"home": home, "away": away, "probability": round(prob, 4)}
                             for home, away, prob in sorted(scores, key=lambda item: item[2], reverse=True)
                             [:10 if full else 5]],
              "warning": ("Current-season data are incomplete, stale or kickoff has passed; research demonstration only"
                          if stale_gap or missing_prior or not fixture or kickoff_passed or unknown
                          or (is_tff and fixture and not fixture[0].get("time"))
                          else "Research baseline; team news, injuries and corners are absent")}
    if on_scheduled_break and age > 14:
        output["scheduled_break"] = True
    if kickoff_evidence:
        output["kickoff_verification"] = kickoff_evidence
    if is_tff:
        output["source_terms"] = "TFF attributed non-commercial research"
        output["historical_test"] = {"matches": artifact["test_matches"],
                                     "log_loss": artifact["test_log_loss"],
                                     "baseline_log_loss": artifact["test_baseline_log_loss"]}
    if full:
        report = json.loads(metrics_path.read_text(encoding="utf-8"))
        selected = report["selected_on_validation"]
        if (report["model"] != artifact["model"]
                or selected["prior_goals"] != state["prior_goals"]
                or selected["half_life_days"] != state["half_life_days"]
                or selected["temperature"] != artifact["temperature"]):
            parser.error("Historical test report and model versions differ; rebuild the model first")
        metrics = report["test"]["leagues"][args.league]
        output["mode"] = "comprehensive"
        try:
            output["event_data"] = event_model_context(args.league)
        except ValueError as error:
            parser.error(str(error))
        output["comprehensive"] = comprehensive_details(
            scores, {"test_season": report["test_season"], **metrics})
        output["comprehensive"]["provenance"] = {
            "model_data_sha256": artifact["data_sha256"],
            "calibration_temperature": artifact["temperature"]}
        output["comprehensive"]["market_backtest"] = market_test_evidence(
            args.league, model_path)
        try:
            output["scorer_candidates"] = scorer_candidates(
                args.league, args.home, args.away, args.date,
                on_scheduled_break=on_scheduled_break)
        except ValueError as error:
            parser.error(str(error))
        try:
            output["yellow_cards"] = card_forecast(
                args.league, model_home, model_away, args.date,
                on_scheduled_break=on_scheduled_break)
        except ValueError as error:
            parser.error(str(error))
        try:
            output["match_context"] = match_context(
                source, args.league, model_home, model_away, args.date, is_tff,
                artifact["data_sha256"])
        except ValueError as error:
            parser.error(str(error))
        output["environment"] = {"status": "unavailable",
                                 "reason": "No source-bound pre-match weather file was supplied"}
        environment_path = args.environment_file
        if environment_path is None and is_tff and fixture:
            automatic = ROOT / "data/environment" / f"{fixture[0]['tff_match_id']}.json"
            if automatic.exists():
                environment_path = automatic
        if environment_path:
            try:
                output["environment"] = load_environment(
                    environment_path, args.league, args.home, args.away, args.date, scheduled)
            except (ValueError, KeyError, OSError) as error:
                parser.error(f"Invalid environment file: {error}")
        output["team_news"] = {"status": "unavailable",
                               "reason": "No sourced pre-match team-news file was supplied"}
        news_path = args.team_news
        if news_path is None and is_tff and fixture:
            official = ROOT / "data/team_news" / f"{fixture[0]['tff_match_id']}_confirmed.json"
            if official.exists():
                news_path = official
        if news_path:
            try:
                news = load_team_news(news_path, args.league, args.home, args.away,
                                      args.date, scheduled)
            except (ValueError, KeyError, OSError) as error:
                parser.error(f"Invalid team-news file: {error}")
            output["team_news"] = {"status": "provided", **news}
            if is_tff:
                try:
                    player_experiment = load_experiment(tff_slug, artifact["data_sha256"])
                    player_scenario = player_lineup_scenario(
                        news, player_experiment, args.home, args.away,
                        model_home, model_away, expected_home, expected_away,
                        artifact["temperature"])
                except (ValueError, KeyError, OSError) as error:
                    parser.error(f"Invalid player context: {error}")
                output["team_news"]["player_model"] = player_scenario
                if player_scenario.get("apply_to_main_forecast"):
                    rates = player_scenario["expected_goals"]
                    apply_validated_player_forecast(
                        output, rates["home"], rates["away"], artifact["temperature"],
                        {"test_season": report["test_season"], **metrics})
                    _, scores = calibrated_score_probabilities(
                        rates["home"], rates["away"], artifact["temperature"])
            if any(value for side in news["impacts"].values() for value in side.values()):
                output["team_news"]["scenario"] = availability_scenario(
                    output["expected_goals"]["home"], output["expected_goals"]["away"],
                    artifact["temperature"], news["impacts"])
            absentees = {(entry["team"], entry["player"].casefold())
                        for entry in news["entries"]
                        if entry["status"] in ("injured", "suspended")}
            confirmed = {
                team: {entry["player"].casefold() for entry in news["entries"]
                       if entry["team"] == team and entry["status"] == "confirmed_starter"}
                for team in (args.home, args.away)}
            candidates = output.get("scorer_candidates", {})
            if candidates.get("status") == "candidate_ranking":
                for side, side_team in (("home", args.home), ("away", args.away)):
                    candidates[side] = [item for item in candidates[side]
                                        if (side_team, item["player"].casefold()) not in absentees]
                    for item in candidates[side]:
                        if confirmed[side_team]:
                            item["confirmed_starter"] = item["player"].casefold() in confirmed[side_team]
            cards = output.get("yellow_cards", {})
            if cards.get("status") == "research_model":
                for side, side_team in (("home", args.home), ("away", args.away)):
                    cards["player_candidates"][side] = [
                        item for item in cards["player_candidates"][side]
                        if (side_team, item["player"].casefold()) not in absentees]
                    for item in cards["player_candidates"][side]:
                        if confirmed[side_team]:
                            item["confirmed_starter"] = item["player"].casefold() in confirmed[side_team]
    if args.odds_file:
        try:
            odds = load_odds(args.odds_file, args.league, args.home, args.away,
                             args.date, scheduled)
            output["market_comparison"] = compare_odds(scores, odds)
        except (ValueError, KeyError, OSError) as error:
            parser.error(f"Invalid odds file: {error}")
    output["corners"] = calculate_corner_expectation(
        args.league, args.home, args.away,
        output["expected_goals"]["home"], output["expected_goals"]["away"])
    if args.include_distribution:
        output["score_distribution"] = scores
        output["fixture"] = fixture[0] if len(fixture) == 1 else None
        output["scheduled_kickoff"] = scheduled.isoformat() if scheduled else None
        code = {name: (ROOT / "scripts" / name).read_text(encoding="utf-8")
                for name in ("train_goal_model.py", "predict_goal.py")}
        output["model_provenance"] = {
            "model_sha256": hashlib.sha256(model_bytes).hexdigest(),
            "model_path": model_path.relative_to(ROOT).as_posix(),
            "model_snapshot": artifact,
            "source": {"path": source.relative_to(ROOT).as_posix(), "sha256": artifact["data_sha256"]},
            "model_source_code": code,
            "model_code_sha256": {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
                                  for name in code},
        }
    try:
        verify_generation(ROOT, data_generation)
    except ValueError as error:
        parser.error(str(error))
    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "text":
        print(format_forecast_text(output))
    elif args.format == "markdown":
        print(format_forecast_markdown(output))
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
