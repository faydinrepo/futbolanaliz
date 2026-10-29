# Sekiz lig günlük işletim raporu

Çalışma: `7cc53df3899744788c682d577f4ffa66`
Zaman: 2026-10-29T12:11:47.379502+03:00
Eksik sonuç kontrol tarihi: 2026-10-28
Çevrimdışı: False

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | unchanged | 2026-10-25 | 0 | 0 |
| Championship | unchanged | 2026-10-24 | 0 | 0 |
| La Liga | unchanged | 2026-10-26 | 0 | 0 |
| Bundesliga | unchanged | 2026-10-25 | 0 | 0 |
| Serie A | unchanged | 2026-10-28 | 0 | 0 |
| Ligue 1 | unchanged | 2026-10-26 | 0 | 0 |
| Süper Lig | unchanged | 2026-10-26 | 0 | 0 |
| Türkiye 1. Lig | unchanged | 2026-10-26 | 0 | 1 |

## İşlem ayrıntıları

- europe: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0
- tff_superlig: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0
- tff_1lig: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0

Pazar raporu: unchanged
Tahmin arşivi değerlendirmesi: completed

Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.
Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.
Zamanlanmış görev kurulmadı. Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
```
