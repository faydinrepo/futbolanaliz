# Dönemsel test, hata analizi ve kalibrasyon

8 lig, 32 dönem ve 10,346 ayrı test maçı değerlendirildi.
Değerlendirme tarihi: 2026-12-28 (Europe/Istanbul). 2026/27 ara değerlendirmesi: 1,361 maç.

Her ligde parametreler her test sezonundan önce yeniden seçildi. Eğitim, doğrulama ve test tarih sırası korunur.
Avrupa liglerinde mevcut üretimin ortak parametreleri yerine lig bazında seçim yapılır; bu rapor yeniden eğitim yöntemini ölçer.
Değerlendirmeler geriye dönüktür. 2026/27 sezonu sürmekte olduğundan yalnız kayıtlı ve değerlendirme tarihine kadar tamamlanmış maçlarla ara değerlendirme yapılır.
Geçmişte incelenmiş maçlar yeni ileriye dönük kanıt sayılmaz. Güncel sezonun sonuçları, o sezonun parametrelerini seçmekte kullanılmaz.

Model log kaybı ve tam skor kaybında düşük değer daha iyidir. Referans, yalnız önceki sonuçlarla güncellenen lig sonucu sıklığıdır.
Kalibrasyon farkı = kalibre edilmiş model kaybı − ham model kaybı; pozitif fark kalibrasyonun bu dönemde kötüleştirdiğini gösterir.

| Lig | Test sezonu | Maç | Model kaybı | Referans kaybı | Tam skor kaybı | Kalibrasyon farkı |
|---|---|---:|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | 0.9835 | 1.0707 | 2.9537 | +0.0000 |
| Süper Lig | 2024-25 | 342 | 0.9521 | 1.0514 | 2.9865 | -0.0012 |
| Süper Lig | 2025-26 | 306 | 1.0010 | 1.0877 | 2.8388 | -0.0003 |
| Süper Lig | 2026-27 (ara) | 144 | 0.9434 | 1.0558 | 3.0364 | +0.0000 |
| Türkiye 1. Lig | 2023-24 | 306 | 1.0089 | 1.0807 | 2.7628 | -0.0035 |
| Türkiye 1. Lig | 2024-25 | 380 | 0.9914 | 1.0649 | 2.9162 | -0.0027 |
| Türkiye 1. Lig | 2025-26 | 380 | 0.9453 | 1.0700 | 2.9734 | +0.0017 |
| Türkiye 1. Lig | 2026-27 (ara) | 190 | 1.0425 | 1.0916 | 3.0027 | +0.0009 |
| Premier League | 2023-24 | 380 | 0.9500 | 1.0574 | 3.0791 | -0.0052 |
| Premier League | 2024-25 | 380 | 0.9982 | 1.0819 | 2.9960 | +0.0022 |
| Premier League | 2025-26 | 380 | 1.0280 | 1.0830 | 2.9014 | -0.0001 |
| Premier League | 2026-27 (ara) | 170 | 1.0219 | 1.0858 | 2.9727 | +0.0017 |
| Championship | 2023-24 | 552 | 1.0415 | 1.0670 | 2.9231 | +0.0004 |
| Championship | 2024-25 | 552 | 1.0261 | 1.0707 | 2.7526 | +0.0013 |
| Championship | 2025-26 | 552 | 1.0689 | 1.0828 | 2.8445 | +0.0011 |
| Championship | 2026-27 (ara) | 276 | 1.0734 | 1.0819 | 2.9721 | -0.0013 |
| La Liga | 2023-24 | 380 | 0.9651 | 1.0764 | 2.8512 | -0.0054 |
| La Liga | 2024-25 | 370 | 0.9761 | 1.0713 | 2.7702 | +0.0013 |
| La Liga | 2025-26 | 380 | 0.9784 | 1.0500 | 2.7882 | -0.0004 |
| La Liga | 2026-27 (ara) | 169 | 0.9564 | 1.0830 | 3.0148 | -0.0052 |
| Bundesliga | 2023-24 | 306 | 0.9943 | 1.0769 | 3.0708 | -0.0005 |
| Bundesliga | 2024-25 | 306 | 1.0265 | 1.0877 | 3.1243 | -0.0024 |
| Bundesliga | 2025-26 | 306 | 0.9792 | 1.0721 | 3.0714 | +0.0080 |
| Bundesliga | 2026-27 (ara) | 126 | 0.9866 | 1.0451 | 3.3314 | +0.0008 |
| Serie A | 2023-24 | 380 | 0.9863 | 1.0859 | 2.7837 | -0.0005 |
| Serie A | 2024-25 | 370 | 0.9772 | 1.0913 | 2.7753 | -0.0009 |
| Serie A | 2025-26 | 380 | 0.9911 | 1.0887 | 2.7642 | +0.0001 |
| Serie A | 2026-27 (ara) | 160 | 0.9372 | 1.0590 | 3.0489 | -0.0028 |
| Ligue 1 | 2023-24 | 306 | 1.0429 | 1.0887 | 2.9272 | +0.0000 |
| Ligue 1 | 2024-25 | 306 | 0.9654 | 1.0530 | 3.0018 | +0.0000 |
| Ligue 1 | 2025-26 | 305 | 1.0015 | 1.0642 | 3.0603 | +0.0025 |
| Ligue 1 | 2026-27 (ara) | 126 | 0.9843 | 1.0564 | 2.9716 | -0.0021 |

