# Sekiz lig günlük işletim raporu

Çalışma: `035d731d61304f479f6e6204344fccdf`
Zaman: 2026-12-25T11:04:45.937808+03:00
Eksik sonuç kontrol tarihi: 2026-12-24
Çevrimdışı: False

| Lig | Durum | Son skor | Eksik geçmiş sonuç | Erteleme |
|---|---|---|---:|---:|
| Premier League | unchanged | 2026-12-21 | 0 | 0 |
| Championship | unchanged | 2026-12-19 | 0 | 0 |
| La Liga | unchanged | 2026-12-21 | 0 | 0 |
| Bundesliga | unchanged | 2026-12-20 | 0 | 0 |
| Serie A | unchanged | 2026-12-20 | 0 | 0 |
| Ligue 1 | unchanged | 2026-12-13 | 0 | 0 |
| Süper Lig | updated | 2026-12-21 | 0 | 0 |
| Türkiye 1. Lig | updated | 2026-12-21 | 0 | 1 |

## İşlem ayrıntıları

- europe: unchanged; yeniden eğitilen: yok; yayımlanan dosya: 0
- tff_superlig: updated; yeniden eğitilen: goals, schedule_tff_superlig, context, multi_comp_schedule, lineup_impact, player_context, national_workload; yayımlanan dosya: 13
  Sıradaki hafta denetimi: 17; tarihi/saati değişen: 17; okunamayan: yok
- tff_1lig: updated; yeniden eğitilen: goals, schedule_tff_1lig, context, multi_comp_schedule, lineup_impact, player_context, national_workload; yayımlanan dosya: 13
  Sıradaki hafta denetimi: 20; tarihi/saati değişen: 20; okunamayan: yok

Pazar raporu: updated
Tahmin arşivi değerlendirmesi: completed

Mevcut ana gol ve bağlam modelleri güncellenir. Olay/kadro verileri indirilmez; bunların kapsamı ayrıca sınırlıdır. Uyarlamalı ve ortak araştırma modelleri otomatik yeniden eğitilmez veya etkinleştirilmez; eski veri sürümünde kalanlar JSON raporunda listelenir.
Avrupa liglerinde listedeki gününde bulunamayan maç tarihsiz de aranır; lig, sezon ve iki takım aynıysa en fazla 3 gün kaymış bitmiş maçın sonucu ve gerçek tarihi alınır.
Yalnız eksik geçmiş sonuçlar sorgulanır; daha önce yayımlanmış skorlara gelen düzeltmeler ve bilinen ertelemelerin yeni durumu otomatik taranmaz.
Hatalı bir grup mevcut dosyalarını değiştirmeden raporlanır; diğer gruplar işlenir.

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
```
