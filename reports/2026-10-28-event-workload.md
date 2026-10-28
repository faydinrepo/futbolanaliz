# Millî oyuncu yükü ve olay modelleri — 28 Ekim 2026

## Eklenen veriler

- [TFF A millî maç arşivinden](https://www.tff.org/default.aspx?pageID=493) 1 Temmuz 2021 sonrası 63 Türkiye maçı alındı. 90 farklı oyuncuya ait 1.488 ilk 11/yedek/dakika satırı üretildi; 63 maçın tamamında oyuncu değişikliği dakikaları ve toplam oyuncu dakikası denetlendi. [Dakika tablosu](../data/national_workload/player_minutes.csv), [kaynak raporu](../data/national_workload/report.json).
- Dakikalar isim benzerliğiyle değil, TFF oyuncu kimliğiyle kulüp ilk 11 kayıtlarına bağlandı. Kapsamlı maç raporunda son 14 ve 28 günlük gözlenen dakika, son millî maç ve kapsam dışı oyuncu sayısı gösterilir. Kullanılan kulüp ilk 11'inin tarihi ayrıca yazılır; gelecek kadro olduğu varsayılmaz.
- [Wyscout açık olay verisinden](https://doi.org/10.6084/m9.figshare.c.4415000) beş büyük ligin **2017/18** sezonundaki 1.826 maç, 3.071.395 olay, 43.040 şut ve 18.181 korner çıkarıldı. Veri CC BY 4.0 kapsamındadır; atıf: Pappalardo & Massucco (2019), Soccer match event dataset. [İndirme manifestosu](../data/wyscout/sources.json) kaynak URL'lerini ve SHA-256 değerlerini saklar.
- Doğrudan korner golleri gol sayımına katıldı; kalecinin aynı gole ait kurtarış etiketi ikinci gol sayılmadı. Chelsea–Manchester City 30 Eylül 2017 maçında atak tarafının gol olayı eksik kaldığından bir maç karantinada. **1.825 maç / 43.021 şut** model için doğrulandı. [Kapsam raporu](../data/wyscout/coverage.json), [olay özellikleri](../data/wyscout/event_features.csv).

## İleri test

Şut xG modeli; mesafe, kale açısı, kafa, penaltı ve serbest vuruş özelliklerini kullanır. Bu, sağlayıcının hazır xG değeri değildir. 2018 öncesindeki 21.879 şutta öğrenildi; Ocak–Şubat 2018'de 8.467 şutla parametre seçildi; Mart ve sonrası 12.675 şut testte tutuldu. O maçın sonucu veya aynı günün diğer maçları tahmin özelliklerine eklenmedi.

| Model ve ölçü | Referans | Seçilen model |
|---|---:|---:|
| Şut gol olasılığı log kaybı, 12.675 şut | 0,3548 sabit gol oranı | 0,3006 mesafe/açı xG |
| Tam skor log kaybı, 545 maç | 2,9149 gol Poisson | 2,9013 %25 xG birleşimi |
| 1-X-2 log kaybı, 545 maç | 0,9799 | 0,9766 |
| 2,5 üst Brier, 545 maç | 0,2468 | 0,2444 |
| KG Brier, 545 maç | 0,2519 | 0,2497 |
| Şut sayısı ortak log kaybı | 5,8378 Poisson | 5,7224 negatif binom, k=32 |
| Korner sayısı ortak log kaybı | 4,7039 Poisson | 4,6543 negatif binom, k=16 |

Daha düşük kayıp daha iyidir. [Model raporu](../data/model/wyscout_event_models.json) kalibrasyon dilimlerini, doğrulama seçeneklerini ve liglere göre sonuçları içerir. Tek sezonun bu testi, güncel sezon veya farklı sezonlar için aynı kazanımı kanıtlamaz. [Maç bazlı test çıktısı](../data/wyscout/event_backtest.csv) beklenen gol, şut ve korner sayılarını saklar.

Millî dakika katsayısı 2025/26'da seçilip 2026/27'de test edildi. Süper Lig'deki 79 uygun maçın 7'sinde önceki 14 güne ait gözlenen Türkiye dakikası vardı; doğrulama sıfır katsayı seçti. 1. Lig'deki 111 test maçında bu kapsamda pozitif dakika yoktu. [Süper Lig](../data/model/tff_superlig_national_workload.json) ve [1. Lig](../data/model/tff_1lig_national_workload.json) raporları kaynak/kadro hash'lerini içerir. Sayısal yorgunluk düzeltmesi kapalıdır.

## Kullanım

```powershell
python scripts/fetch_wyscout.py
python scripts/build_wyscout_events.py
python scripts/train_wyscout_event_models.py
python scripts/predict_event_research.py --match-id 2499990

python scripts/build_national_workload.py
python scripts/train_national_workload.py --competition superlig
python scripts/train_national_workload.py --competition 1lig
python scripts/predict_goal.py --league "Süper Lig" --home "TÜMOSAN KONYASPOR" --away "GALATASARAY A.Ş." --date 2026-10-30 --mode comprehensive --format text
```

`build_national_workload.py` varsayılan olarak önbellekten çalışır; `--refresh` resmî kaynağı saniyede en fazla bir istekle yeniler ve değişen ham sayfaları hash adıyla arşivler. Kadro kaynağı değişirse bağlı deneylerin yeniden eğitilmesi gerekir. Ham HTML ve büyük arşivler Git dışında tutulur.

Tarihsel maç tekrarında xG temelli skor dağılımı, şut ve korner beklenen sayıları ile eşik olasılıkları üretildi. Güncel TFF raporunda millî dakikalar; güncel Avrupa ligi raporunda olay verisinin sezon/kapsam durumu gösterildi. **27 test, derleme ve kaynak hash kontrolleri geçti.**

## Kapsam sınırı

Millî dakika arşivi Türkiye A takımıyla sınırlıdır; diğer ülkeler, seyahat ve duraklama dakikaları kapsam dışıdır. Bilinmeyen yabancı oyuncu yükü raporda sıfır sayılmaz. Wyscout tam lig verisi 2017/18'e aittir; 2026/27 için tüm ligleri kapsayan izinli xG/şut/korner akışı değildir. Bu yüzden tarihsel olay modeli güncel skor yüzdelerine otomatik uygulanmaz. StatsBomb'un ayrı 2023/24 Bayer Leverkusen pilotu da kısmi kapsamını korur.
