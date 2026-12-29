# Ortak hücum/savunma modeli ve belirsizlik

Ev ve deplasman gol ortalamaları ortak, düzenlileştirilmiş Poisson olabilirliğiyle öğrenilir. Takım güçleri Gaussian önsellerle küçültülür; eski maçların ağırlığı zamanla azalır. Ters Hessian yerel parametre belirsizliğini yaklaşıklar; 3×3 Gauss–Hermite integrali bunu skor dağılımına taşır.

Bu, tam Bayesçi örnekleme veya kusursuz tahmin iddiası değildir. [Hiyerarşik futbol modeli araştırması: Baio ve Blangiardo](https://doi.org/10.1080/02664760802684177). [Sayısal optimizasyon: SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html).

Her test sezonunda ayarlar yalnız önceki doğrulama sezonunda seçildi. Sıfır birleşim her zaman adaydır. Aylık yeniden eğitim, o ayın ilk değerlendirilen maç tarihinden kesinlikle önceki sonuçları kullanır. Ay içinde yeni sonuçlar bir sonraki yeniden eğitime kadar modele eklenmez.

| Lig | Sezon | Maç | Yeni model ağırlığı | Belirsizlik | Mevcut sonuç kaybı | Yeni sonuç kaybı | Mevcut tam skor | Yeni tam skor |
|---|---|---:|---:|---|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | 0.75 | hayır | 0.98348 | 0.98512 | 2.95371 | 2.94909 |
| Süper Lig | 2024-25 | 342 | 0.00 | hayır | 0.95213 | 0.95213 | 2.98648 | 2.98648 |
| Süper Lig | 2025-26 | 306 | 0.00 | hayır | 1.00104 | 1.00104 | 2.83876 | 2.83876 |
| Süper Lig | 2026-27 (ara) | 144 | 0.00 | hayır | 0.94337 | 0.94337 | 3.03637 | 3.03637 |
| Türkiye 1. Lig | 2023-24 | 306 | 1.00 | hayır | 1.00893 | 1.01574 | 2.76282 | 2.77447 |
| Türkiye 1. Lig | 2024-25 | 380 | 0.25 | evet | 0.99144 | 0.99123 | 2.91624 | 2.91335 |
| Türkiye 1. Lig | 2025-26 | 380 | 0.25 | evet | 0.94526 | 0.94696 | 2.97335 | 2.97182 |
| Türkiye 1. Lig | 2026-27 (ara) | 190 | 0.00 | hayır | 1.04255 | 1.04255 | 3.00272 | 3.00272 |
| Premier League | 2023-24 | 380 | 0.00 | hayır | 0.95000 | 0.95000 | 3.07909 | 3.07909 |
| Premier League | 2024-25 | 380 | 0.00 | hayır | 0.99819 | 0.99819 | 2.99603 | 2.99603 |
| Premier League | 2025-26 | 380 | 0.00 | hayır | 1.02798 | 1.02798 | 2.90139 | 2.90139 |
| Premier League | 2026-27 (ara) | 170 | 0.00 | hayır | 1.02194 | 1.02194 | 2.97275 | 2.97275 |
| Championship | 2023-24 | 552 | 0.00 | hayır | 1.04153 | 1.04153 | 2.92310 | 2.92310 |
| Championship | 2024-25 | 552 | 0.00 | hayır | 1.02613 | 1.02613 | 2.75262 | 2.75262 |
| Championship | 2025-26 | 552 | 0.00 | hayır | 1.06887 | 1.06887 | 2.84448 | 2.84448 |
| Championship | 2026-27 (ara) | 276 | 0.25 | hayır | 1.07343 | 1.07347 | 2.97207 | 2.97246 |
| La Liga | 2023-24 | 380 | 0.25 | hayır | 0.96513 | 0.96721 | 2.85120 | 2.85244 |
| La Liga | 2024-25 | 370 | 0.50 | hayır | 0.97608 | 0.97533 | 2.77019 | 2.76724 |
| La Liga | 2025-26 | 380 | 0.50 | hayır | 0.97840 | 0.97668 | 2.78818 | 2.78658 |
| La Liga | 2026-27 (ara) | 169 | 0.50 | hayır | 0.95638 | 0.95362 | 3.01485 | 3.01322 |
| Bundesliga | 2023-24 | 306 | 0.00 | hayır | 0.99427 | 0.99427 | 3.07081 | 3.07081 |
| Bundesliga | 2024-25 | 306 | 0.00 | hayır | 1.02651 | 1.02651 | 3.12431 | 3.12431 |
| Bundesliga | 2025-26 | 306 | 0.50 | evet | 0.97924 | 0.97698 | 3.07143 | 3.06846 |
| Bundesliga | 2026-27 (ara) | 126 | 0.75 | hayır | 0.98661 | 0.99011 | 3.33137 | 3.34405 |
| Serie A | 2023-24 | 380 | 0.00 | hayır | 0.98631 | 0.98631 | 2.78368 | 2.78368 |
| Serie A | 2024-25 | 370 | 0.75 | hayır | 0.97723 | 0.98112 | 2.77532 | 2.78007 |
| Serie A | 2025-26 | 380 | 0.00 | hayır | 0.99112 | 0.99112 | 2.76422 | 2.76422 |
| Serie A | 2026-27 (ara) | 160 | 0.25 | hayır | 0.93718 | 0.93301 | 3.04888 | 3.03761 |
| Ligue 1 | 2023-24 | 306 | 0.00 | hayır | 1.04295 | 1.04295 | 2.92719 | 2.92719 |
| Ligue 1 | 2024-25 | 306 | 0.25 | hayır | 0.96538 | 0.96557 | 3.00176 | 3.00157 |
| Ligue 1 | 2025-26 | 305 | 0.00 | hayır | 1.00148 | 1.00148 | 3.06029 | 3.06029 |
| Ligue 1 | 2026-27 (ara) | 126 | 0.75 | hayır | 0.98427 | 0.98465 | 2.97161 | 2.97257 |

## Süper Lig

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00164 [-0.00560, +0.01030] | -0.00463 [-0.01666, +0.00900] |
| 2024-25 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

![Kalibrasyon](tff_superlig_current_calibration.png)

## Türkiye 1. Lig

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00681 [+0.00101, +0.01665] | +0.01165 [+0.00453, +0.02510] |
| 2024-25 | -0.00020 [-0.00242, +0.00252] | -0.00288 [-0.00597, +0.00266] |
| 2025-26 | +0.00170 [-0.00148, +0.00522] | -0.00154 [-0.00714, +0.00609] |
| 2026-27 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

![Kalibrasyon](tff_1lig_current_calibration.png)

## Premier League

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2024-25 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

![Kalibrasyon](premier_league_current_calibration.png)

## Championship

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2024-25 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | +0.00004 [-0.00166, +0.00177] | +0.00039 [-0.00310, +0.00365] |

![Kalibrasyon](championship_current_calibration.png)

## La Liga

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00208 [+0.00069, +0.00330] | +0.00124 [-0.00125, +0.00302] |
| 2024-25 | -0.00075 [-0.00424, +0.00233] | -0.00295 [-0.00649, +0.00167] |
| 2025-26 | -0.00172 [-0.00367, +0.00008] | -0.00160 [-0.00540, +0.00158] |
| 2026-27 | -0.00276 [-0.00569, -0.00074] | -0.00163 [-0.00815, +0.00475] |

![Kalibrasyon](la_liga_current_calibration.png)

## Bundesliga

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2024-25 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2025-26 | -0.00226 [-0.00549, +0.00015] | -0.00297 [-0.00750, +0.00095] |
| 2026-27 | +0.00350 [-0.00915, +0.01098] | +0.01268 [-0.01427, +0.03411] |

![Kalibrasyon](bundesliga_current_calibration.png)

## Serie A

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2024-25 | +0.00389 [-0.00032, +0.00960] | +0.00475 [-0.00206, +0.01636] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | -0.00417 [-0.00921, -0.00139] | -0.01127 [-0.02256, -0.00082] |

![Kalibrasyon](serie_a_current_calibration.png)

## Ligue 1

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2024-25 | +0.00019 [-0.00082, +0.00176] | -0.00018 [-0.00263, +0.00261] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | +0.00038 [-0.00809, +0.00632] | +0.00096 [-0.00484, +0.00364] |

![Kalibrasyon](ligue_1_current_calibration.png)

Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla yaklaşık hesaplanır. Sezonlar daha önce incelendiği için sonuçlar geriye dönük araştırmadır; 2026/27 bir ara değerlendirmedir. Ölçülmemiş yeni maçlar için önceden kaydedilmiş tahminler ayrıca gerekir. Ana tahmin modeli otomatik değiştirilmez.

```powershell
python scripts/train_joint_goal_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
