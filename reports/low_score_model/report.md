# Beraberlik ve düşük skor modeli

Dixon–Coles düzeltmesi 0–0, 0–1, 1–0 ve 1–1 skorlarının bağımlılığını modeller. Bütün gol ve maç sonucu olasılıkları aynı normalize edilmiş skor dağılımından türetilir.

Takım gücü ve sıcaklık önceki doğrulama sezonunda seçilir. Ardından düşük skor katsayısı aynı doğrulama sezonunda, maç sonucu kaybını en aza indirirken tam skor kaybını kötüleştirmeme koşuluyla seçilir. Sıfır düzeltme her zaman adaydır. Test sonuçları seçimde kullanılmaz.

Bu, mevcut takım gücü modeline bir dağılım eklentisidir; özgün makaledeki tüm regresyonun yeniden eğitimi değildir. [Yöntem: Dixon ve Coles (1997), denklem 4.2](https://doi.org/10.1111/1467-9876.00065).

| Lig | Sezon | Maç | Katsayı | Mevcut maç sonucu kaybı | Yeni kayıp | Mevcut tam skor kaybı | Yeni kayıp |
|---|---|---:|---:|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | +0.000 | 0.9835 | 0.9835 | 2.9537 | 2.9537 |
| Süper Lig | 2024-25 | 342 | -0.200 | 0.9521 | 0.9537 | 2.9865 | 2.9915 |
| Süper Lig | 2025-26 | 306 | -0.100 | 1.0010 | 0.9936 | 2.8388 | 2.8276 |
| Süper Lig | 2026-27 (ara) | 81 | -0.200 | 0.9827 | 1.0028 | 3.0743 | 3.1063 |
| Türkiye 1. Lig | 2023-24 | 306 | -0.050 | 1.0089 | 1.0091 | 2.7628 | 2.7603 |
| Türkiye 1. Lig | 2024-25 | 380 | +0.000 | 0.9914 | 0.9914 | 2.9162 | 2.9162 |
| Türkiye 1. Lig | 2025-26 | 380 | +0.025 | 0.9453 | 0.9470 | 2.9734 | 2.9766 |
| Türkiye 1. Lig | 2026-27 (ara) | 119 | -0.150 | 1.0879 | 1.0837 | 2.9758 | 2.9675 |
| Premier League | 2023-24 | 380 | +0.000 | 0.9500 | 0.9500 | 3.0791 | 3.0791 |
| Premier League | 2024-25 | 380 | -0.050 | 0.9982 | 0.9961 | 2.9960 | 2.9964 |
| Premier League | 2025-26 | 380 | +0.000 | 1.0280 | 1.0280 | 2.9014 | 2.9014 |
| Premier League | 2026-27 (ara) | 80 | -0.150 | 1.0231 | 1.0200 | 3.0089 | 3.0104 |
| Championship | 2023-24 | 552 | +0.000 | 1.0415 | 1.0415 | 2.9231 | 2.9231 |
| Championship | 2024-25 | 552 | +0.050 | 1.0261 | 1.0277 | 2.7526 | 2.7530 |
| Championship | 2025-26 | 552 | +0.000 | 1.0689 | 1.0689 | 2.8445 | 2.8445 |
| Championship | 2026-27 (ara) | 144 | +0.000 | 1.0830 | 1.0830 | 3.0026 | 3.0026 |
| La Liga | 2023-24 | 380 | +0.050 | 0.9651 | 0.9698 | 2.8512 | 2.8552 |
| La Liga | 2024-25 | 370 | -0.200 | 0.9761 | 0.9770 | 2.7702 | 2.7886 |
| La Liga | 2025-26 | 380 | +0.000 | 0.9784 | 0.9784 | 2.7882 | 2.7882 |
| La Liga | 2026-27 (ara) | 99 | -0.050 | 0.9499 | 0.9458 | 2.9945 | 2.9867 |
| Bundesliga | 2023-24 | 306 | -0.150 | 0.9943 | 0.9877 | 3.0708 | 3.0670 |
| Bundesliga | 2024-25 | 306 | -0.200 | 1.0265 | 1.0264 | 3.1243 | 3.1250 |
| Bundesliga | 2025-26 | 306 | -0.050 | 0.9792 | 0.9789 | 3.0714 | 3.0721 |
| Bundesliga | 2026-27 (ara) | 63 | -0.050 | 0.9799 | 0.9801 | 3.3280 | 3.3264 |
| Serie A | 2023-24 | 380 | +0.000 | 0.9863 | 0.9863 | 2.7837 | 2.7837 |
| Serie A | 2024-25 | 370 | -0.150 | 0.9772 | 0.9695 | 2.7753 | 2.7721 |
| Serie A | 2025-26 | 380 | -0.200 | 0.9911 | 0.9953 | 2.7642 | 2.7747 |
| Serie A | 2026-27 (ara) | 83 | +0.000 | 0.9011 | 0.9011 | 3.0061 | 3.0061 |
| Ligue 1 | 2023-24 | 306 | -0.050 | 1.0429 | 1.0429 | 2.9272 | 2.9249 |
| Ligue 1 | 2024-25 | 306 | -0.050 | 0.9654 | 0.9674 | 3.0018 | 3.0011 |
| Ligue 1 | 2025-26 | 305 | +0.000 | 1.0015 | 1.0015 | 3.0603 | 3.0603 |
| Ligue 1 | 2026-27 (ara) | 72 | +0.000 | 0.9996 | 0.9996 | 2.9849 | 2.9849 |

## Süper Lig

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2024-25 | +0.0016 [-0.0068, +0.0110] | +0.0050 [-0.0077, +0.0201] | +0.00001 | -0.00093 |
| 2025-26 | -0.0074 [-0.0179, -0.0011] | -0.0112 [-0.0223, -0.0042] | +0.00006 | -0.00082 |
| 2026-27 | +0.0201 [-0.0021, +0.0289] | +0.0320 [-0.0138, +0.0558] | +0.00000 | +0.00352 |

Son dönemde ortalama beraberlik olasılığı: mevcut %23.8, yeni %28.2; gerçekleşen %17.3.

![Yeni model kalibrasyonu](tff_superlig_current_calibration.png)


## Türkiye 1. Lig

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | +0.0002 [-0.0019, +0.0023] | -0.0025 [-0.0054, +0.0013] | -0.00001 | +0.00040 |
| 2024-25 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2025-26 | +0.0017 [+0.0001, +0.0031] | +0.0033 [+0.0003, +0.0064] | -0.00000 | -0.00004 |
| 2026-27 | -0.0043 [-0.0180, +0.0083] | -0.0083 [-0.0196, +0.0113] | +0.00004 | -0.00151 |

Son dönemde ortalama beraberlik olasılığı: mevcut %25.2, yeni %28.9; gerçekleşen %30.3.

![Yeni model kalibrasyonu](tff_1lig_current_calibration.png)


## Premier League

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2024-25 | -0.0021 [-0.0050, +0.0004] | +0.0004 [-0.0039, +0.0043] | -0.00000 | +0.00022 |
| 2025-26 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2026-27 | -0.0032 [-0.0205, +0.0081] | +0.0015 [-0.0114, +0.0154] | -0.00002 | +0.00082 |

Son dönemde ortalama beraberlik olasılığı: mevcut %25.6, yeni %28.6; gerçekleşen %28.7.

![Yeni model kalibrasyonu](premier_league_current_calibration.png)


## Championship

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2024-25 | +0.0016 [-0.0004, +0.0036] | +0.0003 [-0.0028, +0.0027] | +0.00000 | +0.00033 |
| 2025-26 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2026-27 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |

Son dönemde ortalama beraberlik olasılığı: mevcut %25.3, yeni %25.3; gerçekleşen %27.8.

![Yeni model kalibrasyonu](championship_current_calibration.png)


## La Liga

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | +0.0047 [+0.0003, +0.0092] | +0.0040 [-0.0016, +0.0091] | +0.00002 | +0.00016 |
| 2024-25 | +0.0010 [-0.0097, +0.0102] | +0.0184 [-0.0009, +0.0354] | +0.00001 | -0.00267 |
| 2025-26 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2026-27 | -0.0041 [-0.0107, -0.0007] | -0.0078 [-0.0168, -0.0027] | -0.00001 | -0.00063 |

Son dönemde ortalama beraberlik olasılığı: mevcut %22.2, yeni %23.4; gerçekleşen %27.3.

![Yeni model kalibrasyonu](la_liga_current_calibration.png)


## Bundesliga

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | -0.0065 [-0.0132, -0.0005] | -0.0038 [-0.0136, +0.0062] | +0.00001 | +0.00000 |
| 2024-25 | -0.0001 [-0.0116, +0.0120] | +0.0007 [-0.0245, +0.0236] | -0.00000 | +0.00136 |
| 2025-26 | -0.0004 [-0.0021, +0.0009] | +0.0007 [-0.0026, +0.0037] | -0.00006 | -0.00040 |
| 2026-27 | +0.0002 [-0.0012, +0.0023] | -0.0015 [-0.0079, +0.0088] | +0.00000 | +0.00036 |

Son dönemde ortalama beraberlik olasılığı: mevcut %20.6, yeni %21.5; gerçekleşen %20.6.

![Yeni model kalibrasyonu](bundesliga_current_calibration.png)


## Serie A

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2024-25 | -0.0077 [-0.0140, -0.0007] | -0.0033 [-0.0179, +0.0151] | +0.00003 | -0.00121 |
| 2025-26 | +0.0042 [-0.0116, +0.0197] | +0.0105 [-0.0072, +0.0281] | +0.00022 | -0.00029 |
| 2026-27 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |

Son dönemde ortalama beraberlik olasılığı: mevcut %25.2, yeni %25.2; gerçekleşen %16.9.

![Yeni model kalibrasyonu](serie_a_current_calibration.png)


## Ligue 1

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] | Üst Brier farkı | KG Brier farkı |
|---|---|---|---:|---:|
| 2023-24 | -0.0001 [-0.0030, +0.0027] | -0.0023 [-0.0050, +0.0006] | -0.00000 | -0.00061 |
| 2024-25 | +0.0020 [-0.0016, +0.0045] | -0.0007 [-0.0054, +0.0051] | +0.00000 | -0.00027 |
| 2025-26 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |
| 2026-27 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 | +0.00000 |

Son dönemde ortalama beraberlik olasılığı: mevcut %23.4, yeni %23.4; gerçekleşen %26.4.

![Yeni model kalibrasyonu](ligue_1_current_calibration.png)


## Kapsam ve yeniden üretim

Negatif fark daha iyidir. Güven aralıkları aynı maçlardaki kayıp farklarını dört haftalık hareketli bloklarla yeniden örnekler.
2026/27 devam eden sezonun ara değerlendirmesidir. Önceden incelenmiş geçmiş sonuçlarla yapılan bu karşılaştırma geriye dönüktür; yeni maçlar başlamadan kaydedilen tahminlerle ayrıca sınanmalıdır. Ana tahminlerde otomatik etkinleştirme yapılmaz.

```powershell
python scripts/train_low_score_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
