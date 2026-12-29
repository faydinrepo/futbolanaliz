# Güncellenen düşük skor birleşimi

Sıfır düzeltme dahil yedi skor dağılımı birleştirildi. Her günün ağırlıkları o günün bütün maçlarından önce sabitlenir; gün tamamlandıktan sonra gerçekleşen tam skorların olasılıklarıyla güncellenir.

Kurallar testler çalıştırılmadan sabitlendi: önsel ağırlığın %80'i mevcut modelde, kalanı diğer altı katsayıda; kanıtın yarı ömrü 90 gün; 30 etkili maçlık küçültme. Sezon başlangıcında birleşim mevcut modelle aynıdır. Bunlar tasarım tercihleridir; en iyi ayarlar oldukları gösterilmedi.

Takım gücü, sıcaklık ve karşılaştırmadaki sabit katsayı yalnız önceki doğrulama sezonunda seçilir. Birleşim test sezonunda yalnız önceki günlerin sonuçlarından öğrenir. Her test sezonu sıfır gözlemle başlar.

| Lig | Sezon | Maç | Mevcut sonuç kaybı | Sabit düzeltme | Güncellenen birleşim | Mevcut tam skor kaybı | Birleşim tam skor kaybı |
|---|---|---:|---:|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | 0.9835 | 0.9835 | 0.9831 | 2.9537 | 2.9524 |
| Süper Lig | 2024-25 | 342 | 0.9521 | 0.9537 | 0.9519 | 2.9865 | 2.9864 |
| Süper Lig | 2025-26 | 306 | 1.0010 | 0.9936 | 0.9983 | 2.8388 | 2.8348 |
| Süper Lig | 2026-27 (ara) | 144 | 0.9434 | 0.9560 | 0.9435 | 3.0364 | 3.0366 |
| Türkiye 1. Lig | 2023-24 | 306 | 1.0089 | 1.0091 | 1.0092 | 2.7628 | 2.7625 |
| Türkiye 1. Lig | 2024-25 | 380 | 0.9914 | 0.9914 | 0.9917 | 2.9162 | 2.9165 |
| Türkiye 1. Lig | 2025-26 | 380 | 0.9453 | 0.9470 | 0.9436 | 2.9734 | 2.9698 |
| Türkiye 1. Lig | 2026-27 (ara) | 190 | 1.0425 | 1.0422 | 1.0424 | 3.0027 | 3.0023 |
| Premier League | 2023-24 | 380 | 0.9500 | 0.9500 | 0.9495 | 3.0791 | 3.0789 |
| Premier League | 2024-25 | 380 | 0.9982 | 0.9961 | 0.9978 | 2.9960 | 2.9960 |
| Premier League | 2025-26 | 380 | 1.0280 | 1.0280 | 1.0276 | 2.9014 | 2.9003 |
| Premier League | 2026-27 (ara) | 170 | 1.0219 | 1.0171 | 1.0217 | 2.9727 | 2.9724 |
| Championship | 2023-24 | 552 | 1.0415 | 1.0415 | 1.0417 | 2.9231 | 2.9232 |
| Championship | 2024-25 | 552 | 1.0261 | 1.0277 | 1.0259 | 2.7526 | 2.7527 |
| Championship | 2025-26 | 552 | 1.0689 | 1.0689 | 1.0690 | 2.8445 | 2.8443 |
| Championship | 2026-27 (ara) | 276 | 1.0734 | 1.0734 | 1.0733 | 2.9721 | 2.9723 |
| La Liga | 2023-24 | 380 | 0.9651 | 0.9698 | 0.9631 | 2.8512 | 2.8502 |
| La Liga | 2024-25 | 370 | 0.9761 | 0.9770 | 0.9760 | 2.7702 | 2.7702 |
| La Liga | 2025-26 | 380 | 0.9784 | 0.9784 | 0.9784 | 2.7882 | 2.7883 |
| La Liga | 2026-27 (ara) | 169 | 0.9564 | 0.9537 | 0.9559 | 3.0148 | 3.0130 |
| Bundesliga | 2023-24 | 306 | 0.9943 | 0.9877 | 0.9936 | 3.0708 | 3.0704 |
| Bundesliga | 2024-25 | 306 | 1.0265 | 1.0264 | 1.0268 | 3.1243 | 3.1237 |
| Bundesliga | 2025-26 | 306 | 0.9792 | 0.9789 | 0.9791 | 3.0714 | 3.0716 |
| Bundesliga | 2026-27 (ara) | 126 | 0.9866 | 0.9863 | 0.9866 | 3.3314 | 3.3314 |
| Serie A | 2023-24 | 380 | 0.9863 | 0.9863 | 0.9857 | 2.7837 | 2.7836 |
| Serie A | 2024-25 | 370 | 0.9772 | 0.9695 | 0.9763 | 2.7753 | 2.7749 |
| Serie A | 2025-26 | 380 | 0.9911 | 0.9953 | 0.9911 | 2.7642 | 2.7645 |
| Serie A | 2026-27 (ara) | 160 | 0.9372 | 0.9372 | 0.9376 | 3.0489 | 3.0491 |
| Ligue 1 | 2023-24 | 306 | 1.0429 | 1.0429 | 1.0433 | 2.9272 | 2.9269 |
| Ligue 1 | 2024-25 | 306 | 0.9654 | 0.9674 | 0.9657 | 3.0018 | 3.0018 |
| Ligue 1 | 2025-26 | 305 | 1.0015 | 1.0015 | 1.0011 | 3.0603 | 3.0599 |
| Ligue 1 | 2026-27 (ara) | 126 | 0.9843 | 0.9843 | 0.9847 | 2.9716 | 2.9722 |

