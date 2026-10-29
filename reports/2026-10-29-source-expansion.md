# 29 Ekim 2026: UEFA ve olay havuzunun genişlemesi

## Eklenen veri

UEFA lig aşamasındaki 17 boş Conference League skoru, izinli SportScore API'sindeki takım/tarih/turnuva/bitmiş maç eşleşmesiyle dolduruldu. AZ–Hapoel Beer Sheva kaydında OpenLigaDB'nin 2-1 ve 0-0 adayları ayrı kanıt olarak korundu; SportScore 2-1 verdiği için kaynaklar arası kararla 2-1 kabul edildi. Kaynakların üst veri kökeninin birbirinden bağımsız olduğu kanıtlanmadı.

[data/uefa_curated_report.json](../data/uefa_curated_report.json): 396 fikstür, 144 skorlu maç; 29 Ekim öncesine tarihli boş skor sıfır. Bunların 126'sı önceki tek kaynaklı sonuçlardır. Yeni 18 kayıtta kaynak SHA-256, API URL, gözlem zamanı ve açık takım ad eşlemesi saklandı. ODbL kaynak tablosu değiştirilmedi; birleştirilmiş tablo ayrı ve yereldir. 18 hedef maçın başlama saatleri de karşılaştırıldı; fark bulunmadı. Eski ve yeni saatler raporda birlikte tutulur.

Kapsamlı Türkiye ligi raporu yeni UEFA tablosunu kullanır. Kaynak veya model sürümü uyuşmazsa durur. SportScore ham yanıtlarının ve toplu birleşik tablonun yeniden dağıtımı yapılmaz; yerel önbellekler gitignore altında tutulur. Atıf her veri gösteren raporda korunur.

## Korner, xG ve şut

[StatsBomb olay tablosu](../data/validation/statsbomb/event_corpus.csv) 34 maçlık Bundesliga örneğinden 181 maça genişledi: Dünya Kupası 2022 64/64, Copa America 2024 32/32, EURO 2024 51/51, Bundesliga 2023/24 34 maç. **147 yeni maçın olayları eklendi.** Tüm olay dosyaları hash ile sabitlendi; kayıp veya dışlanan maç yok.

Maç kimlikleri, kadrolar, iki normal devrenin bitişi, yinelenen olaylar ve olaylardan sayılan goller kaynak sonuçlarıyla denetlendi. Uzatma/penaltı serisi skorları 90 dakika verisine karıştırılmadı. Beş maçta gösterilen final skoru ile olaylardan çıkarılan 90 dakika skoru farklıdır ve ayrı alanlarda durur. Korner hedefi, StatsBomb'un Corner türündeki pas sayımıdır; bahis sağlayıcılarının sonuçlandırma kuralıyla eşdeğer olduğu varsayılmaz.

Kaynak: [StatsBomb Open Data](https://github.com/hudl/open-data). Bu veri araştırma içindir; yayımlanan araştırmada StatsBomb atfı ve resmî logo kullanımı gerekir. Yeni olaylar hâlen geçmiş turnuva verisidir; 2026/27 lig korner kapsamını tamamlamaz. Ana skor modeline otomatik katsayı eklenmedi.

TheSportsDB güncel örneği de beş lige genişletildi: 13 maç, 65 alan, 6 maçta sağlayıcı xG. Korner alanı bu yanıtların hiçbirinde yok; bilinmeyen değerler sıfır kabul edilmedi. Yeniden çalıştırma eski örnekleri silmez.

## Kaynak araştırması

- SportScore: [API koşulları](https://sportscore.com/developers/terms/) yerel önbellek ve türetilmiş analitiğe izin verir; atıf şartı ve toplu yeniden dağıtım kısıtı kaydedildi. Güncel altı lig maçının ayrıntısı ayrıca denendi; stats alanları boştu. İki UEFA maçında sınırlı istatistik vardı; korner değeri bulunmadı.
- Sportmonks: [resmî ücretsiz plan kapsamı](https://www.sportmonks.com/faq/) Danimarka/İskoçya ligleriyle sınırlı; hedef ligleri ücretsiz tamamlayan kaynak gibi sayılmadı.
- API-Football: [resmî belge](https://www.api-football.com/news/post/how-to-get-all-data-from-a-league-with-api-football) 2026 ücretsiz planında 2022–2024 sezonlarıyla sınırlı erişim açıklıyor; 2026/27 korner kaynağı olarak sayılmadı. Hesap anahtarı gerekir.
- Open-matchday: kendi [kaynak listesi](https://github.com/oladeeayo/open-matchday/blob/master/LEAGUE_INDEX.md) football-data.co.uk, ESPN ve Soccerway kökenlerini gösteriyor. Depoda ücretsiz bulunması, üst kaynakların model kullanım hakkını doğrulamadığından otomatik eğitime alınmadı.
- UEFA doğrudan: kullanım koşullarındaki otomatik toplama/model geliştirme kısıtı nedeniyle veri havuzuna aktarılmadı.

## Yeniden üretim ve kontroller

```powershell
python scripts/build_uefa_sportscore.py
python scripts/build_uefa_sportscore.py --fetch-missing
python scripts/build_statsbomb_corpus.py --fetch-missing
python scripts/build_statsbomb_corpus.py
python scripts/fetch_current_event_stats.py --max-events 20 --per-league 2
python -B -m unittest discover -s tests
```

141 test geçti. UEFA tarafında sıfır skor, yanlış takım/tarih/turnuva, eksik skor, saat dilimi ve gelecekte sonuç reddi denendi. Olay ayrıştırmasında uzatma, penaltı serisi, kendi kalesine gol, eksik devre ve skor çatışması sınandı. Kapsamlı 30 Ekim Konyaspor–Galatasaray raporu normal modda çalıştı ve kaynak atfı çıktı içinde doğrulandı. Tam olay havuzu yeniden indirme yapmadan çevrimdışı üretildi.

Güncel korner kapsamı ve yeni verinin ayrı ileri testleri açık iştir. Yeni UEFA skorları lig modellerinin eğitimine karıştırılmadı; yeni bir UEFA tahmin modeli etkinleştirilmedi.

<a href="https://sportscore.com/" rel="dofollow" title="Sports data by SportScore">Powered by SportScore</a>
