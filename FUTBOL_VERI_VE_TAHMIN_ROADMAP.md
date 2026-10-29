# Ücretsiz kaynaklarla futbol veri havuzu ve tahmin sistemi

**Güncelleme:** 28 Ekim 2026
**Kapsam:** İlk 5 Avrupa ligi, İngiltere Championship, Türkiye Süper Lig ve 1. Lig; UEFA kulüp turnuvaları, UEFA Uluslar Ligi ve EURO; FIFA Dünya Kupası; Copa América.  
**Güncel durum:** Aşağıdaki 28 Ekim ve 27 Ekim bölümleri ile README günceldir; sonraki eski bölümler önceki anlık görüntüleri belgeler.

### 28 Ekim: millî oyuncu dakikası, xG, şut ve korner

[İleri veri raporu](reports/2026-10-28-event-workload.md) kaynakları, modelleri ve komutları içerir. TFF’den 2021 sonrası 63 Türkiye A maçında 90 oyuncuya ait 1.488 dakika/kadro kaydı çıkarıldı. Kulüp ilk 11’lerine kararlı oyuncu kimlikleriyle bağlanan son 14/28 günlük yük kapsamlı raporlara eklendi; yabancı millî takımların bilinmeyen süreleri sıfır gösterilmez. Süper Lig’de 79, 1. Lig’de 111 maçlık 2026/27 testinde doğrulamada seçilen katsayı sıfırdı.

Wyscout CC BY 4.0 arşivinden 2017/18 beş büyük lig için 1.826 maç ve 43.040 şut işlendi; bir maçın olay/skor uyuşmazlığı ayrıldı. 1.825 doğrulanmış maçla bağımsız mesafe/açı şut xG modeli, xG ile gol modelinin birleşimi ve şut/korner negatif binom modelleri kuruldu. Mart 2018 ve sonrası 545 maçlık ileri testte tam skor kaybı 2,9149 → 2,9013; 1-X-2 kaybı 0,9799 → 0,9766; şut sayısı kaybı 5,8378 → 5,7224; korner sayısı kaybı 4,7039 → 4,6543 oldu. [Model raporu](data/model/wyscout_event_models.json) lig bazlı testleri ve kalibrasyonu saklar. Bu tarihsel kazanım güncel olay verisi yerine kullanılamaz; 2026/27 otomatik xG/korner tahmini kapalıdır. 27 test ve gerçek kapsamlı rapor denemeleri geçti.

### 28 Ekim: günlük sonuç ve başlama saati denetimi

27 Ekim’deki üç Serie A sonucu [TheSportsDB anlık görüntüsünden](data/validation/thesportsdb/rolling_results.json) eklendi; altı ligde 27 Ekim ve öncesinde boş skor kalmadı. Zenginleştirilmiş tablo 13.825 skorlu, 12.188 modele uygun kayıt içeriyor. Model, takvim ve negatif binom deneyleri yeni kaynak hash’iyle kuruldu. Güncel TFF kupa sayfası 87 fikstür ve 61 gösterilen sonuç içeriyor. [Başlama saati aracı](scripts/fixture_kickoffs.py) aynı gün maçlarında tam kimlik eşleşmesi, UTC saat tutarlılığı, başlamamış durum ve 24 saatlik kaynak tazeliği arıyor. Milan–Bologna 28 Ekim kapsamlı tahmini normal modda çalıştı; 23 test geçti.

### 27 Ekim: üç başlığın uygulama durumu

