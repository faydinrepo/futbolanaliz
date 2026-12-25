"""Comprehensive Tactical-to-Betting Quantitative Engine.

Translates real-world tactical factors, key absences (defensive absence penalty),
tournament motivation (must-win vs relegated), and early goal volatility into
pure betting market edges across all current UEFA Nations League matches.

Outputs:
- Calibrated xG projections
- True Probabilities & Fair Odds (1/P)
- Market Reference Odds & Expected Value (EV = P * Odds - 1)
- Market Tags: [BANKO], [DEĞERLİ / VALUE], [SÜRPRİZ], [TUZAK] (likely but negative EV), [VETO]
- High-probability and high-EV slip recommendations
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
from typing import Any
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

NATIONAL_COMPETITIONS = {"UEFA Nations League", "UEFA EURO", "Copa América", "FIFA World Cup"}

TURKISH_TO_ENGLISH_NATIONAL = {
    "hollanda": "Netherlands",
    "yunanistan": "Greece",
    "sırbistan": "Serbia",
    "sirbistan": "Serbia",
    "almanya": "Germany",
    "slovenya": "Slovenia",
    "isviçre": "Switzerland",
    "isvicre": "Switzerland",
    "iskoçya": "Scotland",
    "iskocya": "Scotland",
    "kuzey makedonya": "North Macedonia",
    "portekiz": "Portugal",
    "danimarka": "Denmark",
    "norveç": "Norway",
    "norvec": "Norway",
    "galler": "Wales",
    "avusturya": "Austria",
    "irlanda cumhuriyeti": "Republic of Ireland",
    "irlanda": "Republic of Ireland",
    "fransa": "France",
    "türkiye": "Turkey",
    "turkiye": "Turkey",
    "belçika": "Belgium",
    "belcika": "Belgium",
    "italya": "Italy",
    "ispanya": "Spain",
    "ingiltere": "England",
    "hırvatistan": "Croatia",
    "hirvatistan": "Croatia",
    "çekya": "Czech Republic",
    "cekya": "Czech Republic",
    "polonya": "Poland",
    "isveç": "Sweden",
    "isvec": "Sweden",
    "romanya": "Romania",
    "ukrayna": "Ukraine",
    "macaristan": "Hungary",
    "gürcistan": "Georgia",
    "gurcistan": "Georgia",
    "slovakya": "Slovakia",
    "kuzey irlanda": "Northern Ireland",
    "bosna hersek": "Bosnia and Herzegovina",
    "arnavutluk": "Albania",
    "finlandiya": "Finland",
    "izlanda": "Iceland",
    "bulgaristan": "Bulgaria",
    "karadağ": "Montenegro",
    "karadag": "Montenegro",
    "kosova": "Kosovo",
}

GERMAN_TO_ENGLISH_NATIONAL = {
    "Algerien": "Algeria", "Argentinien": "Argentina", "Australien": "Australia",
    "Belgien": "Belgium", "Bosnien-Herzegowina": "Bosnia and Herzegovina",
    "Brasilien": "Brazil", "Curaçao": "Curacao", "DR Kongo": "DR Congo",
    "Deutschland": "Germany", "Ecuador": "Ecuador", "Elfenbeinküste": "Ivory Coast",
    "England": "England", "Frankreich": "France", "Ghana": "Ghana", "Haiti": "Haiti",
    "Irak": "Iraq", "Iran": "Iran", "Japan": "Japan", "Jordanien": "Jordan",
    "Kanada": "Canada", "Kap Verde": "Cape Verde", "Katar": "Qatar",
    "Kolumbien": "Colombia", "Kroatien": "Croatia", "Marokko": "Morocco",
    "Mexiko": "Mexico", "Neuseeland": "New Zealand", "Niederlande": "Netherlands",
    "Norwegen": "Norway", "Panama": "Panama", "Paraguay": "Paraguay",
    "Portugal": "Portugal", "Saudi-Arabien": "Saudi Arabia", "Schottland": "Scotland",
    "Schweden": "Sweden", "Schweiz": "Switzerland", "Senegal": "Senegal",
    "Spanien": "Spain", "Südafrika": "South Africa", "Südkorea": "South Korea",
    "Tschechien": "Czech Republic", "Tunesien": "Tunisia", "Türkei": "Turkey",
    "USA": "United States", "Uruguay": "Uruguay", "Usbekistan": "Uzbekistan",
    "Ägypten": "Egypt", "Österreich": "Austria",
}

STYLE_MATCHUP_MODIFIERS = {
    ("counter", "possession"): 1.04,
    ("possession", "counter"): 0.98,
    ("direct", "counter"): 1.02,
    ("counter", "direct"): 0.99,
    ("possession", "direct"): 1.02,
    ("direct", "possession"): 0.99,
}


@dataclass
class TeamTacticalProfile:
    name: str
    base_att: float          # Hücum gücü endeksi (1.0 = lig/turnuva ortalaması)
    base_def: float          # Savunma zaafiyeti endeksi (1.0 = ortalama, <1.0 = sağlam, >1.0 = zayıf)
    def_absence_penalty: float  # Stoper/kaleci/ön libero eksikliği çarpanı (1.0 = tam kadro, 1.25 = kritik eksik)
    motivation_factor: float    # Motivasyon / hedef çarpanı (1.25 = mutlak galibiyet şart, 0.80 = küme düşmüş/hedefsiz)
    style: str                  # 'counter', 'possession', 'direct', 'balanced'


@dataclass
class MatchFixture:
    match_id: str
    match_date: str
    match_time: str
    league: str
    home_team: TeamTacticalProfile
    away_team: TeamTacticalProfile
    home_pitch_boost: float = 1.15
    tactical_context: str = ""
    market_ref_odds: dict[str, float] = None  # Piyasa referans oranları: {'1': ..., 'X': ..., '2': ..., 'over25': ..., 'btts_yes': ...}


def tau_dixon_coles(x: int, y: int, lambda_val: float, mu_val: float, rho: float = -0.05) -> float:
    """Dixon-Coles adjustment parameter for low score correlations (0-0, 1-0, 0-1, 1-1)."""
    if x == 0 and y == 0:
        return 1.0 - (lambda_val * mu_val * rho)
    elif x == 0 and y == 1:
        return 1.0 + (lambda_val * rho)
    elif x == 1 and y == 0:
        return 1.0 + (mu_val * rho)
    elif x == 1 and y == 1:
        return 1.0 - rho
    return 1.0


def poisson_pmf(k: int, lamb: float) -> float:
    """Compute standard Poisson probability mass function."""
    if lamb <= 0:
        return 1.0 if k == 0 else 0.0
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)


def calculate_tactical_xg(home: TeamTacticalProfile, away: TeamTacticalProfile, home_pitch: float) -> tuple[float, float]:
    """Translate tactical profiles, style matchups, absence penalties and motivation into dynamic xG."""
    # Symmetric base rate avoids double-counting home advantage alongside home_pitch_boost.
    base_rate = 1.20
    home_style_mod = STYLE_MATCHUP_MODIFIERS.get((home.style, away.style), 1.0)
    away_style_mod = STYLE_MATCHUP_MODIFIERS.get((away.style, home.style), 1.0)

    home_xg = base_rate * home.base_att * home_pitch * home.motivation_factor * away.base_def * away.def_absence_penalty * home_style_mod
    away_xg = base_rate * away.base_att * away.motivation_factor * home.base_def * home.def_absence_penalty * away_style_mod

    # Gerçekçi sınırlar (0.25 ile 4.50 arası)
    home_xg = max(0.25, min(4.50, home_xg))
    away_xg = max(0.25, min(4.50, away_xg))

    return home_xg, away_xg


def load_national_matches(before_date: date | None = None) -> list[dict]:
    """Load deduplicated historical international matches strictly before `before_date`."""
    seen: set[tuple[str, str, str]] = set()
    rows: list[dict] = []
    for rel in ("data/national_history/matches.csv", "data/matches_all.csv"):
        path = ROOT / rel
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            for raw in csv.DictReader(handle):
                if raw.get("competition") not in NATIONAL_COMPETITIONS:
                    continue
                fh, fa = raw.get("ft_home", ""), raw.get("ft_away", "")
                if not fh or not fa or not raw.get("date"):
                    continue
                m_date = date.fromisoformat(raw["date"])
                if before_date is not None and m_date >= before_date:
                    continue
                key = (raw["date"], raw["home"], raw["away"])
                if key in seen or raw["home"] == raw["away"]:
                    continue
                seen.add(key)
                rows.append({
                    "match_date": m_date,
                    "home": raw["home"],
                    "away": raw["away"],
                    "goals_home": int(float(fh)),
                    "goals_away": int(float(fa)),
                })

    wc_path = ROOT / "data/world_cup_2026/matches.csv"
    if wc_path.exists():
        with wc_path.open(encoding="utf-8", newline="") as handle:
            for raw in csv.DictReader(handle):
                fh, fa = raw.get("ft90_home", ""), raw.get("ft90_away", "")
                if not fh or not fa or not raw.get("date_utc"):
                    continue
                m_date = date.fromisoformat(raw["date_utc"])
                if before_date is not None and m_date >= before_date:
                    continue
                h = GERMAN_TO_ENGLISH_NATIONAL.get(raw["home"], raw["home"])
                a = GERMAN_TO_ENGLISH_NATIONAL.get(raw["away"], raw["away"])
                key = (raw["date_utc"], h, a)
                if key in seen or h == a:
                    continue
                seen.add(key)
                rows.append({
                    "match_date": m_date,
                    "home": h,
                    "away": a,
                    "goals_home": int(float(fh)),
                    "goals_away": int(float(fa)),
                })
    return sorted(rows, key=lambda r: (r["match_date"], r["home"], r["away"]))


def fit_national_ratings(before_date: date, half_life_days: float = 1460.0, team_precision: float = 2.0) -> dict[str, Any]:
    """Fit regularized JointGoalModel on historical international matches strictly before `before_date`."""
    import sys
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    from joint_goal_model import JointGoalModel

    matches = load_national_matches(before_date=before_date)
    jm = JointGoalModel(half_life_days=half_life_days, team_precision=team_precision).fit(matches, before_date)
    n_teams = len(jm.teams)
    intercept = float(jm.parameters[0])
    home_adv = float(jm.parameters[1])
    ratings = {}
    for team, idx in jm.teams.items():
        att = float(jm.parameters[2 + idx])
        defn = float(jm.parameters[2 + n_teams + idx])
        ratings[team] = {
            "base_att": round(math.exp(att), 4),
            "base_def": round(math.exp(defn), 4),
        }
    return {
        "model": jm,
        "base_rate": math.exp(intercept),
        "home_pitch_boost": math.exp(home_adv),
        "ratings": ratings,
        "training_matches": len(matches),
    }


def resolve_national_name(name: str) -> str:
    key = name.strip().lower().replace("i̇", "i")
    return TURKISH_TO_ENGLISH_NATIONAL.get(key, name)


def build_data_driven_international_fixtures(as_of: date | None = None) -> list[MatchFixture]:
    """Hydrate current international fixtures using data-fitted JointGoalModel ratings (no arbitrary hand-tuned ratings)."""
    cutoff = as_of or date(2026, 11, 13)
    fitted = fit_national_ratings(before_date=cutoff)
    jm = fitted["model"]
    ratings = fitted["ratings"]

    base_fixtures = get_current_international_fixtures()
    hydrated: list[MatchFixture] = []
    for fx in base_fixtures:
        h_en = resolve_national_name(fx.home_team.name)
        a_en = resolve_national_name(fx.away_team.name)
        h_rat = ratings.get(h_en, {"base_att": 1.0, "base_def": 1.0})
        a_rat = ratings.get(a_en, {"base_att": 1.0, "base_def": 1.0})
        hydrated.append(
            MatchFixture(
                match_id=fx.match_id,
                match_date=fx.match_date,
                match_time=fx.match_time,
                league=fx.league,
                home_team=TeamTacticalProfile(
                    name=fx.home_team.name,
                    base_att=h_rat["base_att"],
                    base_def=h_rat["base_def"],
                    def_absence_penalty=1.0,
                    motivation_factor=1.0,
                    style=fx.home_team.style,
                ),
                away_team=TeamTacticalProfile(
                    name=fx.away_team.name,
                    base_att=a_rat["base_att"],
                    base_def=a_rat["base_def"],
                    def_absence_penalty=1.0,
                    motivation_factor=1.0,
                    style=fx.away_team.style,
                ),
                home_pitch_boost=round(fitted["home_pitch_boost"], 4),
                tactical_context=f"Data-driven JointGoalModel ({fitted['training_matches']} international matches < {cutoff}); model={jm.optimization['training_matches']}",
                market_ref_odds=fx.market_ref_odds,
            )
        )
    return hydrated


def solve_bivariate_score_grid(
    home_xg: float,
    away_xg: float,
    max_goals: int | None = None,
    rho: float = -0.06,
) -> np.ndarray:
    """Construct calibrated score grid using Dixon-Coles corrected bivariate distribution."""
    if max_goals is None:
        peak = max(home_xg, away_xg, 0.25)
        max_goals = min(100, max(12, math.ceil(peak + 10.0 * math.sqrt(peak) + 6)))
    grid = np.zeros((max_goals + 1, max_goals + 1), dtype=np.float64)
    
    for h in range(max_goals + 1):
        p_h = poisson_pmf(h, home_xg)
        for a in range(max_goals + 1):
            p_a = poisson_pmf(a, away_xg)
            tau = tau_dixon_coles(h, a, home_xg, away_xg, rho)
            grid[h, a] = max(0.0, p_h * p_a * tau)
            
    # Normalize simplex
    grid_sum = grid.sum()
    if grid_sum > 0:
        grid /= grid_sum
    return grid


def extract_betting_markets(grid: np.ndarray, ref_odds: dict[str, float] = None) -> dict[str, Any]:
    """Calculate exact market probabilities, fair odds, and expected values (EV)."""
    max_h, max_a = grid.shape
    
    p_home_win = 0.0
    p_draw = 0.0
    p_away_win = 0.0
    
    p_over_15 = 0.0
    p_over_25 = 0.0
    p_over_35 = 0.0
    
    p_btts_yes = 0.0
    
    # Handikap: Ev sahibi en az 2 farkla kazanır (H1)
    p_h1 = 0.0
    # Handikap: Deplasman yenilmez (H2 / +1)
    p_h2_plus = 0.0
    
    scores = []
    
    for h in range(max_h):
        for a in range(max_a):
            prob = grid[h, a]
            if prob <= 0:
                continue
                
            scores.append((f"{h}-{a}", prob))
            
            # 1X2
            if h > a:
                p_home_win += prob
            elif h == a:
                p_draw += prob
            else:
                p_away_win += prob
                
            # Goals
            tot = h + a
            if tot > 1.5:
                p_over_15 += prob
            if tot > 2.5:
                p_over_25 += prob
            if tot > 3.5:
                p_over_35 += prob
                
            # BTTS
            if h > 0 and a > 0:
                p_btts_yes += prob
                
            # Handicap
            if (h - a) >= 2:
                p_h1 += prob
            if a >= h:
                p_h2_plus += prob
                
    scores.sort(key=lambda x: x[1], reverse=True)
    top_scores = scores[:4]
    
    # Fair odds (1 / P)
    fair_odds = {
        "1": 1.0 / p_home_win if p_home_win > 0 else 99.0,
        "X": 1.0 / p_draw if p_draw > 0 else 99.0,
        "2": 1.0 / p_away_win if p_away_win > 0 else 99.0,
        "over15": 1.0 / p_over_15 if p_over_15 > 0 else 99.0,
        "under15": 1.0 / (1.0 - p_over_15) if (1.0 - p_over_15) > 0 else 99.0,
        "over25": 1.0 / p_over_25 if p_over_25 > 0 else 99.0,
        "under25": 1.0 / (1.0 - p_over_25) if (1.0 - p_over_25) > 0 else 99.0,
        "over35": 1.0 / p_over_35 if p_over_35 > 0 else 99.0,
        "btts_yes": 1.0 / p_btts_yes if p_btts_yes > 0 else 99.0,
        "btts_no": 1.0 / (1.0 - p_btts_yes) if (1.0 - p_btts_yes) > 0 else 99.0,
        "h1": 1.0 / p_h1 if p_h1 > 0 else 99.0,
        "h2_plus": 1.0 / p_h2_plus if p_h2_plus > 0 else 99.0,
    }
    
    # EV calculation against reference odds
    value_picks = []
    if ref_odds:
        market_map = {
            "1": (p_home_win, "MS 1"),
            "X": (p_draw, "MS X"),
            "2": (p_away_win, "MS 2"),
            "over25": (p_over_25, "2.5 Üst"),
            "under25": (1.0 - p_over_25, "2.5 Alt"),
            "over15": (p_over_15, "1.5 Üst"),
            "btts_yes": (p_btts_yes, "KG Var"),
            "btts_no": (1.0 - p_btts_yes, "KG Yok"),
            "h1": (p_h1, "H1 (Handikap 1)"),
        }
        for key, ref_price in ref_odds.items():
            if key in market_map and ref_price > 1.0:
                prob, label = market_map[key]
                ev = (prob * ref_price) - 1.0
                fair_price = fair_odds.get(key, 99.0)
                
                # Tagging logic
                tag = "NÖTR"
                if prob >= 0.70:
                    tag = "BANKO" if ev >= 0.0 else "TUZAK"
                elif ev >= 0.08:
                    if ref_price >= 2.50:
                        tag = "SÜRPRİZ"
                    else:
                        tag = "DEĞERLİ"
                elif ev <= -0.15:
                    tag = "VETO"
                    
                value_picks.append({
                    "market_key": key,
                    "market_label": label,
                    "prob": prob,
                    "ref_price": ref_price,
                    "fair_price": fair_price,
                    "ev": ev,
                    "tag": tag
                })
                
    value_picks.sort(key=lambda x: (x["tag"] == "BANKO", x["ev"]), reverse=True)
    
    return {
        "p_home": p_home_win,
        "p_draw": p_draw,
        "p_away": p_away_win,
        "p_over_15": p_over_15,
        "p_over_25": p_over_25,
        "p_over_35": p_over_35,
        "p_btts": p_btts_yes,
        "p_h1": p_h1,
        "p_h2_plus": p_h2_plus,
        "fair_odds": fair_odds,
        "top_scores": top_scores,
        "value_picks": value_picks
    }


def analyze_fixture(fixture: MatchFixture) -> dict[str, Any]:
    """Full quantitative run for a fixture."""
    h_xg, a_xg = calculate_tactical_xg(fixture.home_team, fixture.away_team, fixture.home_pitch_boost)
    grid = solve_bivariate_score_grid(h_xg, a_xg)
    markets = extract_betting_markets(grid, fixture.market_ref_odds)
    
    return {
        "fixture": fixture,
        "home_xg": h_xg,
        "away_xg": a_xg,
        "markets": markets
    }


def get_current_international_fixtures() -> list[MatchFixture]:
    """Complete slate of all major UEFA Nations League matches (Nov 13-16, 2026)."""
    fixtures = [
        # --- 13 KASIM 2026 CUMA ---
        MatchFixture(
            match_id="UNL_01",
            match_date="2026-11-13",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Hollanda", base_att=1.45, base_def=0.85, def_absence_penalty=1.05, motivation_factor=1.15, style="possession"),
            away_team=TeamTacticalProfile("Yunanistan", base_att=0.85, base_def=1.05, def_absence_penalty=1.10, motivation_factor=1.00, style="counter"),
            home_pitch_boost=1.18,
            tactical_context="Hollanda Amsterdam'da yüksek presle oynuyor. Yunanistan derinde savunacak.",
            market_ref_odds={"1": 1.38, "X": 4.60, "2": 7.80, "over25": 1.72, "under25": 2.10, "btts_yes": 1.98, "btts_no": 1.80, "h1": 2.05}
        ),
        MatchFixture(
            match_id="UNL_02",
            match_date="2026-11-13",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Sırbistan", base_att=1.10, base_def=1.15, def_absence_penalty=1.15, motivation_factor=1.10, style="direct"),
            away_team=TeamTacticalProfile("Almanya", base_att=1.55, base_def=0.90, def_absence_penalty=1.10, motivation_factor=1.20, style="possession"),
            home_pitch_boost=1.15,
            tactical_context="Belgrad'da sert atmosfer. Almanya hücumda çok akıcı, Sırbistan stoperleri ağır kalıyor.",
            market_ref_odds={"1": 4.80, "X": 3.90, "2": 1.68, "over25": 1.65, "under25": 2.20, "btts_yes": 1.68, "btts_no": 2.12, "h1": 9.50}
        ),
        MatchFixture(
            match_id="UNL_03",
            match_date="2026-11-13",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Slovenya", base_att=0.95, base_def=0.90, def_absence_penalty=1.00, motivation_factor=1.05, style="counter"),
            away_team=TeamTacticalProfile("İsviçre", base_att=1.10, base_def=0.88, def_absence_penalty=1.05, motivation_factor=1.10, style="balanced"),
            home_pitch_boost=1.12,
            tactical_context="Kilitlenmeye aday dengeli maç. Sesko tehlikesi vs İsviçre orta saha disiplini.",
            market_ref_odds={"1": 3.10, "X": 3.20, "2": 2.30, "over25": 2.15, "under25": 1.68, "btts_yes": 1.88, "btts_no": 1.90}
        ),
        MatchFixture(
            match_id="UNL_04",
            match_date="2026-11-13",
            match_time="22:45",
            league="UEFA Uluslar B Ligi",
            home_team=TeamTacticalProfile("İskoçya", base_att=1.15, base_def=0.95, def_absence_penalty=1.05, motivation_factor=1.20, style="direct"),
            away_team=TeamTacticalProfile("Kuzey Makedonya", base_att=0.80, base_def=1.20, def_absence_penalty=1.15, motivation_factor=0.95, style="counter"),
            home_pitch_boost=1.20,
            tactical_context="Hampden Park baskısı. İskoçya hava toplarında ve duran toplarda ezici üstün.",
            market_ref_odds={"1": 1.48, "X": 4.10, "2": 6.70, "over25": 1.85, "under25": 1.92, "btts_yes": 2.05, "btts_no": 1.72, "h1": 2.30}
        ),

        # --- 14 KASIM 2026 CUMARTESİ ---
        MatchFixture(
            match_id="UNL_05",
            match_date="2026-11-14",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Portekiz", base_att=1.50, base_def=0.85, def_absence_penalty=1.00, motivation_factor=1.18, style="possession"),
            away_team=TeamTacticalProfile("Danimarka", base_att=1.15, base_def=0.95, def_absence_penalty=1.10, motivation_factor=1.10, style="balanced"),
            home_pitch_boost=1.16,
            tactical_context="Lizbon'da Portekiz kanat üretkenliği çok yüksek. Danimarka geçişlerde gol bulabilir.",
            market_ref_odds={"1": 1.62, "X": 3.85, "2": 5.40, "over25": 1.78, "under25": 2.02, "btts_yes": 1.80, "btts_no": 1.98, "h1": 2.65}
        ),
        MatchFixture(
            match_id="UNL_06",
            match_date="2026-11-14",
            match_time="20:00",
            league="UEFA Uluslar B Ligi",
            home_team=TeamTacticalProfile("Norveç", base_att=1.40, base_def=1.10, def_absence_penalty=1.10, motivation_factor=1.22, style="direct"),
            away_team=TeamTacticalProfile("Galler", base_att=0.90, base_def=1.15, def_absence_penalty=1.15, motivation_factor=1.05, style="counter"),
            home_pitch_boost=1.18,
            tactical_context="Haaland & Sörloth hattı Galler'in ağır savunmasına karşı ciddi üstünlük kuracaktır.",
            market_ref_odds={"1": 1.55, "X": 3.90, "2": 5.90, "over25": 1.75, "under25": 2.05, "btts_yes": 1.85, "btts_no": 1.92, "h1": 2.45}
        ),
        MatchFixture(
            match_id="UNL_07",
            match_date="2026-11-14",
            match_time="22:45",
            league="UEFA Uluslar B Ligi",
            home_team=TeamTacticalProfile("Avusturya", base_att=1.25, base_def=0.90, def_absence_penalty=1.05, motivation_factor=1.15, style="possession"),
            away_team=TeamTacticalProfile("İrlanda Cumhuriyeti", base_att=0.75, base_def=1.10, def_absence_penalty=1.10, motivation_factor=1.00, style="counter"),
            home_pitch_boost=1.15,
            tactical_context="Rangnick pres ekolü İrlanda'nın topla çıkmasını tamamen felç edecek.",
            market_ref_odds={"1": 1.44, "X": 4.20, "2": 7.20, "over25": 1.80, "under25": 2.00, "btts_yes": 2.10, "btts_no": 1.70, "h1": 2.20}
        ),

        # --- 15 KASIM 2026 PAZAR (KADER GÜNÜ) ---
        MatchFixture(
            match_id="UNL_08",
            match_date="2026-11-15",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Fransa", base_att=1.60, base_def=0.95, def_absence_penalty=1.15, motivation_factor=1.28, style="direct"),
            away_team=TeamTacticalProfile("Türkiye", base_att=0.95, base_def=1.35, def_absence_penalty=1.30, motivation_factor=0.75, style="counter"),
            home_pitch_boost=1.18,
            tactical_context="Türkiye küme düştü, Ozan cezalı, moral sıfır. Fransa San Siro şokundan sonra averaj için saldıracak.",
            market_ref_odds={"1": 1.25, "X": 5.80, "2": 11.50, "over25": 1.50, "under25": 2.55, "over35": 2.25, "btts_yes": 1.85, "btts_no": 1.92, "h1": 1.68}
        ),
        MatchFixture(
            match_id="UNL_09",
            match_date="2026-11-15",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Belçika", base_att=1.35, base_def=1.10, def_absence_penalty=1.10, motivation_factor=1.25, style="counter"),
            away_team=TeamTacticalProfile("İtalya", base_att=1.40, base_def=0.95, def_absence_penalty=1.05, motivation_factor=1.22, style="possession"),
            home_pitch_boost=1.12,
            tactical_context="Kral Baudouin Stadı'nda final düellosu! Beraberlik iki tarafa da yetmeyebilir, iki taraf da kazanmak için hücum oynayacak.",
            market_ref_odds={"1": 2.65, "X": 3.35, "2": 2.60, "over25": 1.82, "under25": 1.98, "btts_yes": 1.68, "btts_no": 2.15}
        ),
        MatchFixture(
            match_id="UNL_10",
            match_date="2026-11-15",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("İspanya", base_att=1.55, base_def=0.85, def_absence_penalty=1.05, motivation_factor=1.18, style="possession"),
            away_team=TeamTacticalProfile("İngiltere", base_att=1.45, base_def=0.90, def_absence_penalty=1.10, motivation_factor=1.15, style="balanced"),
            home_pitch_boost=1.15,
            tactical_context="Dev randevu! Top kontrolü İspanya'da, İngiltere Bellingham ve Saka ile geçiş arayacak. Karşılıklı pozisyon yüksek.",
            market_ref_odds={"1": 2.10, "X": 3.30, "2": 3.45, "over25": 1.95, "under25": 1.85, "btts_yes": 1.75, "btts_no": 2.05}
        ),
        MatchFixture(
            match_id="UNL_11",
            match_date="2026-11-15",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Hırvatistan", base_att=1.15, base_def=0.90, def_absence_penalty=1.05, motivation_factor=1.15, style="possession"),
            away_team=TeamTacticalProfile("Çekya", base_att=1.00, base_def=1.10, def_absence_penalty=1.15, motivation_factor=1.10, style="direct"),
            home_pitch_boost=1.16,
            tactical_context="Zagreb'de Hırvatistan tecrübesiyle oyunu yönetecek. Çekya duran top arayacak.",
            market_ref_odds={"1": 1.78, "X": 3.55, "2": 4.60, "over25": 2.00, "under25": 1.80, "btts_yes": 1.90, "btts_no": 1.88}
        ),

        # --- 16 KASIM 2026 PAZARTESİ ---
        MatchFixture(
            match_id="UNL_12",
            match_date="2026-11-16",
            match_time="22:45",
            league="UEFA Uluslar A Ligi",
            home_team=TeamTacticalProfile("Almanya", base_att=1.55, base_def=0.95, def_absence_penalty=1.10, motivation_factor=1.20, style="possession"),
            away_team=TeamTacticalProfile("Hollanda", base_att=1.45, base_def=1.00, def_absence_penalty=1.10, motivation_factor=1.18, style="counter"),
            home_pitch_boost=1.15,
            tactical_context="Klasik Avrupa derbisi. Münih'te iki hücum takımı karşı karşıya; gol barajının aşılması neredeyse kaçınılmaz.",
            market_ref_odds={"1": 1.95, "X": 3.65, "2": 3.60, "over25": 1.62, "under25": 2.28, "btts_yes": 1.55, "btts_no": 2.40}
        ),
    ]
    return fixtures


def run_full_slate_analysis(data_driven: bool = True):
    """Execute analysis across all fixtures, find high EV bets and generate slips."""
    fixtures = build_data_driven_international_fixtures() if data_driven else get_current_international_fixtures()
    results = [analyze_fixture(f) for f in fixtures]
    mode_tag = "VERİYE DAYALI (JointGoalModel)" if data_driven else "ÖN KAYITLI STATİK"

    print("\n" + "="*85)
    print(f"🚀 GELİŞMİŞ TAKTİKSEL İDDAA VE SAYISAL DEĞERLEME MOTORU [{mode_tag}]")
    print("UEFA Uluslar Ligi Güncel Fikstürü (13 - 16 Kasım 2026)")
    print("="*85 + "\n")
    
    banko_bets = []
    value_bets = []
    surprise_bets = []
    
    for r in results:
        fix = r["fixture"]
        mkts = r["markets"]
        h_name = fix.home_team.name
        a_name = fix.away_team.name
        
        print(f"📌 [{fix.match_date} {fix.match_time}] {h_name} vs {a_name} ({fix.league})")
        print(f"   xG Projeksiyonu: {h_name} {r['home_xg']:.2f} - {r['away_xg']:.2f} {a_name}")
        print(f"   Olasılıklar: MS 1: %{mkts['p_home']*100:.1f} | MS X: %{mkts['p_draw']*100:.1f} | MS 2: %{mkts['p_away']*100:.1f}")
        print(f"   Gol Piyasaları: 2.5 Üst: %{mkts['p_over_25']*100:.1f} | KG Var: %{mkts['p_btts']*100:.1f}")
        
        scores_str = ", ".join([f"{s[0]} (%{s[1]*100:.1f})" for s in mkts['top_scores'][:3]])
        print(f"   Skor Tahminleri: {scores_str}")
        
        # Collect bets
        for p in mkts["value_picks"]:
            item = {
                "match": f"{h_name} - {a_name}",
                "date": fix.match_date,
                "label": p["market_label"],
                "prob": p["prob"],
                "ref_price": p["ref_price"],
                "fair_price": p["fair_price"],
                "ev": p["ev"],
                "tag": p["tag"]
            }
            if p["tag"] == "BANKO":
                banko_bets.append(item)
            elif p["tag"] == "DEĞERLİ":
                value_bets.append(item)
            elif p["tag"] == "SÜRPRİZ":
                surprise_bets.append(item)
                
            if p["tag"] in ("BANKO", "DEĞERLİ", "SÜRPRİZ"):
                print(f"   🎯 [{p['tag']}] {p['market_label']} | Piyasa: {p['ref_price']:.2f} (Adil: {p['fair_price']:.2f}) | EV: +%{p['ev']*100:.1f} | Olasılık: %{p['prob']*100:.1f}")
        print("-" * 85)
        
    # SLIP RECOMMENDATIONS
    print("\n" + "="*85)
    print("🔥 MODELİN SEÇTİĞİ MATEMATİKSEL KUPON ÖNERİLERİ")
    print("="*85)
    
    # 1. Banko Kupon (Yüksek Olasılık & Pozitif/Nötr EV)
    print("\n🟢 1. GÜVENLİ BANKO KUPON (Kazanma Olasılığı Çok Yüksek)")
    # Filter top bankos
    sorted_bankos = sorted(banko_bets, key=lambda x: x["prob"], reverse=True)[:3]
    total_odds_b = 1.0
    for b in sorted_bankos:
        total_odds_b *= b["ref_price"]
        print(f"   • {b['match']} ({b['date']}): {b['label']} -> Oran: {b['ref_price']:.2f} (Model Güveni: %{b['prob']*100:.1f})")
    print(f"   👉 Toplam Oran: {total_odds_b:.2f}")

    # 2. Değer & Gol Kuponu (En Yüksek EV / Piyasa Açığı)
    print("\n🟡 2. DEĞER & GOL KUPONU (Piyasanın Yanıldığı Yüksek EV Bahisleri)")
    sorted_values = sorted([b for b in value_bets if "Üst" in b["label"] or "KG" in b["label"] or "MS" in b["label"]], key=lambda x: x["ev"], reverse=True)[:3]
    total_odds_v = 1.0
    for v in sorted_values:
        total_odds_v *= v["ref_price"]
        print(f"   • {v['match']} ({v['date']}): {v['label']} -> Oran: {v['ref_price']:.2f} (Adil: {v['fair_price']:.2f} | EV: +%{v['ev']*100:.1f})")
    print(f"   👉 Toplam Oran: {total_odds_v:.2f}")

    # 3. Yüksek Oranlı Sürpriz / Sistem Tercihleri
    print("\n🟣 3. SİSTEM & SÜRPRİZ SEÇİMLER (Yüksek Getiri Potansiyeli)")
    sorted_surprises = sorted(surprise_bets, key=lambda x: x["ev"], reverse=True)[:3]
    for s in sorted_surprises:
        print(f"   • {s['match']} ({s['date']}): {s['label']} -> Oran: {s['ref_price']:.2f} (EV: +%{s['ev']*100:.1f})")
        
    print("\n" + "="*85)


if __name__ == "__main__":
    run_full_slate_analysis()

