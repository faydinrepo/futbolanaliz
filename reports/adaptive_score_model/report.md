# Güncellenen düşük skor birleşimi

Sıfır düzeltme dahil yedi skor dağılımı birleştirildi. Her günün ağırlıkları o günün bütün maçlarından önce sabitlenir; gün tamamlandıktan sonra gerçekleşen tam skorların olasılıklarıyla güncellenir.

Kurallar testler çalıştırılmadan sabitlendi: önsel ağırlığın %80'i mevcut modelde, kalanı diğer altı katsayıda; kanıtın yarı ömrü 90 gün; 30 etkili maçlık küçültme. Sezon başlangıcında birleşim mevcut modelle aynıdır. Bunlar tasarım tercihleridir; en iyi ayarlar oldukları gösterilmedi.

Takım gücü, sıcaklık ve karşılaştırmadaki sabit katsayı yalnız önceki doğrulama sezonunda seçilir. Birleşim test sezonunda yalnız önceki günlerin sonuçlarından öğrenir. Her test sezonu sıfır gözlemle başlar.

| Lig | Sezon | Maç | Mevcut sonuç kaybı | Sabit düzeltme | Güncellenen birleşim | Mevcut tam skor kaybı | Birleşim tam skor kaybı |
|---|---|---:|---:|---:|---:|---:|---:|
| Ligue 1 | 2023-24 | 306 | 1.0429 | 1.0429 | 1.0433 | 2.9272 | 2.9269 |
| Ligue 1 | 2024-25 | 306 | 0.9654 | 0.9674 | 0.9657 | 3.0018 | 3.0018 |
| Ligue 1 | 2025-26 | 305 | 1.0015 | 1.0015 | 1.0011 | 3.0603 | 3.0599 |
| Ligue 1 | 2026-27 (ara) | 72 | 0.9996 | 0.9996 | 0.9997 | 2.9849 | 2.9851 |

## Ligue 1

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | +0.00030 [-0.00066, +0.00125] | +0.00036 [-0.00156, +0.00234] |
| 2024-25 | +0.00032 [-0.00047, +0.00096] | -0.00166 [-0.00371, +0.00115] |
| 2025-26 | -0.00037 [-0.00132, +0.00003] | -0.00037 [-0.00132, +0.00003] |
| 2026-27 | +0.00009 [-0.00018, +0.00085] | +0.00009 [-0.00018, +0.00085] |

![Birleşim kalibrasyonu](ligue_1_current_calibration.png)

## Kapsam

Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla hesaplanan yaklaşık belirsizlik ölçüleridir. 2026/27 ara değerlendirmesi geriye dönüktür; daha önce incelenmiş sonuçlar yeni ileriye dönük kanıt sayılmaz.
Ana model otomatik değiştirilmez. Gelecek tahminler için model ve veri sürümüyle maç öncesi arşivleme ayrıca desteklenir.

```powershell
python scripts/train_adaptive_score_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
