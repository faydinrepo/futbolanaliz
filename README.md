# Futbol veri havuzu ve olasılık modeli

Bu depo ücretsiz kaynaklardan oluşturulmuş bir **araştırma sürümüdür**. Kapsam ve somut eksikler [ayrıntılı raporda](FUTBOL_VERI_VE_TAHMIN_ROADMAP.md) yer alır.

**29 Ekim ortak tahmin akışı:** `scripts/unified_forecast.py`, referans ve uyarlamalı araştırma tahminlerini kart ve sezgisel korner bağlamıyla birleştirir. Metin, JSON ve Markdown desteklenir. `--archive` tam hassasiyetli skor dağılımını, kaynak/model hash'lerini ve varsa doğrulanmış başlama saatini değerlendirme komutuyla uyumlu biçimde saklar; saat yoksa yalnız ileriki tarihli fikstür kabul edilir. Varsayılan arşiv modeli, uygunsa uyarlamalı model; aksi halde referanstır. Açıkça istenen araştırma modeli kullanılamıyorsa komut hata verir. Korner katsayıları ölçülmüş güncel korner verisinden öğrenilmemiş varsayımlardır; yüzdeleri kalibre edilmemiştir. Ortak matematiksel modelin kullanım takvimiyle entegrasyonu sürüyor. **159 test geçti; iki modelin gerçek fikstürle geçici arşiv/değerlendirme denemesi hatasız tamamlandı.**

```powershell
python scripts/unified_forecast.py --league "Süper Lig" --home "TÜMOSAN KONYASPOR" --away "GALATASARAY A.Ş." --date 2026-10-30 --format markdown
python scripts/unified_forecast.py --league "Süper Lig" --home "TÜMOSAN KONYASPOR" --away "GALATASARAY A.Ş." --date 2026-10-30 --model baseline --archive --format json
```

**Hafta sonu arşivi:** 30 Ekim–2 Kasım için 79 maçın tamamında referans tahmini, 19'ar maçta uyarlamalı ve ham ortak model tahmini kayıtlı. Farklı tahmin zamanı grubundaki önceki kayıtla değerlendirmede **118 bekleyen tahmin, sıfır veri hatası** var. Ortak model çıktısında seçilmiş karışım/sıcaklık ve aylık eğitim protokolü uygulanmadığı açıkça gösterilir. `python scripts/batch_prematch_archive.py --dry-run` dosya yazmadan eksik kayıtları planlar; normal çalışma atlanan araştırma modellerinin nedenlerini [toplu raporda](reports/prematch_evaluation/batch_archive_report.md) gösterir. Tekrar çalıştırma geçerli maç/model kayıtlarını çoğaltmaz. Sonuçlardan sonra `python scripts/daily_update.py` elle çalıştırılır; otomatik görev kurulmadı. **167 test geçti.**

**29 Ekim kaynak genişlemesi:** [17 eksik UEFA skoru tamamlandı, bir çelişki kaynak karşılaştırmasıyla çözüldü](reports/2026-10-29-source-expansion.md). UEFA lig aşaması tablosunda 144 sonuç var. StatsBomb xG/şut/korner olay havuzuna 147 yeni maç eklendi; toplam 181 maç. Güncel API örneği 13 maça ve 6 xG kaydına genişledi; güncel lig korner kapsamı hâlâ eksik. **141 test geçti.**

<a href="https://sportscore.com/" rel="dofollow" title="Sports data by SportScore">Powered by SportScore</a>

**29 Ekim güncel istatistik pilotu:** [Beş Serie A maçından 25 alan](reports/2026-10-29-free-event-pilot.md) eklendi; iki maçta sağlayıcı xG değeri, beş maçta şut alanları var. Ücretsiz API beş alanla sınırlı ve korner dönmedi. Kaynak hash, zaman ve kimlikleri kayıtlı; kısmi veri ana modelde etkinleştirilmedi.

**29 Ekim güncellemesi:** [Veri ve işletim raporu](reports/2026-10-29-update.md): beş Serie A sonucu eklendi; ana tabloda 13.830 skorlu maç var. TFF güncel olay/ilk 11 kapsamı Süper Lig 81/81, 1. Lig 119/119 oldu. Sekiz lig güncellemesinin tekrarında yeniden eğitim ve veri/model yayını sıfır; iki Türkiye liginde kapsamlı tahmin çalıştı, kart detay boşluğu sıfır. **115 test geçti.** Güncel UEFA ve kapsamlı xG/korner eksikleri sürüyor.

Kalan işler için [uygulama planı](UYGULAMA_PLANI.md) hazır. Arşiv değerlendirmesi, sekiz lig için birleşik güncelleme ve referans/uyarlamalı tahmin komutu hazır; ortak matematiksel modelin kullanım takvimiyle entegrasyonu bekliyor. Güncel xG/kadro verisi ve piyasa karşılaştırması sonraki aşamalardır. Her aşamanın çıktısı ve tamamlanma ölçütü planda belirtilmiştir.

**29 Ekim birleşik güncelleme:** `python scripts/daily_update.py` sekiz ligin eksik geçmiş sonuçlarını alır, kaynakları ve veri/model uyumunu denetler, değişen bileşenleri yeniler, pazar ve [günlük durum raporunu](reports/daily_update/report.md) üretir, tahmin arşivini değerlendirir. 28 Ekim'in **5 yeni Serie A sonucu** eklendi. Sekiz ligde eksik geçmiş skor yok; 1. Lig'de bir resmî erteleme ayrı tutuluyor. Yedekli yayın, kesintiden devam (`--resume`), çevrimdışı kullanım ve değişmeyen bileşenlerde eğitimi atlama eklendi; **133 test geçti**. Ana tahmin komutu yayınla çakışan veri/model okumasını reddeder. Olay/kadro indirme, mevcut skor düzeltmelerini ve erteleme değişikliklerini tarama, araştırma modellerini yenileme/etkinleştirme kapsam dışıdır. Zamanlanmış görev kurulmadı.

