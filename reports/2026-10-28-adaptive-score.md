# Güncellenen skor birleşimi — 28 Ekim 2026

Mevcut model ile altı farklı düşük skor düzeltmesini birleştiren model eklendi.
Her test sezonunun ilk gününde tahmin mevcut modelle aynıdır. Sonraki günlerde
yalnız önceki maç günlerinin tam skorlarına verilen olasılıklar ağırlıkları
günceller. Aynı günün bütün maçları, o günün hiçbir sonucu işlenmeden tahmin edilir.

Başlangıç önselinin %80'i sıfır düzeltmeye ayrılır. Kanıt 90 günlük yarı ömürle
azalır; 30 etkili maçlık küçültme veri azken birleşimi mevcut modele yaklaştırır.
Bu kurallar karşılaştırma çalıştırılmadan sabitlendi; test sonuçlarıyla en iyi
ayar araması yapılmadı. Takım gücü ve sıcaklık önceki doğrulama sezonunda seçilir.

## Süper Lig karşılaştırması

Maç sonucu log kaybında düşük değer daha iyidir.

| Test dönemi | Maç | Mevcut model | Sabit düzeltme | Güncellenen birleşim |
|---|---:|---:|---:|---:|
| 2023/24 | 380 | 0,98348 | 0,98348 | 0,98306 |
| 2024/25 | 342 | 0,95213 | 0,95369 | 0,95190 |
| 2025/26 | 306 | 1,00104 | 0,99359 | 0,99832 |
| 2026/27 (ara) | 81 | 0,98268 | 1,00281 | 0,98293 |

Sabit düzeltmenin güncel sezondaki kötüleşmesi büyük ölçüde azaldı. Bununla
birlikte birleşim 2026/27'de mevcut modelden biraz kötü; geçmiş sezonlardaki
küçük iyileşmelerin yaklaşık güven aralıkları sıfırı içeriyor. Dolayısıyla
mevcut modele karşı güvenilir üstünlük gösterilmedi ve varsayılan tahmin
modeli değiştirilmedi.

Tam skor kaybı 2025/26'da 2,83876'dan 2,83480'e düşerken, 2026/27'de
3,07427'den 3,07462'ye çıktı. Alt/üst ve KG değerlendirmeleri de aynı
birleşik skor dağılımından hesaplanır; ayrıntıları JSON raporları saklar.

Sekiz ligde 32 dönem, 9.726 aynı test maçı ve 2026/27'den 741 maç karşılaştırıldı.
[Bütün sonuçlar ve kalibrasyon grafikleri](adaptive_score_model/report.md).
Geçmiş maçlar daha önce incelendiği için bu sonuçlar geriye dönük araştırmadır.

## Maç öncesi arşiv

`scripts/predict_adaptive_goal.py`, mevcut tahmin komutunun fikstür, veri
tazeliği ve başlama saati denetimlerini çalıştırır. Ardından araştırma
modelinden tahmin üretir ve yeni bir dosyada saklar; geçmiş kayıtları üzerine yazmaz.
Kayda zaman damgası, fikstür, kaynak/veri hash'i, bütün model durumu, model
kaynak kodları, yedi ağırlık ve tam skor dağılımı eklenir. Tamamlanmış veya
başlamış maçlar maç öncesi tahmin olarak kaydedilemez.

İlk geçerli araştırma kaydı **30 Ekim 2026, 20.00 Konyaspor–Galatasaray**
maçı için **28 Ekim 2026, 17.02 İstanbul saatiyle** oluşturuldu:

- Ev sahibi: %22,03
- Beraberlik: %24,15
- Deplasman: %53,81

Bu değerler bir ileriye dönük araştırma gözlemidir; başarı veya piyasa üstünlüğü
henüz ölçülmedi. [Geçerli arşiv kaydı](../data/prematch_forecasts/5332180b41014a1ba0d9205f7537f595.json).

Arşiv denetiminde ilk deneme kaydının `latest_result` alanının tahmin tarihiyle
ilerlediği bulundu ve düzeltildi. Bu kayıt silinmeden geçersizlik kaydıyla
işaretlendi. İkinci deneme aynı olasılıklarla, tam model/kod durumunu içeren
son kayıtla maç başlamadan değiştirildi; o da silinmeden geçersiz işaretlendi.
`valid_snapshots` işlevi, özgün dosya hash'ini doğrulayarak bu kayıtları dışlar.
Arşivde bir geçerli tahmin ve denetim izleri bulunur.

## Yeniden üretim

```powershell
python scripts/train_adaptive_score_model.py --league all --as-of 2026-10-28 --plots
python scripts/predict_adaptive_goal.py --league "Süper Lig" --home "TÜMOSAN KONYASPOR" --away "GALATASARAY A.Ş." --date 2026-10-30
python -m unittest discover -s tests
```

Tahmin komutu yalnız başlama saati ve veri kontrolleri geçerken çalışır;
bu örnek ileride yeniden çalıştırıldığında maç geçmişse reddedilir. Yeni
sonuçlar kaynaklara eklendiğinde eğitim komutu araştırma durumunu yeniler.
Zamanlanmış güncelleme veya otomatik bildirim kurulmadı.

**77 test geçti.** Yeni testler aynı gün ve gelecek bilgi sızıntısını,
soğuk başlangıcı, kanıtın zamanla azalmasını, olasılık tutarlılığını, model
durumunun geri yüklenmesini, arşivin üzerine yazılamamasını ve geçersizlik
kayıtlarının işlenmesini kapsar. Model/veri hash'leri ve 9.726 eşleşmiş
tahminin mevcut/sabit modellerle aynı maçları kapsadığı ayrıca denetlendi.
