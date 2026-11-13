# Sekiz lig günlük işletim raporu

Çalışma: `f0bfba8e33e5433ebf9ed49e27f605f8`
Zaman: 2026-11-07T01:33:11.181193+03:00
Eksik sonuç kontrol tarihi: 2026-11-06
Çevrimdışı: True

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | incomplete | 2026-11-02 | 1 | 0 |
| Championship | incomplete | 2026-11-04 | 1 | 0 |
| La Liga | incomplete | 2026-11-01 | 9 | 0 |
| Bundesliga | incomplete | 2026-11-01 | 1 | 0 |
| Serie A | incomplete | 2026-11-02 | 1 | 0 |
| Ligue 1 | incomplete | 2026-11-01 | 4 | 0 |
| Süper Lig | incomplete | 2026-11-01 | 5 | 0 |
| Türkiye 1. Lig | incomplete | 2026-10-31 | 7 | 1 |

## İşlem ayrıntıları

- europe: updated; yeniden eğitilen: goals, schedule_premier_league, schedule_championship, schedule_la_liga, schedule_bundesliga, schedule_serie_a, schedule_ligue_1, bivariate; yayımlanan dosya: 7
- tff_superlig: updated; yeniden eğitilen: multi_comp_schedule, player_context; yayımlanan dosya: 2
- tff_1lig: updated; yeniden eğitilen: multi_comp_schedule; yayımlanan dosya: 1

Pazar raporu: updated
Tahmin arşivi değerlendirmesi: completed

Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.
Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.
Zamanlanmış görev kurulmadı. Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
```