**TFF sonuç yenilemesi:** [1. Lig 12. hafta](https://www.tff.org/Default.aspx?pageID=142&hafta=12) ve [Süper Lig 9. hafta](https://www.tff.org/Default.aspx?pageID=198&hafta=9) sayfaları yeniden çekildi. Önceki sürümler hash adıyla arşivlendi; 26 Ekim'deki bir 1. Lig ve üç Süper Lig skoru eklendi. [1. Lig kalite raporu](data/tff_1lig/quality_report.json) artık 2.130 fikstürde 1.868 skoru ve 1.840 eğitim uygun maçı; [Süper Lig raporu](data/tff_superlig/quality_report.json) 2.056 fikstürde 1.831 skoru ve 1.802 eğitim uygun maçı doğruluyor. 27 Ekim ve öncesinde resmî ertelenmiş tek maç dışında skorsuz TFF fikstürü yok. Gol, takvim, karşılaşma ve oyuncu deneyleri yeni veri hash'lerine göre yeniden kuruldu; 2025/26 ileri test metrikleri değişmedi. 30 Ekim normal kapsamlı tahmin denemesi iki ligde de geçti. Ayrı olay/kart arşivinin son dört maçının ayrıntısı henüz eklenmediği için kart tahmininin güncelliği ayrıca denetlenir.

- **Eski skorsuz fikstürler:** Championship 49, Serie A 30, Premier League 20 ve La Liga 4 olmak üzere 103 kayıt tamamlandı. [TheSportsDB resmî API uç noktası](https://api.thesportsdb.com/documentation) 102 maçı takım, tarih, lig, sezon ve tam zamanlı sonuç eşleşmesiyle doğruladı; Athletic–Getafe 4-0 skoru [resmî La Liga maç sayfasından](https://www.laliga.com/es-IN/partido/temporada-2026-2027-laliga-ea-sports-athletic-club-getafe-cf-10) alındı. [La Liga kayıtları](data/validation/thesportsdb/official_laliga_2026-10-25.json) içinde diğer iki resmî sonuç API ile uyuştu. 26 Ekim'deki [Sevilla–Osasuna ve PSG–Lyon](data/validation/thesportsdb/official_results_2026-10-26.json) sonuçları da resmî sayfalardan eklendi; 26 Ekim ve öncesinde lig skor boşluğu kalmadı. Önceki Ligue 1 skorlarının 26'sı da [izinli API kaydında](data/validation/thesportsdb/ligue1_2026-10-26.json) doğrulandı; Sky kaynak atfı modelden çıkarıldı. [API kullanım koşulları](https://www.thesportsdb.com/docs_terms_of_use.php) yalnız resmî uç nokta içeriğinin kopyalanıp değiştirilmesine izin verir; görsel ve üçüncü taraf içerik alınmadı. [Zenginleştirme raporu](data/validation/openligadb/enrichment_report.json) kaynak hash'lerini saklar.
- **Kupa, UEFA ve millî maç takvimi:** [TFF arşivindeki](https://www.tff.org/default.aspx?pageID=411) 2021/22–2025/26 beş sezondan [730 kupa fikstürü](data/tff_cup/) ve 729 gösterilen sonuç kulüp kimlikleriyle eklendi; güncel sezon 87 fikstür/53 sonuç. Mevcut UEFA tarihleri ve [FIFA 2026 uluslararası maç pencereleri](data/validation/international_windows_2026.json) de açıklayıcı bağlamda. [Çoklu müsabaka takvim deneyi](data/model/tff_superlig_multi_comp_schedule.json) Süper Lig 2025/26 maç sonucu log kaybını 1,0010'dan 1,0086'ya yükseltti; [1. Lig'de](data/model/tff_1lig_multi_comp_schedule.json) 0,9453 olarak değişmedi. 2025/26 UEL/UECL geçmişi ve oyuncu bazında millî maç dakikaları eksik; yorgunluk katsayısı skora uygulanmıyor.
- **xG, şut, korner:** [StatsBomb açık olay pilotu](data/validation/statsbomb/bundesliga_2023-24_event_pilot.csv) Bayer Leverkusen'in 2023/24 Bundesliga'daki 34 maçı için üç alanı çıkardı. [Altı lig ve beş sezon kaynak denetimi](data/validation/statsbomb/source_coverage_2026-10-27.json) tam sezon bulmadı: Bundesliga 34/306, Ligue 1 2022/23 32/380 ve 2021/22 26/380. Tam olay verisi olmadan yapılan [iki değişkenli negatif binom skor deneyi](data/model/bivariate_negative_binomial_experiment.json) 2024/25 doğrulamasında Poisson sınırını seçti; 2025/26 testinde iyileşme yok. xG simülasyonu ve korner modeli için veri kapsamı hâlâ yetersiz.

[Wyscout'un yayımlanmış CC BY 4.0 olay veri kümesi](https://www.nature.com/articles/s41597-019-0247-7) beş büyük ligin 2017/18 sezonunu kapsar. Bu kaynak olay özelliklerini araştırmak için uygundur; projenin 2021/22–2025/26 ileri test boşluğunu kapatmaz.

`python scripts/fetch_thesportsdb_scores.py`, `python scripts/verify_ligue1_thesportsdb.py`, `python scripts/fetch_tff_cup.py --season all`, `python scripts/audit_statsbomb_coverage.py` ve `python scripts/build_statsbomb_event_pilot.py` ilgili veri dosyalarını yeniden üretir. `python scripts/refresh_current_results.py` yeni tamamlanmış altı lig skorlarını kontrol eder ve gerekiyorsa modelleri yeniler. 2024/25 doğrulama ve 2025/26 test dönemleri sabit kalır.

## 29 Ekim: birleşik işletim akışı

[Uygulama planının](UYGULAMA_PLANI.md) ikinci aşaması tamamlandı. `python scripts/daily_update.py`
sekiz ligde sonuç çekme, denetim, gerekli ana gol/bağlam modellerini yenileme,
pazar raporu ve arşiv değerlendirmesini yönetir. 28 Ekim'in 5 Serie A sonucu
eklendi; [işletim raporu](reports/daily_update/report.md) bütün liglerin durumunu
ayrı gösterir. Çıktılar önce ayrı çalışma alanında doğrulanır; yayın hatası eski
dosyalara döner, kesinti `--resume` ile sürdürülebilir. Kaynak/kod/çıktı hash'leri
aynıysa yeniden eğitim atlanır. Güncelleme araştırma adaylarını etkinleştirmez;
eski veri sürümünde kalan araştırma modelleri ayrıca işaretlenir. Olay/kadro
indirme, mevcut skor düzeltmeleri ve erteleme durumu taraması ayrı işlerdir.
133 test geçti; zamanlanmış görev kurulmadı. Sırada ortak tahmin komutu var.

## 28 Ekim: dönemsel hata analizi ve kalibrasyon

**İleri arşiv değerlendirmesi:** [Uygulama planının](UYGULAMA_PLANI.md) ilk aşaması tamamlandı. `scripts/evaluate_prematch_forecasts.py` kaydedilmiş skor dağılımlarını yeniden eğitmeden kullanır; 0–0 dahil denetimli 90 dakika sonuçlarını eşleştirir, erteleme/iptal/belirsiz eşleşmeleri ayırır, maç sonrası geçersiz sayma ve sonradan iyi tahmin seçme etkisini engeller. [İlk rapor](reports/prematch_evaluation/report.md) 1 bekleyen, 2 dışlanan, 0 sonuçlanan tahmin ve 0 veri hatası gösteriyor; henüz başarı ölçüsü yok. Kaynak, denetim, tahmin ve değerlendirme kodu hash'leri rapora yazılır. Yeni kayıtlar TFF maç/takım kimliklerini de saklar. 114 test geçti. Zamanlanmış görev kurulmadı; veri yenilemesinden sonra değerlendirme komutu çalıştırılır.

**Ortak gol modeli:** [Düzenlileştirilmiş ortak hücum/savunma modeli](reports/2026-10-28-joint-goal-model.md) eklendi. Gol ortalamaları rakip güçleriyle birlikte öğrenilir; pozitif önseller parametreleri tanımlar. Ters Hessian ve 3×3 Gauss–Hermite integrali yerel parametre belirsizliğini skor dağılımına aktarabilir. 32 dönemde 217 aday yalnız önceki doğrulama sezonlarında seçildi; aylık yeniden eğitim gelecekteki sonuçları dışlar. La Liga son üç dönemde iki ana kayıpta iyileşti; Serie A 2026/27 maç sonucu kaybı 0,90113'ten 0,89416'ya indi. Süper Lig güncel döneminde sıfır birleşim seçildi; kusursuzluk veya bütün liglerde üstünlük gösterilmedi. Ana model değiştirilmedi. Gradyan, Hessian, kovaryans, skor kuyruğu ve zaman sırası kontrolleriyle 92 test geçti.

**Güncellenen birleşim ve ileri arşiv:** [Yeni birleşim](reports/2026-10-28-adaptive-score.md) her test sezonuna sıfır gözlemle başlar; aynı günün ağırlıklarını sonuçlardan önce sabitler ve ancak gün tamamlandıktan sonra tam skor olasılıklarıyla öğrenir. 90 günlük kanıt yarı ömrü, %80 sıfır düzeltme önseli ve 30 etkili maçlık küçültme testte ayarlanmadı. Süper Lig 2026/27 kaybı sabit düzeltmenin 1,00281'inden 0,98293'e düştü, mevcut modelin 0,98268 değerini geçmedi. Varsayılan model değiştirilmedi. Maç öncesi araştırma tahminlerini tam model/kod durumuyla ve üzerine yazmadan saklayan komut eklendi; ilk geçerli kayıt 30 Ekim Konyaspor–Galatasaray için alındı. 77 test geçti. Yeni maçların sonuçlarıyla bu arşivin değerlendirilmesi bir sonraki ileri doğrulama aşamasıdır.

**Düşük skor deneyi:** [Dixon–Coles düzeltmesi](reports/2026-10-28-low-score.md) 0–0, 0–1, 1–0 ve 1–1 skorlarına bağımlılık katsayısı ekledi. Sekiz ligde 32 dönemde sıfır düzeltme dahil yedi aday yalnız önceki doğrulama sezonlarında seçildi. Süper Lig 2025/26'da maç sonucu kaybı 1,0010'dan 0,9936'ya ve tam skor kaybı 2,8388'den 2,8276'ya düştü; 2026/27'nin ilk 81 maçında ikisi de kötüleşti. Güncel sezonun daha düşük beraberlik oranına geçmiş katsayı fazla düzeltme uyguladı. Ana modelde etkin değil. Olasılık tutarlılığı ve zaman sırası dahil 62 test geçti. Sonraki araştırma hedefi katsayı belirsizliğini ve yalnız geçmiş maçlardan güncellemeyi hesaba katmak.

**2026/27 eklentisi:** Değerlendirme sekiz ligde 32 döneme ve 9.726 ayrı maça genişletildi. 28 Ekim tarih sınırıyla 2026/27'nin 741 kayıtlı tamamlanmış maçı, Süper Lig'de 81 maç, ayrı ara değerlendirmeye alındı. Parametreler 2025/26 doğrulamasında seçilir; güncel sezon sonuçları seçimde kullanılmaz. Geçmiş ve güncel kalibrasyon grafikleri ayrıdır. `--as-of` tarih sınırı ve `--through-season` son sezon seçeneği eklendi; 50 test geçti. Kaynaklar güncellendikten sonra değerlendirme yeniden çalıştırılabilir; zamanlanmış güncelleme kurulmadı.

[Dönemsel rapor](reports/model_evaluation/report.md) sekiz lig için 2023/24, 2024/25 ve 2025/26 sezonlarında, yalnız önceki sezonlarda seçilen parametrelerle 8.985 ayrı tahmin üretti. 24 dönem için maç bazlı CSV, veri/kod hash'li JSON, maç türlerine göre hata dilimleri, kalibrasyon grafikleri ve dört haftalık bloklardan yaklaşık %95 güven aralıkları kaydedildi. Süper Lig 2025/26'da modelin ortalama beraberlik olasılığı %23,1 iken gerçek oran %29,1; beraberlikle biten 89 maçta log kaybı 1,4620 ve lig sıklığı referansı 1,3138. Beraberlik ve düşük skor bağımlılığı bir sonraki adayın araştırma önceliğidir. Bu dilimler maç sonrasında teşhis için kullanılır; tahmin özelliği sayılmaz. Mevcut sıcaklık kalibrasyonunun bu dönemdeki ek katkısı belirsizdir. Ana model değiştirilmedi; 46 test geçti. Yeni adaylar için ayrıca maç öncesinde kaydedilmiş yeni bir ileri değerlendirme dönemi gereklidir.

## Sonraki geliştirme aşaması — kalan işler

Skor boşlukları 27 Ekim'de kapatıldı. Takvim ve olay verisi çalışmaları başladı; mevcut tahmin yüzdelerine henüz yeni yorgunluk veya xG katsayısı eklenmiş değildir.

1. **Avrupa liglerindeki geçmiş skorsuz fikstürler:** 25 Ekim anlık görüntüsündeki 103 boş kayıt 27 Ekim'de kapatıldı. Yeni maçlar için kaynak erişimi, takım/tarih eşlemesi, 90 dakika skoru ve erteleme denetimi aynı şekilde sürdürülmeli. Tahmin kapısı 25 Ekim sonrasındaki boş skorları ayrıca denetler.
2. **Kupa ve UEFA takvimiyle yorgunluk modeli:** Yerel kupa, UEFA kulüp turnuvaları ve ilgili millî maç takvimleri kaynak ve saatleriyle kulüp/oyuncu maç çizelgesine bağlanacak. Çakışan kimlikler, ertelenmeler, deplasman yolculuğu ve oyuncu dakikaları mümkün olduğu ölçüde ayrılacak. Tam kapsama ve maç öncesi bilinebilirlik denetlenmeden yorgunluk gol katsayısı açılmayacak. Katsayı önce eski sezonlarda seçilip sonraki sezonda hem maç sonucu hem skor dağılımı kaybıyla sınanacak.
3. **xG, şut ve korner:** Lisansı ve kapsamı uygun olay verisi bulunduğunda ayrı bir kalite tablosu kurulacak; eksik gözlemler sıfır kabul edilmeyecek. Önce mevcut Poisson modeliyle aynı maç ve sezonlarda xG/olay özellikli modeli karşılaştıracağız. İki değişkenli negatif binom veya xG tabanlı simülasyon yalnız held-out testte kalibrasyon ve skor/gol marketi ölçülerini iyileştirirse kullanılacak. Korner ayrı bir hedef ve ayrı test olarak ele alınacak.

Her aşamada veri sürümü, kaynak bağlantısı, zaman damgası, lisans ve ileri test sonucu saklanacak. Piyasa oranlarına karşı üstünlük ayrıca ölçülmedikçe bahis getirisi iddiası yapılmayacak.

### 27 Ekim: kaynaklı oyuncu etkisi kapısı

TFF 2025/26 ve 2026/27 resmî ilk 11 arşivinden, her oyuncunun oynadığı **önceki tarihlerdeki** beklenen-gerçekleşen takım gol farkı hesaplandı. [Süper Lig](data/model/tff_superlig_player_context.json) ve [1. Lig](data/model/tff_1lig_player_context.json) deneyleri 2025/26 son bölümünde ağırlığı seçip 2026/27 bölümünde ileri test etti. İki ligde de seçilen ağırlık **0**; oyuncu sinyali temel skor modelini doğrulamada geçemedi. Kaynaklı sakatlık/ceza ve her iki takımın tam beklenen veya doğrulanmış ilk 11'i TFF oyuncu kimlikleriyle sağlanırsa motor bunları eşleştirir. Geçerli katsayı ve resmî iki ilk 11 olmadığı sürece ana yüzdelere oyuncu düzeltmesi uygulanmaz; neden JSON ve metin raporunda görünür. Geçmiş sakatlık ve maç önü beklenen 11 arşivi bulunmadığı için bu durumların ayrı etkisi henüz test edilemez.

### 26 Ekim: Ligue 1 güncel skor ve fikstür düzeltmesi

[Skor güncelleme kaydındaki](data/validation/ligue1_updates_2026-10-26.json) 26 tamamlanmış maç, 27 Ekim'de [TheSportsDB API anlık görüntüsünde](data/validation/thesportsdb/ligue1_2026-10-26.json) tek tek doğrulandı. Toulouse–Troyes ve PSG–Lyon'un değişen tarihleri ayrı [Ligue 1 Toulouse duyurusu](https://ligue1.com/fr/articles/l1_article_5985-) ve [PSG duyurusu](https://ligue1.com/en/articles/l1_article_5994-psg-ol-decale-au-lundi-26-octobre-l1-2627) ile doğrulandı. 26 Ekim anlık görüntüsünde zenginleştirilmiş tabloda 13.717 skorlu ve model için uygun 12.080 maç vardı; 25 Ekim veya öncesindeki skorsuz maç sayısı 103'tü. 27 Ekim güncellemesinde bu boşluklar ve PSG–Lyon sonucu tamamlandı. Sakatlık ve beklenen ilk 11 sayısal modele otomatik girmemiştir.

### 26 Ekim: kapsamlı maç raporu ve sarı kart modeli

`predict_goal.py --mode comprehensive` skor dağılımından tam skor, takım ve toplam gol, 1-X-2, toplam gol eşikleri ve karşılıklı gol olasılıklarını üretir. `--format text` okunur maç raporunu, `predict_matchday.py --date 2026-10-26` ise sabit fikstürdeki bir günün desteklenen maç raporlarını verir. Türkiye liglerinde [TFF gol krallığı](https://www.tff.org/default.aspx?pageID=821) anlık görüntüsünden golcü adayları ve TFF maç detaylarından sezon sarı kart sıralaması gösterilir. Bunlar oyuncu gol/kart olasılığı değildir; kadro doğrulaması yapılmadı.

Takımların önceki beş karşılaşması ile ayrı iç saha/deplasman son sekiz maç özeti artık rapora giriyor. Ayrı ağırlık denemesi doğrulama sezonunda seçildi; 2025/26 testinde [Süper Lig](data/model/tff_superlig_context.json) ve [1. Lig](data/model/tff_1lig_context.json) maç sonucu log kaybı temel modele göre kötüleştiği için skor düzeltmesi devre dışıdır. Bu karşılaşmalardan psikolojik etki katsayısı çıkarılmadı. Sakatlık, ceza ve beklenen 11 için kaynaklı ve zaman damgalı `--team-news` girişi, oyuncu adaylarını filtreler. Elle girilen sayısal etki yalnız gerekçeli analist varsayımıyla ayrı ve test edilmemiş bir senaryoda görünür; yeni otomatik oyuncu deneyi yukarıda açıklanan test kapısına bağlıdır.

Önbellekteki TFF maç detaylarından 2025/26 Süper Lig'de 306, 1. Lig'de 379; 2026/27'de sırasıyla 76 ve 111 maçın tam resmî ilk 11'i oyuncu kimliğiyle çıkarıldı. Kadrodaki oyuncuların önceki gollerinden kurulan basit etki 2025/26 doğrulamasında [iki lig için](data/model/tff_superlig_lineup_impact.json) sıfır ağırlık seçti; 2026/27 ileri testinde sayısal kadro düzeltmesi uygulanmadı. `fetch_tff_confirmed_lineup.py` resmî ilk 11 maç öncesi yayımlandığında kaynak hash'i ve gözlem saatiyle alır; yayımlanmamışsa dosya üretmez. Geçmiş maç sonu kadroları, sakatlık veya maç önü muhtemel 11 arşivi yerine geçmez.

Dinlenme günü ve 14 günlük maç yoğunluğu sekiz desteklenen ligde kronolojik hesaplandı. [Süper Lig takvim denemesi](data/model/tff_superlig_schedule.json) 2025/26 testinde maç sonucu log kaybını 1,0010'dan 1,0144'e yükseltti; başka bazı liglerde çok küçük test iyileşmesi görülse de yalnız lig takviminde Avrupa, kupa ve millî maçlar eksik olduğu için **hiçbir ligde otomatik gol düzeltmesi açılmadı**. 2026/27 UEFA fikstürü TFF'den ayrı ODbL kaynak olarak dört açık [kulüp adı eşlemesiyle](data/validation/uefa_tff_aliases_2026-27.json) yalnız rapor bağlamına katıldı. 26 Ekim derbisinde son tamamlanan lig + UEFA maçı Galatasaray için 21, Fenerbahçe için 20 Ekim; tek kaynaklı UEFA sonuçları bağımsız doğrulanmadı.

[RAMS Park için 17:53 TSİ hava tahmini](data/environment/317862.json) ve [TFF zemin türü](https://www.tff.org/default.aspx?kulupid=3604&pageid=395) kapsamlı raporda kaynak/zaman bilgisiyle görünür. Hava stadyum içi ölçüm değildir; mevcut tarihsel hava tahmini ve maç günü zemin koşulu veri havuzu gol katsayısı eğitmek için yeterli değildir. `--format markdown`, bu gözlemlerle model olasılıklarını ayrı bölümlerde anlatan, doğrulanmamış psikolojik ve taktiksel neden eklemeyen rapor üretir.

[Süper Lig maç olaylarının](data/tff_superlig/events_2025-26_report.json) 2025/26 sezonunda 306/306'sı, [1. Lig maç olaylarının](data/tff_1lig/events_2025-26_report.json) 379/380'i sarı kart eğitimine uygundur. Güncel 2026/27 olay kapsamı sırasıyla 76/78 ve 111/118'dir; eksik detaylar sıfır kart sayılmaz. Ayrı [Süper Lig kart modeli](data/model/tff_superlig_cards.json) ve [1. Lig kart modeli](data/model/tff_1lig_cards.json) maç başına beklenen sarı kart ve toplam kart eşiklerini üretir. 2025/26 son bölümündeki kronolojik testte Süper Lig modeli 104 maçta log kaybı 2,4817 ile lig referansının 2,4763 değerinin gerisinde; 1. Lig modeli 127 maçta 2,1011 ile 2,1206 referansının önündedir. Bu deney sonuçları bahis oranlarına karşı üstünlük göstermez.

### 26 Ekim ek doğrulama: Premier League

[OpenLigaDB Premier League 2026/27 anlık görüntüsünün](data/validation/openligadb/pl_2026.manifest.json) 380 fikstürü, ana tablodaki 380 fikstürle takım çiftleri üzerinden eşleşti. 48 skor uyuştu; 10 boş skor ODbL kaynağından dolduruldu. İki kaynak çelişkisi [Premier League Bournemouth–Brentford](https://www.premierleague.com/en/match/2645225/bournemouth-vs-brentford/highlights) ve [Aston Villa–Nottingham Forest](https://www.premierleague.com/en/match/2645226/aston-villa-vs-nottingham-forest/highlights) maç sayfalarıyla çözüldü. İlkinde OpenLigaDB 2-1, ana kaynak ve lig 2-2; ikincisinde OpenLigaDB'nin aynı maç için üç farklı 90 dakika sonucu vardı, ana kaynak ve lig 1-2. [Satır bazlı karşılaştırma](data/validation/openligadb/score_crosscheck.csv) ve [kalite raporu](data/validation/openligadb/enrichment_report.json) iki çelişkiyi korur; çözümsüz çelişki yok.

İlk anlık görüntüde üç OpenLigaDB ligi toplamında 153 skor uyuştu, 62 boş skor dolduruldu. O aşamada [zenginleştirilmiş ana tabloda](data/matches_curated.csv) 13.691 skorlu, 12.054 model için uygun normal sezon maçı vardı. 25 Ekim veya öncesine tarihli 130 lig fikstüründe skor eksikti: Championship 49, Serie A 30, Ligue 1 27, Premier League 20, La Liga 4. Altı lig modelinin 2025/26 ileri yürüyen 2.303 maçlık testini yeniden çalıştırdık: log loss 1,0123, basit lig oranı 1,0750; 2026/27 ekleri yalnız modelin güncel durumuna işlendi. Güncel sayılar yukarıdaki Ligue 1 düzeltmesinde yer alır.

## 26 Ekim 2026: Süper Lig, UEFA ve milli takım genişlemesi

| Veri kümesi | Son beş yıllık kapsam | Fikstür/maç | Skorlu | Güvenilirlik notu |
| --- | --- | ---: | ---: | --- |
| TFF Süper Lig | 2021/22–2025/26 + 2026/27 | 2.056 | 1.828 | 29 saat bilgisi olmayan 2022/23 kaydı eğitim dışı |
| TFF 1. Lig | 2021/22–2025/26 + 2026/27 | 2.130 | 1.867 | 28 saat bilgisi olmayan kayıt eğitim dışı; 14 Ekim maçı resmî ertelendi |
| OpenFootball UEFA kulüp | 2021/22–2024/25 UCL/UEL/UECL + 2025/26 UCL | 1.939 | 1.939 | 2025/26 UEL/UECL ana dosyaları eksik |
| OpenFootball milli takım ekleri | 2021 EURO/Copa América, 2022/23 Uluslar Ligi | 243 | 243 | 2026 Dünya Kupası OpenFootball dosyası yalnız fikstür, sıfır skor |
| OpenLigaDB 2026 Dünya Kupası | 104 maç | 104 | 104 gösterilen sonuç | 81 açık 90 dakika skoru, 23 yalnız gösterilen sonuç |

[Süper Lig kalite raporu](data/tff_superlig/quality_report.json) kaynak sayfalarının SHA-256 değerlerini, TFF maç/klüp kimliklerini ve eşleşme kurallarını doğrular. [OpenFootball karşılaştırmasında](data/tff_superlig/crosscheck_report.json) 2024/25 ve 2025/26 için 437 skor uyuştu, skor çelişkisi yok; OpenFootball'da 211 sonuç boş. 2025/26'da boş sonuçlu 108 maçın OpenFootball fikstür tarihi TFF ile farklıydı; skorlu maçlarda tarih çelişkisi yok. Kaynakların veri kökeni örtüşebileceğinden bu bağımsız skor doğrulaması sayılmıyor. [TFF kullanım şartları](https://www.tff.org/Default.aspx?pageID=179) nedeniyle veri CC0 ana tabloda değil.

Süper Lig modelinde 2021/22–2023/24 eğitim, 2024/25 parametre seçimi, 2025/26 dokunulmamış ileri yürüyen testtir. [306 test maçında](data/model/tff_superlig_metrics.json) 1-X-2 log loss **1,0010**, basit lig oranı **1,0877**; Brier **0,5982** ve referans **0,6589**. TFF'nin 2026/27 78 skorlu maçına kadar güncellenen model, yalnız sonucu eksiksiz ve başlama saati gelecekte olan sabit fikstürler için normal tahmin verir. 1. Lig'de 14 Ekim Ümraniyespor–Boluspor maçının [TFF detayında ertelendiği](https://www.tff.org/Default.aspx?pageID=29&macId=318185) doğrulanıp hash ile kaydedildi; diğer maçların tahminini bloke eden kayıp skor gibi değerlendirilmez.

[UEFA geçmişi](data/uefa_history/quality_report.json) CC0 kaynaktan Git blob SHA ile sabitlendi. Yalnız UCL grup/lig aşamasının 576 doksan dakikalık maçında kronolojik model eğitildi; [2025/26 144 maçlık testte](data/model/ucl_metrics.json) 1-X-2 log loss **0,9389**, basit referans **1,0209**. Güncel 2026/27 UEFA sonuçları tek kaynaklı olduğu için model **araştırma amaçlı** tutuluyor. Eleme/uzatma sonucunu 90 dakika sonucu gibi eğitime sokmadık. UEL ve Konferans Ligi için 2025/26 ana turnuva dosyaları açık arşivde yok; bu turnuvalarda test edilmiş canlı model de yok.

[2026 Dünya Kupası tablosu](data/world_cup_2026/matches.csv) iki ayrı ODbL topluluk liginden kuruldu. Ortak 72 grup maçının 70 skoru eşleşti; Norveç–Fransa ve Yeni Zelanda–Belçika maçlarında ikinci kayıt 0-0 iken [FIFA'nın resmî sonucu](https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/new-zealand-belgium-match-report-highlights) birincil kaynaktaki 1-4 ve 1-5 skorlarını doğruladı. [Kalite raporu](data/world_cup_2026/quality_report.json) iki çelişkiyi ve çözüm bağlantılarını korur. 23 eleme maçında açık 90 dakika sonucu olmadığından gösterilen final skoru ayrı alanda durur ve 90 dakika modeline girmez. İki OpenLigaDB ligi aynı platformda bulunduğundan kendi aralarındaki uyum bağımsız köken kanıtı değildir.

**Kalan işler:** 2026/27 büyük Avrupa liglerindeki eski skorsuz fikstürleri lisanslı ikinci kaynaklarla tamamlamak; güncel UEFA sonuçlarını bağımsız doğrulamak; 2025/26 UEL/UECL ve 2026/27 Uluslar Ligi sonuçlarına uygun kaynak bulmak; Dünya Kupası eleme maçlarında 90 dakika skorunu güvenilir biçimde ayırmak; korner, şut, xG ve kapsamlı oyuncu olayları için izinli kaynak kurmak. Farklı sezon ve liglerde kalibrasyon izlenmeden genel veya bahis amaçlı güven iddiası yapılmaz.

## 25 Ekim 2026: beş yıllık Türkiye 1. Lig eklemesi

| Sezon | TFF fikstür | Skorlu | Eğitim uygun |
| --- | ---: | ---: | ---: |
| 2021/22 | 342 | 342 | 342 |
| 2022/23 | 342 | 341 | 313 |
| 2023/24 | 306 | 306 | 306 |
| 2024/25 | 380 | 380 | 380 |
| 2025/26 | 380 | 380 | 380 |
| 2026/27 (25 Ekim anlık görüntüsü) | 380 | 118 | 118 |

Resmî [TFF haftalık fikstür sayfaları](https://www.tff.org/Default.aspx?pageID=142) yeni 1. Lig kaynağıdır. Altı sezonun 224 sayfası yerel önbellekte tutulur; SHA-256, kaynak URL, hafta, skor sayısı ve TFF maç/klüp kimliği [manifestolarda](data/tff_1lig) kayıtlıdır. Sayfalar yeniden ayrıştırılıp kimlik, takımın bir haftada tek maç yapması, ev/deplasman eşleşmesinin tekrarlanmaması, sezon tarihi ve skor biçimi denetlendi. 2022/23'te başlama saati bulunmayan 28 skorlu kayıt idari/hükmen sonuç olasılığı nedeniyle eğitimden çıkarıldı; bir kayıt skorsuz. Bu yaklaşım [TFF'nin deprem sonrası çekilme kararına](https://www.tff.org/default.aspx?ftxtID=39836&pageID=687) dayanır. 2026/27'de 262 maçın skoru henüz yok; 25 Ekim veya öncesinde bir skorsuz maç olduğundan canlı tahmin güvenlik kapısı kapalıdır. TFF skorları için bağımsız ikinci veri kökeni henüz bulunmadı. [TFF kullanım şartları](https://www.tff.org/Default.aspx?pageID=179) nedeniyle veri ayrı, atıflı ve ticari olmayan araştırma tablosundadır.

1. Lig için 2021/22–2023/24 geçmişi, 2024/25 parametre seçimi ve 2025/26 dokunulmamış ileri yürüyen test kullanıldı. [Model ölçümlerinde](data/model/tff_1lig_metrics.json) 380 test maçında 1-X-2 log loss 0,9453 (basit lig oranı 1,0700), Brier 0,5614 (referans 0,6471) çıktı. Aynı skor dağılımından gol üstü/altı, iki takımın gol atması, gol yememe, çifte şans ve olası skorlar üretilir; 2,5 gol üstü Brier 0,2363 ve iki takım gol atar Brier 0,2511. Bu tek sezonluk test, korner/oyuncu tahminini veya bahis getirisi üstünlüğünü kanıtlamaz. 2026/27 skoru yenilenmeden canlı mod açılmaz.

**Açık kapsam:** İlk 5 lig ve Championship için 2021/22–2025/26 beş tam sezon mevcuttur. Türkiye 1. Lig bu döneme eklendi. Süper Lig'de 2021/22–2023/24, UEFA kulüp ve milli takım turnuvalarında çok sezonlu kapsam, Dünya Kupası/Copa América ayrıntıları ve korner/şut/oyuncu olayları hâlâ eksiktir. Sıradaki adımlar bu kaynakları lisans ve bağımsız skor denetimiyle tamamlamak; TFF 1. Lig için bağımsız çapraz kontrol bulmak; 2026/27 boş skorları kapatmak; farklı sezonlarda kalibrasyonu tekrar ölçmektir.
**Durum:** 15.820 satırlık ana lig havuzuna ayrı haklarla tutulan 2.130 TFF 1. Lig fikstürü eklendi; ayrıca 396 satırlık 2026/27 UEFA kulüp fikstürü var. Altı Avrupa ligi ve Türkiye 1. Lig için geçmiş sezonda test edilmiş skor olasılığı modelleri mevcut. 1. Lig'in 2026/27 güncel sezonunda bir geçmiş fikstür hâlâ skorsuz; canlı tahmin güvenlik kapısı onu engelliyor. Süper Lig ve kupa geçmişinde, korner ve oyuncu olaylarında kapsam açığı sürüyor.

## 1. Kapsamın kesin listesi

| Tür | Müsabakalar |
|---|---|
| Büyük 5 lig | Premier League, La Liga, Bundesliga, Serie A, Ligue 1 |
| Ek ligler | İngiltere Championship, Türkiye Süper Lig, Türkiye 1. Lig |
| UEFA kulüp | Champions League (UCL), Europa League (UEL), Conference League (UECL) |
| Milli takım | UEFA Nations League, UEFA EURO, FIFA World Cup, Copa América |

Toplam **15 müsabaka kategorisi** var. “UEFA turnuvaları” ifadesindeki EURO'yu da dahil ettim. Şampiyonlar Ligi ön elemesi, Dünya Kupası elemeleri, Türkiye Kupası ve diğer ulusal kupalar bu sürümün ana hedefi değildir; takımın dinlenme süresi ve formunu hesaplamak için ileride yardımcı veri olarak eklenebilir.

## 2. Ücretsiz kaynak araştırmasının sonucu

| Kaynak | Gerçek kullanım | Lisans/kısıt | Bu projede karar |
|---|---|---|---|
| [OpenFootball football.json](https://github.com/openfootball/football.json) | Büyük 5, Championship ve Süper Lig için fikstür, skor, bazı ilk yarı skorları | Depodaki [CC0 lisansı](https://github.com/openfootball/football.json/blob/master/LICENSE.md) | Çekirdek skor havuzu. Sezon ve lig bazlı doluluk zorunlu kontrol edilir. |
| [OpenFootball Europe](https://github.com/openfootball/europe) | Türkiye 1. Lig için bulabildiğimiz açık 2019/20 dosyası | Depoda CC0 | Geçmiş örnek; güncel 1. Lig'in eksiksiz kaynağı gibi sunulmaz. |
| [OpenFootball Champions League](https://github.com/openfootball/champions-league) | UCL, UEL, UECL için maç/skor metinleri | Depoda CC0 | Kulüp turnuvalarının çekirdek kaynağı. 2024/25 üçü için de mevcut; 2025/26 dizininde kontrol edilen tarihte ana UEL/UECL dosyaları yok. |
| [OpenFootball Internationals](https://github.com/openfootball/internationals) | Uluslar Ligi, Dünya Kupası, Copa América, EURO sonuçları | Depoda CC0 | Milli takım turnuvalarının çekirdek kaynağı. |
| [football-data.org ücretsiz planı](https://www.football-data.org/coverage) | Büyük 5, Championship, UCL, Dünya Kupası ve EURO gibi 12 müsabakada gecikmeli skor/fikstür | [Ücretsiz planda](https://www.football-data.org/pricing) 10 istek/dakika; uzun tarihçe ve korner/şut gibi istatistikler ücretli paketlerde | Açık veri boşlukları için ikinci doğrulama kaynağı olabilir; ücretsiz korner havuzu olarak seçilmedi. |
| [StatsBomb Open Data](https://github.com/hudl/open-data/blob/master/README.md) | Seçili müsabaka ve maçlarda olay, kadro ve bazı 360 verileri | Sağlayıcının özel kullanım ve atıf koşulları var | İleri model araştırması için seçili örnek; bütün 15 müsabakayı kapsayan kaynak değildir. |
| [OpenLigaDB](https://www.openligadb.de/) | Bundesliga, La Liga, Premier League 2026/27; UCL, UEL ve UECL lig aşaması | ODbL; API [60 istek/dakika](https://api.openligadb.de/index.html) | Üç ligde 153 skor uyuşması, 62 eksik sonucun tamamlanması ve iki resmî kaynakla çözülen çelişki; UEFA için ayrı, tek kaynaklı veri. |
| [TheSportsDB API](https://api.thesportsdb.com/documentation) | 2026/27 Championship, Serie A, Premier League ve La Liga'da 25 Ekim öncesi eksik sonuçlar | [Resmî API kullanım koşulları](https://www.thesportsdb.com/docs_terms_of_use.php); ücretsiz erişimde istek sınırı, görsel/üçüncü taraf hakları ayrı | 102 tam zamanlı sonuç; 3 La Liga maçı resmî lig sayfasıyla kontrol edildi, biri yalnız resmî kaynakla dolduruldu. |

**Kullanılmayan kaynak:** [Football-Data.co.uk](https://football-data.co.uk/contact.php), ücretsiz CSV'lerinin yoğun otomatik çekim ve AI/model eğitimi projeleri için olmadığını açıkça belirtiyor. Bir üçüncü tarafın bu veriyi yeniden yayımlaması kullanım hakkı sorununu çözmez. Ücretsiz olmak, model eğitimi ve yeniden dağıtım izni anlamına gelmez.

## 3. Veri havuzu ve gerçekleşen doğrulama

[Maç veri dosyası](data/pilot_matches.csv), [kaynak manifestosu](data/pilot_manifest.json) ve [yeniden oluşturma kodu](scripts/build_pilot.py) oluşturuldu. Kaynak dosyalarının tam kopyası `data/raw/` içinde; kod Git blob SHA değerlerini kontrol ederek çevrimdışı yeniden üretim yapar. Eksik dosyalar `--fetch-missing` ile GitHub'dan alınabilir. Kod her başarılı yanıtın kalan istek sayısını okur; varsayılan olarak 5 istek kalınca yeni sorguyu durdurup limit yenilenene kadar `time.sleep()` ile bekler, ardından aynı kaynak sırasından devam eder. Eşik `--reserve-requests` ile değiştirilebilir. Havuz **3.790 maç/fikstür satırı**, bunların **3.582'sinde skor** içeriyor. Kaynaklar 16 dosyadan geliyor; Uluslar Ligi 2024 ve 2025 ayrı dosyalar.

| Müsabaka | Örnek sezon | Satır | Skor mevcut | Not |
|---|---:|---:|---:|---|
| Premier League | 2025/26 | 380 | 380 | Fikstür ve skor |
| Championship | 2025/26 | 557 | 557 | Normal sezon + playoff |
| La Liga | 2025/26 | 380 | 380 | Fikstür ve skor |
| Bundesliga | 2025/26 | 306 | 306 | Fikstür ve skor |
| Serie A | 2025/26 | 380 | 380 | Fikstür ve skor |
| Ligue 1 | 2025/26 | 306 | 305 | Bir maçta skor boş |
| Süper Lig | 2025/26 | 306 | **99** | Kaynak sezonu eksik; 207 skor boş |
| Türkiye 1. Lig | 2019/20 | 311 | 311 | Yalnızca eski bir açık sezon; playoff skor biçimi ayrıca doğrulanmalı |
| UCL / UEL / UECL | 2024/25 | 189 / 189 / 153 | Tam | Eleme dışı ana turnuva dosyaları |
| UEFA Nations League | 2024 + 2025 | 186 | 186 | Aynı 2024/25 döngüsünün takvim yılları |
| FIFA World Cup | 2022 | 64 | 64 | Grup ve eleme aşaması |
| Copa América | 2024 | 32 | 32 | Grup ve eleme aşaması |
| UEFA EURO | 2024 | 51 | 51 | Grup ve eleme aşaması |

### 3.1 Çok sezonlu genişleme

[Birleşik maç havuzu](data/matches_all.csv) ve [kalite raporu](data/quality_report.json) artık **15.820 satır / 13.629 skorlu maç** içeriyor. 2021/22–2024/25 arasında ilk 5 lig ve Championship için dört ek sezon (9.726 satır) eklendi; Süper Lig için 2024/25 de var. 2026/27 için ilk 5 lig ve Championship'ten ayrıca 2.304 fikstür eklendi. [Backfill manifestosu](data/backfill/manifest.json) ve [güncel sezon manifestosu](data/current/manifest.json) ile toplam **47 OpenFootball ham dosyasının** Git blob SHA değeri doğrulandı. 2024/25 La Liga ve Serie A'da 10'ar, Süper Lig'de 4 skor eksik olduğu için boşluklar veri dosyasında korunuyor. Altı lig modeline uygun **11.992** skorlu normal sezon kaydı var; bunun 345'i eksik 2026/27 kaynağından. Championship'in 2021/22–2025/26 arasındaki her sezonunda 552 normal sezon ve 5 playoff maçı var; playofflar eğitim ve testten çıkarıldı. İlk denetimde dört sezondaki 20 playoff maçı yanlışlıkla içeri girmişti; bu giderildi ve model yeniden eğitildi.

OpenFootball 2026/27 kaynağında son skorlu tarih altı ligin tümünde **20 Eylül 2026**. 25 Ekim 2026 itibarıyla bu ana tabloda tarihi geçmiş **194 fikstürün skoru boş**. Lig bazlı eksik sayı kalite raporunda var.

### 3.2 Bağımsız Bundesliga ve La Liga doğrulaması

[OpenLigaDB Bundesliga](data/validation/openligadb/bl1_2026.json) ve [La Liga](data/validation/openligadb/la1_2026.json) anlık görüntüleri ODbL lisansıyla, SHA256 ve çekim zamanı manifestolarında saklandı. [Eşleştirme kodu](scripts/enrich_openligadb.py) 306 Bundesliga ve 380 La Liga fikstürünü takım çiftleriyle eşleştirdi. **105 skor çelişkisiz doğrulandı; 52 boş skor** kaynaktaki `After90Minutes` sonucu ile tamamlandı. Gelecek 37 fikstürün tarihi kaynaklar arasında farklıydı; bitmiş bir La Liga maçında da iki günlük tarih farkı vardı. [Ayrı lisanslı tabloda](data/matches_curated.csv) kullanılan tarih ve orijinal kaynak tarihi birlikte tutuldu. [Doğrulama ve zenginleştirme raporu](data/validation/openligadb/enrichment_report.json) hash'leri ve sayıları içeriyor.

Zenginleştirilmiş tabloda **13.681 skorlu maç**, **286 bağımsız doğrulanmış skor** ve modele uygun **12.044 normal sezon skoru** var. 25 Ekim veya öncesine tarihli skoru boş fikstür sayısı **140**; Bundesliga'da boşluk kalmadı, La Liga'da 4 aynı gün maçı boş. ODbL ile birleştirilmiş tablo CC0 ana tablodan ayrı tutulur. Yayımlama ve yeniden dağıtımda ODbL'nin atıf ve paylaşım koşulları ayrıca değerlendirilmelidir.

### 3.3 UEFA 2026/27 lig aşaması

[Ayrı UEFA tablosu](data/uefa_current.csv), OpenLigaDB'nin UCL/UEL/UECL için verdiği **396 fikstürü** içeriyor: sırasıyla 144, 144 ve 108. Kaynakta 127 maç bitmiş işaretliydi; **126'sında tek ve açık 90 dakika skoru** bulundu. Bir UEL maçı (OpenLigaDB 87778), aynı kaynakta hem 2-1 hem 0-0 final sonucu taşıdığı için skor karantinaya alındı ve [kalite raporunda](data/uefa_current_report.json) belirtildi. Bu sonuçlar henüz bağımsız kaynakla doğrulanmadı; elemeler ve knockout aşamaları bu anlık görüntüde yok. UEFA tablosu lig modeli eğitimine eklenmedi.

İkinci veri kökeni olarak [StatsBomb Open Data](https://github.com/hudl/open-data) içinden Dünya Kupası 2022, Copa América 2024, EURO 2024 ve Bundesliga 2023/24'teki seçili maçlar alındı. [Karşılaştırma kaydı](data/validation/score_crosscheck.csv) **181 eşleşme ve 0 skor çelişkisi** gösteriyor. Copa América'nın 24 eşleşmesinde takvim tarihi bir gün farklı; tarafsız saha maçlarının bazılarında ev/deplasman sırası ters. Bu farklar kaydedildi; sessizce tek tarihe/sıraya indirgenmedi. Eşleştirici ikinci en yakın adayla farkı da kontrol ediyor; belirsiz eşleşme yok. Kalan 13.448 skorlu maç **tek kaynaktan** geliyor ve bağımsız doğrulanmış sayılmıyor. OpenFootball JSON, Football.TXT kaynaklarından üretiliyor; bunlar birbirinden bağımsız iki kaynak değildir. OpenFootball Internationals ise [martj42 veri kümesinin aynasıdır](https://github.com/openfootball/internationals/blob/master/README.md).

**Önemli sınır:** Havuz tüm sezonları kapsamıyor. Dosyada **korner, şut, xG, kart, oyuncu olayı veya oran bulunmuyor**. Saat alanları kaynağın metnidir; saat dilimi doğrulanmadığı için UTC'ye çevrilmedi. Kupa skorlarında uzatma/penaltı ile 90 dakika sonucunun ayrımı doğrulanmadı; `score_basis=source_display_unverified` etiketi var ve bunlar 1-X-2 eğitimine olduğu gibi sokulmadı. Boş skor sıfır değildir.

## 4. “Her detay” hedefinin ücretsiz veride gerçekçi sınırı

| Hedef veri | Ücretsiz çekirdek durum | Yapılacak iş |
|---|---|---|
| Fikstür ve maç skoru | Çoğu kategori için açık CC0 kayıt var | Tüm sezonlara backfill, karşılaştırmalı doğrulama, düzenli güncelleme |
| İlk yarı skor, tur/aşama | Bazı dosyalarda var | Standart şema ve eksiklik raporu |
| Korner sayısı | 15 kategorinin tüm sezonlarında güvenilir, açık lisanslı ortak kaynak doğrulanmadı | Kaynak bazında tek tek lisans/doluluk araştırması; mevcut değilse korner tahmini ertelenir |
| Şut, kart, xG | Seçili açık olay verilerinde olabilir; eşit kapsam yok | Kısmi veri olarak ayrı model, kaynak ve sezon etiketi |
| Oyuncu bazlı olay/konum | StatsBomb gibi sınırlı açık koleksiyonlar | Tam kapsam iddiası olmadan deney; sağlayıcı koşullarına uyum |
| Gelecek maçın kadrosu/sakatlığı | Ücretsiz tarihsel zaman damgalı akış zor | Sadece tahmin anında gerçekten bilinen bilgi; yoksa eksik bayrağı |

Bu nedenle ilk tamamlanan araştırma modeli **skor ve 1-X-2** içindir. Korner tahmini, kapsanan lig ve sezonlarda yeterli korner etiketi toplanırsa ayrı çıkarılır. Skor verisinden korner sayısını güvenilir biçimde geri üretmek mümkün değildir.

## 5. Veri mimarisi

1. **Ham katman:** CC0 kaynak dosyalarının sürüm, URL, SHA ve çekim zamanını sakla. GitHub'daki `master` değişebildiğinden aynı kaynağın yeni sürümünü eski sürümün üzerine yazma.
2. **Kanonik maç:** `competition_id`, `season`, `stage`, tarih, saat metni ve doğrulanmış saat dilimi, ev/deplasman kimlikleri, skor türü, ilk yarı ve final skoru, kaynak kimliği. Takım adlarına ligler arası kalıcı kimlik eşleştirmesi yap.
3. **Kalite:** Kaynakta bildirilen maç sayısı ile ayrıştırılan satır sayısını karşılaştır; tarihsiz, takımsız, yinelenen veya yanlış skor biçimli maçları ayır. Pilot dosyası 16 kaynağın beklenen maç sayılarını ayrıştırdı; tarih/takım boşluğu ve yarım skor çifti bulunmadı.
4. **Zaman bilgisi:** Geriye dönük kaynaktan öğrenilen final skorunu, geçmiş maç için o tarihte yayımlanmış bilgi gibi gösterme. İleri testte yalnızca maçtan önce bitmiş maçları özellik olarak kullan; canlı/kadro verisi eklenirse `published_at` gerektir.
5. **Model özellikleri:** Son 5/10 maç, ev/deplasman, rakip gücü, dinlenme, yükselme/düşme, turnuva aşaması, tarafsız saha. Kulüp ve milli takım modellerinin takım kimliği ve güç ölçeği ayrıdır.

## 6. Tahmin sistemi

### 6.1 Tamamlanan ilk model ve ölçüm

[Eğitim kodu](scripts/train_goal_model.py), [model dosyası](data/model/goal_model.json), [maç bazlı backtest](data/model/backtest_predictions.csv) ve [ölçüm raporu](data/model/metrics.json) hazır. Model yalnızca Premier League, Championship, La Liga, Bundesliga, Serie A ve Ligue 1 için çalışıyor; zenginleştirilmiş tabloyu ve hash kontrolünü kullanıyor. 2021/22–2023/24 başlangıç geçmişi, 2024/25 parametre seçimi, 2025/26 dokunulmamış test olarak ayrıldı. İleri yürüyen testte tahminlerden sonra gerçekleşmiş maçlarla takım güçleri güncelleniyor. Aynı gün oynanan maçların sonuçları, o günkü tahminler üretilmeden özelliklere girmiyor. Yeni 2026/27 skorları test sezonundan sonra geldiği için geçmiş test ölçülerini değiştirmedi.

| 2025/26 test ölçüsü | Poisson modeli | Basit lig oranı referansı |
|---|---:|---:|
| Maç | 2.303 | 2.303 |
| 1-X-2 log loss (düşük iyi) | **1,0123** | 1,0750 |
| Çok sınıflı Brier (düşük iyi) | **0,6056** | 0,6504 |

Model ayrıca testte 2,8878 skor dağılımı log loss, 1,2735 toplam gol mutlak hatası ve 0,0161 havuzlanmış kalibrasyon hatası verdi. İlk iki değer farklı hedeflerin ölçüsüdür; bunları 1-X-2 referansı ile doğrudan kıyaslamak doğru olmaz. Altı ligin her birinde 1-X-2 log loss basit lig oranı referansından düşük; ayrıntı ölçüm dosyasında. Bu sonuç, piyasa oranlarını veya daha güçlü harici modelleri geçtiğini **kanıtlamaz**.

[Tahmin komutu](scripts/predict_goal.py), modelin son skor kaydı 14 günden eskiyse, önceki fikstürlerde skor boşsa veya maç sabitlenmiş 2026/27 fikstüründe yoksa tahmin vermeyi varsayılan olarak reddeder. Aynı günün maçları kickoff saati doğrulanmadığından dışarıda. Bundesliga'nın 25 Ekim'e kadar skorları tamamlandığı için 30 Ekim'deki kayıtlı fikstür için araştırma modeli olasılık üretebiliyor; La Liga'nın dört aynı gün sonucu ve diğer dört ligin daha eski boşlukları tamamlanmadan onlar için tahmin açılmaz. `--allow-stale` yalnızca araştırma gösterimi içindir.

- **Referans:** Lig/sezon taban oranları, Elo benzeri takım gücü ve Poisson gol modeli. Kupa/uluslararası maçlarda tarafsız saha ve güç farkı ayrı ele alınır.
- **Sonraki model:** Geçmiş maçlardan kurulan tablo verisinde gradient boosting veya düzenlileştirilmiş hiyerarşik model. 1-X-2 olasılıkları, olası skor dağılımı, toplam gol ve karşılıklı gol tutarlı hesaplanır.
- **Derin öğrenme:** Yalnızca yeterince çok ve homojen olay verisi doğrulanırsa denenir. Şu anki pilot skor dosyasıyla büyük ağ eğitmek için gerekçe yoktur.
- **Kupa sonucu tanımı:** 90 dakika sonucu, uzatma sonrası skor ve penaltı galibi ayrı hedeflerdir. Pilotun kupa skoru doğrulanmadan bahis tipi 1-X-2 etiketine dönüştürülmez.
- **Test:** Sezon sırasına göre ileri yürüyen backtest. Rastgele maç karıştırma yok. Log loss/Brier, kalibrasyon, skor dağılımı ve her müsabaka için ayrı rapor. [Zaman serisi doğrulaması](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) ve [olasılık kalibrasyonu](https://scikit-learn.org/stable/modules/calibration) bu tasarımın dayanaklarıdır.

## 7. Ücretsiz sürüm için yol haritası

| Aşama | Süre tahmini | Somut teslim | Çıkış ölçütü |
|---|---:|---|---|
| A — Açık veri envanteri | 1 hafta | 15 kategori × sezon × alan matrisi, CC0 kaynak listesi | Skor/korner/olay kapsamı ayrı ve kaynaklı |
| B — Skor backfill | 2–3 hafta | Uygun OpenFootball sezonlarının tümünü içeri alan tekrarlanabilir aktarım; 2026/27 fikstürlerinin düzenli takibi | Müsabaka başına kaynak sayımı ve eksik maç raporu |
| C — Düzeltme ve kimlik | 1–2 hafta | Takım alias'ları, playoff/uzatma/penaltı ayrımı, çift kaynak karşılaştırması | 90 dakika etiketleri denetlenmiş, boş sonuçlar ayrılmış |
| D — Referans tahmin | 2 hafta | Kulüp ve milli takım için ayrı Elo/Poisson, olasılıklı skor ve 1-X-2 | Geçmiş sezonlarda ileri yürüyen rapor ve kalibrasyon |
| E — Ürün | 2 hafta | Gelecek maç listesi, maç analizi, olasılıklar, veri tazeliği, kaynak ve model sürümü | Her tahmin tekrar üretilebilir; eksik veri görünür |
| F — Ayrıntılı veri deneyi | Kapsama bağlı | Kısmi açık olay verisinden xG/stil; korner etiketi bulunan müsabakalar | Ayrı lisans ve doluluk matrisi, referansa karşı ölçülmüş kazanım |

Çok sezonlu ilk aktarım, 2026/27 fikstür anlık görüntüsü ve altı lig için referans model hazır. Sıradaki teknik adım **25 Ekim veya öncesine tarihli 140 lig sonucu boşluğunu güvenilir kaynaklarla kapatmak**, 2026/27 UEFA skorlarını bağımsız doğrulamak ve Türkiye liglerine uygun açık kaynak bulmaktır. Ücretsiz kaynak bu ayrıntıları sağlamazsa raporda boş kalır; sahte doluluk veya tahmin üretilmez.

## 8. Hemen görülen veri riskleri

- **Güncellik:** OpenFootball dosyaları topluluk tarafından güncelleniyor; sonuçlar gecikebilir. Pilot Süper Lig 2025/26 dosyasındaki 99/306 skor bunun somut örneğidir.
- **Türkiye 1. Lig:** Bulunan açık 2019/20 dosyası, bugünkü takım ve form modelini tek başına besleyemez.
- **Korner:** Ücretsiz ve açık kapsam teyit edilmeden korner modeli vaat edilemez.
- **Kupalar:** Penaltı sonucunu maç skoru veya 90 dakika galibi saymak ciddi etiket hatası yaratır.
- **Lisans:** StatsBomb ve OpenLigaDB CC0 değildir; ODbL ile zenginleştirilmiş veri ayrı tutulur.
- **Tek kaynak çelişkisi:** UEL 2026/27'de aynı OpenLigaDB maçına iki farklı final skoru girilmiş; kayıt karantinadadır.

## 9. Kaynaklar

- [OpenFootball football.json](https://github.com/openfootball/football.json), [Europe](https://github.com/openfootball/europe), [Champions League](https://github.com/openfootball/champions-league), [Internationals](https://github.com/openfootball/internationals)
- [football-data.org kapsam](https://www.football-data.org/coverage) ve [ücretsiz/ücretli alan ayrımı](https://www.football-data.org/pricing)
- [StatsBomb Open Data koşulları ve veri yapısı](https://github.com/hudl/open-data/blob/master/README.md)
- [OpenLigaDB veri lisansı](https://www.openligadb.de/) ve [API dokümantasyonu](https://api.openligadb.de/index.html)
- [Football-Data.co.uk kullanım açıklaması](https://football-data.co.uk/contact.php)
