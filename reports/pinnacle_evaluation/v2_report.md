# Kulüp Gol Modeli v2 vs v1 vs Pinnacle Kapanış Karşılaştırması

**Örneklem:** $N = 615$ maç ($K = 57$ tarih kümesi)  
**Yenilikler (v2):** Rakip-gücü düzeltmeli `OpponentAdjustedRunningLeague` + Dixon–Coles $\rho$ + tam skor matrisi sıcaklık kalibrasyonu (`2025-26` üzerinde sızıntısız seçim).

## Genel Özet

| Model | 1X2 Log-Loss | 1X2 Brier | Top-1 ECE | Sınıf-Bazlı ECE | Pinnacle Farkı ($\Delta LL$) | %95 Bootstrap GA |
|---|---:|---:|---:|---:|---:|:---:|
| **v1 (Mevcut)** | 0.98393 | 0.58481 | 4.64% | 2.83% | +0.02217 | [+0.00594, +0.03664] |
| **v2 (Rakip+DC+Matris T)** | **0.98720** | **0.58720** | **3.90%** | **3.17%** | **+0.02544** | **[+0.01061, +0.03888]** |
| **Pinnacle Shin** | 0.96176 | 0.57023 | 3.04% | 3.10% | 0.00000 | — |

- **v2 vs v1 Farkı:** $\Delta LL = +0.00327$ (%95 GA: `[-0.00261, +0.00989]`)
- **Bağlayıcı Karar Kuralı ($CI_{\text{upper}} < 0$):** `DESTEKLENMEZ`

## Lig Bazlı Karşılaştırma

| Lig | Maç | v1 LL | v2 LL | Pinnacle LL | v2 − v1 | v2 − Pinnacle |
|---|---:|---:|---:|---:|---:|---:|
| Premier League | 80 | 1.04302 | 1.03606 | 1.02866 | -0.00695 | +0.00741 |
| Championship | 143 | 1.05532 | 1.05730 | 1.01767 | +0.00198 | +0.03962 |
| La Liga | 88 | 0.93233 | 0.92170 | 0.89898 | -0.01063 | +0.02272 |
| Serie A | 90 | 0.91549 | 0.92560 | 0.90821 | +0.01011 | +0.01739 |
| Bundesliga | 72 | 0.99503 | 0.99381 | 1.01467 | -0.00122 | -0.02086 |
| Ligue 1 | 72 | 0.94798 | 0.95556 | 0.92495 | +0.00758 | +0.03061 |
| Süper Lig | 70 | 0.94897 | 0.97541 | 0.90226 | +0.02643 | +0.07315 |