**28 Ekim ilk işletim aşaması tamamlandı:** `python scripts/evaluate_prematch_forecasts.py`, değiştirilmeyen maç öncesi arşivi denetimli 90 dakika sonuçlarıyla eşleştirip [performans raporu](reports/prematch_evaluation/report.md), JSON ve CSV üretir. İlk çalıştırma: **1 bekleyen, 2 dışlanan, 0 sonuçlanan tahmin; 0 veri hatası**. Sonuç yokken ölçüler sıfır yazılmaz. En erken geçerli kayıt önceden belirlenen model/fikstür/tahmin zamanı grubunda seçilir; maç sonrası geçersizlik kayıtları geçmiş başarıyı değiştiremez. Yeni tahmin kayıtlarına sezon ve TFF maç/takım kimlikleri eklendi. **114 test geçti.**

**28 Ekim ortak matematiksel model:** [Ortak hücum/savunma modeli](reports/2026-10-28-joint-goal-model.md) gol ortalamalarını düzenlileştirilmiş Poisson olabilirliğiyle birlikte öğrenir ve Laplace/Gauss–Hermite yaklaşımıyla parametre belirsizliğini skor dağılımına katabilir. Sekiz ligde 32 dönem ve 9.726 maç, yalnız önceki sezonlarda seçilen 217 adayla değerlendirildi. La Liga'nın son üç test döneminde iki ana kayıp azaldı; Serie A 2026/27'de maç sonucu kaybı **0,90113 → 0,89416** oldu. Süper Lig güncel döneminde doğrulama mevcut modeli seçti; bütün liglerde üstünlük veya kusursuza yakın tahmin başarısı gösterilmedi. Varsayılan model değiştirilmedi. Yeni araştırma ve testleri için NumPy/SciPy; grafikler için Matplotlib gerekir (`requirements-joint-model.txt`). **92 test geçti.**

**28 Ekim güncellenen birleşim:** [Günlük güncellenen skor birleşimi](reports/2026-10-28-adaptive-score.md) sıfır düzeltme dahil yedi dağılımı, yalnız önceki günlerin sonuçlarıyla ağırlıklandırır. Sekiz ligde 32 dönem ve 9.726 maç karşılaştırıldı. Süper Lig 2026/27'de sabit düzeltmenin **1,00281** kaybı **0,98293**'e indi; mevcut model **0,98268** ile hâlâ biraz daha iyi. Ana tahminlerde otomatik açılmadı. Maç başlamadan araştırma tahmini arşivleyen `scripts/predict_adaptive_goal.py` eklendi; 30 Ekim Konyaspor–Galatasaray için model/kod durumu ve zaman damgasıyla ilk geçerli kayıt alındı. **77 test geçti.**

**28 Ekim düşük skor modeli:** [Dixon–Coles düzeltmesi](reports/2026-10-28-low-score.md) sekiz ligde 32 dönem ve 9.726 test maçında karşılaştırıldı. Süper Lig 2025/26 maç sonucu kaybı **1,0010 → 0,9936**, tam skor kaybı **2,8388 → 2,8276** iyileşti. Ancak 2026/27'nin 81 maçında maç sonucu kaybı **0,9827 → 1,0028** kötüleşti; önceki sezonun katsayısı yeni sezonda fazla beraberlik olasılığı üretti. Katsayılar yalnız önceki doğrulama sezonunda seçildi. Dönemler arası tutarlı iyileşme gösterilemediği için ana modelde açılmadı. `python scripts/train_low_score_model.py --league all --as-of 2026-10-28 --plots` karşılaştırmayı yeniden üretir. **62 test geçti.**

**28 Ekim dönemsel değerlendirme:** [Hata ve kalibrasyon raporu](reports/model_evaluation/report.md), sekiz ligde **32 dönem ve 9.726 ayrı maçı** kapsıyor. 2026/27 sezonunun kayıtlı **741 tamamlanmış maçı**, Süper Lig'de **81 maç**, ayrı ara değerlendirme olarak eklendi. Her dönemin 72 parametre birleşimi yalnız önceki sezonlarda seçilir; 2026/27 için doğrulama sezonu 2025/26'dır. Güncel ve geçmiş sezonların kalibrasyon grafikleri ayrıdır. `--as-of 2026-10-28` tarih sınırı sonraki tarihli sonuçları dışarıda tutar; `--through-season 2025-26` yalnız geçmiş sezonları değerlendirir. Rapor maç türlerine göre hataları, örneklem sayılarını ve dört haftalık bloklardan yaklaşık güven aralıklarını içerir. Süper Lig 2025/26'da ortalama beraberlik olasılığı %23,1, gerçekleşen oran %29,1 bulundu. Bu değerlendirme geriye dönüktür; Avrupa ligleri için lig bazında yeniden seçim yöntemini ölçer. `python scripts/evaluate_goal_model.py --league all --plots` çıktıları yeniden üretir; grafikler için matplotlib gerekir. Yeni sonuçlar kaynaklara eklendikten sonra komut yeniden çalıştırılır; otomatik zamanlama kurulmadı. Ana tahmin katsayıları değiştirilmedi. **50 test geçti.**

**28 Ekim algoritma deneyi:** [Rakip gücü ve ev/deplasman modeli](reports/2026-10-28-strength-model.md) sekiz ligde, lig başına 216 parametre birleşimiyle karşılaştırıldı. Parametre araması yalnız 2024/25 verisini kullanır; aynı günün bütün tahmin ve rakip beklentileri sonuçlardan önce sabitlenir. Hiçbir lig maç sonucu, tam skor ve gol pazarları için birlikte kabul koşullarını sağlamadığından yeni model ana tahminlere uygulanmadı. Tam skor değerlendirmesi artık raporda gösterilen kalibre edilmiş dağılımdan hesaplanıyor. `python scripts/train_strength_model.py --league all` deneyi yeniden üretir; **37 test geçti**.

