"""
Evaluate joint_regularized_poisson_laplace_selected_v1 against Pinnacle closing lines.
Pre-registered in PRE_REGISTRATION_DECISION_RULE.md (Commit 38dced5).
"""

from __future__ import annotations

import ast
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
import numpy as np
import pandas as pd
import scipy.optimize as opt

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_goal_model import load_matches, RunningLeague, temperature_scale, outcome_index
from joint_goal_model import JointGoalModel
from market_odds import devig_probabilities

TIPSAUDIT_CSV = ROOT / "data" / "validation" / "tipsaudit_predictions_all.csv"
REPORTS_DIR = ROOT / "reports" / "pinnacle_evaluation"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Team name mapping from TipsAudit to internal names
TEAM_MAP = {
    # Premier League
    'Arsenal': 'Arsenal FC', 'Aston Villa': 'Aston Villa FC', 'Bournemouth': 'AFC Bournemouth',
    'Brentford': 'Brentford FC', 'Brighton': 'Brighton & Hove Albion FC', 'Chelsea': 'Chelsea FC',
    'Coventry': 'Coventry City FC', 'Crystal Palace': 'Crystal Palace FC', 'Everton': 'Everton FC',
    'Fulham': 'Fulham FC', 'Hull City': 'Hull City AFC', 'Ipswich': 'Ipswich Town FC',
    'Leeds': 'Leeds United FC', 'Liverpool': 'Liverpool FC', 'Manchester City': 'Manchester City FC',
    'Manchester United': 'Manchester United FC', 'Newcastle': 'Newcastle United FC',
    'Nottingham Forest': 'Nottingham Forest FC', 'Sunderland': 'Sunderland AFC', 'Tottenham': 'Tottenham Hotspur FC',
    
    # Championship
    'Birmingham': 'Birmingham City FC', 'Blackburn': 'Blackburn Rovers FC', 'Bolton': 'Bolton Wanderers FC',
    'Bristol City': 'Bristol City FC', 'Burnley': 'Burnley FC', 'Cardiff': 'Cardiff City FC',
    'Charlton': 'Charlton Athletic FC', 'Derby': 'Derby County FC', 'Lincoln': 'Lincoln City FC',
    'Middlesbrough': 'Middlesbrough FC', 'Millwall': 'Millwall FC', 'Norwich': 'Norwich City FC',
    'Portsmouth': 'Portsmouth FC', 'Preston': 'Preston North End FC', 'QPR': 'Queens Park Rangers FC',
    'Sheffield Utd': 'Sheffield United FC', 'Southampton': 'Southampton FC', 'Stoke City': 'Stoke City FC',
    'Swansea': 'Swansea City AFC', 'Watford': 'Watford FC', 'West Brom': 'West Bromwich Albion FC',
    'West Ham': 'West Ham United FC', 'Wolves': 'Wolverhampton Wanderers FC', 'Wrexham': 'Wrexham AFC',

    # La Liga
    'Alaves': 'Deportivo Alavés', 'Athletic Club': 'Athletic Club', 'Atletico Madrid': 'Club Atlético de Madrid',
    'Barcelona': 'FC Barcelona', 'Celta Vigo': 'RC Celta de Vigo', 'Deportivo La Coruna': 'RC Deportivo La Coruña',
    'Elche': 'Elche CF', 'Espanyol': 'RCD Espanyol de Barcelona', 'Getafe': 'Getafe CF', 'Levante': 'Levante UD',
    'Malaga': 'Málaga CF', 'Osasuna': 'CA Osasuna', 'Racing Santander': 'Real Racing Club de Santander',
    'Rayo Vallecano': 'Rayo Vallecano de Madrid', 'Real Betis': 'Real Betis Balompié', 'Real Madrid': 'Real Madrid CF',
    'Real Sociedad': 'Real Sociedad de Fútbol', 'Sevilla': 'Sevilla FC', 'Valencia': 'Valencia CF', 'Villarreal': 'Villarreal CF',

    # Serie A
    'AC Milan': 'AC Milan', 'AS Roma': 'AS Roma', 'Atalanta': 'Atalanta BC', 'Bologna': 'Bologna FC 1909',
    'Cagliari': 'Cagliari Calcio', 'Como': 'Como 1907', 'Fiorentina': 'ACF Fiorentina', 'Frosinone': 'Frosinone Calcio',
    'Genoa': 'Genoa CFC', 'Inter': 'FC Internazionale Milano', 'Juventus': 'Juventus FC', 'Lazio': 'SS Lazio',
    'Lecce': 'US Lecce', 'Monza': 'AC Monza', 'Napoli': 'SSC Napoli', 'Parma': 'Parma Calcio 1913',
    'Sassuolo': 'US Sassuolo Calcio', 'Torino': 'Torino FC', 'Udinese': 'Udinese Calcio', 'Venezia': 'Venezia FC',

    # Bundesliga
    '1. FC Köln': '1. FC Köln', '1899 Hoffenheim': 'TSG 1899 Hoffenheim', 'Bayer Leverkusen': 'Bayer 04 Leverkusen',
    'Bayern München': 'FC Bayern München', 'Borussia Dortmund': 'Borussia Dortmund',
    'Borussia Mönchengladbach': 'Borussia Mönchengladbach', 'Eintracht Frankfurt': 'Eintracht Frankfurt',
    'FC Augsburg': 'FC Augsburg', 'FC Schalke 04': 'FC Schalke 04', 'FSV Mainz 05': '1. FSV Mainz 05',
    'Hamburger SV': 'Hamburger SV', 'RB Leipzig': 'RB Leipzig', 'SC Freiburg': 'SC Freiburg',
    'SC Paderborn 07': 'SC Paderborn 07', 'SV Elversberg': 'SV 07 Elversberg', 'Union Berlin': '1. FC Union Berlin',
    'VfB Stuttgart': 'VfB Stuttgart', 'Werder Bremen': 'SV Werder Bremen',

    # Ligue 1
    'Angers': 'Angers SCO', 'Auxerre': 'AJ Auxerre', 'Estac Troyes': 'ES Troyes AC', 'Le Havre': 'Le Havre AC',
    'Le Mans': 'Le Mans FC', 'Lens': 'Racing Club de Lens', 'Lille': 'Lille OSC', 'Lorient': 'FC Lorient',
    'Lyon': 'Olympique Lyonnais', 'Marseille': 'Olympique de Marseille', 'Monaco': 'AS Monaco FC',
    'Nice': 'OGC Nice', 'Paris FC': 'Paris FC', 'Paris Saint Germain': 'Paris Saint-Germain FC',
    'Rennes': 'Stade Rennais FC 1901', 'Stade Brestois 29': 'Stade Brestois 29',
    'Strasbourg': 'RC Strasbourg Alsace', 'Toulouse': 'Toulouse FC',

    # Süper Lig
    'Alanyaspor': 'CORENDON ALANYASPOR', 'Amed': 'AMED SPORTİF FAALİYETLER', 'Başakşehir': 'İSTANBUL BAŞAKŞEHİR FK',
    'Beşiktaş': 'BEŞİKTAŞ A.Ş.', 'Erzurumspor FK': 'ERZURUMSPOR FK', 'Eyüpspor': 'EYÜPSPOR',
    'Fenerbahçe': 'FENERBAHÇE A.Ş.', 'Galatasaray': 'GALATASARAY A.Ş.', 'Gaziantep FK': 'GAZİANTEP FUTBOL KULÜBÜ A.Ş.',
    'Gençlerbirliği S.K.': 'GENÇLERBİRLİĞİ', 'Göztepe': 'GÖZTEPE A.Ş.', 'Kasımpaşa': 'KASIMPAŞA A.Ş.',
    'Kocaelispor': 'KOCAELİSPOR', 'Konyaspor': 'TÜMOSAN KONYASPOR', 'Rizespor': 'ÇAYKUR RİZESPOR A.Ş.',
    'Samsunspor': 'SAMSUNSPOR A.Ş.', 'Trabzonspor': 'TRABZONSPOR A.Ş.', 'Çorum FK': 'ARCA ÇORUM FK'
}

