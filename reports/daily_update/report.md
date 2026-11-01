# Sekiz lig günlük işletim raporu

Çalışma: `27b9e0d243b04f35b23ebad30145f28b`
Zaman: 2026-11-01T15:50:32.606427+03:00
Eksik sonuç kontrol tarihi: 2026-10-31
Çevrimdışı: True

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | incomplete | 2026-10-25 | 8 | 0 |
| Championship | incomplete | 2026-10-24 | 12 | 0 |
| La Liga | incomplete | 2026-10-26 | 5 | 0 |
| Bundesliga | incomplete | 2026-10-25 | 7 | 0 |
| Serie A | incomplete | 2026-10-28 | 5 | 0 |
| Ligue 1 | incomplete | 2026-10-26 | 6 | 0 |
| Süper Lig | unchanged | 2026-11-01 | 0 | 0 |
| Türkiye 1. Lig | unchanged | 2026-10-31 | 0 | 1 |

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
