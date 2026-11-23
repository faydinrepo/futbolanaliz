# Sekiz lig günlük işletim raporu

Çalışma: `e19ce54f46c24516ace989c4b2edb542`
Zaman: 2026-11-23T23:20:07.693381+03:00
Eksik sonuç kontrol tarihi: 2026-11-22
Çevrimdışı: False

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | updated | 2026-11-22 | 0 | 0 |
| Championship | updated | 2026-11-22 | 0 | 0 |
| La Liga | incomplete | 2026-11-21 | 11 | 0 |
| Bundesliga | updated | 2026-11-22 | 0 | 0 |
| Serie A | updated | 2026-11-22 | 0 | 0 |
| Ligue 1 | updated | 2026-11-22 | 0 | 0 |
| Süper Lig | updated | 2026-11-23 | 0 | 0 |
| Türkiye 1. Lig | updated | 2026-11-23 | 0 | 1 |

## İşlem ayrıntıları

- europe: updated; yeniden eğitilen: goals, schedule_premier_league, schedule_championship, schedule_la_liga, schedule_bundesliga, schedule_serie_a, schedule_ligue_1, bivariate; yayımlanan dosya: 11
- tff_superlig: updated; yeniden eğitilen: goals, schedule_tff_superlig, context, multi_comp_schedule, lineup_impact, player_context, national_workload; yayımlanan dosya: 15
- tff_1lig: updated; yeniden eğitilen: goals, schedule_tff_1lig, context, multi_comp_schedule, lineup_impact, player_context, national_workload; yayımlanan dosya: 15

Pazar raporu: updated
Tahmin arşivi değerlendirmesi: failed

Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.
Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.
Zamanlanmış görev kurulmadı. Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
```