**28 Ekim ileri veri katmanı:** [Millî oyuncu yükü ve olay modelleri raporu](reports/2026-10-28-event-workload.md) eklendi. TFF’den 63 Türkiye A millî maçında 90 oyuncuya ait 1.488 dakika/kadro kaydı çıkarılıp TFF oyuncu kimlikleriyle kulüp raporlarına bağlandı. Wyscout CC BY 4.0 arşivinden beş büyük ligin 2017/18 sezonunda 1.826 maç ve 43.040 şut işlendi; bir olay/skor uyuşmazlığı ayrılarak 1.825 maç doğrulandı. Mesafe/açı xG, şut ve korner modelleri kuruldu. 545 maçlık ileri testte xG birleşimi tam skor kaybını 2,9149’dan 2,9013’e düşürdü; şut ve kornerde negatif binom Poisson’dan daha iyi çıktı. `python scripts/predict_event_research.py --match-id 2499990` geçmiş bir maç için xG temelli skor, şut ve korner dağılımını üretir. Millî yük Türkiye A ile, tam olay verisi 2017/18 ile sınırlı olduğu için güncel skor katsayılarına otomatik uygulanmaz. **27 test geçti.**

**28 Ekim güncellemesi:** 27 Ekim’deki üç Serie A sonucu [API kaydıyla](data/validation/thesportsdb/rolling_results.json) eklendi. Zenginleştirilmiş tablo **13.825 skorlu maç / 12.188 model uygun kayıt** içeriyor; altı ligde 27 Ekim ve öncesinde boş skor yok. Gol ve takvim modelleri yeni kaynak hash’iyle yeniden kuruldu. Türkiye Kupası mevcut sezonu **87 fikstür / 61 gösterilen sonuca** ulaştı. Aynı gün tahmini için [UTC başlama saati doğrulaması](scripts/fixture_kickoffs.py) eklendi; 28 Ekim Milan–Bologna kapsamlı raporu normal modda çalıştı.

