# TipsAudit 3-Yönlü Pinnacle Kapsama, Kalibrasyon ve CLV Değerlendirmesi

**Tarih:** 2026-11-30 23:51:09  
**Veri Kaynağı / Atıf:** `tipsaudit/track-record-public` (**CC BY 4.0**)  
**Protokol:** [PRE_REGISTRATION_ADDENDUM_LARGE_SAMPLE.md](../../PRE_REGISTRATION_ADDENDUM_LARGE_SAMPLE.md) (Revizyon 2)  

> [!WARNING]
> **ÖRNEKLEM STATÜSÜ (KAPILAR 1 & 2):** `tipsaudit-predictions-all.csv` 6 Kasım 2026'da durduğu için `post_tuning_unseen` = **0 maçtır**. Bu rapordaki tüm ölçümler önceki **615 maçlık (`seen_615`)** 3-yönlü Pinnacle arşivinde **keşifsel / genişleyen walk-forward** olarak sunulmaktadır. Çok-sezonlu gerçek büyük örneklem (`~7.500` maç) ve şut tabanlı xG vekili testi, çevrimdışı `football-data.co.uk` CSV'leri sağlandığında ayrıca çalıştırılacaktır.

## 1. Kapsamlı Model Özeti (N = 615 Maç, K = 57 Tarih Kümesi)

| Model | 1X2 Log-Loss | 1X2 Brier | 1X2 RPS | Tam Skor LL | Kalibrasyon Eğimi ($\beta$) | Top-1 ECE | Sınıf ECE |
|---|---:|---:|---:|---:|---:|---:|---:|
| **v1 (`JointGoalModel`)** | 0.98393 | 0.58481 | 0.20530 | 3.06618 | 1.1835 | 4.64% | 2.83% |
| **v2 (Rakip+DC+Matris T)** | 0.98720 | 0.58720 | 0.20597 | 3.08198 | 1.2678 | 3.90% | 3.17% |
| **Pinnacle Shin (Kapanış)** | **0.96176** | **0.57023** | **0.19871** | — | **1.1533** | **3.04%** | **3.10%** |

### Eşleştirilmiş (Paired) Kümelenmiş Bootstrap Karşılaştırmaları ($B = 10{,}000$)

| Karşılaştırma | Ortalama Fark | %95 Bootstrap GA |
|---|---:|:---:|
| v1 − Pinnacle Shin (1X2 LL) | +0.02217 | `[+0.00594, +0.03664]` |
| v2 − Pinnacle Shin (1X2 LL) | +0.02544 | `[+0.01061, +0.03888]` |
| v2 − v1 (1X2 LL) | +0.00327 | `[-0.00261, +0.00989]` |
| v2 − v1 (1X2 RPS) | +0.00068 | `[-0.00084, +0.00239]` |
| v2 − v1 (Tam Skor LL) | +0.01580 | `[+0.00441, +0.02864]` |
| v1 − Pinnacle Shin (1X2 RPS) | +0.00659 | `[+0.00153, +0.01117]` |
| v2 − Pinnacle Shin (1X2 RPS) | +0.00726 | `[+0.00253, +0.01144]` |

## 2. Genişleyen Aylık Walk-Forward Kapsama Testi (`>= 2026-10-01` OOS)

| Eval Ayı | Eğitim N | Test N | $T^*_{\text{mkt}}$ | $w^*_{v1}$ (vs Recal T) | $w^*_{v2}$ (vs Recal T) | $w^*_{v1}$ (vs Raw) | $w^*_{v2}$ (vs Raw) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-10 | 306 | 271 | 1.0380 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| 2026-11 | 577 | 38 | 0.8839 | 0.0417 | 0.0214 | 0.0000 | 0.0000 |

- **OOS Havuz Sonucu (Ekim–Kasım, $N=309$, $K=23$ küme):**
  - `Pool(Recal_T, v1) − Recal_T`: $\Delta LL_{enc} = -0.00010$ (%95 GA: `[-0.00037, +0.00010]`)
  - `Pool(Recal_T, v2) − Recal_T`: $\Delta LL_{enc} = +0.00000$ (%95 GA: `[-0.00007, +0.00009]`)
  - `Pool(Recal_Logit, v1) − Recal_Logit`: $\Delta LL = -0.00013$ (`[-0.00043, +0.00011]`)
  - `Recal_T − Raw_Shin`: `+0.00083` (`[-0.00348, +0.00403]`)
- **Tam 615 Maç In-Sample Referans Ağırlıkları (yalnızca iyimserlik kontrolü):** `w_v1_recalT=0.0868`, `w_v2_recalT=0.0460`, `t_mkt_full=0.8671`

## 3. Gerçek Açılış → Kapanış CLV Analizi (`pin_open_*` → `pin_close_*`)

| Model / Küme | Pearson $r$ (p) | Spearman $\rho$ (p) | Yön İsabeti (`|dev|>=2%`) | Ort. Olasılık CLV (`edge>=3%`) | Ort. Fiyat CLV (`edge>=3%`) |
|---|---|---|---:|---:|---:|
| v1 (Tüm 615) | +0.0981 (p=0.0000) | +0.0837 (p=0.0003) | 53.1% (599/1129) | +0.40% (n=486) | -5.41% |
| v2 (Tüm 615) | +0.0848 (p=0.0003) | +0.0854 (p=0.0002) | 55.0% (621/1130) | +0.29% (n=534) | -5.76% |
| v1 (Ekim–Kasım OOS) | +0.2045 (p=0.0000) | +0.1907 (p=0.0000) | 57.7% (358/620) | +0.88% (n=240) | -3.54% |
| v2 (Ekim–Kasım OOS) | +0.1920 (p=0.0000) | +0.1950 (p=0.0000) | 59.3% (376/634) | +0.77% (n=272) | -3.77% |

## 4. Lig Bazlı Betimleyici Kırılım

| Lig | N | v1 LL | v2 LL | Shin LL | v1 RPS | v2 RPS | Shin RPS | v1 Skor LL | v2 Skor LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bundesliga | 72 | 0.99503 | 0.99381 | 1.01467 | 0.21043 | 0.21000 | 0.21849 | 3.28266 | 3.30524 |
| Championship | 143 | 1.05532 | 1.05730 | 1.01767 | 0.22392 | 0.22443 | 0.21000 | 3.01869 | 3.02397 |
| La Liga | 88 | 0.93233 | 0.92170 | 0.89898 | 0.18417 | 0.18178 | 0.17865 | 2.97788 | 2.99217 |
| Ligue 1 | 72 | 0.94798 | 0.95556 | 0.92495 | 0.19357 | 0.19625 | 0.18625 | 3.02989 | 3.05107 |
| Premier League | 80 | 1.04302 | 1.03606 | 1.02866 | 0.21507 | 0.21309 | 0.20997 | 2.96263 | 2.95705 |
| Serie A | 90 | 0.91549 | 0.92560 | 0.90821 | 0.19257 | 0.19508 | 0.19105 | 3.10523 | 3.12171 |
| Süper Lig | 70 | 0.94897 | 0.97541 | 0.90226 | 0.20580 | 0.21040 | 0.19031 | 3.15701 | 3.20727 |