## Süper Lig

2026-27 döneminde ortalama beraberlik olasılığı %22.9; gerçekleşen beraberlik oranı %18.8. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](tff_superlig_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](tff_superlig_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1282, -0.0569] | [+0.0000, +0.0000] |
| 2024-25 | [-0.1515, -0.0535] | [-0.0038, +0.0005] |
| 2025-26 | [-0.1243, -0.0623] | [-0.0051, +0.0029] |
| 2026-27 | [-0.2088, -0.0391] | [+0.0000, +0.0000] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %23.2 | %26.3 |
| 2024-25 | %22.3 | %23.4 |
| 2025-26 | %23.1 | %29.1 |
| 2026-27 | %22.9 | %18.8 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 62 | 1.0127 | 1.0659 | hayır |
| Favori olasılığı | %60 ve üzeri | 38 | 0.6949 | 0.9862 | hayır |
| Favori olasılığı | %45 altı | 44 | 1.0602 | 1.1017 | hayır |
| En az takım geçmişi (maç) | 0-4 | 14 | 1.0806 | 1.0231 | evet |
| En az takım geçmişi (maç) | 20+ | 99 | 0.9340 | 1.0620 | hayır |
| En az takım geçmişi (maç) | 5-19 | 31 | 0.9113 | 1.0508 | hayır |
| Sezon aşaması | İlk 5 takım maçı | 45 | 1.0787 | 1.0711 | hayır |
| Sezon aşaması | Sonraki maçlar | 99 | 0.8819 | 1.0489 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 99 | 0.9340 | 1.0620 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 45 | 0.9640 | 1.0422 | hayır |
| Gerçekleşen sonuç | Deplasman | 50 | 1.0031 | 1.2016 | hayır |
| Gerçekleşen sonuç | Beraberlik | 27 | 1.4785 | 1.3728 | evet |
| Gerçekleşen sonuç | Ev sahibi | 67 | 0.6831 | 0.8193 | hayır |
| Gerçekleşen toplam gol | 0-1 | 31 | 1.0586 | 1.0950 | hayır |
| Gerçekleşen toplam gol | 2-3 | 66 | 0.9695 | 1.0391 | hayır |
| Gerçekleşen toplam gol | 4+ | 47 | 0.8306 | 1.0535 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 137 | 0.8976 | 1.0430 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 7 | 1.8382 | 1.3061 | evet |

## Türkiye 1. Lig

