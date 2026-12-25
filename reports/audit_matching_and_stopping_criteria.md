# Eşleştirme Denetimi, No-Vig Duyarlılık Analizi ve Proje Durma Kriteri

**Tarih:** 14 Kasım 2026, 01:50 TSİ  
**Amaç:** Veri eşleştirme bütünlüğünün denetlenmesi, İddaa–Pinnacle örtüşmesinin düzeltilmesi, no-vig duyarlılığının ölçülmesi ve projenin sınırlarını belirleyen resmi durma kriterinin kayda geçirilmesi.

> [!CAUTION]
> **Düzeltme (25 Aralık 2026):** Bu rapordaki "yerel İddaa arşivi" gerçek İddaa oranı içermemektedir; fiyatlar modelin kendi
> tahminine %11,5 marj eklenerek üretilmiştir. Bu nedenle:
> - **1.B ve 2. bölüm geçersizdir:** 55 maçlık CLV değerleri İddaa'yı değil, marj eklenmiş modeli Pinnacle ile karşılaştırır. Ortalama CLV'nin marj tabanına oturması da bundandır.
> - **4. bölümdeki durma kararının 1. ve 2. gerekçesi dayanaksızdır** (%11,52 marj ve -%10,34 CLV). Canlı çekilmiş ve maç başlamadan kaydedilmiş 19 kulüp maçında (4–7 Kasım) gerçek İddaa 1X2 marjı ortalama %16,6'dır (en düşük %14,7, en yüksek %19,1). Bu, 1. gerekçeyi zayıflatmaz, güçlendirir; 2. gerekçenin yerine geçecek bir ölçüm yoktur. Kararın geçerliliği proje sahibinin değerlendirmesindedir.
> - 1.A bölümü (615 maçlık Pinnacle testi) etkilenmez.

---

## 1. Veri ve Takım Eşleştirme Denetimi

### A. 615 Maçlık Walk-Forward Kulüp Modeli Testi
Önceki raporda takım adı eşleştirmelerinin sonuçları etkileyip etkilemediği sorusu üzerine kod tabanı ve veritabanı satır satır denetlenmiştir:

> [!IMPORTANT]
> **Protokol Uyarısı (Protokolden Sapma):**
> Ön kayıtlı birincil karar kuralı (`PRE_REGISTRATION_DECISION_RULE.md`), Süper Lig dahil **615 maçlık** tam örneklem üzerinden kilitlenmiştir. Aşağıdaki Süper Lig hariç 545 maçlık inceleme, veri sorununu sonradan gördükten sonra yapılan **post-hoc bir duyarlılık analizidir (protokolden sapmadır)**. Birincil hakem sonucu 615 maçlık testtir.

1. **6 Büyük Avrupa Ligi (545 Maç):**
   - Ligler ve Maç Sayıları (Doğrulanmış):
     - **Championship:** 143 maç
     - **Serie A:** 90 maç
     - **La Liga:** 88 maç
     - **Premier League:** 80 maç
     - **Bundesliga:** 72 maç
     - **Ligue 1:** 72 maç
     - *(Toplam 6 Lig: 545 maç; Süper Lig 70 maç ile birlikte genel toplam tam 615 maçtır. Önceki metin taslağındaki 144, 89, 89, 71 sayıları rapordaki yazım hatasından kaynaklanmış olup, `walk_forward_evaluation_records.csv` kayıtlarında sayılar 143, 90, 88, 80, 72, 72 olarak kayıtlıdır).*
   - **Eşleştirme Yöntemi:** `scripts/evaluate_pinnacle_walk_forward.py` içinde tanımlı `TEAM_MAP` sözlüğü üzerinden **%100 deterministik ve birebir** olarak yapılmıştır. Fuzzy veya kelime benzerliği kullanılmamıştır.
   - **Veritabanı Formatı:** 6 Avrupa liginin tamamında takımların metin olarak ('Brentford FC', 'Valencia CF' vb.) saklandığı ve hiçbir ligde sayısal kimlik kullanılmadığı doğrulanmıştır. 545 maçın tamamında ev sahibi, deplasman, lig ve tarihler tarihsel veritabanıyla eksiksiz eşleşmiştir. **Sıfır (0) takım adı hatası / sıfır kayıp.**
   - **Metrik:** Bu 545 maçta Model Log-Loss `0.98841` vs Pinnacle Shin `0.96940` çıkmış; $\Delta LL = \mathbf{+0.01901}$ ve %95 kümelenmiş bootstrap güven aralığı `[+0.00302, +0.03363]` aralığında kalmıştır. Alt sınır sıfıra yakın (+0.0030) olmakla birlikte **testin ana yönü korunmaktadır**.

