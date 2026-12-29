# Sekiz lig günlük işletim raporu

Çalışma: `98e9d763b47f40b38769910976c829c2`
Zaman: 2026-12-29T14:48:01.707224+03:00
Eksik sonuç kontrol tarihi: 2026-12-28
Çevrimdışı: True

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | unchanged | 2026-12-27 | 0 | 0 |
| Championship | unchanged | 2026-12-26 | 0 | 0 |
| La Liga | unchanged | 2026-12-21 | 0 | 0 |
| Bundesliga | unchanged | 2026-12-20 | 0 | 0 |
| Serie A | unchanged | 2026-12-20 | 0 | 0 |
| Ligue 1 | unchanged | 2026-12-13 | 0 | 0 |
| Süper Lig | unchanged | 2026-12-21 | 0 | 0 |
| Türkiye 1. Lig | unchanged | 2026-12-21 | 0 | 0 |

## İşlem ayrıntıları

- europe: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0
- tff_superlig: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0
- tff_1lig: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0

Pazar raporu: unchanged
Tahmin arşivi değerlendirmesi: completed

Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.
Avrupa liglerinde listedeki gününde bulunamayan maç tarihsiz de aranır; lig, sezon ve iki takım aynıysa en fazla 3 gün kaymış bitmiş maçın sonucu ve gerçek tarihi alınır.
Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.
Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
```