2026-27 döneminde ortalama beraberlik olasılığı %24.5; gerçekleşen beraberlik oranı %26.8. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](tff_1lig_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](tff_1lig_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1103, -0.0407] | [-0.0084, -0.0002] |
| 2024-25 | [-0.0997, -0.0355] | [-0.0082, +0.0048] |
| 2025-26 | [-0.1741, -0.0939] | [-0.0042, +0.0061] |
| 2026-27 | [-0.0865, -0.0132] | [-0.0014, +0.0036] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %25.2 | %25.2 |
| 2024-25 | %24.6 | %23.9 |
| 2025-26 | %20.4 | %25.0 |
| 2026-27 | %24.5 | %26.8 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 90 | 1.0441 | 1.0779 | hayır |
| Favori olasılığı | %60 ve üzeri | 26 | 0.9407 | 1.0463 | evet |
| Favori olasılığı | %45 altı | 74 | 1.0764 | 1.1241 | hayır |
| En az takım geçmişi (maç) | 0-4 | 24 | 1.1291 | 1.1340 | evet |
| En az takım geçmişi (maç) | 20+ | 105 | 1.0340 | 1.0922 | hayır |
| En az takım geçmişi (maç) | 5-19 | 61 | 1.0232 | 1.0738 | hayır |
| Sezon aşaması | İlk 5 takım maçı | 50 | 1.1284 | 1.1199 | hayır |
| Sezon aşaması | Sonraki maçlar | 140 | 1.0119 | 1.0815 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 78 | 1.0534 | 1.1022 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 112 | 1.0350 | 1.0842 | hayır |
| Gerçekleşen sonuç | Deplasman | 64 | 1.1360 | 1.1544 | hayır |
| Gerçekleşen sonuç | Beraberlik | 51 | 1.4000 | 1.3255 | hayır |
| Gerçekleşen sonuç | Ev sahibi | 75 | 0.7197 | 0.8789 | hayır |
| Gerçekleşen toplam gol | 0-1 | 33 | 1.0858 | 1.1046 | hayır |
| Gerçekleşen toplam gol | 2-3 | 106 | 1.0851 | 1.1099 | hayır |
| Gerçekleşen toplam gol | 4+ | 51 | 0.9261 | 1.0452 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 178 | 0.9919 | 1.0836 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 12 | 1.7934 | 1.2094 | evet |

## Premier League

2026-27 döneminde ortalama beraberlik olasılığı %25.8; gerçekleşen beraberlik oranı %29.4. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](premier_league_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](premier_league_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1390, -0.0515] | [-0.0095, +0.0027] |
| 2024-25 | [-0.1166, -0.0360] | [+0.0006, +0.0048] |
| 2025-26 | [-0.0833, -0.0270] | [-0.0024, +0.0021] |
| 2026-27 | [-0.0884, -0.0192] | [-0.0048, +0.0037] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %20.0 | %21.6 |
| 2024-25 | %20.3 | %24.5 |
| 2025-26 | %24.9 | %27.4 |
| 2026-27 | %25.8 | %29.4 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 75 | 1.0171 | 1.0793 | hayır |
| Favori olasılığı | %60 ve üzeri | 15 | 0.6892 | 0.9627 | evet |
| Favori olasılığı | %45 altı | 80 | 1.0888 | 1.1150 | hayır |
| En az takım geçmişi (maç) | 0-4 | 9 | 0.9742 | 1.0657 | evet |
| En az takım geçmişi (maç) | 20+ | 137 | 1.0295 | 1.0946 | hayır |
| En az takım geçmişi (maç) | 5-19 | 24 | 0.9965 | 1.0435 | evet |
| Sezon aşaması | İlk 5 takım maçı | 50 | 1.0284 | 1.1105 | hayır |
| Sezon aşaması | Sonraki maçlar | 120 | 1.0193 | 1.0756 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 122 | 1.0483 | 1.1018 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 48 | 0.9550 | 1.0454 | hayır |
| Gerçekleşen sonuç | Deplasman | 48 | 1.0168 | 1.1603 | hayır |
| Gerçekleşen sonuç | Beraberlik | 50 | 1.3367 | 1.3318 | hayır |
| Gerçekleşen sonuç | Ev sahibi | 72 | 0.8067 | 0.8654 | hayır |
| Gerçekleşen toplam gol | 0-1 | 33 | 1.1193 | 1.1432 | hayır |
| Gerçekleşen toplam gol | 2-3 | 83 | 0.9823 | 1.0552 | hayır |
| Gerçekleşen toplam gol | 4+ | 54 | 1.0234 | 1.0980 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 168 | 1.0112 | 1.0867 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 2 | 1.9201 | 1.0116 | evet |

## Championship

