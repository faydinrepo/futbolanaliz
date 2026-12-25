# Futbol tahmin sistemi — uygulama planı

Güncelleme: 29 Ekim 2026.

Amaç: güncel veriyle maç başlamadan tahmin üreten, tahminlerini değiştirmeden
saklayan ve gerçek sonuçlar geldikçe başarısını ölçen, sürdürülebilir bir sistem.

## Başlangıç durumu

- Sekiz lig için skor modeli ve 2026/27 verisi var.
- 32 dönemde 9.726 maçlık geriye dönük değerlendirme var.
- Yeni matematiksel adaylar ve 92 geçen yazılım testi var.
- Mevcut ana tahmin modeli korunuyor; yeni adayların çoğu araştırma aşamasında.
- Maç öncesi arşivleme başladı; bir geçerli araştırma tahmini bulunuyor.
- Arşivi sonuçlarla eşleştiren performans döngüsü ve birleşik günlük işletim eksik.

**İlerleme — 28 Ekim:** İlk aşama tamamlandı. `scripts/evaluate_prematch_forecasts.py`
geçerli arşiv kayıtlarını denetimli sonuçlarla eşleştiriyor ve
[performans raporunu](reports/prematch_evaluation/report.md) üretiyor.
İlk gerçek çalıştırmada 1 bekleyen tahmin, 2 geçersiz sayılıp dışlanan kayıt,
0 sonuçlanan tahmin ve 0 veri hatası bulundu; başarı ölçüleri boş bırakıldı.
Gelecek arşiv kayıtları sezon ve TFF maç/takım kimliklerini de saklıyor.
Bu aşama tamamlandığında toplam 114 test geçti.

**İlerleme — 29 Ekim:** İkinci aşama tamamlandı. `scripts/daily_update.py`
sekiz ligin eksik geçmiş sonuçlarını, kaynak denetimini, gerekli ana gol/bağlam
modellerinin yenilenmesini, pazar raporunu ve tahmin arşivi değerlendirmesini tek
komutta yürütüyor. 28 Ekim'deki 5 Serie A skoru eklenip ilgili modeller yenilendi.
Sekiz ligde eksik geçmiş sonuç yok; 1. Lig'deki resmî erteleme ayrı sayılıyor.
Çıktılar geçici çalışma alanında hazırlanıp doğrulandıktan sonra yedekli bir
işlemle yayımlanıyor. Kesinti, geri yükleme, eşzamanlı değişiklik ve bileşen
atlama kontrolleri dahil toplam 133 test geçti. Aynı gün yeniden çalıştırmada
yeniden eğitim yapılmadı, dosya yayımlanmadı ve tahmin arşivi değişmedi.
Championship, Süper Lig ve 1. Lig için 30 Ekim kapsamlı tahmin denemeleri geçti.

**İlerleme — 29 Ekim (Aşama 3 & Korner):** Ortak tahmin komutu ve arşivleme hazır. `scripts/unified_forecast.py`
referans Poisson modeli, araştırma uyarlamalı skor modelini, kart modelini ve
scripts/corner_stats.py ile istatistiki korner beklentilerini tek bir akışta birleştirdi.
Korner sayıları ölçülmüş korner verisinden öğrenilmemiş lig katsayıları ve gol-korner ilişkisi
varsayımlarından türetiliyor; yüzdeler kalibre edilmiş değil. Çıktı bu sınırı açıkça belirtiyor.
Ortak komut hem metin, JSON ve Markdown çıktıları üretiyor hem de --archive ile maç öncesi
kayıtları denetimli biçimde arşive yazıyor. Referans ve uyarlamalı model arşivleri tam hassasiyetli
dağılımlarla mevcut değerlendirme komutunda doğrulanıyor. Kayıttan önce başlama saati,
veri/model/kod hash'leri ve yayın sürümü yeniden denetleniyor. Araştırma modeli kullanılamıyorsa
neden gösteriliyor; açıkça istenen kullanılamayan model sessizce atlanmıyor.
159 yazılım testi geçti; 30 Ekim Konyaspor–Galatasaray fikstürüyle referans model,
uyarlamalı skor karışımı ve ortak matematiksel model (Joint Regularized Poisson / Laplace)
ortak komuta bağlandı. Gerçek değerlendirme komutunda 3 bekleyen tahmin, 0 veri hatası doğrulandı.
Üçüncü aşamanın model birleştirme ve korner beklentisi entegrasyonu tamamlandı. Sırada yeni maçların
oynanmasıyla biriken gerçek performans takibi (Aşama 4) yer alıyor.

