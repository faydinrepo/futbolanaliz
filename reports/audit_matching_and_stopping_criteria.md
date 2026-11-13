# Eşleştirme Denetimi, No-Vig Duyarlılık Analizi ve Proje Durma Kriteri

**Tarih:** 14 Kasım 2026, 01:50 TSİ  
**Amaç:** Veri eşleştirme bütünlüğünün denetlenmesi, İddaa–Pinnacle örtüşmesinin düzeltilmesi, no-vig duyarlılığının ölçülmesi ve projenin sınırlarını belirleyen resmi durma kriterinin kayda geçirilmesi.

---

## 1. Veri ve Takım Eşleştirme Denetimi

### A. 615 Maçlık Walk-Forward Kulüp Modeli Testi
Önceki raporda takım adı eşleştirmelerinin sonuçları etkileyip etkilemediği sorusu üzerine kod tabanı ve veritabanı satır satır denetlenmiştir:

1. **6 Büyük Avrupa Ligi (545 Maç):**
   - Ligler: Premier League (80), Championship (144), La Liga (89), Serie A (89), Bundesliga (72), Ligue 1 (71).
   - Eşleştirme Yöntemi: `scripts/evaluate_pinnacle_walk_forward.py` içinde tanımlı `TEAM_MAP` sözlüğü üzerinden **%100 deterministik ve birebir** olarak yapılmıştır. Fuzzy veya kelime benzerliği kullanılmamıştır.
   - **Sonuç:** 545 maçın tamamında ev sahibi, deplasman, lig ve tarih tarihsel veritabanıyla eksiksiz eşleşmiştir. **Sıfır (0) takım adı hatası / sıfır kayıp.**
   - **Metrik:** Bu 545 maçta Model Log-Loss `0.98841` vs Pinnacle Shin `0.96940` çıkmış; $\Delta LL = \mathbf{+0.01901}$ ve %95 kümelenmiş bootstrap güven aralığı tamamen pozitif kalmıştır (`[+0.00302, +0.03363]`). Modelin Pinnacle kapanışını yenemediği bulgusu eşleştirme hatasından bağımsız olarak sağlamdır.

2. **Süper Lig (70 Maç):**
   - Yapılan incelemede, tarihsel Süper Lig dosyasında (`data/model/tff_superlig_backtest.csv`) takımların isim yerine TFF sayısal kulüp kimlikleriyle (örn. '3590', '3591') saklandığı tespit edilmiştir.
   - Bu durum modelin takımlara ait geçmişi okuyamamasına ve lig ortalaması öncülüne (prior) dönmesine yol açmış, Süper Lig'deki $\Delta LL$'yi +0.053'e yükseltmiştir.
   - Ancak yukarıda belirtildiği üzere, Süper Lig analizden tamamen çıkarıldığında dahi sonuç değişmemektedir.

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

## 3. Canlı Keskin Referans Kaynağı Durumu ve Prospektif Uygulanamazlık

Kâğıt üzerinde takip (paper trading) veya canlı sinyal motoru kurabilmek için karar anında keskin bir referans gereklidir. Yapılan piyasa ve teknik fizibilite incelemesi:

1. **Pinnacle API:**
   - Türkiye'den doğrudan erişim yasal ve teknik olarak engellidir (BTK IP blokajı).
   - Resmi API erişimi için minimum 500$ ve üzeri aylık bahis hacmi şartı koşulmaktadır.
2. **Betfair Exchange API:**
   - Betfair Türkiye'de lisanslı değildir; hesap açılışı ve API erişimi kapalıdır.
3. **Üçüncü Parti Toplayıcılar (The Odds API vb.):**
   - Ücretsiz katmanda Pinnacle bulunmamakta, gecikmeli (5-15 dakika) veri sunulmaktadır. Gecikmeli veriyle "hantallık/gecikme (latency)" ticareti yapılamaz.
4. **Sonuç:**
   - Karar anında kullanılabilecek, zaman damgalı, keskin, erişilebilir ve yasal bir canlı oran akışı **mevcut değildir**.
   - Canlı keskin referans olmaksızın "İddaa küresel piyasayı geç takip ediyor" hipotezi ampirik olarak test edilemez.
   - Dolayısıyla gerçek zamanlı veya prospektif bir değer/sinyal motoru inşa etmek eldeki imkanlarla mümkün değildir.

---

## 4. Resmi Proje Durma Kriteri (Stopping Criterion)

Sürekli yeni alt-hipotezler türeterek döngüye girmeyi engellemek amacıyla aşağıdaki durma kuralı kesin olarak belirlenmiştir:

> [!IMPORTANT]
> **Durma Protokolü:**
> 1. **Hafta Sonu Kayıtları (14–16 Kasım):** Uluslar Ligi'nde kalan 10 maç için kurulan 16 adet Windows Task Scheduler görevi otomatik olarak çalışacak ve kapanış snapshot'larını kaydedecektir.
> 2. **Final Betimleyici Rapor:** Maçlar tamamlandığında sonuçlar betimleyici olarak raporlanacaktır (kupon kârı/ROI iddiaları olmaksızın).
> 3. **Projenin Kapatılması:** Zaman damgalı, erişilebilir keskin bir piyasa veri akışı bulunmadığı için canlı sinyal üretme hedefi **resmen sonlandırılacaktır**.
> 4. **Nihai Çıktı:** Proje, yeni varsayımlar eklenmeksizin, bilimsel olarak test edilmiş, ön kayıtlı ve denetlenebilir bir **"Spor Bahisleri Değerlendirme ve Denetim Altyapısı" (Sports Betting Audit & Evaluation Pipeline)** olarak dondurulacak ve arşivlenecektir.
