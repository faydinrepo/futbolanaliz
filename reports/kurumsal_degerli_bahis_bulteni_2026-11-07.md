# Kurumsal Değer Odaklı Bahis Bülteni & Tuzak Analizi (2026-11-07)
*Üretilme Zamanı: 2026-11-08 00:44:31 (Europe/Istanbul)*

> [!IMPORTANT]
> **Sıfır Banko İlkesi:** Bu sistemde 'banko' diye bir kavram yoktur. İddaa oranlarının kâr marjı (overround) kazınmış, modelin kalibre olasılığı ile piyasa karşılaştırılarak sadece **+EV (Matematiksel Değer)** taşıyan seçimler filtrelenmiştir. Oranı 1.20 - 1.40 olup uzun vadede eksi getiri sağlayan tüm 'kör bankolar' doğrudan **TUZAK ORAN** olarak etiketlenmiştir.

---

## 💎 1. Günün Doğrulanmış +EV (Değerli) Fırsatları

| Maç | Lig | Bahis / Seçim | Oran | Model % | Piyasa Adil % | Edge (+Fark) | EV (Beklenen Değer) | Kasa Payı (Kelly) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `result_and_btts: 2_no` | **9.04** | %13.4 | %9.3 | **+%4.1** | **+%20.7** | **%0.6** |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `total_goals_3_5: under` | **1.71** | %67.9 | %50.9 | **+%17.0** | **+%16.1** | **%2.5** |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `total_goals_4_5: under` | **1.24** | %83.9 | %69.8 | **+%14.1** | **+%4.0** | **%2.5** |
| **Galatasaray vs Amed SK** | Süper Lig | `result: X` | **4.59** | %24.1 | %18.4 | **+%5.7** | **+%10.5** | **%0.7** |
| **Galatasaray vs Amed SK** | Süper Lig | `result: 2` | **5.72** | %20.0 | %14.7 | **+%5.3** | **+%14.6** | **%0.8** |
| **Valencia CF vs Real Madrid CF** | La Liga | `result: 1` | **8.87** | %20.6 | %9.8 | **+%10.8** | **+%83.1** | **%2.5** |
| **Valencia CF vs Real Madrid CF** | La Liga | `result: X` | **5.69** | %25.0 | %15.3 | **+%9.8** | **+%42.4** | **%2.3** |
| **Valencia CF vs Real Madrid CF** | La Liga | `result_and_btts: 1_yes` | **16.00** | %9.8 | %5.2 | **+%4.6** | **+%57.6** | **%1.0** |
| **Valencia CF vs Real Madrid CF** | La Liga | `result_and_btts: 1_no` | **18.95** | %10.8 | %4.4 | **+%6.4** | **+%104.3** | **%1.5** |
| **Valencia CF vs Real Madrid CF** | La Liga | `result_and_btts: X_yes` | **7.29** | %17.5 | %11.5 | **+%6.1** | **+%27.9** | **%1.1** |
| **Valencia CF vs Real Madrid CF** | La Liga | `result_and_btts: X_no` | **21.75** | %7.5 | %3.8 | **+%3.6** | **+%62.9** | **%0.8** |
| **Valencia CF vs Real Madrid CF** | La Liga | `total_goals_3_5: under` | **1.52** | %72.8 | %57.2 | **+%15.7** | **+%10.7** | **%2.5** |
| **Valencia CF vs Real Madrid CF** | La Liga | `total_goals_2_5: under` | **2.43** | %50.8 | %35.7 | **+%15.1** | **+%23.4** | **%2.5** |

> [!TIP]
> Yukarıdaki seçimler İddaa'nın piyasa marjına rağmen istatistiksel avantaj sunan maçlardır. Belirtilen kasa payları (Quarter Kelly) tek maç (Single Bet) olarak değerlendirilmelidir.
---

## ⛔ 2. Tespit Edilen 'Kör Banko' ve Tuzak Oranlar (-EV Traps)
*(Yüksek olasılık yanılsamasıyla oynatılan ama oranının düşüklüğü yüzünden uzun vadede kasayı eriten maçlar)*