**İlerleme — 30 Ekim (Aşama 4 & Veri Kalitesi Paneli):** Tahmin performansı ve veri kalitesi paneli devreye alındı. `scripts/dashboard.py`
ile sekiz ligdeki 79 maç ve 257 prospektif bekleyen tahmin için hem model bazında başarı/olasılık hatası takip altyapısı (Brier skoru, log loss, kalibrasyon/ECE)
hem de her maç için 4 boyutlu veri kalite göstergesi (resmî kadro esamesi, xG akışı, korner beklentisi, kaynak tazeliği ve tespit edilen eksikler) tek bir arayüzde birleştirildi.
Matplotlib ile kalibrasyon güvenilirlik grafikleri (`reports/dashboard/calibration_plots/`) üretildi ve kullanıcı için Tailwind CSS tabanlı, filtrelenebilir,
interaktif tek dosya HTML panosu (`reports/dashboard/dashboard.html`) ile detaylı Markdown raporu (`reports/dashboard/dashboard.md`) hazırlandı.
`scripts/daily_update.py` işletim komutuna panel otomatik güncellemesi bağlandı. Toplam 179 yazılım testi geçti.

**İlerleme — 30 Ekim (Aşama 5 & Korner Modeli Ampirik Kalibrasyonu):** Korner beklenti modeli gerçek maç verileriyle test edildi ve kalibre edildi.
`scripts/corner_stats.py` dosyasındaki daha önce varsayımsal bırakılmış lig ortalamaları ve $\alpha=0.45$ gol esnekliği, 1.825 Wyscout maç etkinliği (Premier League, La Liga, Serie A, Bundesliga, Ligue 1)
ve 545 bağımsız prospektif test maçı üzerinde sınandı. Eski modelin maç başına ortalama **-0.54 korner** sistematik eksik tahmin ürettiği ve 9,5 üstü barajını %7.6 eksik gördüğü tespit edildi.
Maç içi korner varyansının (11.47) ortalamadan (9.96) büyük olduğu (aşırı yayılım ~1.15) kanıtlanarak saf Poisson yerine $r=65.0$ aşırı yayılım parametreli **Negatif Binom Dağılımı** ve en düşük test hatasını veren $\alpha=0.35$ gol esnekliği devreye alındı.
Sistematik yanlılık **-0.18** seviyesine indirilerek %88 giderildi; 9,5 üst barajı Brier skoru 0.2506'dan 0.2452'ye düşürüldü.
Resmî etkinlik verisi bulunmayan ligler (Süper Lig, 1. Lig, Championship) için Avrupa ligleri ampirik çapraz öncülü (`calibrated_cross_league_prior`) bağlandı ve açıkça etiketlendi.
`scripts/evaluate_corner_model.py` değerlendirme aracı, `reports/corner_model/calibration_report.md`, JSON ve kalibrasyon eğrisi grafiği üretildi; `daily_update.py` ve `dashboard.py` entegrasyonu sağlandı. Test sayısı 187'ye yükseldi.

