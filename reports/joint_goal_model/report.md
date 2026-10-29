# Ortak hücum/savunma modeli ve belirsizlik

Ev ve deplasman gol ortalamaları ortak, düzenlileştirilmiş Poisson olabilirliğiyle öğrenilir. Takım güçleri Gaussian önsellerle küçültülür; eski maçların ağırlığı zamanla azalır. Ters Hessian yerel parametre belirsizliğini yaklaşıklar; 3×3 Gauss–Hermite integrali bunu skor dağılımına taşır.

Bu, tam Bayesçi örnekleme veya kusursuz tahmin iddiası değildir. [Hiyerarşik futbol modeli araştırması: Baio ve Blangiardo](https://doi.org/10.1080/02664760802684177). [Sayısal optimizasyon: SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html).

Her test sezonunda ayarlar yalnız önceki doğrulama sezonunda seçildi. Sıfır birleşim her zaman adaydır. Aylık yeniden eğitim, o ayın ilk değerlendirilen maç tarihinden kesinlikle önceki sonuçları kullanır. Ay içinde yeni sonuçlar bir sonraki yeniden eğitime kadar modele eklenmez.

| Lig | Sezon | Maç | Yeni model ağırlığı | Belirsizlik | Mevcut sonuç kaybı | Yeni sonuç kaybı | Mevcut tam skor | Yeni tam skor |
|---|---|---:|---:|---|---:|---:|---:|---:|
| Ligue 1 | 2023-24 | 306 | 0.00 | hayır | 1.04295 | 1.04295 | 2.92719 | 2.92719 |
| Ligue 1 | 2024-25 | 306 | 0.25 | hayır | 0.96538 | 0.96557 | 3.00176 | 3.00157 |
| Ligue 1 | 2025-26 | 305 | 0.00 | hayır | 1.00148 | 1.00148 | 3.06029 | 3.06029 |
| Ligue 1 | 2026-27 (ara) | 72 | 0.75 | hayır | 0.99964 | 0.99882 | 2.98489 | 2.98401 |

## Ligue 1

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2024-25 | +0.00019 [-0.00082, +0.00176] | -0.00018 [-0.00263, +0.00261] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | -0.00082 [-0.01334, +0.00784] | -0.00088 [-0.01025, +0.00329] |

![Kalibrasyon](ligue_1_current_calibration.png)

Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla yaklaşık hesaplanır. Sezonlar daha önce incelendiği için sonuçlar geriye dönük araştırmadır; 2026/27 bir ara değerlendirmedir. Ölçülmemiş yeni maçlar için önceden kaydedilmiş tahminler ayrıca gerekir. Ana tahmin modeli otomatik değiştirilmez.

```powershell
python scripts/train_joint_goal_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