2026-27 döneminde ortalama beraberlik olasılığı %24.7; gerçekleşen beraberlik oranı %28.6. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](championship_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](championship_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.0551, -0.0048] | [-0.0030, +0.0051] |
| 2024-25 | [-0.0606, -0.0287] | [-0.0017, +0.0045] |
| 2025-26 | [-0.0320, +0.0102] | [-0.0004, +0.0030] |
| 2026-27 | [-0.0314, +0.0010] | [-0.0021, +0.0005] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %26.0 | %23.4 |
| 2024-25 | %26.8 | %28.3 |
| 2025-26 | %25.4 | %26.4 |
| 2026-27 | %24.7 | %28.6 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 112 | 1.0453 | 1.0606 | hayır |
| Favori olasılığı | %60 ve üzeri | 17 | 1.0991 | 1.0824 | evet |
| Favori olasılığı | %45 altı | 147 | 1.0919 | 1.0981 | hayır |
| En az takım geçmişi (maç) | 0-4 | 18 | 1.1114 | 1.1053 | evet |
| En az takım geçmişi (maç) | 20+ | 202 | 1.0664 | 1.0789 | hayır |
| En az takım geçmişi (maç) | 5-19 | 56 | 1.0865 | 1.0854 | hayır |
| Sezon aşaması | İlk 5 takım maçı | 60 | 1.1023 | 1.0874 | hayır |
| Sezon aşaması | Sonraki maçlar | 216 | 1.0654 | 1.0804 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 153 | 1.0373 | 1.0674 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 123 | 1.1183 | 1.1000 | hayır |
| Gerçekleşen sonuç | Deplasman | 79 | 1.1019 | 1.1731 | hayır |
| Gerçekleşen sonuç | Beraberlik | 79 | 1.4129 | 1.3011 | hayır |
| Gerçekleşen sonuç | Ev sahibi | 118 | 0.8271 | 0.8741 | hayır |
| Gerçekleşen toplam gol | 0-1 | 63 | 1.0587 | 1.0869 | hayır |
| Gerçekleşen toplam gol | 2-3 | 121 | 1.1029 | 1.0881 | hayır |
| Gerçekleşen toplam gol | 4+ | 92 | 1.0448 | 1.0704 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 269 | 1.0570 | 1.0788 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 7 | 1.7031 | 1.2007 | evet |

## La Liga

2026-27 döneminde ortalama beraberlik olasılığı %21.8; gerçekleşen beraberlik oranı %25.4. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](la_liga_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](la_liga_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1347, -0.0886] | [-0.0122, -0.0010] |
| 2024-25 | [-0.1291, -0.0523] | [-0.0057, +0.0103] |
| 2025-26 | [-0.1100, -0.0441] | [-0.0021, +0.0008] |
| 2026-27 | [-0.1549, -0.0910] | [-0.0101, +0.0043] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %23.5 | %28.2 |
| 2024-25 | %22.7 | %25.4 |
| 2025-26 | %23.6 | %24.5 |
| 2026-27 | %21.8 | %25.4 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 85 | 1.0456 | 1.1002 | hayır |
| Favori olasılığı | %60 ve üzeri | 45 | 0.6496 | 1.0045 | hayır |
| Favori olasılığı | %45 altı | 39 | 1.1159 | 1.1362 | hayır |
| En az takım geçmişi (maç) | 0-4 | 14 | 1.0303 | 1.0596 | evet |
| En az takım geçmişi (maç) | 20+ | 121 | 0.9642 | 1.0895 | hayır |
| En az takım geçmişi (maç) | 5-19 | 34 | 0.8981 | 1.0698 | hayır |
| Sezon aşaması | İlk 5 takım maçı | 51 | 0.9754 | 1.0706 | hayır |
| Sezon aşaması | Sonraki maçlar | 118 | 0.9482 | 1.0884 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 121 | 0.9642 | 1.0895 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 48 | 0.9367 | 1.0668 | hayır |
| Gerçekleşen sonuç | Deplasman | 55 | 1.0264 | 1.2588 | hayır |
| Gerçekleşen sonuç | Beraberlik | 43 | 1.4571 | 1.3560 | hayır |
| Gerçekleşen sonuç | Ev sahibi | 71 | 0.5989 | 0.7816 | hayır |
| Gerçekleşen toplam gol | 0-1 | 36 | 1.1844 | 1.1239 | hayır |
| Gerçekleşen toplam gol | 2-3 | 75 | 0.9844 | 1.1028 | hayır |
| Gerçekleşen toplam gol | 4+ | 58 | 0.7787 | 1.0320 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 159 | 0.8998 | 1.0697 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 10 | 1.8567 | 1.2949 | evet |