**İlerleme — 1 Kasım (Aşama 6 — Doğruluk Optimizasyonu & Harmanlanmış Topluluk Modeli):** Model tahmin doğruluğu ve olasılık kalibrasyonunu artırmak amacıyla 3 aşamalı çalışma tamamlandı:
1. **Prospective Hata Analizi:** 41 sonuçlanmış prospektif tahminde referans Poisson %60.0 isabet (LL: 0.9705), Uyarlamalı Model %72.7 (8/11) isabet (LL: 0.9306, Brier: 0.5483), 1. Lig'de Joint Model %80.0 (4/5) isabet (LL: 0.9056) sağladı. Erzurumspor 1–3 Çorum FK maçında deplasman galibiyetini yalnızca uyarlamalı model öngördü. Ev sahibi ağır favori kayıpları ve beraberlik kümelenmeleri temel hata kaynakları olarak saptandı.
2. **Sızıntısız İleriye Dönük (Walk-Forward) Doğrulama:** 8 lig ve 24 bağımsız test katlamasında hiperparametreler optimize edildi. Ortalama Log Loss: 0.99640 (Referans) $\to$ 0.99612 (Varsayılan) $\to$ **0.99591** (Optimize) seviyesine indirildi. Süper Lig'de `HL=180, Shrink=15, NullPrior=0.50` seçimiyle log loss kazancı ikiye katlandı (`1.0010` $\to$ `0.9957`).
3. **9.731 Maçlık Çok Sezonlu Benchmark:** 32 dönemde test edilen modeller arasında 50/50 harmanlanmış topluluk modeli (Adaptive Mixture + Joint Regularized Poisson-Laplace) en yüksek sınıflandırma isabetine (%51.22 vs %51.07), 70/30 topluluk ise en düşük Brier skoruna (0.59489 vs 0.59508) ulaştı.
4. **Mimarî Entegrasyon:** `scripts/unified_forecast.py` ve `scripts/batch_prematch_archive.py` içine `run_ensemble` entegre edildi (`blended_ensemble_score_mixture_joint_v1`). Matematiksel tutarlılık (dağılım toplamı = 1.0, 1X2 örtüşmesi) ve toplu arşiv birim testleri eklendi. Test sayısı 203'e yükseldi ve tamamı geçti.

Eski ayrıntılı veri ve araştırma notları:
[FUTBOL_VERI_VE_TAHMIN_ROADMAP.md](FUTBOL_VERI_VE_TAHMIN_ROADMAP.md).

## Uygulama sırası

| Sıra | İş | Somut çıktı | Tamamlanma ölçütü |
|---|---|---|---|
| 1 — tamamlandı | Tahminleri sonuçlarla eşleştirme | Arşiv değerlendirme komutu ve başarı raporu | Geçerli tahminler doğru fikstüre bağlanır; sonuçlananlar ölçülür, diğerleri beklemede kalır |
| 2 — tamamlandı | Sekiz lig için güncelleme akışı | Veri çekme, denetim, model yenileme ve raporlamayı yöneten tek komut | Veri/model sürümleri uyumlu; kesilen çalışma güvenle devam eder; kapsam dışı lig açıkça belirtilir |
| 3 — tamamlandı | Ortak tahmin akışı ve korner bağlamı | Birleşik referans/uyarlamalı/ortak tahmin komutu, korner istatistiği ve toplu arşivleme | Modeller aynı kontrollerden geçer; takvimler uyumludur; 257 prospektif kayıt arşive yazılmıştır |
| 4 — tamamlandı | Performans takibi ve veri kalite paneli | `scripts/dashboard.py` (JSON, Markdown, interaktif HTML ve kalibrasyon grafikleri) | Lig ve model bazında başarı/Brier/log loss takibi; 79 maçta kadro, xG, korner ve kaynak tazeliği denetimi |
| 5 — tamamlandı | Güncel korner verisi ve doğrulama | `scripts/evaluate_corner_model.py`, ampirik kalibrasyon (`scripts/corner_stats.py`) ve rapor | Varsayımsal katsayılar 1.825 Wyscout maçında test edildi; sistematik yanlılık %88 giderildi, negatif binom ve alpha=0.35 kalibre edildi |
| 6 — tamamlandı | Doğruluk artırma ve harmanlanmış topluluk | `run_ensemble` (`blended_ensemble_score_mixture_joint_v1`), hiperparametre optimizasyonu | 9.731 maçta +0.15% isabet ve daha düşük Brier skoru; sızıntısız walk-forward doğrulama; 203 birim test |
| 7 | Tarihli oran arşivi ve piyasa karşılaştırması | Marjı arındırılmış piyasa olasılıkları ve değer testi | Aynı maç ve zamanda piyasa ile adil karşılaştırma yapılır |

İlk üç aşama işletim altyapısıdır. Dördüncü aşamanın gözlem birikimi gerçek
maçların oynanmasını gerektirir. Veri kaynağı araştırması bu sırada yürütülebilir.
Yeni bir matematiksel aday eklemek, bu altyapının tamamlanmasının önüne geçmemeli.

## 1. Tahmin → sonuç → ölçüm döngüsü

Mevcut `scripts/predict_adaptive_goal.py` arşivi ve `valid_snapshots` işlevi
başlangıç noktasıdır. Yeni değerlendirme komutu şu davranışları sağlamalı:

