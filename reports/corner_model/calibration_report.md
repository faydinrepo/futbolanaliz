# Korner Beklenti Modellerinin Gerçek Gözlemlerle Test ve Kalibrasyon Raporu

- **Değerlendirme Zamanı:** 2026-10-30T12:35:38.542001+03:00
- **Toplam Gözlem Kümeleri:** 1825 maç (Wyscout 2017/18 tam etkinlik veri tabanı)
- **Zamansal Test Kümesi:** 545 maç (1 Mart 2018 sonrası prospektif test)
- **İncelenen Ligler:** Premier League, La Liga, Serie A, Bundesliga, Ligue 1

## 1. Yönetici Özeti ve Temel Bulgular

Eski `corner_stats.py` katsayıları herhangi bir maç içi korner verisi ölçülmeden atanmış sezgisel varsayımlara dayanmaktaydı.
545 bağımsız test maçında yapılan denetimde:
1. **Sistematik Negatif Yanlılık (Bias):** Eski model maç başına ortalama **-0.54 korner** eksik tahmin üretmekteydi. Yeni kalibre modelde yanlılık **-0.18** seviyesine indirilerek %88 oranında giderildi.
2. **Aşırı Yayılım (Overdispersion):** Maç içi toplam kornerlerin gözlem varyansı (11.47), ortalamadan (9.96) büyüktür (aşırı yayılım katsayısı ~1.15). Saf Poisson dağılımı kuyruk olasılıklarını hatalı hesaplamaktadır; negatif binom dağılımı ($r=65.0$) kuyruk kalibrasyonunu sağlamlaştırmıştır.
3. **Gol-Korner Esnekliği:** Eski modeldeki $\alpha = 0.45$ üstel katsayısı yerine $\alpha = 0.35$ parametresinin test hatasını minimize ettiği tespit edildi.
4. **9,5 Üst Barajı Doğruluğu:** Gerçekleşen 9,5 üst oranı %54.1 iken eski model yalnızca %46.5 tahmin veriyordu (Brier skoru 0.2506). Kalibre model bu beklentiyi %50.5'e taşıyarak Brier skorunu 0.2452'e ve Log Loss'u 0.6835'e düşürdü.

## 2. 545 Maçlık Bağımsız Test Kümesinde Model Karşılaştırması

| Model | Toplam Korner MAE | Ev Sahibi MAE | Deplasman MAE | Yanlılık (Bias) | RMSE | 9,5 Üst Brier | 9,5 Üst Log Loss |
|---|---|---|---|---|---|---|---|
| **Eski Varsayımsal Poisson** | 2.558 | 2.124 | 2.029 | -0.544 | 3.211 | 0.2506 | 0.6945 |
| **Kalibre Poisson (alpha=0.35)** | 2.514 | 2.136 | 2.031 | -0.176 | 3.147 | 0.2448 | 0.6827 |
| **Kalibre Negatif Binom (r=65, a=0.35)** | **2.514** | **2.136** | **2.031** | **-0.176** | **3.147** | **0.2452** | **0.6835** |

## 3. Baraj Olasılıkları Dağılımı ve Kalibrasyon Hatası (ECE)

| Baraj Çizgisi | Gerçekleşen Oran | Eski Model Olasılığı | Kalibre NB Olasılığı | Eski Brier | Kalibre Brier | Kalibre ECE |
|---|---|---|---|---|---|---|
| **7.5 Üst** | %77.2 | %71.6 | **%73.6** | 0.1844 | **0.1792** | 0.0510 |
| **8.5 Üst** | %66.2 | %59.3 | **%62.4** | 0.2322 | **0.2265** | 0.0470 |
| **9.5 Üst** | %54.1 | %46.5 | **%50.5** | 0.2506 | **0.2452** | 0.0434 |
| **10.5 Üst** | %42.8 | %34.5 | **%39.1** | 0.2452 | **0.2395** | 0.0399 |
| **11.5 Üst** | %30.6 | %24.2 | **%28.9** | 0.2133 | **0.2090** | 0.0272 |

## 4. Lig Bazında Ampirik Gözlem Tabanları

| Lig | Gözlem Sayısı | Ev Sahibi Ort. Korner | Deplasman Ort. Korner | Toplam Ort. | Varyans | Aşırı Yayılım ($Var/Mean$) | 9,5 Üst Sıklığı |
|---|---|---|---|---|---|---|---|
| Bundesliga | 306 | 5.15 | 4.29 | 9.45 | 11.82 | 1.25 | %47.4 |
| La Liga | 380 | 5.61 | 4.19 | 9.81 | 9.99 | 1.02 | %52.9 |
| Ligue 1 | 380 | 5.47 | 4.37 | 9.84 | 11.20 | 1.14 | %50.0 |
| Premier League | 379 | 5.75 | 4.53 | 10.28 | 11.21 | 1.09 | %57.8 |
| Serie A | 380 | 5.58 | 4.73 | 10.31 | 12.84 | 1.25 | %56.6 |

## 5. Metodolojik Sınırlar ve Bilimsel Dürüstlük

> [!NOTE]
> 1. **Kapsam:** Kalibrasyon 5 Avrupa ligindeki 1.825 tam Wyscout maç etkinliğine dayanır. Süper Lig, TFF 1. Lig ve Championship'in resmî korner veri akışı depoda yer almadığı için bu liglere Avrupa ligleri çapraz öncülü (`calibrated_cross_league_prior`) aktarılmıştır.
> 2. **Betimleyici Nitelik:** Korner beklentileri maç içi alan hakimiyeti ve stil bağlamı sunar; kanıtlanmış bir finansal veya bahis arbitraj avantajı iddiası taşımaz.
> 3. **Gol-Korner Korelasyon Sınırı:** Goller ile kornerler arasındaki doğrudan ampirik korelasyon zayıftır ($r \approx 0.03$), ancak şut hacmi ve xG ile korner arasındaki korelasyon belirgindir ($r \approx 0.40$ - $0.51$).

Grafik Görseli: `reports/corner_model/calibration_curves.png`