2. **Süper Lig Kimlik Eşleştirme Hatası (4 Maçlık Walk-Forward Hatası — Düzeltildi):**
   - Önceki sürümde Süper Lig'deki `ΔLL = +0.0535` farkının tamamının TFF sayısal kulüp kimlikleri (`home_id`/`away_id`) kaynaklı olduğu düşünülmüştü; ancak satır bazlı denetimde 70 maçın **66'sının** önceden üretilmiş `tff_superlig_predictions.csv` dosyasından **doğru takım geçmişiyle** geldiği (`ΔLL = +0.0525`), kimlik eşleştirme hatasının yalnızca 1–2 Kasım 2026 tarihli **4 walk-forward maçında** (`dummy_row` içine kimlik yerine takım adı verilmesi nedeniyle) ortaya çıktığı tespit edilmiştir.
   - `scripts/evaluate_pinnacle_walk_forward.py` içinde `league_name_to_id` eşlemesi eklenerek bu 4 maç düzeltilmiş, Süper Lig $\Delta LL$'si `+0.0535` $\rightarrow$ **`+0.0467`**, 615 maçlık genel $\Delta LL$ ise `+0.02294` $\rightarrow$ **`+0.02217`** (%95 GA: `[+0.00594, +0.03664]`) olarak güncellenmiştir. Ana karar (`DESTEKLENMEZ`) değişmemiştir.

### B. İddaa – Pinnacle Örtüşmesi Düzeltmesi (86 $\rightarrow$ 55 Maç)
- İlk taramada `crosscheck_pinnacle_iddaa.py` betiğindeki basit kelime eşleştirme kuralı, "FC", "FK", "City", "United" gibi jenerik kısaltmalar nedeniyle 31 alakasız maçı eşleştirmiştir.
- Jenerik takılar filtrelenip sıkı (strict) doğrulama yapıldığında, yerel İddaa arşivi (`data/market_odds/`) ile TipsAudit Pinnacle kapanışı arasında **kesin ve temiz eşleşen maç sayısı 55'tir (165 adet 1X2 seçimi).**

---

## 2. No-Vig Duyarlılık Analizi (55 Maç, 165 Seçim)

Pozitif CLV seçimlerinin uzun şanslara (underdogs/draws) kayması durumunda marj arındırma modelinin duyarlılığı test edilmiştir. 55 maç için **Shin**, **Power (k-faktörü)** ve **Orantılı (Proportional)** yöntemleri kıyaslanmıştır:

| Metrik | Shin No-Vig | Power Method | Orantılı (Proportional) |
| :--- | :---: | :---: | :---: |
| **Ortalama CLV** | **-%10.34** | **-%10.52** | **-%9.91** |
| **Medyan CLV** | **-%10.09** | **-%10.02** | **-%9.55** |
| **CLV > %0 Seçim Sayısı** | **33 / 165 (%20.0)** | **33 / 165 (%20.0)** | **34 / 165 (%20.6)** |
| **CLV > +%3 Seçim Sayısı** | **26 / 165 (%15.8)** | **26 / 165 (%15.8)** | **26 / 165 (%15.8)** |
| **CLV > +%5 Seçim Sayısı** | **21 / 165 (%12.7)** | **21 / 165 (%12.7)** | **21 / 165 (%12.7)** |

**Çıkarım:**
- Ortalama CLV her üç yöntemde de teorik marj tabanına (İddaa marjı %11.52 iken $1 / 1.1152 - 1 \approx -\%10.33$) tam olarak oturmaktadır.
- Pozitif seçim sayısı yöntemler arasında neredeyse hiç değişmemektedir (%20.0 vs %20.6).
- **Gürültü Uyarısı:** 33 pozitif seçimde gerçekleşen +0.65 birimlik net kârın standart sapması $\approx \pm 10$ birimdir. Bu rakam istatistiksel olarak tamamen gürültüden ibarettir, raporda bir başarı veya kenar (edge) olarak kullanılamaz.
- 55 maç bağımsız değildir; tamamı 30 Ekim – 2 Kasım 2026 tarihlerindeki tek bir hafta sonu kümesine aittir.

---

## 3. Canlı Keskin Referans Kaynağı Durumu ve Veri İncelemesi

