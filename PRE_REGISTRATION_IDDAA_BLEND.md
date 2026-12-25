# Ön Kayıt: Model + İddaa Oranı Birleşimi

**Yazıldığı tarih:** 2026-12-25, ilk kayıt alınmadan önce.
**Kayıt aracı:** `scripts/log_iddaa_odds.py` → `data/odds_log/` (her çalışma yeni dosya açar, eskisi değişmez).

## Soru
Üretim modelinin 1X2 tahmini, maçtan önceki gerçek İddaa oranıyla birleştirilince daha isabetli olur mu?

## Neden yeni veri gerekiyor
- 615 Pinnacle maçındaki olumlu sonuç keşifseldir: yarı yarıya birleşimde log-loss farkı −0,0124, isabet farkı +3,4 puan. Fikir aynı maçlarda bulunduğu için kanıt sayılmaz.
- O ölçüm Pinnacle açılış oranıyla yapıldı (marj yaklaşık %5). İddaa marjı yaklaşık %17'dir; aynı kazanç varsayılamaz.
- Geçmiş oran dosyalarına (`football-data.co.uk`) bu bağlantıdan erişilemiyor.

## Karşılaştırma
- **Taban:** maçtan önce kaydedilmiş üretim modeli tahmini (`forecast.status = ready`), başlama saatinden önceki son kayıt.
- **Oran:** başlama saatinden önceki son İddaa 1X2 kaydı; marj Shin yöntemiyle çıkarılır.
- **Aday:** iki olasılığın yarı yarıya geometrik ortalaması, `sqrt(p_model · p_oran)`, toplamı 1'e ölçeklenir. Ağırlık bu veride ayarlanmaz.

## Kapsam
- Sekiz lig, 2026-27 sezonu, ilk kayıttan sonra oynanan maçlar; her maç bir kez sayılır.
- Dışarıda kalanlar: ertelenen veya 90 dakika sonucu doğrulanamayan maçlar, kayıttan sonra tarihi değişenler, 1/oran toplamı 1,00–1,35 aralığı dışında kalanlar.
- Maç günü olarak İddaa kaydındaki başlama saati esas alınır; yerel fikstürdeki geçici tarihin sonradan düzeltilmesi maçı dışarıda bırakmaz. (25 Aralık 2026'da, hiçbir sonuç hesaplanmadan eklendi.)
- Tahmini olmayan ama oranı olan maçlar birincil ölçüme girmez; sayıları ve nedenleri raporlanır.

## Karar kuralı
- **Birincil ölçü:** log-loss farkı (aday − taban), tarih kümeli bootstrap (B = 10.000, tohum 42).
- **İki bakış:** (1) 520 maç dolunca, (2) sezon sonunda (en geç 2027-06-30). İki kez bakıldığı için her bakışta %97,5 güven aralığı kullanılır.
- **Kabul:** aralığın üst sınırı 0'ın altında **ve** isabet farkının nokta değeri 0'ın üstünde. İkinci bakışta da sağlanmazsa birleşim eklenmez.
- Bakışlar arasında sonuç hesaplanmaz; yalnız kayıt sayısı izlenir (`--status`).
- **İkincil (karara girmez):** isabet farkı ve aralığı, birleşim ile yalnız oranın farkı, lig kırılımı.

520 maç, etki Pinnacle ölçümündeki kadarsa yaklaşık %80 güç verir. Etki yarısı kadarsa yaklaşık 2.080 maç gerekir; bu sezon o sayıya ulaşılamaz ve sonuç belirsiz kalabilir.

Kabul edilse bile bu, İddaa'ya karşı kazanç kanıtı değildir; yalnızca tahminin daha isabetli olduğunu gösterir.
