import pandas as pd
import numpy as np

df_eval = pd.read_csv("reports/pinnacle_evaluation/walk_forward_evaluation_records.csv")
sl = df_eval[df_eval['league'] == 'Süper Lig'].copy()

print(f"Toplam değerlendirilen Süper Lig maçı: {len(sl)}")
print("="*80)
print("SÜPER LİG 20 MAÇ BİREBİR KONTROL:")
print("="*80)

sample_20 = sl.iloc[::3].head(20)
for idx, r in sample_20.iterrows():
    h = str(r['home'])[:18].strip()
    a = str(r['away'])[:18].strip()
    dt = str(r['date'])
    res = str(r['result'])
    odds = f"{r['pin_close_home']:.2f}/{r['pin_close_draw']:.2f}/{r['pin_close_away']:.2f}"
    pm = f"%{r['p_model_home']*100:.1f}"
    ps = f"%{r['p_shin_home']*100:.1f}"
    dll = f"{r['delta_ll_shin']:+.4f}"
    print(f"{dt} | {h:18} vs {a:18} | Sonuç: {res} | Pin: {odds:15} | Mod: {pm:6} | Shin: {ps:6} | dLL: {dll}")

# Now let's recalculate bootstrap EXCLUDING Süper Lig
df_no_sl = df_eval[df_eval['league'] != 'Süper Lig'].copy()
print("\n" + "="*80)
print(f"SÜPER LİG HARİÇ BOOTSTRAP DEĞERLENDİRMESİ (N = {len(df_no_sl)} Maç)")
print("="*80)

def run_cluster_bootstrap(sub_df: pd.DataFrame, n_iter: int = 10000, seed: int = 42) -> dict:
    rng = np.random.default_rng(seed)
    clusters = sub_df['cluster'].unique()
    n_clusters = len(clusters)
    cluster_groups = {c: sub_df[sub_df['cluster'] == c] for c in clusters}
    
    diffs = []
    for _ in range(n_iter):
        sampled_c = rng.choice(clusters, size=n_clusters, replace=True)
        sampled_df = pd.concat([cluster_groups[c] for c in sampled_c], ignore_index=True)
        d_shin = sampled_df['ll_model'].mean() - sampled_df['ll_pinnacle_shin'].mean()
        diffs.append(d_shin)
        
    diffs = np.array(diffs)
    ci_lower, ci_upper = np.percentile(diffs, [2.5, 97.5])
    return {
        'n_matches': len(sub_df),
        'n_clusters': n_clusters,
        'll_model': sub_df['ll_model'].mean(),
        'll_pinnacle_shin': sub_df['ll_pinnacle_shin'].mean(),
        'obs_delta_ll': sub_df['ll_model'].mean() - sub_df['ll_pinnacle_shin'].mean(),
        'ci_lower': ci_lower,
        'ci_upper': ci_upper
    }

res_no_sl = run_cluster_bootstrap(df_no_sl)
print(f"Süper Lig Hariç Maç Sayısı: {res_no_sl['n_matches']}")
print(f"Model Log-Loss:             {res_no_sl['ll_model']:.5f}")
print(f"Pinnacle Shin Log-Loss:     {res_no_sl['ll_pinnacle_shin']:.5f}")
print(f"Delta LL (Model - Pin):     {res_no_sl['obs_delta_ll']:+.5f}")
print(f"%95 Kümelenmiş Bootstrap GA: [{res_no_sl['ci_lower']:+.5f}, {res_no_sl['ci_upper']:+.5f}]")
print(f"Üst Sınır < 0 mı?:          {res_no_sl['ci_upper'] < 0} (Karar: {'PASSED' if res_no_sl['ci_upper'] < 0 else 'DESTEKLENMEZ'})")