## Bundesliga

2026-27 döneminde ortalama beraberlik olasılığı %20.5; gerçekleşen beraberlik oranı %21.4. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](bundesliga_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](bundesliga_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1126, -0.0537] | [-0.0030, +0.0014] |
| 2024-25 | [-0.0943, -0.0124] | [-0.0058, +0.0004] |
| 2025-26 | [-0.1251, -0.0727] | [+0.0003, +0.0193] |
| 2026-27 | [-0.1206, -0.0108] | [-0.0024, +0.0041] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %21.5 | %26.5 |
| 2024-25 | %22.1 | %25.2 |
| 2025-26 | %24.6 | %24.5 |
| 2026-27 | %20.5 | %21.4 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 57 | 1.0691 | 1.0738 | hayır |
| Favori olasılığı | %60 ve üzeri | 37 | 0.8051 | 0.9934 | hayır |
| Favori olasılığı | %45 altı | 32 | 1.0495 | 1.0540 | hayır |
| En az takım geçmişi (maç) | 0-4 | 10 | 1.0269 | 1.0741 | evet |
| En az takım geçmişi (maç) | 20+ | 99 | 0.9950 | 1.0494 | hayır |
| En az takım geçmişi (maç) | 5-19 | 17 | 0.9138 | 1.0032 | evet |
| Sezon aşaması | İlk 5 takım maçı | 45 | 0.9861 | 1.0396 | hayır |
| Sezon aşaması | Sonraki maçlar | 81 | 0.9869 | 1.0482 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 87 | 0.9852 | 1.0419 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 39 | 0.9898 | 1.0524 | hayır |
| Gerçekleşen sonuç | Deplasman | 36 | 1.0173 | 1.1515 | hayır |
| Gerçekleşen sonuç | Beraberlik | 27 | 1.6309 | 1.3812 | evet |
| Gerçekleşen sonuç | Ev sahibi | 63 | 0.6929 | 0.8404 | hayır |
| Gerçekleşen toplam gol | 0-1 | 22 | 1.0792 | 1.1212 | evet |
| Gerçekleşen toplam gol | 2-3 | 39 | 0.8519 | 1.0036 | hayır |
| Gerçekleşen toplam gol | 4+ | 65 | 1.0361 | 1.0443 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 115 | 0.8937 | 1.0217 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 11 | 1.9585 | 1.2903 | evet |

## Serie A

2026-27 döneminde ortalama beraberlik olasılığı %24.5; gerçekleşen beraberlik oranı %19.4. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](serie_a_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](serie_a_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1395, -0.0728] | [-0.0032, +0.0016] |
| 2024-25 | [-0.1659, -0.0848] | [-0.0034, +0.0007] |
| 2025-26 | [-0.1406, -0.0656] | [-0.0065, +0.0048] |
| 2026-27 | [-0.1703, -0.0675] | [-0.0055, +0.0000] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %24.5 | %29.5 |
| 2024-25 | %24.3 | %29.2 |
| 2025-26 | %24.6 | %26.1 |
| 2026-27 | %24.5 | %19.4 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 66 | 0.9804 | 1.0764 | hayır |
| Favori olasılığı | %60 ve üzeri | 47 | 0.7284 | 0.9953 | hayır |
| Favori olasılığı | %45 altı | 47 | 1.0852 | 1.0983 | hayır |
| En az takım geçmişi (maç) | 20+ | 160 | 0.9372 | 1.0590 | hayır |
| Sezon aşaması | İlk 5 takım maçı | 50 | 0.9268 | 1.0633 | hayır |
| Sezon aşaması | Sonraki maçlar | 110 | 0.9419 | 1.0571 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 114 | 0.9403 | 1.0748 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 46 | 0.9293 | 1.0200 | hayır |
| Gerçekleşen sonuç | Deplasman | 55 | 0.9237 | 1.1184 | hayır |
| Gerçekleşen sonuç | Beraberlik | 31 | 1.3761 | 1.3210 | hayır |
| Gerçekleşen sonuç | Ev sahibi | 74 | 0.7634 | 0.9051 | hayır |
| Gerçekleşen toplam gol | 0-1 | 28 | 0.9952 | 1.0479 | evet |
| Gerçekleşen toplam gol | 2-3 | 79 | 0.9615 | 1.0511 | hayır |
| Gerçekleşen toplam gol | 4+ | 53 | 0.8703 | 1.0767 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 148 | 0.8585 | 1.0557 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 12 | 1.9077 | 1.0995 | evet |