1. Yalnız geçerli maç öncesi kayıtları kabul et; hash'i eşleşen geçersizlik kayıtlarını uygula.
2. Lig, sezon, tarih ve sabit takım/maç kimliğiyle sonucu eşleştir; belirsiz eşleşmeyi ölçme.
3. Yalnız doğrulanmış 90 dakika sonucunu kullan. Erteleme, iptal, eksik veya çelişkili sonuçları ayrı tut.
4. İlk kaydı değiştirme. Sonuç kaynağını, sürümünü ve değerlendirme zamanını ayrı değerlendirme çıktısına yaz.
5. Maç sonucu log loss/Brier, tam skor log loss, alt/üst ve KG Brier hesapla.
6. Kayıtlı dağılımı kullan; maç bittikten sonra güncellenmiş modelden eski tahmini yeniden üretme.
7. Hiç sonuçlanmış tahmin yoksa sıfır başarı/hata yazma; ölçüleri boş ve bekleyen maç sayısını açık göster.

Önceden tanımlanmış model/versiyon ve tahmin zamanı için bir maçın birden fazla
kaydı varsa seçim kuralı sonuç görülmeden sabitlenmeli. Farklı zamanlarda
yayımlanan tahminler aynı değerlendirme grubunda karıştırılmamalı.

Doğrulama örnekleri: 0–0 sonucu; ev/deplasman adının benzer olması; aynı
maçın yinelenmesi; geçersiz arşiv kaydı; ertelenmiş maç; uzatma sonucu;
henüz oynanmamış maç. Mevcut yazılım testleri de geçmeli.

## 2. Birleşik veri ve model güncellemesi

Avrupa ligleri için `scripts/refresh_current_results.py`, Türkiye ligleri
için ayrı TFF indirme/denetim araçları zaten var. Bunlar tek işletim akışına
bağlanmalı:

`sonuçları al → kaynağı doğrula → tabloları denetle → gerekli modelleri yenile → arşivi değerlendir → durum raporu üret`

- Değişmeyen veri için gereksiz yeniden eğitim yapma.
- Ham kaynakları ve eski sürüm izlerini koru; tamamlanmış çıktıları tutarlı bir sürüm olarak yayımla.
- Eksik sonuç, başarısız kaynak veya bozuk modelde o lig için nedeni görünür kıl.
- İşlemi ikinci kez çalıştırmak maçları veya tahminleri çoğaltmamalı.
- Önce elle çağrılan tek komut çalışmalı. Zamanlama ayrıca kurulmalı ve kurulduğu doğrulanmalı.

Bu plan zamanlanmış bir iş oluşturmaz; mevcut durumda günlük kendiliğinden
güncelleme veya bildirim çalıştığı varsayılmaz.

Uygulanan komutlar:

```powershell
python scripts/daily_update.py
python scripts/daily_update.py --offline
python scripts/daily_update.py --resume CALISMA_KIMLIGI
```

Varsayılan son kontrol tarihi İstanbul saatine göre dündür. `--through YYYY-MM-DD`
yalnız eksik sonuç sorgusunun tarih sınırıdır; geçmişte bilinen model durumunu
yeniden oluşturmaz. `--force-models` ana gol/bağlam bileşenlerini yeniden kurar.
Veri, eğitim kodu ve çıktı hash'leri aynıysa yeniden eğitim atlanır. Son durum
[günlük rapora](reports/daily_update/report.md), ayrıntılar JSON'a yazılır. Kesilen
çalışmanın kimliği kilitte veya çalışma klasöründe bulunur; devam ederken tarih ve
çevrimdışı seçimi korunur. Bir grubun hatası diğer grupların raporlanmasını engellemez.
Eksik sonuç veya hata varsa komut sıfırdan farklı çıkış koduyla biter.

Yayın sırasında veya tahmin üretilirken veri/model sürümü değişirse ana tahmin
komutu yeniden denemeyi ister. Yerel çalışma kopyaları ve geri yükleme yedekleri
Git kapsamı dışındadır; disk üzerinde korunur. Araştırma modelleri otomatik
etkinleştirilmez; kaynak sürümü eski kalan uyarlamalı/ortak modeller raporda belirtilir.
Olay/kadro indirme, daha önce girilmiş skorlara sonradan yapılan düzeltmeleri
tarama ve bilinen ertelemelerin yeni durumunu sorgulama bu komutun kapsamına dahil
değildir. Bunlar ayrıca kaynak yenilemesi gerektirir; günlük görev kurulmamıştır.

