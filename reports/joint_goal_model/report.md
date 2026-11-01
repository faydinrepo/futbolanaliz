# Ortak hücum/savunma modeli ve belirsizlik

Ev ve deplasman gol ortalamaları ortak, düzenlileştirilmiş Poisson olabilirliğiyle öğrenilir. Takım güçleri Gaussian önsellerle küçültülür; eski maçların ağırlığı zamanla azalır. Ters Hessian yerel parametre belirsizliğini yaklaşıklar; 3×3 Gauss–Hermite integrali bunu skor dağılımına taşır.

Bu, tam Bayesçi örnekleme veya kusursuz tahmin iddiası değildir. [Hiyerarşik futbol modeli araştırması: Baio ve Blangiardo](https://doi.org/10.1080/02664760802684177). [Sayısal optimizasyon: SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html).

Her test sezonunda ayarlar yalnız önceki doğrulama sezonunda seçildi. Sıfır birleşim her zaman adaydır. Aylık yeniden eğitim, o ayın ilk değerlendirilen maç tarihinden kesinlikle önceki sonuçları kullanır. Ay içinde yeni sonuçlar bir sonraki yeniden eğitime kadar modele eklenmez.

| Lig | Sezon | Maç | Yeni model ağırlığı | Belirsizlik | Mevcut sonuç kaybı | Yeni sonuç kaybı | Mevcut tam skor | Yeni tam skor |
|---|---|---:|---:|---|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | 0.75 | hayır | 0.98348 | 0.98512 | 2.95371 | 2.94909 |
| Süper Lig | 2024-25 | 342 | 0.00 | hayır | 0.95213 | 0.95213 | 2.98648 | 2.98648 |
| Süper Lig | 2025-26 | 306 | 0.00 | hayır | 1.00104 | 1.00104 | 2.83876 | 2.83876 |
| Süper Lig | 2026-27 (ara) | 86 | 0.00 | hayır | 0.98324 | 0.98324 | 3.08080 | 3.08080 |

## Süper Lig

| Sezon | Maç sonucu farkı [%95 aralık] | Tam skor farkı [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00164 [-0.00560, +0.01030] | -0.00463 [-0.01666, +0.00900] |
| 2024-25 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2025-26 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-27 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

![Kalibrasyon](tff_superlig_current_calibration.png)

Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla yaklaşık hesaplanır. Sezonlar daha önce incelendiği için sonuçlar geriye dönük araştırmadır; 2026/27 bir ara değerlendirmedir. Ölçülmemiş yeni maçlar için önceden kaydedilmiş tahminler ayrıca gerekir. Ana tahmin modeli otomatik değiştirilmez.

```powershell
python scripts/train_joint_goal_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