LEAGUES_FILES = {
    'Premier League': 'premier_league',
    'Championship': 'championship',
    'La Liga': 'la_liga',
    'Serie A': 'serie_a',
    'Bundesliga': 'bundesliga',
    'Ligue 1': 'ligue_1',
    'Süper Lig': 'tff_superlig'
}


def shin_devig(o_home: float, o_draw: float, o_away: float) -> tuple[np.ndarray, float]:
    odds = np.array([o_home, o_draw, o_away], dtype=float)
    inv = 1.0 / odds
    inv_sum = np.sum(inv)

    def obj(z):
        p = (np.sqrt(z**2 + 4 * (1 - z) * (inv**2 / inv_sum)) - z) / (2 * (1 - z))
        return (np.sum(p) - 1.0)**2

    res = opt.minimize_scalar(obj, bounds=(1e-5, 0.99), method='bounded')
    z_opt = float(res.x)
    p = (np.sqrt(z_opt**2 + 4 * (1 - z_opt) * (inv**2 / inv_sum)) - z_opt) / (2 * (1 - z_opt))
    p = p / np.sum(p)
    return p, z_opt


def power_devig(o_home: float, o_draw: float, o_away: float) -> np.ndarray:
    probs, _ = devig_probabilities({"1": o_home, "X": o_draw, "2": o_away}, method="power")
    return np.array([probs["1"], probs["X"], probs["2"]], dtype=float)


