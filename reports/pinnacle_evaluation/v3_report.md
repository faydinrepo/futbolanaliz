# Kulüp Gol Modeli v3 vs v2 vs v1 vs Pinnacle Kapanış Karşılaştırması

**Örneklem:** $N = 615$ maç ($K = 57$ tarih kümesi)  
**Yenilikler (v3):** Terfi/düşme Bayesçi ön dağılımları (`<= 2025-26` verisinden), sezon arası yaşlanma (`offseason_decay`), Dixon–Coles $\rho$, Laplace belirsizlik entegrasyonu ve 2-sezon (`2024-25` + `2025-26`) havuzlanmış sızıntısız hiperparametre seçimi.

**Seçilen Havuzlanmış Konfigürasyon:** `half_life=365.0`, `precision=10.0`, `offseason_decay=0.85`, `rho=-0.08`, `blend=0.0`, `temperature=1.0` (2024-25/2025-26 val LL: `0.99864`)
**2026-27 Terfi/Düşme Öncülleri (`<= 2025-26`):** `promoted=(-0.19201576835908643, 0.11309108872016783)`, `relegated=(0.0956653520671707, -0.13609124976089443)`

## 1. Genel Özet

| Model | 1X2 Log-Loss | 1X2 Brier | Top-1 ECE | Sınıf-Bazlı ECE | Pinnacle Farkı ($\Delta LL$) | %95 Bootstrap GA |
|---|---:|---:|---:|---:|---:|:---:|
| **v1 (Mevcut)** | 0.98393 | 0.58481 | 4.64% | 2.83% | +0.02217 | [+0.00594, +0.03664] |
| **v2 (Tek Sezon/Lig)** | 0.98720 | 0.58720 | 3.90% | 3.17% | +0.02544 | [+0.01061, +0.03888] |
| **v3 (Terfi/Düşme+Laplace)** | **0.99746** | **0.59440** | **1.72%** | **2.66%** | **+0.03570** | **[+0.02212, +0.04800]** |
| **Pinnacle Shin** | 0.96176 | 0.57023 | 3.04% | 3.10% | 0.00000 | — |

- **v3 vs v1 Farkı:** $\Delta LL = +0.01353$ (%95 GA: `[+0.00388, +0.02442]`)
- **Bağlayıcı Karar Kuralı ($CI_{\text{upper}} < 0$):** `DESTEKLENMEZ`

## 2. Terfi / Düşme Alt Kırılımı

| Alt Küme | Maç | v1 LL | v3 LL | Pinnacle LL | v3 − v1 | v3 − Pinnacle |
|---|---:|---:|---:|---:|---:|---:|
| Her İki Takım Yerleşik | 420 | 0.97010 | 0.97868 | 0.95199 | +0.00858 | +0.02669 |
| Yeni Takım İçeren (Toplam) | 195 | 1.01372 | 1.03789 | 0.98278 | +0.02417 | +0.05511 |
| Yükselen (Promoted) İçeren | 163 | 0.98909 | 1.00569 | 0.96399 | +0.01660 | +0.04170 |
| Düşen (Relegated PL→Champ) İçeren | 32 | 1.13916 | 1.20192 | 1.07851 | +0.06276 | +0.12341 |

## 3. Lig Bazlı Karşılaştırma

| Lig | Maç | v1 LL | v2 LL | v3 LL | Pinnacle LL | v3 − v1 | v3 − Pinnacle |
|---|---:|---:|---:|---:|---:|---:|---:|
| Premier League | 80 | 1.04302 | 1.03606 | 1.04692 | 1.02866 | +0.00391 | +0.01827 |
| Championship | 143 | 1.05532 | 1.05730 | 1.07577 | 1.01767 | +0.02045 | +0.05810 |
| La Liga | 88 | 0.93233 | 0.92170 | 0.93709 | 0.89898 | +0.00476 | +0.03811 |
| Serie A | 90 | 0.91549 | 0.92560 | 0.92273 | 0.90821 | +0.00725 | +0.01452 |
| Bundesliga | 72 | 0.99503 | 0.99381 | 1.01456 | 1.01467 | +0.01953 | -0.00011 |
| Ligue 1 | 72 | 0.94798 | 0.95556 | 0.94654 | 0.92495 | -0.00144 | +0.02158 |
| Süper Lig | 70 | 0.94897 | 0.97541 | 0.98766 | 0.90226 | +0.03869 | +0.08541 |