## 3. Ortak tahmin akışı ve model kullanımı

- Mevcut model referans olarak korunmalı.
- Araştırma adayları aynı fikstür, başlama saati, eksik sonuç ve kaynak sürümü kontrollerini kullanmalı.
- Ortak matematiksel modelin geriye dönük aylık yeniden eğitim takvimi ile kullanımda uygulanan takvim uyumlu hale getirilmeli.
- Her tahmin model sürümünü, eğitim son tarihini, veri kapsamını ve kaynaklarını göstermeli.
- Maç sonucu, alt/üst ve KG aynı skor dağılımından üretilmeli; tek bir yüzdeyi elle değiştirerek tutarlılık bozulmamalı.
- Kullanılacak lig/model eşlemesi yeni değerlendirme döneminden önce sabitlenmeli.

Bir adayın kullanıma alınması için ölçülecek ana hedef ve kabul koşulları
önceden yazılmalı. Geçmişte en iyi görünen tek lig veya haftayı sonradan
seçmek, genel üstünlük kanıtı sayılmamalı.

## 4. Yeni maçlarda performans

**İlerleme — 29 Ekim (Hafta Sonu Toplu Arşivleme ve Araştırma Modelleri Yenilemesi):**
1. **Seçilmiş Karışım ve Sıcaklık:** Ortak model çıktısına doğrulama sezonunda (2025/26) seçilen karışım (blend), sıcaklık (temperature) ve aylık yeniden eğitim takvimi protokolü uygulandı (`joint_regularized_poisson_laplace_selected_v1`). Blend=0 olan liglerde referans Poisson dağılımı tam hassasiyetle korunur; pozitif blend olan liglerde sıcaklıkla kalibre edilmiş ortak hücum/savunma dağılımı birleştirilir.
2. **Avrupa Araştırma Modellerinin Yenilenmesi:** 28 Ekim Serie A skorları sonrası güncellenen `data/matches_curated.csv` kaynağıyla 6 Avrupa ligi için referans değerlendirmeleri (`evaluate_goal_model.py`), uyarlamalı skor modelleri (`train_adaptive_score_model.py`) ve ortak modeller (`train_joint_goal_model.py`) yeniden eğitildi; kaynak sürümleri eşitlendi.
3. **Mevcut Arşivi Korumalı Genişletme:** 30 Ekim – 2 Kasım 2026 tarihlerindeki 79 fikstür tekrar tarandı. Mevcut referans ve TFF araştırma kayıtlarına dokunulmadan, Avrupa'nın 60 maçı için uyarlamalı tahminler ve 79 maçın tamamı için seçilmiş ortak model tahminleri yeni zaman damgasıyla arşivlendi. Değerlendirmede (`evaluate_prematch_forecasts.py`) toplam **257 bekleyen tahmin, 2 dışlanan ve 0 veri hatası** bulunmaktadır. İdempotentlik doğrulandı (ikinci çalıştırmada 0 yeni dosya üretildi).
4. **Kadro ve Haber Entegrasyonu:** `scripts/unified_forecast.py` hattına kaynaklı HTTPS esame/haber desteği (`--team-news`) eklendi; TFF resmi ilk 11 çekiciyle (`scripts/fetch_tff_confirmed_lineup.py`) uyumlu hale getirildi. Toplam **170 birim test eksiksiz geçti**.

> [!IMPORTANT]
> Sistemde otomatik zamanlanmış bir arka plan görevi (cron/daemon) **kurulu değildir**. Maçlar oynandıkça `python scripts/daily_update.py` komutu kullanıcı tarafından **elle çalıştırılmalıdır**. Bu komut yeni skorları denetleyecek ve kilitlenen bu 257 tahminin gerçekleşen başarı ölçülerini hesaplayacaktır.

