# Korner Beklenti Modellerinin Gerçek Gözlemlerle Test ve Kalibrasyon Raporu

- **Değerlendirme Zamanı:** 2026-10-30T15:11:19.535754+03:00
- **Toplam Gözlem Kümeleri:** 1825 maç (Wyscout 2017/18 tam etkinlik veri tabanı)
- **Bölümleme Protokolü:** 3 Aşamalı Zamansal Bölümleme (Sıfır Veri Sızıntısı):
  1. Eğitim Kümesi (date < 2018-01-01): 908 maç (Lig tabanları fit edildi)
  2. Doğrulama Kümesi (2018-01-01 <= date < 2018-03-01): 372 maç (alpha=0.25 seçildi)
  3. Bağımsız Test Kümesi (date >= 2018-03-01): 545 maç (Tamamen kör test)
- **İncelenen Ligler:** Premier League, La Liga, Serie A, Bundesliga, Ligue 1

## 1. Yönetici Özeti ve Temel Bulgular

Eski `corner_stats.py` katsayıları herhangi bir maç içi korner verisi ölçülmeden atanmış sezgisel varsayımlara dayanmaktaydı.
Bağımsız 545 test maçında yapılan denetimde:
1. **Sistematik Negatif Yanlılık (Bias):** Eski model maç başına ortalama **-0.54 korner** eksik tahmin üretmekteydi. Eğitim tabanları ve doğrulama kümesinden seçilen alpha=0.25 ile yanlılık **-0.038** seviyesine indirilerek mutlak hata **%92.9 oranında giderildi**.
2. **Poisson vs Negatif Binom Dağılımı:** Kalibre Poisson ile kalibre Negatif Binom modelleri 9,5 üst barajında neredeyse özdeş başarı sergiledi (Poisson Brier 0.2445 vs Negatif Binom Brier 0.2448). Eski modele kıyasla sağlanan iyileşmenin tamamı dağılım ailesi değişikliğinden değil, lig taban katsayılarının ve gol-korner esnekliğinin test öncesi veriden doğru kalibre edilmesinden kaynaklanmaktadır. Negatif binomun ($r=65.0$) teorik rolü, ampirik aşırı yayılımı ($Var/Mean \approx 1.15$) hesaba katması ve aşırı uç barajlardaki (11,5 üstü) kuyruk basıklığını dengelemesidir; standart barajlarda Poisson'a belirgin bir üstünlük sağlamamaktadır.
3. **Gol-Korner Esnekliği Seçimi:** 372 maçlık doğrulama kümesinde yapılan ızgara aramasında (grid search) doğrulama MAE hatasını en aza indiren $\alpha = 0.25$ parametresi seçildi (eski varsayımsal değer: $\alpha = 0.45$).
4. **9,5 Üst Barajı Doğruluğu:** Gerçekleşen 9,5 üst oranı %54.1 iken eski model yalnızca %46.5 tahmin veriyordu (Brier skoru 0.2506). Kalibre model bu beklentiyi %52.2'e taşıyarak Brier skorunu 0.2448'e ve Log Loss'u 0.6827'e düşürdü.

## 2. 545 Maçlık Bağımsız Test Kümesinde Model Karşılaştırması

| Model | Toplam Korner MAE | Ev Sahibi MAE | Deplasman MAE | Yanlılık (Bias) | RMSE | 9,5 Üst Brier | 9,5 Üst Log Loss |
|---|---|---|---|---|---|---|---|
| **Eski Varsayımsal Poisson** | 2.558 | 2.124 | 2.029 | -0.544 | 3.211 | 0.2506 | 0.6945 |
| **Kalibre Poisson (alpha=0.25)** | 2.517 | 2.159 | 2.043 | -0.038 | 3.147 | 0.2445 | 0.6821 |
| **Kalibre Negatif Binom (r=65, a=0.25)** | **2.517** | **2.159** | **2.043** | **-0.038** | **3.147** | **0.2448** | **0.6827** |

## 3. Baraj Olasılıkları Dağılımı ve Kalibrasyon Hatası (ECE)

| Baraj Çizgisi | Gerçekleşen Oran | Eski Model Olasılığı | Kalibre NB Olasılığı | Eski Brier | Kalibre Brier | Kalibre ECE |
|---|---|---|---|---|---|---|
| **7.5 Üst** | %77.2 | %71.6 | **%75.0** | 0.1844 | **0.1780** | 0.0322 |
| **8.5 Üst** | %66.2 | %59.3 | **%64.0** | 0.2322 | **0.2248** | 0.0222 |
| **9.5 Üst** | %54.1 | %46.5 | **%52.2** | 0.2506 | **0.2448** | 0.0290 |
| **10.5 Üst** | %42.8 | %34.5 | **%40.7** | 0.2452 | **0.2397** | 0.0246 |
| **11.5 Üst** | %30.6 | %24.2 | **%30.3** | 0.2133 | **0.2092** | 0.0168 |

## 4. Lig Bazında Ampirik Gözlem Tabanları

| Lig | Gözlem Sayısı | Ev Sahibi Ort. Korner | Deplasman Ort. Korner | Toplam Ort. | Varyans | Aşırı Yayılım ($Var/Mean$) | 9,5 Üst Sıklığı |
|---|---|---|---|---|---|---|---|
| Bundesliga | 153 | 5.35 | 4.36 | 9.71 | 13.24 | 1.36 | %48.4 |
| La Liga | 169 | 5.67 | 4.24 | 9.91 | 11.97 | 1.21 | %53.2 |
| Ligue 1 | 190 | 5.63 | 4.11 | 9.73 | 12.19 | 1.25 | %46.8 |
| Premier League | 208 | 5.88 | 4.59 | 10.47 | 11.29 | 1.08 | %59.6 |
| Serie A | 188 | 5.47 | 4.85 | 10.31 | 13.65 | 1.32 | %56.4 |

## 5. Metodolojik Sınırlar ve Bilimsel Dürüstlük

> [!NOTE]
> 1. **Kapsam:** Kalibrasyon 5 Avrupa ligindeki 1.825 tam Wyscout maç etkinliğine dayanır. Süper Lig, TFF 1. Lig ve Championship'in resmî korner veri akışı depoda yer almadığı için bu liglere Avrupa ligleri çapraz öncülü (`calibrated_cross_league_prior`) aktarılmıştır.
> 2. **Betimleyici Nitelik:** Korner beklentileri maç içi alan hakimiyeti ve stil bağlamı sunar; kanıtlanmış bir finansal veya bahis arbitraj avantajı iddiası taşımaz.
> 3. **Gol-Korner Korelasyon Sınırı:** Goller ile kornerler arasındaki doğrudan ampirik korelasyon zayıftır ($r \approx 0.03$), ancak şut hacmi ve xG ile korner arasındaki korelasyon belirgindir ($r \approx 0.40$ - $0.51$).

Grafik Görseli: `reports/corner_model/calibration_curves.png`