| Maç | Lig | Tuzak Bahis | Verilen Oran | Model % | Gereken Başabaş % | Eksi Değer (EV) | Analiz & Uyarı |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Parma Calcio 1913 vs Bologna FC 1909** | Serie A | `result: 2` | 1.52 | %49.1 | %65.8 | **-%25.4** | Yüksek olasılık gibi gözükse de oran (1.52) matematiksel olarak dezavantajlıdır. EV: -%25.4. Uzun vadede kesin kaybettirir! |
| **Parma Calcio 1913 vs Bologna FC 1909** | Serie A | `total_goals_2_5: over` | 1.89 | %33.8 | %52.9 | **-%36.0** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%66.2) öngörüyor. Model olasılığı (%33.8) %50'nin altında kaldığından, oran cazibesi (1.89) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `result: 1` | 1.74 | %46.1 | %57.5 | **-%19.9** | Yüksek olasılık gibi gözükse de oran (1.74) matematiksel olarak dezavantajlıdır. EV: -%19.9. Uzun vadede kesin kaybettirir! |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `total_goals_3_5: over` | 1.77 | %32.1 | %56.5 | **-%43.2** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%67.9) öngörüyor. Model olasılığı (%32.1) %50'nin altında kaldığından, oran cazibesi (1.77) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `both_teams_score: yes` | 1.27 | %57.4 | %78.7 | **-%27.1** | Yüksek olasılık gibi gözükse de oran (1.27) matematiksel olarak dezavantajlıdır. EV: -%27.1. Uzun vadede kesin kaybettirir! |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `both_teams_score: no` | 2.75 | %42.6 | %36.4 | **-%17.2** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%57.4) öngörüyor. Model olasılığı (%42.6) %50'nin altında kaldığından, oran cazibesi (2.75) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `total_goals_4_5: over` | 2.87 | %16.1 | %34.8 | **-%53.7** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%83.9) öngörüyor. Model olasılığı (%16.1) %50'nin altında kaldığından, oran cazibesi (2.87) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `total_goals_2_5: under` | 2.81 | %45.7 | %35.6 | **-%28.3** | YÜKSEK TEMPO VETOSU: Maçın toplam beklenen golü (2.86 xG >= 2.70) gol beklentisi yüksek bir mücadeleye işaret ediyor. 2.5 Alt seçimi yön çelişkisi nedeniyle VETO edildi. |
| **VfB Stuttgart vs SV Werder Bremen** | Bundesliga | `total_goals_2_5: over` | 1.25 | %54.3 | %80.0 | **-%32.1** | Yüksek olasılık gibi gözükse de oran (1.25) matematiksel olarak dezavantajlıdır. EV: -%32.1. Uzun vadede kesin kaybettirir! |
| **Galatasaray vs Amed SK** | Süper Lig | `result: 1` | 1.26 | %55.9 | %79.4 | **-%29.6** | Yüksek olasılık gibi gözükse de oran (1.26) matematiksel olarak dezavantajlıdır. EV: -%29.6. Uzun vadede kesin kaybettirir! |
| **Galatasaray vs Amed SK** | Süper Lig | `total_goals_2_5: under` | 2.51 | %47.7 | %39.8 | **-%19.8** | YÜKSEK TEMPO VETOSU: Maçın toplam beklenen golü (2.80 xG >= 2.70) gol beklentisi yüksek bir mücadeleye işaret ediyor. 2.5 Alt seçimi yön çelişkisi nedeniyle VETO edildi. |
| **Galatasaray vs Amed SK** | Süper Lig | `total_goals_2_5: over` | 1.27 | %52.3 | %78.7 | **-%33.6** | Yüksek olasılık gibi gözükse de oran (1.27) matematiksel olarak dezavantajlıdır. EV: -%33.6. Uzun vadede kesin kaybettirir! |
| **Göztepe vs Başakşehir** | Süper Lig | `result: 1` | 1.74 | %57.1 | %57.5 | **-%0.6** | Yüksek olasılık gibi gözükse de oran (1.74) matematiksel olarak dezavantajlıdır. EV: -%0.6. Uzun vadede kesin kaybettirir! |
| **Göztepe vs Başakşehir** | Süper Lig | `total_goals_2_5: under` | 1.91 | %48.6 | %52.4 | **-%7.1** | YÜKSEK TEMPO VETOSU: Maçın toplam beklenen golü (2.77 xG >= 2.70) gol beklentisi yüksek bir mücadeleye işaret ediyor. 2.5 Alt seçimi yön çelişkisi nedeniyle VETO edildi. |
| **Göztepe vs Başakşehir** | Süper Lig | `total_goals_2_5: over` | 1.51 | %51.4 | %66.2 | **-%22.4** | Yüksek olasılık gibi gözükse de oran (1.51) matematiksel olarak dezavantajlıdır. EV: -%22.4. Uzun vadede kesin kaybettirir! |
| **AS Roma vs US Sassuolo Calcio** | Serie A | `result: 1` | 1.16 | %77.7 | %86.2 | **-%9.9** | Yüksek olasılık gibi gözükse de oran (1.16) matematiksel olarak dezavantajlıdır. EV: -%9.9. Uzun vadede kesin kaybettirir! |
| **AS Roma vs US Sassuolo Calcio** | Serie A | `total_goals_2_5: under` | 2.66 | %49.7 | %37.6 | **-%32.2** | YÜKSEK TEMPO VETOSU: Maçın toplam beklenen golü (2.84 xG >= 2.70) gol beklentisi yüksek bir mücadeleye işaret ediyor. 2.5 Alt seçimi yön çelişkisi nedeniyle VETO edildi. |
| **AS Roma vs US Sassuolo Calcio** | Serie A | `total_goals_2_5: over` | 1.23 | %50.3 | %81.3 | **-%38.1** | Yüksek olasılık gibi gözükse de oran (1.23) matematiksel olarak dezavantajlıdır. EV: -%38.1. Uzun vadede kesin kaybettirir! |
| **Valencia CF vs Real Madrid CF** | La Liga | `result: 2` | 1.16 | %54.3 | %86.2 | **-%37.0** | Yüksek olasılık gibi gözükse de oran (1.16) matematiksel olarak dezavantajlıdır. EV: -%37.0. Uzun vadede kesin kaybettirir! |
| **Valencia CF vs Real Madrid CF** | La Liga | `total_goals_3_5: over` | 2.03 | %27.2 | %49.3 | **-%44.8** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%72.8) öngörüyor. Model olasılığı (%27.2) %50'nin altında kaldığından, oran cazibesi (2.03) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **Valencia CF vs Real Madrid CF** | La Liga | `both_teams_score: yes` | 1.74 | %50.5 | %57.5 | **-%12.0** | Yüksek olasılık gibi gözükse de oran (1.74) matematiksel olarak dezavantajlıdır. EV: -%12.0. Uzun vadede kesin kaybettirir! |
| **Valencia CF vs Real Madrid CF** | La Liga | `both_teams_score: no` | 1.74 | %49.5 | %57.5 | **-%14.0** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%50.5) öngörüyor. Model olasılığı (%49.5) %50'nin altında kaldığından, oran cazibesi (1.74) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **Valencia CF vs Real Madrid CF** | La Liga | `total_goals_4_5: over` | 3.45 | %12.6 | %29.0 | **-%56.6** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%87.4) öngörüyor. Model olasılığı (%12.6) %50'nin altında kaldığından, oran cazibesi (3.45) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |
| **Valencia CF vs Real Madrid CF** | La Liga | `total_goals_2_5: over` | 1.35 | %49.2 | %74.1 | **-%33.5** | YÖN ÇELİŞKİSİ VETOSU: Model bu maçta bariz şekilde karşı seçeneği (%50.8) öngörüyor. Model olasılığı (%49.2) %50'nin altında kaldığından, oran cazibesi (1.35) 'Azınlık Tuzağı' (Minority Trap) oluşturur; onaylanamaz. |