## Süper Lig

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | -0.00043 [-0.00215, +0.00144] | -0.00043 [-0.00215, +0.00144] |
| 2024-25 | -0.00023 [-0.00103, +0.00043] | -0.00178 [-0.01070, +0.00588] |
| 2025-26 | -0.00272 [-0.00709, +0.00021] | +0.00472 [+0.00072, +0.01183] |
| 2026-27 | +0.00016 [-0.00002, +0.00033] | -0.01243 [-0.03073, +0.00466] |

![Birleşim kalibrasyonu](tff_superlig_current_calibration.png)

## Türkiye 1. Lig

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00024 [-0.00019, +0.00065] | +0.00006 [-0.00180, +0.00172] |
| 2024-25 | +0.00025 [-0.00003, +0.00066] | +0.00025 [-0.00003, +0.00066] |
| 2025-26 | -0.00165 [-0.00602, +0.00136] | -0.00335 [-0.00902, +0.00121] |
| 2026-27 | -0.00015 [-0.00142, +0.00101] | +0.00017 [-0.00900, +0.00966] |

![Birleşim kalibrasyonu](tff_1lig_current_calibration.png)

## Premier League

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | -0.00051 [-0.00176, +0.00012] | -0.00051 [-0.00176, +0.00012] |
| 2024-25 | -0.00040 [-0.00138, +0.00049] | +0.00166 [-0.00003, +0.00385] |
| 2025-26 | -0.00039 [-0.00135, +0.00073] | -0.00039 [-0.00135, +0.00073] |
| 2026-27 | -0.00026 [-0.00078, +0.00041] | +0.00460 [-0.00700, +0.01413] |

![Birleşim kalibrasyonu](premier_league_current_calibration.png)

## Championship

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00016 [+0.00006, +0.00035] | +0.00016 [+0.00006, +0.00035] |
| 2024-25 | -0.00020 [-0.00059, +0.00009] | -0.00176 [-0.00421, +0.00040] |
| 2025-26 | +0.00013 [-0.00042, +0.00055] | +0.00013 [-0.00042, +0.00055] |
| 2026-27 | -0.00010 [-0.00045, +0.00015] | -0.00010 [-0.00045, +0.00015] |

![Birleşim kalibrasyonu](championship_current_calibration.png)

## La Liga

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | -0.00201 [-0.00542, +0.00041] | -0.00668 [-0.01418, -0.00021] |
| 2024-25 | -0.00011 [-0.00102, +0.00095] | -0.00107 [-0.00983, +0.00869] |
| 2025-26 | +0.00002 [-0.00036, +0.00035] | +0.00002 [-0.00036, +0.00035] |
| 2026-27 | -0.00047 [-0.00189, +0.00079] | +0.00221 [+0.00026, +0.00440] |

![Birleşim kalibrasyonu](la_liga_current_calibration.png)

## Bundesliga

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | -0.00063 [-0.00116, -0.00019] | +0.00592 [+0.00026, +0.01199] |
| 2024-25 | +0.00025 [-0.00082, +0.00153] | +0.00035 [-0.01078, +0.01100] |
| 2025-26 | -0.00016 [-0.00055, +0.00010] | +0.00020 [-0.00080, +0.00164] |
| 2026-27 | -0.00003 [-0.00046, +0.00012] | +0.00024 [-0.00055, +0.00220] |

![Birleşim kalibrasyonu](bundesliga_current_calibration.png)

## Serie A

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | -0.00060 [-0.00113, -0.00013] | -0.00060 [-0.00113, -0.00013] |
| 2024-25 | -0.00088 [-0.00188, -0.00015] | +0.00681 [+0.00035, +0.01238] |
| 2025-26 | -0.00007 [-0.00113, +0.00076] | -0.00423 [-0.01908, +0.01061] |
| 2026-27 | +0.00039 [+0.00006, +0.00077] | +0.00039 [+0.00006, +0.00077] |

![Birleşim kalibrasyonu](serie_a_current_calibration.png)

## Ligue 1

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00030 [-0.00066, +0.00125] | +0.00036 [-0.00156, +0.00234] |
| 2024-25 | +0.00032 [-0.00047, +0.00096] | -0.00166 [-0.00371, +0.00115] |
| 2025-26 | -0.00037 [-0.00132, +0.00003] | -0.00037 [-0.00132, +0.00003] |
| 2026-27 | +0.00045 [-0.00000, +0.00087] | +0.00045 [-0.00000, +0.00087] |

![Birleşim kalibrasyonu](ligue_1_current_calibration.png)

## Kapsam

Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla hesaplanan yaklaşık belirsizlik ölçüleridir. 2026/27 ara değerlendirmesi geriye dönüktür; daha önce incelenmiş sonuçlar yeni ileriye dönük kanıt sayılmaz.
Ana model otomatik değiştirilmez. Gelecek tahminler için model ve veri sürümüyle maç öncesi arşivleme ayrıca desteklenir.

```powershell
python scripts/train_adaptive_score_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