## Ligue 1

2026-27 döneminde ortalama beraberlik olasılığı %23.1; gerçekleşen beraberlik oranı %20.6. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](ligue_1_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](ligue_1_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.0730, -0.0118] | [+0.0000, +0.0000] |
| 2024-25 | [-0.1134, -0.0575] | [+0.0000, +0.0000] |
| 2025-26 | [-0.0929, -0.0338] | [-0.0048, +0.0098] |
| 2026-27 | [-0.1328, -0.0348] | [-0.0072, +0.0007] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %25.8 | %26.5 |
| 2024-25 | %23.5 | %20.3 |
| 2025-26 | %21.1 | %24.3 |
| 2026-27 | %23.1 | %20.6 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 57 | 0.9457 | 1.0728 | hayır |
| Favori olasılığı | %60 ve üzeri | 19 | 0.8699 | 1.0177 | evet |
| Favori olasılığı | %45 altı | 50 | 1.0717 | 1.0523 | hayır |
| En az takım geçmişi (maç) | 0-4 | 10 | 1.0860 | 1.1282 | evet |
| En az takım geçmişi (maç) | 20+ | 99 | 0.9646 | 1.0456 | hayır |
| En az takım geçmişi (maç) | 5-19 | 17 | 1.0391 | 1.0765 | evet |
| Sezon aşaması | İlk 5 takım maçı | 45 | 1.0613 | 1.0965 | hayır |
| Sezon aşaması | Sonraki maçlar | 81 | 0.9415 | 1.0340 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 99 | 0.9646 | 1.0456 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 27 | 1.0565 | 1.0957 | evet |
| Gerçekleşen sonuç | Deplasman | 43 | 0.9915 | 1.1396 | hayır |
| Gerçekleşen sonuç | Beraberlik | 26 | 1.4523 | 1.4182 | evet |
| Gerçekleşen sonuç | Ev sahibi | 57 | 0.7653 | 0.8285 | hayır |
| Gerçekleşen toplam gol | 0-1 | 26 | 1.1221 | 1.0954 | evet |
| Gerçekleşen toplam gol | 2-3 | 59 | 0.9848 | 1.0606 | hayır |
| Gerçekleşen toplam gol | 4+ | 41 | 0.8961 | 1.0254 | hayır |
| Gerçek sonuca %20 altı olasılık | Hayır | 122 | 0.9578 | 1.0538 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 4 | 1.7916 | 1.1357 | evet |

## Yorumlama ve yeniden üretim

- Güven aralıkları, aynı maçlardaki kayıp farklarını dört haftalık hareketli bloklarla yeniden örnekler; yaklaşık belirsizlik ölçüsüdür.
- Geçmiş kalibrasyon çizimleri üç tamamlanmış test sezonunu birleştirir; 2026/27 ayrı çizilir. Boş kutular sıfır başarı diye gösterilmez.
- Kaynak tabloda bulunmayan sonuçlar bu komutla indirilmez. Yeni sonuçlar kaynaklara eklendikten sonra aynı komut raporu günceller; otomatik zamanlama kurulmaz.
- actual_result, realized_total ve surprise maç sonrasında bilinir; yalnız teşhis içindir, tahmin özelliği değildir.
- no_previous_season_history, önceki sezon bu ligde kaydı olmayan takım göstergesidir; yükselme durumunun doğrulanmış etiketi değildir.
- Teknik direktör değişimi, maç öncesi sakatlık ve kadro değişimi etiketleri bu veri kapsamıyla ölçülmez.
- Aday modeli seçmek için bu hata dilimlerine tekrar tekrar uyum sağlamak yeni bir seçim yanlılığı oluşturabilir; sonuçlar keşif amaçlıdır.
- Ana model dosyaları ve tahmin katsayıları değiştirilmez. Yeni, maç öncesinde kilitlenmiş tahmin dönemi ayrıca gereklidir.

```powershell
python scripts/evaluate_goal_model.py --league all --plots
python -m unittest discover -s tests
```
