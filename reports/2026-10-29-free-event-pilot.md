# 29 Ekim: güncel olay istatistiği pilotu

TheSportsDB resmî ücretsiz API uç noktasından, 28 Ekim 2026 tarihli beş Serie A maçının 25 istatistik alanı ayrı tabloya eklendi: data/validation/free_event_pilot/current_statistics.csv.

İki maçta provider expected_goals alanı mevcut: Parma–Udinese 1,20–1,43; Venezia–Inter 1,67–2,39. Beş maçta ceza sahası içi/dışı şut alanları var. Korner alanı hiçbir yanıtta yok; eksik alanlar sıfır sayılmıyor. Ücretsiz uç nokta maç başına beş alanla sınırlı olduğundan bunlar tam maç istatistiği değildir. xG hesaplama yöntemi ve üst veri kökeni bilinmiyor; diğer sağlayıcılarla aynı tanım varsayılmıyor.

Her yanıt SHA-256, çekim saati, API URL ve koşul bağlantısıyla sabitlendi. İstatistik event ID değeri daha önce takım/tarih/lig/sezon/FT eşleşmesinden geçen skor kaydına bağlanıyor. Veri ana skor modelinde etkinleştirilmedi. Yeniden çalıştırma önbellekten aynı tabloyu üretir:

`python scripts/fetch_current_event_stats.py --max-events 5`

UEFA için üç ODbL kaynak 29 Ekim'de yenilendi; 126 sonuç, 17 boş Konferans Ligi skoru ve bir çelişkili UEL sonucu değişmedi. İki TheSportsDB UEFA eşleştirme denemesi boş döndü; sonuç eklenmedi. UEFA sitesinin 6.2 maddesindeki otomatik toplama/model kullanım yasağı nedeniyle UEFA sayfalarından veri havuzu kurulmadı. Kaynak kararı source_assessment.json içinde saklanıyor. Güncel UEFA tahmini açılmadı.
