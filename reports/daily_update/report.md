# Sekiz lig günlük işletim raporu

Çalışma: `682a6bff06a24216876fc3d009bc39aa`
Zaman: 2026-11-23T22:43:47.164180+03:00
Eksik sonuç kontrol tarihi: 2026-11-22
Çevrimdışı: True

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | incomplete | 2026-11-07 | 14 | 0 |
| Championship | incomplete | 2026-11-07 | 12 | 0 |
| La Liga | incomplete | 2026-11-07 | 14 | 0 |
| Bundesliga | incomplete | 2026-11-07 | 12 | 0 |
| Serie A | incomplete | 2026-11-07 | 13 | 0 |
| Ligue 1 | incomplete | 2026-11-07 | 15 | 0 |
| Süper Lig | incomplete | 2026-11-07 | 12 | 0 |
| Türkiye 1. Lig | incomplete | 2026-11-07 | 13 | 1 |

## İşlem ayrıntıları

- europe: unchanged; yeniden eğitilen: goals, schedule_premier_league, schedule_championship, schedule_la_liga, schedule_bundesliga, schedule_serie_a, schedule_ligue_1, bivariate; yayımlanan dosya: 0
- tff_superlig: updated; yeniden eğitilen: goals, schedule_tff_superlig, context, multi_comp_schedule, lineup_impact, player_context, national_workload; yayımlanan dosya: 1
- tff_1lig: updated; yeniden eğitilen: goals, schedule_tff_1lig, context, multi_comp_schedule, lineup_impact, player_context, national_workload; yayımlanan dosya: 1

Pazar raporu: updated
Tahmin arşivi değerlendirmesi: failed

Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.
Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.
Zamanlanmış görev kurulmadı. Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
```
