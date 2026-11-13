# Maç öncesi tahminlerin sonuç değerlendirmesi

Değerlendirme zamanı: 2026-11-06T22:42:31.066866+03:00
Kayıt sınırı: 2026-11-06T22:42:28.160833+03:00
Değerlendirme kimliği: `ffb834ff96fb4673b75323f854a47e93`

Yalnız maç başlamadan kaydedilmiş geçerli dağılımlar değerlendirilir. Eski tahminler yeniden hesaplanmaz.

| Durum | Tahmin sayısı |
|---|---:|
| Sonuçlanan ve ölçülen | 0 |
| Bekleyen | 0 |
| Ertelenmiş | 0 |
| Dışlanan | 0 |
| Veri sorunu | 0 |

| Ölçü | Değer |
|---|---:|
| result_log_loss | Henüz ölçülemedi |
| result_brier | Henüz ölçülemedi |
| score_log_loss | Henüz ölçülemedi |
| over_2_5_brier | Henüz ölçülemedi |
| btts_brier | Henüz ölçülemedi |
| accuracy | Henüz ölçülemedi |

| Maç | Tarih | Durum | Açıklama |
|---|---|---|---|

## Değerlendirme kuralı

Aynı lig, sezon, fikstür, model ailesi ve tahmin zamanı grubunda en erken oluşturulmuş geçerli kayıt seçilir; eşit zamanda dosya adı sırası kullanılır. Model sürümünün sonradan değişmesi aynı grupta ikinci kez sayılmaz.
Tahmin zamanı grupları: 48 saat ve üzeri, 24–48 saat, 6–24 saat, 6 saatten az; saatsiz kayıtlarda ayrı tarih grubu.
Maç başladıktan sonra oluşturulmuş geçersizlik kayıtları geçmiş tahmini başarı hesabından çıkaramaz; bunlar ayrıca raporlanır.
Sonuçlar güncel denetimli kaynak anlık görüntülerinden alınır. Eski bir tarihte hangi sonucun ne zaman erişilebilir olduğu yeniden kurulmaz.
JSON raporu kaynak ve denetim hash'lerini, model/sürüm/zaman gruplarını ve dışlama nedenlerini saklar. Farklı grupların toplam ölçüleri tek başına model karşılaştırması değildir. Az sayıda maç başarı kanıtı sayılmaz.

```powershell
python scripts/evaluate_prematch_forecasts.py
```