def prop_devig(o_home: float, o_draw: float, o_away: float) -> np.ndarray:
    probs, _ = devig_probabilities({"1": o_home, "X": o_draw, "2": o_away}, method="proportional")
    return np.array([probs["1"], probs["X"], probs["2"]], dtype=float)


def main():
    print("Loading TipsAudit dataset...")
    tips = pd.read_csv(TIPSAUDIT_CSV)
    valid_tips = tips[tips['league'].isin(LEAGUES_FILES.keys()) & tips['void_reason'].isnull()].copy()
    print(f"Total valid tips matches in 7 target leagues: {len(valid_tips)}")

    # Load locked model predictions
    all_preds = []
    for t_lg, f_stem in LEAGUES_FILES.items():
        df_p = pd.read_csv(ROOT / "reports" / "joint_goal_model" / f"{f_stem}_predictions.csv")
        df_p = df_p[df_p['season'] == '2026-27'].copy()
        df_p['league'] = t_lg
        all_preds.append(df_p)
    model_df = pd.concat(all_preds, ignore_index=True)
    print(f"Loaded {len(model_df)} locked predictions from reports/joint_goal_model/")

    # Load league configurations and team name -> internal ID mappings
    league_configs = {}
    league_raw_matches = {}
    league_name_to_id = {}
    for t_lg, f_stem in LEAGUES_FILES.items():
        with open(ROOT / "reports" / "joint_goal_model" / f"{f_stem}_model.json", "r", encoding="utf-8") as f:
            league_configs[t_lg] = json.load(f)
        matches, _ = load_matches(t_lg)
        league_raw_matches[t_lg] = matches
        name_map = {}
        for row in matches:
            if "home_name" in row:
                name_map[row["home_name"]] = row["home"]
            if "away_name" in row:
                name_map[row["away_name"]] = row["away"]
        league_name_to_id[t_lg] = name_map

    # Process all matches
    rows = []
    result_map = {'1': 0, 'X': 1, '2': 2}

    for idx, r in valid_tips.iterrows():
        lg = r['league']
        h_orig = r['home']
        a_orig = r['away']
        h = TEAM_MAP.get(h_orig, h_orig)
        a = TEAM_MAP.get(a_orig, a_orig)
        pin_h = float(r['pin_close_home'])
        pin_x = float(r['pin_close_draw'])
        pin_a = float(r['pin_close_away'])
        raw_result = str(r['result']).strip()
        reversed_flag = (r.get('teams_reversed_after_logging') == 1)
        if reversed_flag:
            h, a = a, h
            pin_h, pin_a = pin_a, pin_h
            if raw_result == '1':
                raw_result = '2'
            elif raw_result == '2':
                raw_result = '1'

        p_shin, z_val = shin_devig(pin_h, pin_x, pin_a)
        p_power = power_devig(pin_h, pin_x, pin_a)
        p_prop = prop_devig(pin_h, pin_x, pin_a)

        act_idx = result_map[raw_result]

        # Check if pre-recorded prediction exists
        m = model_df[(model_df['league'] == lg) & (model_df['home_name'] == h) & (model_df['away_name'] == a)]
        is_pre_recorded = False
        if len(m) == 1:
            is_pre_recorded = True
            raw_probs = m.iloc[0]['probabilities']
            m_probs = ast.literal_eval(raw_probs) if isinstance(raw_probs, str) else raw_probs
            p_model = np.array(m_probs, dtype=float)
        else:
            # Walk-forward prediction for remaining matches using exact frozen config
            cfg = league_configs[lg]
            sel = cfg['selected']
            base_cfg = cfg['baseline_settings']
            all_m = league_raw_matches[lg]
            name_map = league_name_to_id[lg]
            h_model = name_map.get(h, h)
            a_model = name_map.get(a, a)

            # Match date
            m_date_str = str(r['kickoff_utc'])[:10]
            m_date = date.fromisoformat(m_date_str)

            # Baseline RunningLeague
            hist_matches = [row for row in all_m if row['match_date'] < m_date]
            rl = RunningLeague(base_cfg['prior_goals'], base_cfg['half_life_days'])
            for row in hist_matches:
                rl.update(row)

            # Dummy row for predict
            dummy_row = {'home': h_model, 'away': a_model, 'season': '2026-27', 'match_date': m_date}
            base_p, _, _, _ = rl.predict(dummy_row)
            base_cal = np.array(temperature_scale(base_p, base_cfg['temperature']))

            weight = sel['blend']
            if weight == 0:
                p_model = base_cal
            else:
                # Joint model refit as of first fixture date of month (matching train_joint_goal_model.py)
                month_dates = [
                    row['match_date'] for row in all_m
                    if row['match_date'].year == m_date.year and row['match_date'].month == m_date.month
                ]
                cutoff = min(month_dates + [m_date])
                joint_hist = [row for row in all_m if row['match_date'] < cutoff]
                jm = JointGoalModel(sel['half_life_days'], sel['team_precision']).fit(joint_hist, cutoff)
                fc = jm.forecast(h_model, a_model, m_date, bool(sel.get('uncertainty', False)))
                mat = fc['matrix']
                h_idx, a_idx = np.indices(mat.shape)
                outcomes = np.array([mat[h_idx > a_idx].sum(), mat[h_idx == a_idx].sum(), mat[h_idx < a_idx].sum()])
                joint_cal = np.array(temperature_scale(outcomes.tolist(), sel['temperature']))
                p_model = (1 - weight) * base_cal + weight * joint_cal

            p_model = p_model / np.sum(p_model)

        # Log losses
        ll_model = -math.log(max(p_model[act_idx], 1e-12))
        ll_pinnacle_shin = -math.log(max(p_shin[act_idx], 1e-12))
        ll_pinnacle_power = -math.log(max(p_power[act_idx], 1e-12))
        ll_pinnacle_prop = -math.log(max(p_prop[act_idx], 1e-12))
        
        # Brier scores
        y = np.zeros(3)
        y[act_idx] = 1.0
        brier_model = float(np.sum((p_model - y)**2))
        brier_shin = float(np.sum((p_shin - y)**2))

        rows.append({
            'id': r['id'],
            'date': str(r['kickoff_utc'])[:10],
            'cluster': str(r['kickoff_utc'])[:10], # group by date cluster
            'league': lg,
            'home': h,
            'away': a,
            'result': raw_result,
            'actual_idx': act_idx,
            'is_pre_recorded': is_pre_recorded,
            'p_model_home': p_model[0], 'p_model_draw': p_model[1], 'p_model_away': p_model[2],
            'p_shin_home': p_shin[0], 'p_shin_draw': p_shin[1], 'p_shin_away': p_shin[2],
            'pin_close_home': pin_h, 'pin_close_draw': pin_x, 'pin_close_away': pin_a,
            'shin_z': z_val,
            'll_model': ll_model,
            'll_pinnacle_shin': ll_pinnacle_shin,
            'll_pinnacle_power': ll_pinnacle_power,
            'll_pinnacle_prop': ll_pinnacle_prop,
            'delta_ll_shin': ll_model - ll_pinnacle_shin,
            'delta_ll_power': ll_model - ll_pinnacle_power,
            'delta_ll_prop': ll_model - ll_pinnacle_prop,
            'brier_model': brier_model,
            'brier_shin': brier_shin,
            'delta_brier': brier_model - brier_shin
        })

    df = pd.DataFrame(rows)
    df.to_csv(REPORTS_DIR / "walk_forward_evaluation_records.csv", index=False)
    print(f"Processed {len(df)} matches. Pre-recorded: {df['is_pre_recorded'].sum()} / {len(df)}")

    # Run Cluster-Bootstrap Analysis
    def run_cluster_bootstrap(sub_df: pd.DataFrame, n_iter: int = 10000, seed: int = 42) -> dict:
        rng = np.random.default_rng(seed)
        clusters = sub_df['cluster'].unique()
        n_clusters = len(clusters)
        cluster_groups = {c: sub_df[sub_df['cluster'] == c] for c in clusters}
        
        diffs = []
        diffs_power = []
        diffs_prop = []
        diffs_brier = []
        
        mean_ll_m = sub_df['ll_model'].mean()
        mean_ll_shin = sub_df['ll_pinnacle_shin'].mean()
        obs_delta = mean_ll_m - mean_ll_shin
        
        for _ in range(n_iter):
            sampled_c = rng.choice(clusters, size=n_clusters, replace=True)
            sampled_df = pd.concat([cluster_groups[c] for c in sampled_c], ignore_index=True)
            d_shin = sampled_df['ll_model'].mean() - sampled_df['ll_pinnacle_shin'].mean()
            d_pow = sampled_df['ll_model'].mean() - sampled_df['ll_pinnacle_power'].mean()
            d_prop = sampled_df['ll_model'].mean() - sampled_df['ll_pinnacle_prop'].mean()
            d_br = sampled_df['brier_model'].mean() - sampled_df['brier_shin'].mean()
            
            diffs.append(d_shin)
            diffs_power.append(d_pow)
            diffs_prop.append(d_prop)
            diffs_brier.append(d_br)
            
        diffs = np.array(diffs)
        ci_lower, ci_upper = np.percentile(diffs, [2.5, 97.5])
        ci_pow = np.percentile(diffs_power, [2.5, 97.5])
        ci_prop = np.percentile(diffs_prop, [2.5, 97.5])
        ci_br = np.percentile(diffs_brier, [2.5, 97.5])
        
        p_val_superior = np.mean(diffs >= 0) # P(Delta LL >= 0)
        
        return {
            'n_matches': len(sub_df),
            'n_clusters': n_clusters,
            'll_model': mean_ll_m,
            'll_pinnacle_shin': mean_ll_shin,
            'obs_delta_ll': obs_delta,
            'ci_lower': ci_lower,
            'ci_upper': ci_upper,
            'p_value_superior': p_val_superior,
            'ci_power': ci_pow.tolist(),
            'ci_prop': ci_prop.tolist(),
            'obs_delta_brier': sub_df['brier_model'].mean() - sub_df['brier_shin'].mean(),
            'ci_brier': ci_br.tolist()
        }

    # Evaluate full 615 matches
    res_full = run_cluster_bootstrap(df)
    # Evaluate 537 strictly pre-locked matches
    res_locked = run_cluster_bootstrap(df[df['is_pre_recorded']])

    print("\n================== FULL SAMPLE (N = 615) ==================")
    print(f"Model Log-Loss:         {res_full['ll_model']:.5f}")
    print(f"Pinnacle Shin Log-Loss: {res_full['ll_pinnacle_shin']:.5f}")
    print(f"Delta LL (Model - Pin): {res_full['obs_delta_ll']:+.5f}")
    print(f"95% Cluster-CI:         [{res_full['ci_lower']:+.5f}, {res_full['ci_upper']:+.5f}]")
    print(f"Upper Bound < 0?:       {res_full['ci_upper'] < 0} (Decision Rule: {'PASSED' if res_full['ci_upper'] < 0 else 'DESTEKLENMEZ'})")

    print("\n================ PRE-LOCKED SUBSET (N = 537) ===============")
    print(f"Model Log-Loss:         {res_locked['ll_model']:.5f}")
    print(f"Pinnacle Shin Log-Loss: {res_locked['ll_pinnacle_shin']:.5f}")
    print(f"Delta LL (Model - Pin): {res_locked['obs_delta_ll']:+.5f}")
    print(f"95% Cluster-CI:         [{res_locked['ci_lower']:+.5f}, {res_locked['ci_upper']:+.5f}]")
    print(f"Upper Bound < 0?:       {res_locked['ci_upper'] < 0} (Decision Rule: {'PASSED' if res_locked['ci_upper'] < 0 else 'DESTEKLENMEZ'})")

    # League-by-league descriptive breakdown
    league_breakdown = {}
    for lg in LEAGUES_FILES.keys():
        sub_lg = df[df['league'] == lg]
        m_ll = sub_lg['ll_model'].mean()
        p_ll = sub_lg['ll_pinnacle_shin'].mean()
        d_ll = m_ll - p_ll
        league_breakdown[lg] = {
            'n': len(sub_lg),
            'model_ll': m_ll,
            'shin_ll': p_ll,
            'delta_ll': d_ll,
            'brier_model': sub_lg['brier_model'].mean(),
            'brier_shin': sub_lg['brier_shin'].mean(),
            'delta_brier': sub_lg['brier_model'].mean() - sub_lg['brier_shin'].mean()
        }

    # Calibration evaluation
    # Expected Calibration Error (ECE) for model vs Pinnacle (Top-1 and Classwise)
    def compute_ece(probs, actuals, n_bins=10):
        conf = np.max(probs, axis=1)
        pred_class = np.argmax(probs, axis=1)
        correct = (pred_class == actuals).astype(float)

        bins = np.linspace(0.0, 1.0, n_bins + 1)
        ece = 0.0
        n_total = len(actuals)

        bin_data = []
        for i in range(n_bins):
            if i == n_bins - 1:
                mask = (conf >= bins[i]) & (conf <= bins[i + 1])
                bracket = f"[{bins[i]:.1f}-{bins[i+1]:.1f}]"
            else:
                mask = (conf >= bins[i]) & (conf < bins[i + 1])
                bracket = f"[{bins[i]:.1f}-{bins[i+1]:.1f})"
            if np.sum(mask) > 0:
                bin_acc = float(np.mean(correct[mask]))
                bin_conf = float(np.mean(conf[mask]))
                bin_weight = float(np.sum(mask) / n_total)
                ece += bin_weight * abs(bin_acc - bin_conf)
                bin_data.append({'bin': bracket, 'count': int(np.sum(mask)), 'acc': bin_acc, 'conf': bin_conf})
        return float(ece), bin_data

    def compute_classwise_ece(probs, actuals, n_bins=10):
        bins = np.linspace(0.0, 1.0, n_bins + 1)
        n_total = len(actuals)
        per_class_ece = []
        for cls_idx in range(probs.shape[1]):
            cls_probs = probs[:, cls_idx]
            cls_actuals = (actuals == cls_idx).astype(float)
            cls_ece = 0.0
            for i in range(n_bins):
                if i == n_bins - 1:
                    mask = (cls_probs >= bins[i]) & (cls_probs <= bins[i + 1])
                else:
                    mask = (cls_probs >= bins[i]) & (cls_probs < bins[i + 1])
                if np.sum(mask) > 0:
                    cls_ece += float(np.sum(mask) / n_total) * abs(float(np.mean(cls_actuals[mask])) - float(np.mean(cls_probs[mask])))
            per_class_ece.append(cls_ece)
        return float(np.mean(per_class_ece)), {'home': per_class_ece[0], 'draw': per_class_ece[1], 'away': per_class_ece[2]}

    m_probs_arr = df[['p_model_home', 'p_model_draw', 'p_model_away']].values
    shin_probs_arr = df[['p_shin_home', 'p_shin_draw', 'p_shin_away']].values
    act_arr = df['actual_idx'].values

    ece_model, model_bins = compute_ece(m_probs_arr, act_arr)
    ece_shin, shin_bins = compute_ece(shin_probs_arr, act_arr)
    cw_ece_model, cw_model_detail = compute_classwise_ece(m_probs_arr, act_arr)
    cw_ece_shin, cw_shin_detail = compute_classwise_ece(shin_probs_arr, act_arr)

    # Save summary report
    summary = {
        'full_sample': res_full,
        'locked_subset': res_locked,
        'leagues': league_breakdown,
        'ece': {'model': ece_model, 'pinnacle_shin': ece_shin},
        'ece_classwise': {
            'model': cw_ece_model,
            'pinnacle_shin': cw_ece_shin,
            'model_by_class': cw_model_detail,
            'pinnacle_shin_by_class': cw_shin_detail,
        },
        'calibration_bins': {'model': model_bins, 'pinnacle_shin': shin_bins}
    }
    with open(REPORTS_DIR / "evaluation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\nSummary saved to reports/pinnacle_evaluation/evaluation_summary.json")

if __name__ == '__main__':
    main()