---

## ⚽ 3. Maç Bazlı Bütünsel Saha, Korner ve Tempo Analizleri

| Maç | Beklenen xG | Saha & Canlı Hava | Korner Durumu & Tahmin | Oran Durumu |
| :--- | :---: | :--- | :--- | :--- |
| **Parma Calcio 1913 vs Bologna FC 1909** (Serie A) | Ev 0.8 - Dep 1.4 (Top: 2.2 xG) | Parma Calcio 1913 Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~9.2 (✅ Uygun) | ✅ Canlı Oran Doğrulandı |
| **CA Osasuna vs Athletic Club** (La Liga) | Ev 1.02 - Dep 0.98 (Top: 2.0 xG) | CA Osasuna Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~8.4 (✅ Uygun) | ⚠️ Oran Yok / Çekilemedi |
| **VfB Stuttgart vs SV Werder Bremen** (Bundesliga) | Ev 1.64 - Dep 1.22 (Top: 2.86 xG) | VfB Stuttgart Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~8.4 (✅ Uygun) | ✅ Canlı Oran Doğrulandı |
| **Galatasaray vs Amed SK** (Süper Lig) | Ev 1.82 - Dep 0.98 (Top: 2.8 xG) | Ali Sami Yen Spor Kompleksi RAMS Park (7.6°C, normal (3 km/s rüzgar), Zemin: natural_grass) | ~11.6 (⛔ VETO: VETO: Missing verified team corner event tracking for ['Amed SK']. Prediction is descriptive context only.) | ✅ Canlı Oran Doğrulandı |
| **Göztepe vs Başakşehir** (Süper Lig) | Ev 1.83 - Dep 0.94 (Top: 2.77 xG) | Göztepe Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~10.4 (✅ Uygun) | ✅ Canlı Oran Doğrulandı |
| **AS Roma vs US Sassuolo Calcio** (Serie A) | Ev 2.34 - Dep 0.5 (Top: 2.84 xG) | AS Roma Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~12.8 (✅ Uygun) | ✅ Canlı Oran Doğrulandı |
| **Paris Saint-Germain FC vs ES Troyes AC** (Ligue 1) | Ev 1.75 - Dep 0.75 (Top: 2.5 xG) | Paris Saint-Germain FC Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~10.3 (✅ Uygun) | ⚠️ Oran Yok / Çekilemedi |
| **Valencia CF vs Real Madrid CF** (La Liga) | Ev 0.95 - Dep 1.72 (Top: 2.67 xG) | Valencia CF Stadyumu (Genel) (15.0°C, normal (10 km/s rüzgar), Zemin: natural_grass) | ~11.1 (✅ Uygun) | ✅ Canlı Oran Doğrulandı |

---
### Kurumsal Model Metodolojisi
1. **Dixon-Coles & Poisson Entegrasyonu:** 2.989 out-of-sample maçta test edilmiş ve %50.6 1X2 başarımı doğrulanmış model parametreleri.
2. **Oran Marjı Kazıma (De-vigging):** İddaa'nın %8-12 kâr marjı orandan arındırılarak gerçek piyasa beklentisi ortaya çıkarılmıştır.
3. **Sıfır Banko Prensibi:** $EV < 0$ olan hiçbir seçim ne kadar güvenilirse görünsün kupona alınmaz.