Kâğıt üzerinde takip (paper trading) veya bir piyasa değer radarı kurabilmek için karar anında eşzamanlı keskin bir referans gereklidir. Yapılan web doğrulamaları ve teknik inceleme:

1. **Ticari Oran Toplayıcılar (The Odds API - 14 Kasım 2026 Doğrulaması):**
   - URL: `https://the-odds-api.com/` (ve `https://the-odds-api.com/#pricing`)
   - The Odds API, `region=eu` altında Pinnacle oranlarını sağlamaktadır.
   - Ücretsiz Starter katmanı aylık 500 istek ile sınırlıdır (günde ~16 istek; sürekli tarama için yetersizdir).
   - Düzenli tarama için gereken 20K istek planı aylık $30 seviyesindedir.
   - *Gecikme (Latency) Analizi:* Toplayıcıların birkaç dakikalık önbellek gecikmesi maçtan saatler önceki oran karşılaştırmaları için bir engel teşkil etmez; bu gecikme yalnızca başlama vuruşuna dakikalar kala veya canlı haber arbitrajı için sorun yaratır.
2. **Yasal Çerçeve ve Yabancı Bürolar (7258 & 5651 Sayılı Kanunlar):**
   - 7258 sayılı *Futbol ve Diğer Spor Müsabakalarında Bahis ve Şans Oyunları Düzenlenmesi Hakkında Kanun* (md. 5) uyarınca Türkiye'de yalnızca Spor Toto teşkilatına bağlı yasal bayiler (İddaa vb.) yetkilidir.
   - Yabancı bahis siteleri ve bahis borsaları (Betfair vb.) yerel lisansa sahip değildir ve 5651 sayılı Kanun (md. 8/1-a-4) kapsamında BTK tarafından idari/yargı kararlarıyla erişim engeline tabidir.

---

## 4. Durma Kararının Dürüst Gerekçesi (Stopping Criterion)

> [!IMPORTANT]
> **Gerekçe Kaymasının Açıkça Belgelenmesi:**
> Başlangıçta durma gerekçesi *"keskin referans kaynağının bulunamaması"* olarak tanımlanmıştı. Ancak The Odds API'de $30/aylık bir planla Pinnacle verisinin erişilebilir olduğu doğrulandığından, bu koşul artık teknik bir imkansızlık teşkil etmemektedir.
> 
> Ayrıca "değer radarı" hipotezi kendi zayıf Poisson modelimizi değil, doğrudan Pinnacle'ı referans aldığı için, kulüp modelimizin başarısızlığı radar hipotezini tek başına çürütmez.
> 
> **Gerçek Durma Gerekçesi:**
> Durma kararı **teknik bir veri imkânsızlığı değil; rasyonel bir çaba, maliyet ve getiri beklentisi kararıdır**:
> 1. İddaa'nın perakende marjı ortalama **%11.52** olarak ölçülmüştür. Tipik bir bahsin negatif getiri tabanı yaklaşık -%10.3'tür.
> 2. Temiz 55 maçlık İddaa–Pinnacle örtüşmesinde ortalama CLV **-%10.34** çıkmış, gerçekleşen sonuçlar gürültü sınırında kalmış ve tek bir hafta sonu verisi perakende büroda sürdürülebilir bir pozitif beklenti (edge) göstermemiştir.
> 3. Bu zayıf beklenti tabanına rağmen ücretli API aboneliği başlatıp yeni bir alt-hipotez kovalamak yerine, süreci sınırlandırmak rasyonel bir projedir.
> 
> **Kapanış Protokolü:**
> 1. **Hafta Sonu Kayıtları (14–16 Kasım):** Uluslar Ligi'nde kalan maçlar için 16 otomatik Windows zamanlayıcı görevi kayıtları arşivleyecek ve maç bitimlerinde betimleyici rapor dosyaya eklenecektir.
> 2. **Canlı Sinyal Hedefinin Kapatılması:** Ücretli veri toplayıcı abonelikleri ve doğrulanmamış getiri varsayımları peşinde koşulmayacak; canlı sinyal üretme hedefi bu noktada resmen sonlandırılacaktır.
> 3. **Nihai Çıktı:** Proje, yeni varsayımlar eklenmeksizin, zaman damgalı ve git'te kayıtlı ön protokollerle denetlenebilir bir **"Spor Bahisleri Değerlendirme ve Denetim Altyapısı" (Sports Betting Audit & Evaluation Pipeline)** olarak dondurulacaktır.