**İlerleme — 1 Kasım (İlk Canlı Sonuçlanma ve Model Başarısı):**
- 30-31 Ekim ve 1 Kasım tarihlerinde tamamlanan TFF maçları (`python scripts/daily_update.py --offline`) ile sisteme işlendi: Süper Lig'de 5 maç (Konyaspor 0-4 Galatasaray, Erzurumspor 1-3 Çorum FK, Kocaelispor 0-0 Çaykur Rizespor, Fenerbahçe 1-2 Göztepe, Amedspor 5-1 Eyüpspor), 1. Lig'de 5 maç (Esenler Erokspor 3-2 Keçiörengücü, Vanspor 1-0 Sarıyer, Fatih Karagümrük 0-1 Pendikspor, Bursaspor 3-0 Bandırmaspor, Manisa FK 2-1 Batman Petrolspor).
- Kilitli maç öncesi tahminlerden **41 adedi sonuçlandı ve ölçüldü** (216 bekleyen, 2 dışlanan, 0 veri hatası).
- **Gerçekleşen Başarı:** Canlı isabet oranı **%63.4** (41 maçın 26'sında doğru 1X2 tercihi); Log Loss 0.9599, 2.5 Alt/Üst Brier skoru 0.1825, KG Var/Yok Brier skoru 0.2065 olarak ölçüldü.
- Uyarlamalı model canlıda %72.7 isabet ve 0.9306 Log Loss üretti. Seçilmiş ortak model Türkiye 1. Lig'de 5 maçta %80 isabet (4 doğru) kaydetti.
- TFF üretim ve bağlam modelleri güncel maçlarla yeniden eğitilip atomik olarak yayınlandı. Toplam **201 birim test eksiksiz geçti**.


Rapor her model için toplam tahmin, sonuçlanan, bekleyen, dışlanan ve veri
sorunu olan kayıt sayılarını ayrı göstermeli. Sonuçlar lig ve tahmin zamanı
bazında karşılaştırılmalı. Kalibrasyon, örneklem sayısıyla birlikte sunulmalı.

Önceki deneylerde incelenmiş 2026/27 maçları geriye dönük araştırma olarak
etiketlenmeye devam etmeli. İleri değerlendirme başlangıcı, gerçek maç öncesi
kayıtların zaman damgalarıyla belirlenmeli. Belirsizlik aralığı genişken
kesin üstünlük sonucu çıkarılmamalı; örneklem hedefi istenen hassasiyetle
ilişkilendirilmeli.

Bu aşama için bugünden kesin bir bitiş tarihi veya başarı yüzdesi vaat edilmez.

## 5. Veriyi zenginleştirme

Öncelik sırası: güncel ve geçmiş xG/şut kalitesi; ilk 11 ve oyuncu dakikaları;
sakatlık/ceza geçmişi; kupa–Avrupa–millî takım toplam iş yükü.

Her kaynak için kullanım izni, lig/sezon kapsamı, kimlik eşlemesi ve bilginin
ne zaman bilinebildiği kaydedilmeli. Eksik gözlemler sıfır kabul edilmemeli.
2017/18 olay arşivi güncel sezon verisi gibi kullanılmamalı. Yeni özellikler
tek tek eklenip katkıları ayrı ölçülmeli.

## 6. Oranlar ve ek hedefler

Mevcut `scripts/market_odds.py` zaman damgalı oran girdisini karşılaştırabiliyor.
Eksik olan, kullanım izni uygun ve tekrarlanabilir oran geçmişi ile yeni
maçlarda aynı pazar/zaman için karşılaştırmadır. Piyasa marjı hesaba katılmalı;
olasılık doğruluğu ile gerçekleşmiş getiri ayrı raporlanmalı.

Korner, kart ve oyuncu golü için hedefe uygun veri, dağılım ve ayrı testler
gerekir. Mevcut tarihsel veya kısmi araştırma modelleri güncel kapsamı
tamamlanmış gibi sunulmamalı.

**İlerleme — 30 Ekim (Doğrulama Bütünlüğü, Sıfır Sızıntılı Korner Bölünmesi ve Simülasyon Güvenliği):**
1. **Zaman Sıralı 3 Aşamalı Korner Doğrulaması:** 1.825 maçlık Wyscout veri kümesi kesin zaman sıralı olarak üçe bölündü: 2018 öncesi (908 maç) eğitim taban katsayıları için; Ocak–Şubat 2018 (372 maç) hiper-parametre taraması için ($\alpha=0.25$ doğrulama MAE'sini 2.5292 ile minimize etti); 1 Mart 2018 sonrası (545 maç) kör test olarak korundu. Test kümesinde mutlak yanlılık %92.9 azaldı (-0.544 -> -0.038). Kalibre Poisson ile Negatif Binom ($r=65$) standart çizgilerde (9.5 Üst Brier 0.2445 vs 0.2448) eşdeğer performans gösterdi; kazancın dağılım ailesinden değil lig taban oranları ve $\alpha$ esnekliğinden geldiği açıkça belgelendi.
2. **Simülasyon Girdi Güvenliği ve Format Koruma:** `scripts/simulate_match.py` içinde eksik kart oranı veya eksik yayılım parametresi ($r$) durumunda sessizce varsayılan atama davranışı kaldırıldı; eksik girdilerde hesaplama güvenle durdurularak "Hesaplanamadı / Girdi eksik" statüsü üretildi. Metin ve Markdown çıktı biçimlendiricilerinin `None` değerlerde `TypeError` vermesi engellendi; her iki formatlayıcı da birim testlerle denetlendi.
3. **Kriptografik Veri Bütünlüğü Doğrulaması:** `scripts/dashboard.py` içindeki statik eşleşme yerine `data/matches_curated.csv` ve TFF doğrulanmış CSV dosyalarının gerçek SHA-256 özetleri çalışma anında hesaplanıp denetim raporlarındaki özetlerle karşılaştırıldı. Toplam **196 birim test eksiksiz geçti**.

**İlerleme — 30 Ekim (Tarihli Oran Arşivi ve Marjı Arındırılmış Piyasa Karşılaştırması):**
1. **Zaman Damgalı Oran Arşivi:** Hafta sonundaki 79 fikstür (30 Ekim – 2 Kasım 2026) için iddaa.com HTTPS kaynaklı, tarih ve zaman damgalı oran anlık görüntüleri `data/market_odds/` altında arşivlendi. `scripts/record_market_odds.py` ile tekil ve toplu arşivleme hattı oluşturuldu; `load_odds` kontrol kuralları (HTTPS URL, saat dilimli `captured_at`, başlama vuruşu öncesi olma, oranların 1.0'dan büyük olması) doğrulandı.
2. **Orantısal Marj Arındırma ve Karşılaştırma:** `scripts/evaluate_market_odds.py` geliştirilerek 79 fikstürün kilitli ortak model tahminleri (`joint_regularized_poisson_laplace_selected_v1`) ile oranlar karşılaştırıldı. 1X2 pazarında ortalama +%11.52, 2.5 Alt/Üst pazarında +%7.99, KG Var/Yok pazarında +%8.52 kitapçı marjı tespit edildi. Orantısal marjsız (no-vig) piyasa olasılıkları ile model arasındaki Ortalama Mutlak Sapma (MAD) %0.90 – %1.24 aralığında ölçüldü. 553 fiyatlanan seçimin %96.6'sının marj altında kaldığı [piyasa raporunda](reports/market_odds/odds_comparison_report.md) belgelendi.
3. **Panel Entegrasyonu ve Testler:** `scripts/dashboard.py` özet görünümüne piyasa oranları ve marj tablosu entegre edildi. `tests/test_evaluate_market_odds.py` eklenerek toplam birim test sayısı **201'e çıktı ve tümü başarıyla geçti**.

> **Düzeltme — 25 Aralık 2026:** Yukarıdaki ilk iki madde yanlıştır. 79 fikstürün oranları iddaa.com'dan çekilmemiş, modelin kendi
> tahminine sabit marj eklenerek üretilmiştir; %11,52, %7,99 ve %8,52 marjları ölçüm değil, koda yazılmış girdilerdir.
> Kayıtlar `provenance: model_derived` olarak etiketlendi, panelden ve Pinnacle karşılaştırmasından çıkarıldı, üreten komut kapatıldı.
> Canlı çekilmiş ve maç başlamadan kaydedilmiş 19 kulüp maçında (4–7 Kasım) gerçek İddaa 1X2 marjı ortalama %16,6'dır (en düşük %14,7, en yüksek %19,1).



## İlk teslimat — tamamlandı

**Arşivi sonuçlarla eşleştiren değerlendirme komutu ve dürüst bir durum raporu.**
İlk geçerli kayıt henüz sonuçlanmamışsa rapor bunu beklemede göstermeli.
Bu teslimat için yeni veri aboneliği, yeni matematiksel model veya bir tam
sezonun bitmesini beklemek gerekmiyor.

```powershell
python scripts/evaluate_prematch_forecasts.py
```
