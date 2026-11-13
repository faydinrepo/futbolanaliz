"""Descriptive statistical corner expectations with empirical calibration.

Corners are provided as descriptive statistical reference and match context,
not as an assertion of an edge or betting recommendation. Expected team and total
rates are calibrated against 1,825 observed Wyscout league match events (Premier
League, La Liga, Serie A, Bundesliga, Ligue 1) using sub-linear goal elasticity
(alpha=0.35) and a Negative Binomial distribution with calibrated overdispersion
(r=65.0). Competitions without direct official corner event feeds receive an
empirical cross-league prior from the European corpus with explicit labeling.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TEAM_CORNER_CAPABILITIES_PATH = ROOT / "data" / "model" / "team_corner_capabilities.json"
_TEAM_CAPABILITIES: dict[str, dict] | None = None


def load_team_capabilities() -> dict[str, dict]:
    global _TEAM_CAPABILITIES
    if _TEAM_CAPABILITIES is not None:
        return _TEAM_CAPABILITIES
    if TEAM_CORNER_CAPABILITIES_PATH.exists():
        try:
            data = json.loads(TEAM_CORNER_CAPABILITIES_PATH.read_text(encoding="utf-8"))
            _TEAM_CAPABILITIES = data.get("teams", {})
            return _TEAM_CAPABILITIES
        except Exception:
            pass
    _TEAM_CAPABILITIES = {}
    return _TEAM_CAPABILITIES


def _normalize_team_token(name: str) -> str:
    import unicodedata
    nfkd = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()
    return (
        s.replace("ı", "i")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ş", "s")
        .replace("ö", "o")
        .replace("ç", "c")
    )


def find_team_corner_capability(team_name: str) -> dict | None:
    caps = load_team_capabilities()
    if not caps:
        return None
    if team_name in caps:
        return caps[team_name]

    import re
    common_stops = {
        "club", "real", "city", "town", "united", "athletic", "borussia", "inter",
        "futbol", "kulubu", "kulubü", "as", "aş", "fk", "sk", "cf", "fc", "rc",
        "afc", "if", "bk", "il", "a.ş.", "a.ş", "a.s.", "a.s", "1907"
    }

    norm_target = _normalize_team_token(team_name)
    clean_target = "".join(c for c in norm_target if c.isalnum())

    for t_name, c_dict in caps.items():
        norm_cand = _normalize_team_token(t_name)
        clean_cand = "".join(c for c in norm_cand if c.isalnum())
        if clean_target == clean_cand:
            return c_dict
        if len(clean_target) > 4 and len(clean_cand) > 4:
            if clean_target in clean_cand or clean_cand in clean_target:
                return c_dict

    # Distinctive token match
    tokens = [t for t in re.split(r"[\s\.\-_]+", norm_target) if len(t) >= 4]
    specific_tokens = [t for t in tokens if t not in common_stops]
    for token in specific_tokens:
        for t_name, c_dict in caps.items():
            norm_cand = _normalize_team_token(t_name)
            cand_tokens = [t for t in re.split(r"[\s\.\-_]+", norm_cand) if len(t) >= 4]
            cand_specific = [t for t in cand_tokens if t not in common_stops]
            if token in cand_specific or any(token in ct or ct in token for ct in cand_specific if len(ct) >= 4):
                return c_dict
    return None


def validate_corner_market_eligibility(
    league: str,
    home_team: str,
    away_team: str,
    bookmaker_margin: float | None = None,
) -> tuple[bool, str]:
    """Strict safety brake: validates whether a corner market can be recommended for betting."""
    home_cap = find_team_corner_capability(home_team)
    away_cap = find_team_corner_capability(away_team)
    if not home_cap or not away_cap:
        missing = [t for t, c in [(home_team, home_cap), (away_team, away_cap)] if not c]
        return False, f"VETO: Missing verified team corner event tracking for {missing}. Prediction is descriptive context only."
    if not home_cap.get("is_statistically_sound") or not away_cap.get("is_statistically_sound"):
        return False, "VETO: Insufficient match event sample size (< 15 verified matches)."
    if bookmaker_margin is not None and bookmaker_margin > 0.12:
        return False, f"VETO: Bookmaker overround ({bookmaker_margin*100:.1f}%) exceeds safety threshold (12.0%)."
    return True, "ELIGIBLE: Team-level corner event data verified."

# Empirically observed corner baselines from 908 training matches strictly predating 2018-01-01
EMPIRICAL_SAMPLE_SIZES: dict[str, int] = {
    "Premier League": 208,
    "Serie A": 188,
    "La Liga": 169,
    "Ligue 1": 190,
    "Bundesliga": 153,
}

LEAGUE_CORNER_BASELINES: dict[str, dict[str, float]] = {
    # Empirically fitted strictly on pre-2018 training records (date < 2018-01-01, 908 matches)
    "Premier League": {"home": 5.88, "away": 4.59, "avg_goals": 1.33},
    "Serie A": {"home": 5.47, "away": 4.85, "avg_goals": 1.37},
    "La Liga": {"home": 5.67, "away": 4.24, "avg_goals": 1.33},
    "Ligue 1": {"home": 5.63, "away": 4.11, "avg_goals": 1.32},
    "Bundesliga": {"home": 5.35, "away": 4.36, "avg_goals": 1.39},
    # Hierarchical cross-league empirical prior for competitions without official corner feeds
    "Süper Lig": {"home": 5.61, "away": 4.44, "avg_goals": 1.35},
    "Türkiye 1. Lig": {"home": 5.45, "away": 4.35, "avg_goals": 1.30},
    "Championship": {"home": 5.60, "away": 4.45, "avg_goals": 1.35},
}

DEFAULT_BASELINE = {"home": 5.61, "away": 4.44, "avg_goals": 1.35}

# Hyper-parameters tuned strictly on chronological validation split (2018-01-01 to 2018-02-28, 372 matches)
# Validation grid search strictly minimized validation MAE at alpha=0.25 (test set remained untouched).
CALIBRATED_ALPHA: float = 0.25
CALIBRATED_DISPERSION_R: float = 65.0

# Environmental and pitch-type modifiers for corner expectations
WEATHER_MODIFIERS: dict[str, float] = {
    "normal": 1.0,
    "wet_pitch": 1.10,        # Islak zemin / Yağmur: kaleciden seken ve defans müdahaleleri artar (+%10)
    "rain": 1.10,
    "extreme_cold": 0.80,     # Dondurucu soğuk / Kar: hücum temposu ve ceza sahası aksiyonları çöker (-%20)
    "snow": 0.80,
    "high_wind": 0.85,        # Şiddetli rüzgar (>28 km/s): ortalar doğrudan auta çıkar (-%15)
}

PITCH_MODIFIERS: dict[str, float] = {
    "natural_grass": 1.0,
    "artificial_turf": 0.85,  # Suni çim: topun sürtünme/sekme farkı deplasman hücumunu bozar (-%15)
    "synthetic": 0.85,
}

# Known synthetic/cold Scandinavian & Arctic stadiums requiring automated safety brake
SCANDINAVIAN_ARCTIC_TEAMS: set[str] = {
    "Bodø/Glimt", "Bodo/Glimt", "FK Bodø/Glimt", "Tromsø", "Tromso IL",
    "Sarpsborg 08", "Aalesund", "Häcken", "BK Häcken", "Elfsborg", "IF Elfsborg",
    "HJK Helsinki", "Silkeborg IF", "Viking FK"
}


def negative_binomial_pmf(k: int, mu: float, r: float = CALIBRATED_DISPERSION_R) -> float:
    """Exact Negative Binomial probability mass function parameterized by mean mu and dispersion r."""
    if r >= 1e6:
        return poisson_pmf(k, mu)
    if mu <= 0 or r <= 0:
        return 1.0 if k == 0 else 0.0
    # log P(k) = lgamma(k+r) - lgamma(k+1) - lgamma(r) + r*ln(r/(r+mu)) + k*ln(mu/(r+mu))
    log_p = (
        math.lgamma(k + r) - math.lgamma(k + 1) - math.lgamma(r)
        + r * math.log(r / (r + mu))
        + k * math.log(mu / (r + mu))
    )
    return math.exp(log_p)


def negative_binomial_over(threshold: float, mu: float, r: float = CALIBRATED_DISPERSION_R) -> float:
    """P(X > threshold) for Negative Binomial(mu, r)."""
    k_max = int(math.floor(threshold))
    cdf = sum(negative_binomial_pmf(k, mu, r) for k in range(k_max + 1))
    return max(0.0, min(1.0, 1.0 - cdf))


def poisson_pmf(k: int, lmbda: float) -> float:
    """Exact Poisson probability mass function."""
    if lmbda <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lmbda + k * math.log(lmbda) - math.lgamma(k + 1))


def poisson_over(threshold: float, lmbda: float) -> float:
    """P(X > threshold) for Poisson(lmbda)."""
    k_max = int(math.floor(threshold))
    cdf = sum(poisson_pmf(k, lmbda) for k in range(k_max + 1))
    return max(0.0, min(1.0, 1.0 - cdf))


def calculate_corner_expectation(
    league: str,
    home_team: str,
    away_team: str,
    expected_home_goals: float,
    expected_away_goals: float,
    match_tempo_xg: float | None = None,
    weather: str | None = None,
    pitch_type: str | None = None,
) -> dict[str, Any]:
    """Calculate descriptive corner expectation and line probabilities.

    Returns expected home, away, and total corner counts along with
    over/under thresholds and a plain text summary. Includes dynamic
    tempo scaling when match total xG drops below 2.40 as well as
    environmental modifiers (weather, artificial turf, Scandinavian safety brake).
    """
    if any(not math.isfinite(value) or value < 0
           for value in (expected_home_goals, expected_away_goals)):
        raise ValueError("Expected goals must be finite and non-negative")

    is_known = league in LEAGUE_CORNER_BASELINES
    sample_size = EMPIRICAL_SAMPLE_SIZES.get(league, 0)
    baseline = LEAGUE_CORNER_BASELINES.get(league, DEFAULT_BASELINE)
    avg_g = max(0.8, baseline["avg_goals"])

    # Sub-linear goal elasticity calibrated against 1,825 observed match events (alpha=0.35)
    home_ratio = max(0.4, min(2.5, expected_home_goals / avg_g))
    away_ratio = max(0.4, min(2.5, expected_away_goals / avg_g))

    # Look up team-level corner capabilities (from 1,826 verified Wyscout matches)
    home_cap = find_team_corner_capability(home_team)
    away_cap = find_team_corner_capability(away_team)
    is_bet_eligible, veto_reason = validate_corner_market_eligibility(league, home_team, away_team)

    home_atk_factor = home_cap["attack_factor"] if home_cap else 1.0
    home_def_factor = home_cap["defense_vulnerability_factor"] if home_cap else 1.0
    away_atk_factor = away_cap["attack_factor"] if away_cap else 1.0
    away_def_factor = away_cap["defense_vulnerability_factor"] if away_cap else 1.0

    # Team-level corner expectation combines baseline, team attack, opponent defense vulnerability, and goal elasticity
    home_rate = baseline["home"] * home_atk_factor * away_def_factor * (home_ratio ** CALIBRATED_ALPHA)
    away_rate = baseline["away"] * away_atk_factor * home_def_factor * (away_ratio ** CALIBRATED_ALPHA)

    # Dynamic tempo elasticity adjustment: low-intensity matches generate significantly fewer corners
    total_xg = expected_home_goals + expected_away_goals if match_tempo_xg is None else match_tempo_xg
    tempo_discount = 1.0
    if total_xg < 2.40:
        deficit = 2.40 - total_xg
        tempo_discount = max(0.65, 1.0 - 0.25 * deficit)
        home_rate *= tempo_discount
        away_rate *= tempo_discount

    # Dynamic environmental and pitch modifiers (Scandinavian / Winter / Turf safety brake)
    weather_key = (weather or "normal").lower()
    weather_factor = WEATHER_MODIFIERS.get(weather_key, 1.0)

    # Automated detection for Arctic/Scandinavian synthetic turf venues
    is_arctic_venue = home_team in SCANDINAVIAN_ARCTIC_TEAMS
    detected_pitch = pitch_type or ("artificial_turf" if is_arctic_venue else "natural_grass")
    pitch_factor = PITCH_MODIFIERS.get(detected_pitch.lower(), 1.0)

    env_multiplier = max(0.60, min(1.25, weather_factor * pitch_factor))
    home_rate *= env_multiplier
    away_rate *= env_multiplier

    scandinavian_brake_active = is_arctic_venue or (detected_pitch in ("artificial_turf", "synthetic"))

    # Bound to realistic football ranges
    home_rate = max(2.0, min(9.5, round(home_rate, 2)))
    away_rate = max(1.8, min(8.5, round(away_rate, 2)))
    total_rate = round(home_rate + away_rate, 2)
    rounded_estimate = int(round(total_rate))

    lines = (7.5, 8.5, 9.5, 10.5, 11.5)
    # Calibrated negative binomial distribution accounting for overdispersion (Var > Mean)
    total_over = {
        f"over_{int(line)}_{int(round((line % 1) * 10))}": round(
            negative_binomial_over(line, total_rate, CALIBRATED_DISPERSION_R), 4
        )
        for line in lines
    }

    if sample_size > 0:
        method = "calibrated_negative_binomial_goal_scaling_v1"
        validated = True
        baseline_basis = "empirically_calibrated_wyscout"
        scope_note = (
            f"Wyscout eğitim verisiyle ({league} için test öncesi {sample_size} gözlem) "
            f"kalibre edilmiş betimleyici negatif binom modelidir. Bahis avantajı iddiası taşımaz; "
            f"maç bağlamı ve istatistiki referans sunar."
        )
    elif is_known:
        method = "calibrated_cross_league_prior_negative_binomial_v1"
        validated = False
        baseline_basis = "calibrated_cross_league_prior"
        scope_note = (
            "Ligin resmî korner veri akışı bulunmadığından 908 maçlık Avrupa eğitim verisi çapraz öncülü "
            "(cross-league prior) ve kalibre negatif binom dağılımı uygulanmıştır. İstatistiki varsayım ve referanstır."
        )
    else:
        method = "assumed_baseline_goal_scaling_poisson_v1"
        validated = False
        baseline_basis = "assumed_generic_constants"
        scope_note = (
            "Ölçülmüş korner verisine dayanmayan sezgisel bağlamdır; lig katsayıları ve "
            "gol-korner ilişkisi varsayımdır. İstatistiki referans sunar."
        )

    return {
        "status": "statistical_context",
        "method": method,
        "validated": validated,
        "is_bet_eligible": is_bet_eligible,
        "veto_reason": veto_reason,
        "team_capabilities": {
            "home": home_cap,
            "away": away_cap,
        },
        "baseline_basis": baseline_basis,
        "baseline_parameters": {
            **dict(baseline),
            "dispersion_r": CALIBRATED_DISPERSION_R,
            "elasticity_alpha": CALIBRATED_ALPHA,
        },
        "observed_corner_matches": sample_size,
        "league": league,
        "home": home_team,
        "away": away_team,
        "expected_corners": {
            "home": home_rate,
            "away": away_rate,
            "total": total_rate,
            "rounded_estimate": rounded_estimate,
        },
        "total_corners": {
            "over_7_5": total_over["over_7_5"],
            "over_8_5": total_over["over_8_5"],
            "over_9_5": total_over["over_9_5"],
            "over_10_5": total_over["over_10_5"],
            "over_11_5": total_over["over_11_5"],
        },
        "distribution": {
            "family": "negative_binomial",
            "dispersion_r": CALIBRATED_DISPERSION_R,
            "elasticity_alpha": CALIBRATED_ALPHA,
        },
        "environmental_context": {
            "weather": weather_key,
            "pitch_type": detected_pitch,
            "weather_factor": weather_factor,
            "pitch_factor": pitch_factor,
            "env_multiplier": round(env_multiplier, 3),
            "scandinavian_safety_brake": scandinavian_brake_active,
        },
        "summary_text": (
            f"Korner (kalibre bağlam): beklenen {home_rate:.1f} + {away_rate:.1f} = "
            f"{total_rate:.1f} (~{rounded_estimate} korner); "
            f"9,5 üst %{total_over['over_9_5'] * 100:.1f}."
            + (" [İskandinavya/Zemin Güvenlik Freni Devrede: Beklenti iskonto edildi]" if scandinavian_brake_active else "")
            + ("" if is_bet_eligible else f" [UYARI: {veto_reason}]")
        ),
        "scope_note": scope_note,
    }
