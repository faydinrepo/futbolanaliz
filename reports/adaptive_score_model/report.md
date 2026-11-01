# Güncellenen düşük skor birleşimi

Sıfır düzeltme dahil yedi skor dağılımı birleştirildi. Her günün ağırlıkları o günün bütün maçlarından önce sabitlenir; gün tamamlandıktan sonra gerçekleşen tam skorların olasılıklarıyla güncellenir.

Kurallar testler çalıştırılmadan sabitlendi: önsel ağırlığın %80'i mevcut modelde, kalanı diğer altı katsayıda; kanıtın yarı ömrü 90 gün; 30 etkili maçlık küçültme. Sezon başlangıcında birleşim mevcut modelle aynıdır. Bunlar tasarım tercihleridir; en iyi ayarlar oldukları gösterilmedi.

Takım gücü, sıcaklık ve karşılaştırmadaki sabit katsayı yalnız önceki doğrulama sezonunda seçilir. Birleşim test sezonunda yalnız önceki günlerin sonuçlarından öğrenir. Her test sezonu sıfır gözlemle başlar.

| Lig | Sezon | Maç | Mevcut sonuç kaybı | Sabit düzeltme | Güncellenen birleşim | Mevcut tam skor kaybı | Birleşim tam skor kaybı |
|---|---|---:|---:|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | 0.9835 | 0.9835 | 0.9831 | 2.9537 | 2.9524 |
| Süper Lig | 2024-25 | 342 | 0.9521 | 0.9537 | 0.9519 | 2.9865 | 2.9864 |
| Süper Lig | 2025-26 | 306 | 1.0010 | 0.9936 | 0.9983 | 2.8388 | 2.8348 |
| Süper Lig | 2026-27 (ara) | 86 | 0.9832 | 1.0028 | 0.9835 | 3.0808 | 3.0811 |

## Süper Lig

| Sezon | Sonuç farkı: birleşim − mevcut [%95 aralık] | Birleşim − sabit [%95 aralık] |
|---|---|---|
| 2023-24 | -0.00043 [-0.00215, +0.00144] | -0.00043 [-0.00215, +0.00144] |
| 2024-25 | -0.00023 [-0.00103, +0.00043] | -0.00178 [-0.01070, +0.00588] |
| 2025-26 | -0.00272 [-0.00709, +0.00021] | +0.00472 [+0.00072, +0.01183] |
| 2026-27 | +0.00024 [+0.00004, +0.00029] | -0.01936 [-0.02772, +0.00210] |

![Birleşim kalibrasyonu](tff_superlig_current_calibration.png)

## Kapsam

Negatif fark daha iyidir. Aralıklar dört haftalık bloklarla hesaplanan yaklaşık belirsizlik ölçüleridir. 2026/27 ara değerlendirmesi geriye dönüktür; daha önce incelenmiş sonuçlar yeni ileriye dönük kanıt sayılmaz.
Ana model otomatik değiştirilmez. Gelecek tahminler için model ve veri sürümüyle maç öncesi arşivleme ayrıca desteklenir.

```powershell
python scripts/train_adaptive_score_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```
