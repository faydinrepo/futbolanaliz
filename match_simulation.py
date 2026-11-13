import numpy as np
from scipy.stats import poisson

def simulate_match(home_team, away_team, base_home_xg, base_away_xg, 
                   home_motivation=1.0, away_motivation=1.0,
                   home_def_penalty=1.0, away_def_penalty=1.0,
                   simulations=50000):
    
    # Adjusted xG based on motivations and defensive absences
    # Higher def_penalty means conceding more goals (worse defense)
    adj_home_xg = base_home_xg * home_motivation * away_def_penalty
    adj_away_xg = base_away_xg * away_motivation * home_def_penalty
    
    # Monte Carlo simulation using Poisson distribution
    np.random.seed(42)
    home_goals = np.random.poisson(adj_home_xg, simulations)
    away_goals = np.random.poisson(adj_away_xg, simulations)
    
    # Calculate outcomes
    home_wins = np.sum(home_goals > away_goals) / simulations
    draws = np.sum(home_goals == away_goals) / simulations
    away_wins = np.sum(home_goals < away_goals) / simulations
    
    over_1_5 = np.sum((home_goals + away_goals) > 1.5) / simulations
    over_2_5 = np.sum((home_goals + away_goals) > 2.5) / simulations
    over_3_5 = np.sum((home_goals + away_goals) > 3.5) / simulations
    btts = np.sum((home_goals > 0) & (away_goals > 0)) / simulations
    
    # Top scorelines
    scorelines = {}
    for h, a in zip(home_goals, away_goals):
        score = f"{h}-{a}"
        scorelines[score] = scorelines.get(score, 0) + 1
        
    sorted_scores = sorted(scorelines.items(), key=lambda x: x[1], reverse=True)[:5]
    top_scores = [(score, count / simulations * 100) for score, count in sorted_scores]
    
    return {
        "match": f"{home_team} vs {away_team}",
        "adj_home_xg": adj_home_xg,
        "adj_away_xg": adj_away_xg,
        "home_win_pct": home_wins * 100,
        "draw_pct": draws * 100,
        "away_win_pct": away_wins * 100,
        "over_1_5": over_1_5 * 100,
        "over_2_5": over_2_5 * 100,
        "over_3_5": over_3_5 * 100,
        "btts": btts * 100,
        "top_scores": top_scores
    }

print("="*60)
print("GÜNCELLENMİŞ MONTE CARLO / DİNAMİK XG SİMÜLASYONU (50,000 TUR)")
print("="*60)

# 1. FRANSA vs TÜRKİYE
# Koşullar:
# Fransa: San Siro şoku sonrası liderlik reaksiyonu (mot: 1.25). Savunma eksikleri sürüyor (def_penalty: 1.15)
# Türkiye: Küme düştü, moral düşük, rotasyon olası (mot: 0.80). Ozan Kabak cezalı, savunma zaafı yüksek (def_penalty: 1.30)
res_fr_tr = simulate_match(
    home_team="Fransa", away_team="Türkiye",
    base_home_xg=2.10, base_away_xg=0.95,
    home_motivation=1.25, away_motivation=0.80,
    home_def_penalty=1.15, away_def_penalty=1.30
)

print(f"\n[{res_fr_tr['match']}]")
print(f"Dinamik xG: Fransa {res_fr_tr['adj_home_xg']:.2f} - {res_fr_tr['adj_away_xg']:.2f} Türkiye")
print(f"1 (Fransa): %{res_fr_tr['home_win_pct']:.1f} | X (Beraberlik): %{res_fr_tr['draw_pct']:.1f} | 2 (Türkiye): %{res_fr_tr['away_win_pct']:.1f}")
print(f"2.5 Üst: %{res_fr_tr['over_2_5']:.1f} | 3.5 Üst: %{res_fr_tr['over_3_5']:.1f} | KG Var: %{res_fr_tr['btts']:.1f}")
print("En Olası Skorlar:")
for score, pct in res_fr_tr['top_scores']:
    print(f"  {score} -> %{pct:.1f}")

# 2. BELÇİKA vs İTALYA
# Koşullar:
# Belçika: Ev sahibi, galibiyet lider yapabilir (mot: 1.20). Savunma geçiş hatası yapabiliyor (def_penalty: 1.10)
# İtalya: San Siro'daki moralle liderliği korumak zorunda (mot: 1.20). Defans formda (def_penalty: 0.95)
res_be_it = simulate_match(
    home_team="Belçika", away_team="İtalya",
    base_home_xg=1.45, base_away_xg=1.40,
    home_motivation=1.18, away_motivation=1.20,
    home_def_penalty=1.15, away_def_penalty=1.05
)

print(f"\n[{res_be_it['match']}]")
print(f"Dinamik xG: Belçika {res_be_it['adj_home_xg']:.2f} - {res_be_it['adj_away_xg']:.2f} İtalya")
print(f"1 (Belçika): %{res_be_it['home_win_pct']:.1f} | X (Beraberlik): %{res_be_it['draw_pct']:.1f} | 2 (İtalya): %{res_be_it['away_win_pct']:.1f}")
print(f"2.5 Üst: %{res_be_it['over_2_5']:.1f} | 3.5 Üst: %{res_be_it['over_3_5']:.1f} | KG Var: %{res_be_it['btts']:.1f}")
print("En Olası Skorlar:")
for score, pct in res_be_it['top_scores']:
    print(f"  {score} -> %{pct:.1f}")

