# 13 Kasım 2026 Uluslar Ligi Gece 1 Maç Sonuçları ve Kapanış Hattı Değerlendirme Raporu

**Protokol:** [PRE_REGISTRATION_NATIONAL_EVALUATION.md](file:///c:/Users/Furkan/Documents/ChatGPT/idd/PRE_REGISTRATION_NATIONAL_EVALUATION.md) (Commit `a733fb3`)  
**Kilitli Tahmin Dosyası:** [pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json) (Commit `8574c57`)  
**Kapanış Snapshot:** `2026-11-13_22h40` (T-5 dakika)  
**Tarih / Saat:** 14 Kasım 2026, 00:37 TSİ  
**Örneklem:** $N = 2$ maç (Hollanda vs Yunanistan, Sırbistan vs Almanya)  

---

## 1. Yönetici Özeti ve Temel Bulgular

13 Kasım 2026 22:45 TSİ seansında oynanan 2 UEFA Uluslar Ligi karşılaşması tamamlanmış ve maç öncesinde kilitlenen tahminler ([pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json)), başlama vuruşundan 5 dakika önce çekilen İddaa kapanış çizgisinin Shin no-vig olasılıklarıyla karşılaştırılmıştır.

> [!IMPORTANT]
> **Ön Kayıt Kuralı Uyarınca:**
> $N = 2$ maç istatistiksel genelleme veya hipotez testi için yetersiz güçtedir. Bu rapor yalnızca betimleyici (descriptive) bir gözlemdir. Protokol gereği kupon kar/zararı veya bahis getiri oranı (ROI) raporlanmamıştır; değerlendirme **1X2 Çok Sınıflı Log-Loss** ve **Brier Skoru** üzerinden yapılmıştır.

### Özet Metrik Tablosu

| Metrik | Model Ortalama | Piyasa Kapanış (Shin) | Fark ($\Delta = \text{Model} - \text{Piyasa}$) | Yorum |
| :--- | :---: | :---: | :---: | :--- |
| **1X2 Log-Loss** | **0.4008** | **0.2818** | **+0.1190** | Piyasa kapanış çizgisi ortalamada daha keskin ve düşük hata üretti. |
| **1X2 Brier Skoru** | **0.1782** | **0.0980** | **+0.0802** | Piyasa olasılıklarının karesel hatası daha düşük. |
| **2.5 Gol Ü/A Log-Loss** | 0.2397 | 0.3698 | -0.1301 | 2 maç da 2.5 Üst bitti (5-0 ve 1-3). |
| **KG Var/Yok Log-Loss** | 0.5084 | 0.8040 | -0.2956 | 1 maç KG Yok (5-0), 1 maç KG Var (1-3). |

---

## 2. Maç Bazlı Ayrıntılı Karşılaştırma

### Maç 1: Hollanda 5 – 0 Yunanistan
- **Gerçekleşen Skor:** 5–0 (Sonuç: MS 1, 2.5 Üst, KG Yok)
- **Model Tahmini (Kilitli):** MS1 %80.9 \| Beraberlik %12.4 \| MS2 %6.7 (Beklenen Goller: xG 2.40 – 0.44)
- **Piyasa Kapanışı (22:40 Shin):** MS1 %67.9 \| Beraberlik %18.0 \| MS2 %14.0 (Ham Oranlar: 1.34 / 4.38 / 5.38)
- **Olasılık Karşılaştırması:**
  - Model, Hollanda galibiyetine piyasadan %13.0 daha yüksek olasılık atamıştı (%80.9 vs %67.9).
  - Hollanda'nın 5-0'lık ezici galibiyetiyle sonuçlanan bu maçta, yüksek olasılık atayan model daha düşük log-loss kaydetti:
    - **1X2 Log-Loss:** Model `0.2123` vs Piyasa Shin `0.3865` ($\Delta LL = \mathbf{-0.1742}$)
    - **Brier Skoru:** Model `0.0565` vs Piyasa Shin `0.1549` ($\Delta Brier = \mathbf{-0.0985}$)
  - 2.5 Üst Log-Loss: Model `0.2960` vs Piyasa `0.4140` ($\Delta LL = -0.1180$)
  - KG V/Y Log-Loss: Model `0.7818` vs Piyasa `0.8926` ($\Delta LL = -0.1109$)

---

### Maç 2: Sırbistan 1 – 3 Almanya
- **Gerçekleşen Skor:** 1–3 (Sonuç: MS 2, 2.5 Üst, KG Var)
- **Model Tahmini (Kilitli):** MS1 %25.8 \| Beraberlik %18.7 \| MS2 %55.5 (Beklenen Goller: xG 1.34 – 1.98)
- **Piyasa Kapanışı (22:40 Shin):** MS1 %5.4 \| Beraberlik %10.9 \| MS2 %83.8 (Ham Oranlar: 10.70 / 5.35 / 1.10)
- **Olasılık ve Değer Sapması Analizi:**
  - Gün içinde motorun ürettiği sahte "+%131 EV Sırbistan" uyarısı, modelin Almanya'ya yalnızca %55.5 şans verip Sırbistan'a %25.8 ihtimal tanımasından kaynaklanıyordu.
  - Oysa piyasa Almanya'yı kapanışta %83.8 adil olasılıkla ağır favori olarak fiyatlamıştı (oran 1.10).
  - Almanya maçı 3-1 kazandı. Piyasanın keskin %83.8'lik ataması, modelin zayıf %55.5'lik atamasını Log-Loss tarafında ezdi:
    - **1X2 Log-Loss:** Model `0.5893` vs Piyasa Shin `0.1772` ($\Delta LL = \mathbf{+0.4121}$, piyasa lehine devasa fark)
    - **Brier Skoru:** Model `0.2999` vs Piyasa Shin `0.0411` ($\Delta Brier = \mathbf{+0.2589}$)
  - Bu tek maç, modelin Sırbistan/Almanya dengesinde piyasadan ne kadar kopuk olduğunu ve üretilen yüksek EV yüzdelerinin "avantaj" değil, **kalibrasyonsuzluk / piyasa bilgisinden yoksunluk** olduğunu açıkça gösterdi.

---

## 3. Metodolojik Çıkarımlar

1. **"Yüksek EV" Yanılsamasının Doğrulanması:**
   - İlk sohbette tartışılan "+%131 Sırbistan EV" iddiası, modelin piyasanın 10.70'e açtığı bir sonuca gereksiz yüksek olasılık (%25.8) uydurmasından ibaretti. Gerçekleşen sonuçta piyasa kapanışı haklı çıktı ve model 0.4121 log-loss cezası yedi.
   - Bu durum, kulüp modelinde 615 maçlık testte görülen sonucun ($\Delta LL = +0.02294$) milli maç tarafında da geçerli olduğuna dair ilk gözlemsel kanıttır.

2. **Altyapı ve Veri Boru Hattının Başarısı:**
   - Maç öncesi tahmin kilitleme (`pre_kickoff_predictions_locked.json`),
   - Otomatik Windows Zamanlayıcı snapshot'ları (13:30, 21:58, 22:15, 22:40),
   - T-5m kapanış oranlarının sıfır kayıpla çekilmesi,
   - Maç sonrası hatasız otomatik sonuç eşleştirme adımları
   tamamen bağımsız ve denetlenebilir şekilde işlemiştir.

---

## 4. 14 Kasım Cumartesi Programı ve Hazırlık

Kalan 10 maçın takibi için sistem devrededir:
- **17:00:** T-3h Erken Çekim (Norveç vs Galler & Gürcistan vs Macaristan)
- **19:30:** T-30m Kapanış (20:00 maçları için)
- **19:45:** T-3h Erken Çekim (22:45 Portekiz & Romanya maçları için)
- **22:15 & 22:40:** T-30m & T-5m Kapanış (22:45 maçları için)
