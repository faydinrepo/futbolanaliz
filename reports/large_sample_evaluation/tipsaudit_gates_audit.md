# TipsAudit (2026-11-30) Kör 5-Kapı Veri ve Örtüşme Denetimi

**Kaynak:** `tipsaudit/track-record-public` (`2026-11-30`, **CC BY 4.0**)  
**Körlük Durumu:** Bu denetim yalnızca ham veri, örtüşme, oran kalitesi ve takım eşleştirmesini ölçer; **hiçbir model tahmini veya log-loss metriği içermez.**

## Kapı 1 & 2: Örtüşme Haritası ve Alt Küme Etiketleri

- Toplam TipsAudit satırı: **8124** (`2026-06-11T00:00:00+00:00` → `2026-11-06T00:30:00+00:00`)
- 7 Hedef Lig toplam satır: **617** (`void_reason` dışlanan: 2, geçersiz sonuç: 0)
- Geçerli hedef lig satırı: **615**
  - `seen_615` (önceki değerlendirme kümesi / keşifsel): **615** (yerel skorlu eşleşen: **615**)
  - `post_tuning_unseen` (ayar sonrası, analizden önce sonuçları görülmemiş): **0** (yerel skorlu eşleşen: **0**, tarih: `None` → `None`)
- `<= 2025-26` hiperparametre doğrulama sezonlarıyla çakışma: **0**
- **Kaynak Şema Notu:** GitHub datasets/tipsaudit-predictions-all.csv stopped updating on 2026-11-06 (8,124 rows, 0 post-Nov-6 3-way target rows). Newer data/track-2026-11-30T05-40-01Z.json (9,933 rows, 214 settled post-Nov-6 target rows) omits 3-way pin_close_home/draw/away and pin_open_home/draw/away.

## Kapı 3: Veri Kalitesi ve Overround Dağılımı

- Eksik/bozuk kapanış oranı: 0 eksik, 0 overround dışı (`[1.00, 1.12]`)
- Eksik/bozuk açılış oranı: 0 eksik, 0 overround dışı (`[1.00, 1.15]`)
- `teams_reversed_after_logging == 1` düzeltilen kayıt: **1**
- Zaman damgası alanı: yalnızca `kickoff_utc` mevcut (ayrı kapanış scrape zaman damgası sütunu arşivde yok).
- Kapanış overround istatistiği: `{'n': 615, 'min': 1.02235, 'p05': 1.02524, 'median': 1.03205, 'mean': 1.03326, 'p95': 1.05174, 'max': 1.06618}`
- Açılış overround istatistiği: `{'n': 615, 'min': 1.03173, 'p05': 1.03673, 'median': 1.05116, 'mean': 1.05189, 'p95': 1.06517, 'max': 1.10625}`

## Kapı 4: Lig Bazlı Takım Eşleştirme Oranları

| Lig | Geçerli | `seen_615` Eşleşen | `unseen` Eşleşen | Yerel Skor Bekleyen (>max tarih) | Alias / Tarih Boşluğu | Eşleşme Oranı (Skorlu) |
|---|---:|---:|---:|---:|---:|---:|
| Premier League | 80 | 80 | 0 | 0 | 0 | 100.00% |
| Championship | 143 | 143 | 0 | 0 | 0 | 100.00% |
| La Liga | 88 | 88 | 0 | 0 | 0 | 100.00% |
| Serie A | 90 | 90 | 0 | 0 | 0 | 100.00% |
| Bundesliga | 72 | 72 | 0 | 0 | 0 | 100.00% |
| Ligue 1 | 72 | 72 | 0 | 0 | 0 | 100.00% |
| Süper Lig | 70 | 70 | 0 | 0 | 0 | 100.00% |