**27 Ekim notu:** 25 Ekim veya öncesindeki 103 skorsuz lig fikstürünün tamamı kapandı: Championship 49, Serie A 30, Premier League 20, La Liga 4. [TheSportsDB API koşullarına](https://www.thesportsdb.com/docs_terms_of_use.php) uygun resmî uç noktadan 102 skor alındı; Athletic–Getafe skoru [La Liga'nın resmî maç sayfasından](https://www.laliga.com/es-IN/partido/temporada-2026-2027-laliga-ea-sports-athletic-club-getafe-cf-10) tamamlandı. 26 Ekim'de oynanan Sevilla–Osasuna ve PSG–Lyon maçları da [resmî sonuçlarla](data/validation/thesportsdb/official_results_2026-10-26.json) eklendi; 26 Ekim ve öncesinde altı ligde boş skor kalmadı. Ligue 1'in önceki 26 skoru da [izinli API anlık görüntüsünde](data/validation/thesportsdb/ligue1_2026-10-26.json) tek tek doğrulandı; eski Sky kaynak atfı modelden çıkarıldı. [Zenginleştirme raporu](data/validation/openligadb/enrichment_report.json) kaynak hash'lerini saklar. [TFF Türkiye Kupası](data/tff_cup/matches_2026-27.csv) mevcut sezonun açıklayıcı iş yüküne bağlandı; [StatsBomb olay pilotu](data/validation/statsbomb/bundesliga_2023-24_event_pilot.csv) xG, şut ve korner için kısmi kapsamı ölçüyor. Sayısal yorgunluk ve xG katsayıları kapalıdır.

**27 Ekim TFF güncellemesi:** [1. Lig 12. hafta](https://www.tff.org/Default.aspx?pageID=142&hafta=12) ve [Süper Lig 9. hafta](https://www.tff.org/Default.aspx?pageID=198&hafta=9) resmî sayfaları yeniden çekilip önceki HTML hash ile arşivlendi. 26 Ekim'deki dört sonuç eklendi: 1. Lig toplamı **1.868**, Süper Lig toplamı **1.831** skorlu maç. İki kalite raporu yeniden ayrıştırma ve kaynak SHA-256 denetiminden geçti; gol ve kapsamlı raporun kaynak sürümüne bağlı deneyleri yeniden üretildi. 27 Ekim ve öncesinde ertelenmiş Ümraniyespor–Boluspor maçı dışında skorsuz geçmiş TFF fikstürü yok; 30 Ekim için normal kapsamlı tahmin komutu iki ligde de çalıştı. Oyuncu, takvim ve karşılaşma etkileri ileri test kapısını geçmediğinden sayısal gol düzeltmesi kapalı kaldı.

TFF'nin 2021/22–2025/26 [kupa arşivinden](data/tff_cup/) 730 fikstür ve 729 gösterilen sonuç eklendi. [Çoklu müsabaka takvim deneyinde](data/model/tff_superlig_multi_comp_schedule.json) 2025/26 Süper Lig test kaybı 1,0010'dan 1,0086'ya kötüleşti; [1. Lig'de](data/model/tff_1lig_multi_comp_schedule.json) 0,9453 olarak değişmedi. [İki değişkenli negatif binom deneyinde](data/model/bivariate_negative_binomial_experiment.json) doğrulama Poisson sınırını seçti. Bu bulgular ve eksik millî takım oyuncu dakikaları nedeniyle sayısal yorgunluk/xG düzeltmesi açılmadı.

Kayıtlı football-data.org anahtarı sağlandığında `FOOTBALL_DATA_API_KEY` ortam değişkeniyle `python scripts/fetch_football_data_org.py` iki ligin kaynak anlık görüntülerini alır. Anahtar depoya yazılmaz. Takım, tarih, maç durumu ve skor eşlemesi tamamlanmadan bu sonuçlar modele eklenmez.

Anahtarsız TheSportsDB güncellemesi `python scripts/fetch_thesportsdb_scores.py` ile alınır. Ücretsiz API sınırına uyulur; işlem kesilirse aynı komut kayıtlı yerden devam eder. İlk veri oluşturma sırası: skorları çek, `python scripts/enrich_openligadb.py` ile tabloyu kur, ardından gol ve takvim modellerini yeniden üret. API görüntüsü takım, tarih, lig, sezon, `FT` durumu ve skor alanları doğrulanmadan tabloya alınmaz; görsel içerik kullanılmaz.

Sonraki maç günleri için `python scripts/refresh_current_results.py` yalnız dün veya daha eski skorsuz fikstürleri kontrol eder; kesinleşen skorları ekleyip gol ve takvim modellerini yeniden kurar. Geçici/ertelenmiş sonuçlar skorsuz kalır ve sonraki çalıştırmada tekrar sorgulanır. Komutun günlük çalıştırılması gerekir; otomatik zamanlama bu depoda kurulmamıştır.

Aynı gün Avrupa ligi tahmini öncesinde `python scripts/fixture_kickoffs.py --date 2026-10-28 --league "Serie A"` başlama saatlerini API’den doğrular. Tam takım/tarih/lig/sezon eşleşmesi, `NS` durumu, uyumlu UTC zaman damgası ve en fazla 24 saatlik kaynak aranır. Maç başladıysa tahmin kapısı kapanır; OpenFootball saatinin saat dilimi varsayılmaz.

## Durum (28 Ekim 2026)

- 15 müsabaka kategorisinde 15.820 fikstür var. CC0 ana tabloda 13.629, kaynakları ayrı kaydedilen zenginleştirilmiş tabloda 13.825 skorlu maç var. Ayrıca 2026/27 UEFA kulüp turnuvaları için ayrı 396 fikstür tutuluyor.
- Ana havuzdan ayrı olarak TFF'den 2021/22–2025/26 beş tam sezon ve 2026/27 fikstürüyle **2.130 Türkiye 1. Lig**, **2.056 Süper Lig** maçı alındı. Açık arşivde ayrıca 13 dosyadan **1.939 UEFA kulüp**, 4 dosyadan **243 milli takım** skoru var. 2026 Dünya Kupası için ayrı ODbL tablosunda 104 maçın gösterilen sonucu tutuluyor; 81 maçta 90 dakika skoru belirlenebildi.
- OpenFootball kökenli ana 47 dosya, UEFA/milli takım ek 17 dosya, StatsBomb kökenli 4 dosya, TFF haftalık sayfaları ve OpenLigaDB anlık görüntüleri içerik hash'iyle sabitlenmiş durumda.
- İlk bağımsız kaynak karşılaştırmaları: StatsBomb ile 181, OpenLigaDB ile Bundesliga/La Liga/Premier League'de 153 skor uyuştu. Üç ligde 62 eksik skor tamamlandı. Premier League'deki iki kaynak çelişkisi resmî lig sayfalarıyla çözüldü; çözümsüz çelişki yok. Diğer skorların bağımsız doğrulaması yok.
- İlk 5 lig ve Championship için 12.188 normal sezon skoru ilk modele uygun. Championship playoffları dışarıda.
- 2025/26 ileri yürüyen testinde 2.303 tahmin için 1-X-2 log loss 1,0123; basit lig oranı referansı 1,0750.
- İlk 5 lig ve Championship'e ek olarak Türkiye 1. Lig ve Süper Lig için ayrı test edilmiş skor modelleri var. UCL grup/lig aşaması için geçmiş sezon testi yapılmış araştırma modeli var; güncel UEFA skorları bağımsız doğrulanmadığı için canlı tahmine açılmadı. TFF maç detaylarında gol ve kart olayları bulunuyor; korner, şut, xG ve piyasa oranı verisi modelde yok.
- 2026/27 altı lig fikstürü eklendi. OpenLigaDB ile Bundesliga'da 27, La Liga'da 25 ve Premier League'de 10 eksik sonuç dolduruldu. Ligue 1'in 26 tamamlanmış skoru TheSportsDB API'sinde doğrulandı; Toulouse–Troyes ve PSG–Lyon tarihleri resmî lig duyurularıyla düzeltildi. 25 Ekim veya öncesindeki kalan **103** skor 27 Ekim'de TheSportsDB ve resmî La Liga sayfasıyla tamamlandı; kaynak ve maç kimliği her satırda kayıtlıdır. UEFA 2026/27 ayrı tablosunda 126 bağımsız doğrulanmamış, tek kaynaklı sonuç var; bir UEL maçındaki çelişkili çift skor karantinaya alındı. Tahmin komutu lig bazında tazelik ve boşluk denetimi yapar.
- [Türkiye 1. Lig tablosu](data/tff_1lig/matches_verified.csv) 2.130 fikstür ve 1.868 skor içeriyor; 28 saat bilgisi olmayan 2022/23 sonucu eğitim dışında. 14 Ekim'deki skorsuz Ümraniyespor–Boluspor maçının [resmî olarak ertelendiği](https://www.tff.org/Default.aspx?pageID=29&macId=318185) doğrulandı. 2025/26 ileri yürüyen 380 maçlık 1. Lig testinde 1-X-2 log loss **0,9453**, basit lig oranı **1,0700**.
- [Süper Lig tablosu](data/tff_superlig/matches_verified.csv) 2.056 fikstür ve 1.831 skor içeriyor. 29 saat bilgisi olmayan 2022/23 kaydı eğitim dışında. OpenFootball ile iki sezonda **437 skor uyuştu, sıfır skor çelişkisi** görüldü; 211 OpenFootball skoru boştu. 2025/26 ileri yürüyen 306 maçlık testte log loss **1,0010**, basit lig oranı **1,0877**. OpenFootball'un TFF'den bağımsız kökeni kanıtlanmadığından bu karşılaştırma bağımsız doğrulama sayılmaz.
- [2026 Dünya Kupası kalite raporunda](data/world_cup_2026/quality_report.json) iki OpenLigaDB kaynağı arasındaki iki skor çelişkisi ve [FIFA](https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/new-zealand-belgium-match-report-highlights) ile çözümü kayıtlıdır. 23 eleme maçının 90 dakika skoru açıkça belirlenemediği için sadece gösterilen sonuçları tutulur.
- 26 Ekim’deki dört TFF sonucu 27 Ekim’de eklendi; 30 Ekim için iki ligde normal kapsamlı tahmin doğrulandı. Resmî olarak ertelenen Ümraniyespor–Boluspor maçı geçmiş skor boşluğu olarak sayılmaz.

## Yeniden üretim

Temel veri ve tahmin komutları için Python 3.10+ yeterlidir; üçüncü taraf Python paketi gerekmez. Yeni ortak gol modeli ve ilgili testler NumPy/SciPy, araştırma grafikleri Matplotlib kullanır; doğrulanan ortam `requirements-joint-model.txt` dosyasındadır. Komutlar depo kökünde çalıştırılır:

```powershell
python scripts/build_pilot.py
python scripts/build_pilot.py --manifest data/backfill/manifest.json --raw-dir data/backfill/raw --output data/backfill/matches.csv
python scripts/build_pilot.py --manifest data/current/manifest.json --raw-dir data/current/raw --output data/current/matches.csv
python scripts/validate_sources.py
python scripts/build_warehouse.py
python scripts/fetch_thesportsdb_scores.py
python scripts/verify_ligue1_thesportsdb.py
python scripts/enrich_openligadb.py
python scripts/fetch_tff_cup.py --season all
python scripts/build_uefa_current.py
python scripts/train_goal_model.py
python scripts/test_bivariate_negative_binomial.py
python scripts/fetch_tff_1lig.py --season all
python scripts/audit_tff_1lig.py
python scripts/train_tff_1lig.py
python scripts/fetch_tff_1lig.py --competition superlig --season all
python scripts/audit_tff_superlig.py
python scripts/crosscheck_tff_superlig.py
python scripts/train_tff_superlig.py
python scripts/build_tff_events.py --competition superlig --season 2025-26
python scripts/build_tff_events.py --competition superlig --season 2026-27
python scripts/build_tff_events.py --competition 1lig --season 2025-26
python scripts/build_tff_events.py --competition 1lig --season 2026-27
python scripts/train_tff_cards.py --competition superlig
python scripts/train_tff_cards.py --competition 1lig
python scripts/train_match_context.py --competition superlig
python scripts/train_match_context.py --competition 1lig
python scripts/train_schedule_context.py --league "Süper Lig"
python scripts/train_schedule_context.py --league "Türkiye 1. Lig"
python scripts/train_multi_comp_schedule_context.py --league "Süper Lig"
python scripts/train_multi_comp_schedule_context.py --league "Türkiye 1. Lig"
python scripts/build_tff_lineups.py --competition superlig --season 2025-26
python scripts/build_tff_lineups.py --competition superlig --season 2026-27
python scripts/build_tff_lineups.py --competition 1lig --season 2025-26
python scripts/build_tff_lineups.py --competition 1lig --season 2026-27
python scripts/train_lineup_impact.py --competition superlig
python scripts/train_lineup_impact.py --competition 1lig
python scripts/train_player_context.py --competition superlig
python scripts/train_player_context.py --competition 1lig
python scripts/build_uefa_history.py
python scripts/train_uefa_ucl.py
python scripts/build_national_history.py
python scripts/build_world_cup_2026.py
```

İndirme komutları hariç denetim ve eğitim yerel ham kaynaklardan çevrimdışı çalışır. 26 Ekim Ligue 1 skor/tarih düzeltmesi `data/validation/ligue1_updates_2026-10-26.json` dosyasında kaynak URL'leriyle tutulur ve `enrich_openligadb.py` çalışınca yeniden uygulanır. Bu 26 skor, resmî TheSportsDB API anlık görüntüsüyle eşleştirilmiştir; API koşulları ve kaynak hash değerleri zenginleştirme raporundadır. TFF fikstür ve maç detayı araçları yaklaşık saniyede bir istekle indirir ve önbellekten devam eder. Değişen bir haftayı `--season 2026-27 --refresh-round 10` ile yenilerken eski HTML'i hash adıyla arşivler. Maç detayı araçları ham HTML'i `.gitignore` altındaki önbellekte, türetilmiş gol/kart etiketlerini kaynak hash'iyle ayrı TFF tablolarında tutar. UEFA ve milli takım geçmişi eksik ham dosyaları `--fetch-missing` ile çeker; GitHub kota rezervi varsayılan 10 istektir. Kaynak hash'i değişirse işlem hata verir. Çıktılar `data/` altında lisanslarına göre ayrı tutulur.

Eksik, manifestoda zaten sabitlenmiş bir OpenFootball dosyasını indirmek için `build_pilot.py` komutuna `--fetch-missing` eklenir. GitHub cevap başlıklarında kalan istek sayısı varsayılan 5'e düşünce kod yeni sorguyu durdurur, sıfırlanma zamanına kadar `time.sleep()` ile bekler ve kaldığı dosyadan devam eder. Eşik `--reserve-requests 10` gibi değiştirilebilir. Bu, Codex sohbetinin token kotasını veya otomatik görev devamını yönetmez; yalnızca GitHub API isteklerini yönetir.

Yeni sezon için URL, beklenen satır/skor sayısı ve Git blob SHA değeri açıkça manifestoya eklenmelidir. Güncel sezon eksikse kaynak dosyası tam sezonmuş gibi işaretlenmez; boş skorlar boş kalır. Başka kaynaktan doğrulama eklendiğinde takım adı/tarih eşleştirmesi ve skor uyuşmazlıkları gözden geçirilmelidir.

## Tahmin komutu

```powershell
python scripts/predict_goal.py --league "Bundesliga" --home "SV 07 Elversberg" --away "1. FSV Mainz 05" --date 2026-10-30
python scripts/predict_goal.py --league "Bundesliga" --home "SV 07 Elversberg" --away "1. FSV Mainz 05" --date 2026-10-30 --mode comprehensive
python scripts/predict_goal.py --league "Süper Lig" --home "GALATASARAY A.Ş." --away "FENERBAHÇE A.Ş." --date 2026-10-26 --format text
python scripts/predict_goal.py --league "Süper Lig" --home "GALATASARAY A.Ş." --away "FENERBAHÇE A.Ş." --date 2026-10-26 --format markdown
python scripts/predict_goal.py --league "Türkiye 1. Lig" --home "TFF fikstüründeki ev sahibi adı" --away "TFF fikstüründeki deplasman adı" --date 2026-10-30
python scripts/predict_goal.py --league "Süper Lig" --home "TFF fikstüründeki ev sahibi adı" --away "TFF fikstüründeki deplasman adı" --date 2026-10-30
python scripts/predict_matchday.py --date 2026-10-26
```

Modelin son skor kaydı 14 günden eskiyse veya tahmin tarihinden önce ve raporun üretildiği günden eski, sonucu boş, resmî olarak ertelenmemiş fikstür varsa komut hata verir. İleri tarihli tahminlerde bugün veya gelecekte oynanacak aradaki maçlar eksik geçmiş sonuç sayılmaz; `pending_prior_fixtures` alanında gösterilir. Tahmin, üretim anındaki veriyle hesaplanır ve aradaki maçlar tamamlanınca yenilenmelidir. TFF liglerinde fikstürün başlama saati de geçmiş olmamalıdır. Fikstürün sabitlenmiş 2026/27 kaynağında bulunması ve son skor gününden sonraya ait olması gerekir. `--allow-stale` yalnızca araştırma gösterimi içindir. Takım adları ilgili veri tablosundaki yazımla aynı olmalıdır. Çıktı, beklenen goller, 1-X-2, çifte şans, toplam gol eşikleri, iki takımın gol atması, gol yememe, iki farkla galibiyet ve olası skorları aynı kalibre edilmiş skor dağılımından üretir. Bu sonuçların piyasa oranlarına karşı üstünlüğü gösterilmemiştir.

`--mode comprehensive` aynı güvenlik denetimleriyle takım başına gol sayısı, tam toplam gol, galibiyet farkı, maç sonucu × karşılıklı gol, maç sonucu × 2,5 gol alt/üst, 2,5 gol alt/üst × karşılıklı gol olasılıkları ve en olası 10 skoru gösterir. Ayrıca ilgili ligin 2025/26 ileri yürüyen test ölçülerini, model veri hash'ini ve eksik özellikleri belirtir. Bütün ek olasılıklar mevcut 90 dakika skor dağılımından türetilir; ayrı eğitilmiş veya ayrı doğrulanmış pazar modelleri değildir. Korner, şut, xG, kadro ve oyuncu gol olasılığı için test edilmiş model yoktur. Varsayılan `basic` çıktısı korunur; `--allow-stale` bu modda da yalnız araştırma içindir.

### Tarihli iddaa oran karşılaştırması

`--odds-file oranlar.json` ile **aynı fikstürün**, doğrudan iddaa.com bağlantılı ve zaman damgalı ondalık oranları eklenir. Dosya 12 saatten eski veya maç başlangıcından sonraysa reddedilir. Oranlar otomatik çekilmez; analiz anında siteden doğrulanıp dosyaya kaydedilmelidir. Maç sonucu, KG, 0,5–4,5 toplam/takım golü, maç sonucu × alt/üst, maç sonucu × KG ve alt/üst × KG desteklenir. Bunlar 90 dakika ve hakem ek süresi içindir. İlk yarı, oyuncu, korner ve kart oranları bu skor modeline karıştırılmaz.

```json
{
  "league": "Süper Lig",
  "date": "YYYY-MM-DD",
  "home": "FİKSTÜRDEKİ EV SAHİBİ ADI",
  "away": "FİKSTÜRDEKİ DEPLASMAN ADI",
  "source_url": "https://www.iddaa.com/program/futbol",
  "captured_at": "YYYY-MM-DDTHH:MM:SS+03:00",
  "markets": {
    "result": {"1": 2.10, "X": 3.20, "2": 3.60},
    "total_goals_2_5": {"under": 1.80, "over": 1.95},
    "result_and_total_goals_2_5": {"1_over": 3.40, "1_under": 4.20},
    "result_and_btts": {"1_yes": 4.10, "1_no": 4.80}
  }
}
```

Bu sayılar **yalnız şema örneğidir**, gerçek oran değildir. Her seçim için model olasılığı, oranın başabaş eşiği `1/oran` ve aralarındaki fark gösterilir. Bir marketin bütün seçenekleri girildiyse toplam ters oran üzerinden marj ve marjdan arındırılmış piyasa olasılığı da hesaplanır. Eksik seçenekli markette bunlar gösterilmez. Pozitif model farkı kârlılık kanıtı sayılmaz: modelin oranlara karşı ileriye dönük testi ve işlem koşulları doğrulanmadı.

`python scripts/backtest_markets.py` 2024/25 sonuçlarıyla kurulan basit lig sıklığı referansını, 2025/26 dokunulmamış maçlarında mevcut skor modelinin altı pazar olasılığıyla karşılaştırır. [Sonuç dosyası](data/model/market_backtest.json) sekiz lig için kaynak hash'lerini, maç sayılarını, log kaybı ve Brier ölçülerini içerir. Maç sonucu × 2,5 gol alt/üst log kaybı sekiz ligin hepsinde basit referanstan düşük çıktı; bazı tekil alt/üst, KG ve alt/üst × KG testleri referanstan **daha kötü**. Dolayısıyla bu oranlara genel bir model üstünlüğü atfedilmez. `--odds-file` raporu, kaynağı hâlâ eşleşen pazarların ilgili test ölçüsünü de gösterir.

`--format text` aynı kapsamlı hesabı okunur rapor olarak verir: en olası skorlar, beklenen ve toplam gol, 1-X-2, KG, kart ve veri durumu. `predict_matchday.py` bu raporu kaynakta kayıtlı bir günün bütün desteklenen maçları için üretir; güvenlik kontrolünü geçmeyenleri gerekçesiyle atlar. Türkiye liglerinde 26 Ekim 2026 tarihli [TFF Süper Lig gol krallığı](https://www.tff.org/default.aspx?pageID=821) ve [TFF 1. Lig gol krallığı](https://www.tff.org/default.aspx?pageID=822) anlık görüntülerinden ilk üç golcü adayı listelenir. [Kaynak anlık görüntüsü](data/tff_scorer_leaders_2026-10-26.json) hash ile sabittir ve yedi gün sonra kullanılamaz. Bu liste yalnız sezon gol sıralamasıdır; ilk 11, sakatlık ve oyuncunun bu maçta gol atma olasılığı doğrulanmadı. TFF maç detayları tamamlanan liglerde ayrı sarı kart modeli beklenen kart sayısı ve eşik olasılıkları verir; sezon kart sayısına göre oyuncu adayları ayrıca listelenir. Oyuncuya kart görme yüzdesi atanmaz. Desteklenmeyen liglerde kart tahmini üretilmez.

Kapsamlı rapor iki takımın son beş karşılaşmasını, ev sahibinin son sekiz iç saha ve rakibin son sekiz deplasman maçını kaynak veriden gösterir. Yalnız tahmin tarihinden önceki sonuçlar kullanılır. Ayrı saha/karşılıklı maç artıklarını skor modeline katma deneyi 2024/25 doğrulama sezonunda seçilip 2025/26'da sınandı. [Süper Lig deneyinde](data/model/tff_superlig_context.json) 306 maçın 1-X-2 log kaybı 1,0010'dan 1,0052'ye; [1. Lig deneyinde](data/model/tff_1lig_context.json) 380 maçta 0,9453'ten 0,9454'e çıktı. Bu nedenle ek ağırlık kapalıdır; karşılıklı maç geçmişi psikolojik etki kanıtı sayılmaz.

Dinlenme günü ve son 14 gündeki maç sayısı kronolojik olarak hesaplanır. [Takvim deneyleri](data/model/tff_superlig_schedule.json) 2024/25'te katsayı seçip 2025/26'da skor modeline karşı sınanır. Yalnız lig maçlarıyla yapılan hesapta Avrupa, kupa ve millî maçlar eksik olduğundan bütün liglerde sayısal yorgunluk düzeltmesi kapalıdır. 2026/27 için açık ve ayrı lisanslı UEFA tablosuyla [dört TFF kulübünün ad eşlemesi](data/validation/uefa_tff_aliases_2026-27.json) raporda gösterilir; UEFA sonuçları tek kaynaklıdır, skor modeline eklenmez. Örneğin 26 Ekim Galatasaray–Fenerbahçe raporunda lig takvimi her iki takım için 9 gün gösterirken lig + UEFA son tamamlanan maçtan bu yana sırasıyla 5 ve 6 gün gösterir. Bu, oyuncu dakikası veya seyahat ölçümü değildir.

`--format markdown` sayısal tahminle tarihli bağlamı ayrı bölümlerde anlatır; metin yalnız yapılandırılmış kaynak ve model alanlarından kurulur. Doğrulanmamış taktik veya psikolojik neden üretmez. Mevcut skor dağılımı olasılıkları analitik hesapladığından 10.000 Monte Carlo örneklemesi gerektirmez.

Sakatlık, ceza ve beklenen ilk 11 için `--team-news haber.json` ile fikstüre tam eşleşen, maçtan en fazla yedi gün önce güncellenmiş oyuncu kayıtları verilebilir. Her kayıtta oyuncu, takım, `injured` / `suspended` / `doubtful` / `expected_starter` / `confirmed_starter` durumu, HTTPS kaynak bağlantısı ve kaynak yayın zamanı (`source_published_at`) ya da sayfada zaman damgası yoksa gözlem zamanı (`source_observed_at`) bulunur. Sakat veya cezalı oyuncu golcü/kart adayı listesinden çıkarılır. Dosya olmadan rapor veri eksikliğini açıkça belirtir. Manuel girişte sistem bağlantının içeriğini doğrulamaz; güncel sakatlık ve muhtemel 11 haberi otomatik toplanmıyor. Bir maç istendiğinde kulüp/TFF/lig duyuruları, ceza listesi ve tarihli güvenilir haberler yeniden incelenmeli; çelişkili veya tarihi belirsiz iddialar kesin eksik olarak girilmemelidir. İlk 11 açıklandığında analiz yenilenmelidir. Bu süreç gecelik otomatik hafızaya dayanmaz. İsteğe bağlı `attack_impact_pct` ve `defense_impact_pct` değerleri gerekçeli analist varsayımları olarak **ayrı bir senaryo** hesaplar; ikincisi rakibin beklenen golünü etkiler. Temel model yüzdelerini değiştirmezler ve tarihsel testle doğrulanmış oyuncu etki katsayıları değildir. Örnek dosya yapısı:

```json
{
  "league": "Süper Lig",
  "date": "2026-10-26",
  "home": "GALATASARAY A.Ş.",
  "away": "FENERBAHÇE A.Ş.",
  "as_of": "2026-10-26T12:00:00+03:00",
  "entries": [{
    "team": "GALATASARAY A.Ş.",
    "player": "KAYNAKTAKİ OYUNCU ADI",
    "status": "injured",
    "source_url": "https://example.org/club-news",
    "source_published_at": "2026-10-26T11:00:00+03:00",
    "attack_impact_pct": -5,
    "impact_basis": "Analistin belgelenmiş senaryo varsayımı"
  }]
}
```

Örnekteki oyuncu, bağlantı ve etki yüzdesi yer tutucudur; gerçek maç verisi olarak kullanılmamalıdır. Ceza kontrolü için [TFF ceza arama sayfası](https://www.tff.org/default.aspx?pageID=633) ve kulüplerin tarihli açıklamaları kaynak olabilir.

TFF [maç detayında](https://www.tff.org/Default.aspx?pageID=29&macId=317862) resmî ilk 11 maç öncesi yayımlandığında, tek isteklik araç bunu kaynak HTML hash'i ve gözlem saatiyle alır. Henüz yayımlanmadıysa dosya oluşturmaz:

```powershell
python scripts/fetch_tff_confirmed_lineup.py --league "Süper Lig" --home "GALATASARAY A.Ş." --away "FENERBAHÇE A.Ş." --date 2026-10-26
python scripts/predict_goal.py --league "Süper Lig" --home "GALATASARAY A.Ş." --away "FENERBAHÇE A.Ş." --date 2026-10-26 --format text --team-news data/team_news/317862_confirmed.json
```

İkinci komut ancak ilk komut `published` dönerse çalıştırılır; varsayılan dosya yolundaysa kapsamlı tahmin komutu `--team-news` verilmeden de onu yükler. Resmî ilk 11 adaylara `confirmed_starter` işareti ekler; yedekten gol atma olasılığı olduğu için diğer adayları otomatik silmez. [Geçmiş Süper Lig ilk 11 testi](data/model/tff_superlig_lineup_impact.json) ve [1. Lig testi](data/model/tff_1lig_lineup_impact.json) TFF'nin 2025/26 ve 2026/27 maç detaylarından çıkarılan kadroları kullanır. 2025/26 doğrulamasında oyuncuların önceki gol sayılarına dayanan basit kadro etki ağırlığı iki ligde de **sıfır** seçildi.

27 Ekim'de eklenen [Süper Lig oyuncu gol farkı deneyi](data/model/tff_superlig_player_context.json) ve [1. Lig deneyi](data/model/tff_1lig_player_context.json) oyuncuların ilk 11'de oynadığı önceki maçlardaki beklenen-gerçekleşen gol farkını, yalnız önceki tarihlerden hesaplar. Sonraki maçın ilk 11'i, kaynaklı `--team-news` dosyasında her iki takım için 11 ayrı TFF oyuncu kimliğiyle bulunursa bu geçmişle eşleştirilir. Sakatlık ve ceza kayıtları oyuncuyu ilk 11 dışında tutar; beklenen 11 ile resmî doğrulanmış 11 ayrı işaretlenir. Doğrulama sezonunda bu ikinci etki de iki lig için **sıfır ağırlık** seçti. Dolayısıyla ana skor yüzdeleri henüz oyuncu etkisiyle değişmiyor. Kod, ancak ayrı ileri testte hem maç sonucu hem tam skor kaybı iyileşmişse ve maç öncesi iki resmî ilk 11 tamamlanmışsa sayısal düzeltmeyi tüm skor türevi piyasalara birlikte uygulayacak şekilde bağlandı. Beklenen 11 kaynak doğruluğu ve geçmiş sakatlık/ceza nedenleri için arşiv olmadığı için bu koşullar bugün sağlanmıyor; elle girilen yüzde etkileri yalnız açıkça test edilmemiş senaryodur.

Maç saati hava tahmini, doğrulanmış koordinat ve stadyum kaynağıyla `fetch_openmeteo_match_weather.py` üzerinden maçtan önce alınabilir. Araç Open-Meteo yanıtını içerik hash'i, gözlem ve geçerlilik zamanıyla saklar; TFF'den alınan zemin türünü de ayrı kaynakla ekler. `predict_goal.py` eşleşen dosyayı kapsamlı raporda otomatik yükler. [26 Ekim RAMS Park örneği](data/environment/317862.json) 17:53 TSİ anlık görüntüsüdür; tarihsel tahmin testine sokulmadı ve gole otomatik hava/zemin çarpanı uygulanmıyor. Hava kaynağı [Open-Meteo CC-BY 4.0 ve ücretsiz API'nin ticari olmayan kullanım koşullarına](https://open-meteo.com/en/terms) tabidir. Maç başladıktan sonra bu araç maç önü tahmini üretmez.

Kart verisinde 2025/26 Süper Lig'in 306 maçından 306'sı, 1. Lig'in 380 maçından 379'u olay eğitimi için kullanılabildi. 2026/27'de 26 Ekim öncesi Süper Lig 78 maçının 76'sı, 1. Lig 118 maçının 111'i tam olay zaman çizelgesine sahip; eksikler sıfır kart gibi sayılmaz. Önceki sezonun son bölümündeki ileri yürüyen testte Süper Lig kart modeli 104 maçta log kaybı **2,4817** (basit lig referansı **2,4763**), 4,5 üst Brier **0,2422** (referans **0,2450**) verdi. 1. Lig'de 127 maçta log kaybı **2,1011** (referans **2,1206**), 4,5 üst Brier **0,2354** (referans **0,2420**). Kart modeli araştırma düzeyindedir; hakem ve doğrulanmış ilk 11 etkisi içermez, piyasa oranlarına karşı üstünlüğü gösterilmemiştir. [Süper Lig kart modeli](data/model/tff_superlig_cards.json) ve [1. Lig kart modeli](data/model/tff_1lig_cards.json) kaynak hash'leri ile test ölçülerini içerir.

## Kaynak hakları

OpenFootball verisi CC0 olarak sunulur. StatsBomb Open Data ayrı koşullara ve atıf gereğine sahiptir; seçili araştırma doğrulamasında kullanılmıştır. [OpenLigaDB](https://www.openligadb.de/) verisi ODbL kapsamındadır. Bu nedenle ODbL ile birleştirilmiş `matches_curated.csv` ve `uefa_current.csv` ana CC0 dosyasından ayrıdır; yayımlamadan önce ODbL atıf ve paylaşım koşulları uygulanmalıdır.

[TFF kullanım şartları](https://www.tff.org/Default.aspx?pageID=179), kaynak gösterilerek ticari olmayan kullanım ve kişisel araştırmaya izin verir; ticari kullanım ve ham sayfaların yeniden dağıtımı için izin sağlamaz. Bu yüzden iki Türkiye ligi CC0 havuzuna karıştırılmadı, ham HTML `.gitignore` altında yerel tutuldu. [TFF kalite raporları](data/tff_superlig/quality_report.json) bağımsız skor doğrulamasını sıfır olarak açıkça gösterir. Dünya Kupası ve güncel UEFA verisi ODbL, OpenFootball UEFA/milli takım arşivi CC0 olarak ayrı tutulur.

Open-Meteo tahmini [CC-BY 4.0 atıf ve ücretsiz API için ticari olmayan kullanım koşullarına](https://open-meteo.com/en/terms) bağlıdır. Hava anlık görüntüleri kaynak URL'si, zaman ve ham yanıt hash'iyle `data/environment/` altında ayrı tutulur; CC0 ana havuza katılmaz.
