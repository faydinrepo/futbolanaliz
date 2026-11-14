# 14 Kasım 2026 Uluslar Ligi Gece 2 Maç Sonuçları ve Kapanış Hattı Değerlendirme Raporu

**Protokol:** [PRE_REGISTRATION_NATIONAL_EVALUATION.md](file:///c:/Users/Furkan/Documents/ChatGPT/idd/PRE_REGISTRATION_NATIONAL_EVALUATION.md) (Commit `a733fb3`)  
**Kilitli Tahmin Dosyası:** [pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json) (Commit `8574c57`)  
**Kapanış Snapshot'ları:** `2026-11-14_22h40` (T-5 dakika) ve `2026-11-14_02h05`  
**Tarih / Saat:** 15 Kasım 2026, 01:50 TSİ  
**Gece 2 Örneklemi:** $N = 3$ maç (Portekiz vs Danimarka, Norveç vs Galler, Avusturya vs İrlanda)  
**Kümülatif Örneklem (Gece 1 + Gece 2):** $N = 5$ maç  

---

## 1. Yönetici Özeti ve Temel Bulgular

14 Kasım 2026 seansında oynanan UEFA Uluslar Ligi karşılaşmaları tamamlanmış ve maç öncesinde kilitlenen tahminler, İddaa kapanış çizgisinin Shin no-vig olasılıklarıyla karşılaştırılmıştır.

> [!IMPORTANT]
> **Ön Kayıt Kuralı Uyarınca:**
> $N = 3$ (kümülatif $N = 5$) maç istatistiksel genelleme veya hipotez testi için yetersiz güçtedir. Bu rapor yalnızca betimleyici (descriptive) bir gözlemdir. Protokol gereği kupon kar/zararı veya getiri oranı (ROI) raporlanmamıştır; değerlendirme **1X2 Çok Sınıflı Log-Loss** ve **Brier Skoru** üzerinden yapılmıştır.

### Özet Metrik Tablosu

| Metrik | Gece 2 Model | Gece 2 Piyasa (Shin) | Gece 2 Fark ($\Delta LL$) | Kümülatif Model ($N=5$) | Kümülatif Piyasa ($N=5$) | Kümülatif Fark ($\Delta LL$) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1X2 Log-Loss** | **0.8574** | **0.8140** | **+0.0434** | **0.6747** | **0.6011** | **+0.0736** |
| **1X2 Brier Skoru** | **0.4839** | **0.4670** | **+0.0169** | **0.3616** | **0.3194** | **+0.0422** |

*(Not: Pozitif $\Delta$ değeri, piyasa kapanış çizgisinin modelden daha düşük hata / daha yüksek keskinlik ürettiğini gösterir).*

---

## 2. Maç Bazlı Ayrıntılı Karşılaştırma

### Maç 1: Portekiz 1 – 4 Danimarka
- **Gerçekleşen Skor:** 1–4 (Sonuç: MS 2, 2.5 Üst, KG Var)
- **Model Tahmini (Kilitli):** MS1 %71.9 \| X %15.7 \| MS2 %12.5
- **Piyasa Kapanışı (22:40 Shin):** MS1 %61.2 \| X %21.0 \| MS2 %17.8 (Ham Oranlar: 1.48 / 3.88 / 4.45)
- **Metrikler:**
  - Danimarka'nın sürpriz galibiyetinde, piyasa kapanışı Danimarka'ya %17.8 şans verirken model yalnızca %12.5 vermişti.
  - **1X2 Log-Loss:** Model `2.0826` vs Piyasa Shin `1.7253` ($\Delta LL = \mathbf{+0.3573}$, piyasa lehine belirgin fark)
  - **Brier Skoru:** Model `1.3075` vs Piyasa Shin `1.0944` ($\Delta Brier = \mathbf{+0.2132}$)
  - 2.5 Üst Log-Loss: Model `0.2601` vs Piyasa `0.4465` ($\Delta LL = -0.1864$)
  - KG V/Y Log-Loss: Model `0.4179` vs Piyasa `0.4913` ($\Delta LL = -0.0734$)

### Maç 2: Norveç 3 – 1 Galler
- **Gerçekleşen Skor:** 3–1 (Sonuç: MS 1, 2.5 Üst, KG Var)
- **Model Tahmini (Kilitli):** MS1 %79.3 | X %11.8 | MS2 %8.9 (Model skor projeksiyonunda "3-1" ilk sıradaydı)
- **Piyasa Erken Snapshot'ı (02:05 Shin, T-18s):** MS1 %84.3 | X %10.4 | MS2 %5.2 (Ham Oranlar: 1.09 / 6.59 / 10.70)
  *(Not: 19:30 kapanış görevi bilgisayar uyku modunda olduğu için çalışamamış ve 21:51'de 0xC000013A hatasıyla sonlanmıştır. Bu nedenle bu maç gerçek bir kapanış hattı değil, T-18s erken bülten çizgisi olarak kaydedilmiştir.)*
- **Metrikler:**
  - Norveç galibiyetinde her iki taraf da güçlü favori ataması yapmış, erken bülten çizgisi %84.3 ile modele göre daha yüksek güven sergilemiştir.
  - **1X2 Log-Loss:** Model `0.2319` vs Piyasa Shin `0.1703` ($\Delta LL = \mathbf{+0.0616}$, piyasa lehine)
  - **Brier Skoru:** Model `0.0647` vs Piyasa Shin `0.0381` ($\Delta Brier = \mathbf{+0.0265}$)
  - 2.5 Üst Log-Loss: Model `0.1528` vs Piyasa `0.3051` ($\Delta LL = -0.1523$)
  - KG V/Y Log-Loss: Model `0.3600` vs Piyasa `0.6895` ($\Delta LL = -0.3296$)

### Maç 3: Avusturya 1 – 0 İrlanda Cumhuriyeti
- **Gerçekleşen Skor:** 1–0 (Sonuç: MS 1, 2.5 Alt, KG Yok)
- **Model Tahmini (Kilitli):** MS1 %77.3 \| X %14.8 \| MS2 %7.9
- **Piyasa Kapanışı (22:40 Shin):** MS1 %57.9 \| X %24.8 \| MS2 %17.3 (Ham Oranlar: 1.56 / 3.36 / 4.57)
- **Metrikler:**
  - Avusturya tek golle (79' Kalajdzic) kazanmıştır. Model Avusturya'ya %77.3 ile piyasadan (%57.9) çok daha agresif şans verdiği için 1X2 tarafında daha düşük log-loss almıştır:
    - **1X2 Log-Loss:** Model `0.2575` vs Piyasa Shin `0.5462` ($\Delta LL = \mathbf{-0.2887}$, model lehine)
    - **Brier Skoru:** Model `0.0796` vs Piyasa Shin `0.2685` ($\Delta Brier = \mathbf{-0.1889}$)
  - **Gol Pazarları:** Ancak maç 1-0 kısır bittiği için modelin agresif hücum varsayımları gol pazarlarında cezalandırılmıştır:
    - 2.5 Alt Log-Loss: Model `1.1187` vs Piyasa `0.6572` ($\Delta LL = \mathbf{+0.4615}$, piyasa ezdi)
    - KG Yok Log-Loss: Model `0.7107` vs Piyasa `0.6822` ($\Delta LL = \mathbf{+0.0285}$, piyasa daha iyi)

---

## 3. Metodolojik Çıkarımlar ve Kümülatif Tablo

İlk iki gecede tamamlanan maçlar incelendiğinde:
- **Tüm Sonuçlanan Maçlar ($N = 5$, Norveç T-18s Dahil):**
  - 1X2 Log-Loss: Model `0.6747` vs Piyasa Shin `0.6011` ($\Delta LL = \mathbf{+0.0736}$)
  - 1X2 Kafa Kafaya: Piyasa **3 maçta** daha iyi (Sırbistan, Portekiz, Norveç), Model **2 maçta** daha iyi (Hollanda, Avusturya).
- **Salt Kapanış Hattı ($N = 4$, Norveç Hariç):**
  - 1X2 Log-Loss: Model `0.7854` vs Piyasa Shin `0.7088` ($\Delta LL = \mathbf{+0.0766}$)
  - 1X2 Kafa Kafaya: Piyasa **2 maçta** daha iyi (Sırbistan, Portekiz), Model **2 maçta** daha iyi (Hollanda, Avusturya).
- **İstatistiksel Güç Uyarısı:**
  - $N=4$ veya $N=5$ maçlık örneklemler hiçbir istatistiksel genelleme gücüne sahip değildir. Güven aralığı sıfırı kapsar ve sonuçlar saf betimleyicidir.
  - Gol pazarlarında (Ü/A ve KG) modelin görünürdeki başarısı, örneklemin yüksek skorlu maçlara denk gelmesinden (toplam goller: 5, 4, 5, 4, 1) kaynaklanmaktadır; bu bir bulgu değil, küçük örneklem varyansıdır.

---

## 4. Pazar (15 Kasım) Programı

15 Kasım Pazar seansında kalan kilitli maçlar:
- **Fransa vs Türkiye** (22:45 TSİ)
- **Belçika vs İtalya** (22:45 TSİ)
- **Hırvatistan vs Çekya** (22:45 TSİ)
- **İspanya vs İngiltere** (22:45 TSİ)

Otomatik zamanlayıcılar 14:00, 16:30, 19:45, 22:15 ve 22:40 saatlerinde bu maçların kapanış hatlarını kaydetmeye devam edecektir.
