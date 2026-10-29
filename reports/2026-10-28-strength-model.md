# Rakip gücü ve saha performansı deneyi — 28 Ekim 2026

`scripts/train_strength_model.py`, mevcut gol modeline iki özellik ekler: geçmiş
gollerin beklentisini o maçtaki rakibin hücum/savunma gücüyle düzeltmek ve ev/deplasman
performansını takımın genel geçmişine doğru daraltarak hesaplamak. Az maçı olan
takımlar için önsel korunur; eski gözlemlerin ağırlığı zamanla azalır.

Her ligde 216 parametre birleşimi yalnız 2024/25 sezonunda karşılaştırıldı.
Arama sırasında 2025/26 ve 2026/27 kayıtları modele verilmedi. Seçilen birleşim
daha sonra 2025/26 maçlarında zaman sırasıyla değerlendirildi. Bir günün bütün
tahminleri ve rakip beklentileri, o günün ilk skoru işlenmeden sabitlenir.
2026/27 sonuçları yalnız son model durumunu günceller.

## Sonuçlar

Maç sonucu log kaybında düşük değer daha iyidir. Karşılaştırma aynı fikstürler
ve skorlar üzerinde yapılır; eşleşme ve mevcut modelin yayımlanmış maç sonucu
kaybı kod tarafından denetlenir.

| Lig | Test maçı | Mevcut model | Yeni model | Fark (yeni − mevcut) |
|---|---:|---:|---:|---:|
| Süper Lig | 306 | 1,00104 | 1,00794 | +0,00690 |
| Türkiye 1. Lig | 380 | 0,94526 | 0,94691 | +0,00166 |
| Premier League | 380 | 1,02711 | 1,02920 | +0,00209 |
| Championship | 552 | 1,06546 | 1,07041 | +0,00495 |
| La Liga | 380 | 0,98051 | 0,97716 | −0,00335 |
| Bundesliga | 306 | 0,97409 | 0,98087 | +0,00678 |
| Serie A | 380 | 0,99282 | 0,99738 | +0,00456 |
| Ligue 1 | 305 | 0,99975 | 1,00461 | +0,00486 |

La Liga'da maç sonucu kaybı azalırken tam skor kaybı 2,78625'ten 2,78704'e,
2,5 üst Brier ölçüsü 0,24513'ten 0,24675'e, karşılıklı gol Brier ölçüsü
0,24630'dan 0,24809'a yükseldi. Hiçbir lig tüm kabul koşullarını sağlamadı.
Yeni model ana tahminlere uygulanmadı.

Kabul koşulları: mevcut modelden daha iyi doğrulama maç sonucu kaybı, testte
hem maç sonucu hem tam skor kaybında azalma ve 2,5 üst/KG Brier ölçülerinde
kötüleşme olmaması. Uygunluk otomatik etkinleştirme anlamına gelmez.

## Değerlendirme düzeltmesi

`train_goal_model.summarize` içindeki `score_log_loss`, artık kullanıcıya
gösterilen normalize edilmiş ve maç sonucu kalibrasyonu uygulanmış skor
dağılımının gerçekleşen skora verdiği olasılıktan hesaplanır. Önceden ham
bağımsız Poisson olasılığı kullanılıyordu; sıcaklık 1 dışında olduğunda iki
ölçüm farklılaşabiliyordu. Deney, mevcut modelin tam skor ölçüsünü de
aynı dağılımdan yeniden hesaplar. Eski üretim model dosyaları değiştirilmedi.

## Yeniden üretim ve sınırlar

```powershell
python scripts/train_strength_model.py --league all
python -m unittest discover -s tests
```

Tek lig için `--league "Süper Lig"` kullanılabilir. Model durumları, ölçüler
ve maç bazlı geçmiş tahminler `data/model/strength/` altında yazılır. Her
rapor veri, temel model, temel geçmiş tahmin dosyası ve eğitim kodunun SHA-256
değerlerini içerir. Bütün testler geçti: 37 test; bu çalışma 8 test ekledi.

Bu, daha önce araştırılmış bir test sezonunda geriye dönük bir karşılaştırmadır.
2025/26 artık yeni bir model için tamamen görülmemiş kanıt sayılamaz. Bir
sonraki adayın parametreleri sabitlenip sonraki maçlar başlamadan tahminleri
kaydedilmeli; başarısı yeni bir zaman aralığında izlenmelidir. Güncel xG,
kadrolar ve piyasa oranları bu deneyin özellikleri arasında değildir.
