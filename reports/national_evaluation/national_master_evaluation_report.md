# Uluslar Ligi Kilitli Fikstürler Ana Değerlendirme Raporu (Master Evaluation)

**Protokol:** [PRE_REGISTRATION_NATIONAL_EVALUATION.md](file:///c:/Users/Furkan/Documents/ChatGPT/idd/PRE_REGISTRATION_NATIONAL_EVALUATION.md) (Commit `a733fb3`)  
**Kilitli Tahmin Dosyası:** [pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json) (Commit `8574c57`, 12 Fikstür)  
**Değerlendirme Betiği:** [scripts/evaluate_national_master.py](file:///c:/Users/Furkan/Documents/ChatGPT/idd/scripts/evaluate_national_master.py)  
**Tarih / Saat:** 15 Kasım 2026, 02:00 TSİ  

---

## 1. Kilitli 12 Fikstürün Tam Kapsam ve Durum Tablosu

Aşağıdaki tablo, önceden kilitlenen 12 fikstürün tamamını hiçbir maç dışarıda bırakılmaksızın ve sonuçtan bağımsız olarak listelemektedir:

| ID | Tarih | Fikstür | Skor | Durum | Kapanış Hattı Snapshot | Model 1X2 LL | Piyasa 1X2 LL | Fark ($\Delta LL$) | 1X2 Üstün |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **UNL_01** | 13.11 | Hollanda vs Yunanistan | 5–0 | **DEĞERLENDİRİLDİ** | `2026-11-13_22h40` | 0.2123 | 0.3865 | **-0.1742** | MODEL |
| **UNL_02** | 13.11 | Sırbistan vs Almanya | 1–3 | **DEĞERLENDİRİLDİ** | `2026-11-13_22h40` | 0.5893 | 0.1772 | **+0.4121** | PİYASA |
| **UNL_03** | 13.11 | Slovenya vs İsviçre | 0–0 | **VERİ YOK** | *Kayıt Yok (Bkz. Not 1)* | — | — | — | — |
| **UNL_04** | 13.11 | İskoçya vs K. Makedonya | 2–1 | **VERİ YOK** | *Kayıt Yok (Bkz. Not 1)* | — | — | — | — |
| **UNL_05** | 14.11 | Portekiz vs Danimarka | 1–4 | **DEĞERLENDİRİLDİ** | `2026-11-14_22h40` | 2.0826 | 1.7253 | **+0.3573** | PİYASA |
| **UNL_06** | 14.11 | Norveç vs Galler | 3–1 | **DEĞERLENDİRİLDİ** | `2026-11-14_02h05` *(Not 2)* | 0.2319 | 0.1703 | **+0.0616** | PİYASA |
| **UNL_07** | 14.11 | Avusturya vs İrlanda | 1–0 | **DEĞERLENDİRİLDİ** | `2026-11-14_22h40` | 0.2575 | 0.5462 | **-0.2887** | MODEL |
| **UNL_08** | 15.11 | Fransa vs Türkiye | — | **BEKLİYOR** | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_09** | 15.11 | Belçika vs İtalya | — | **BEKLİYOR** | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_10** | 15.11 | İspanya vs İngiltere | — | **BEKLİYOR** | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_11** | 15.11 | Hırvatistan vs Çekya | — | **BEKLİYOR** | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_12** | 16.11 | Almanya vs Hollanda | — | **BEKLİYOR** | *16 Kasım 22:45 TSİ* | — | — | — | — |

> [!NOTE]
> **Not 1 (Gece 1 Eksik Kayıtları):** Slovenya 0–0 İsviçre ve İskoçya 2–1 Kuzey Makedonya maçları 13 Kasım'da resmen oynanmıştır. Ancak 13 Kasım seansında Türkçe noktalı `İ` harfi (`İsviçre`, `İskoçya`) normalizasyon hatası sebebiyle bu iki maç snapshot'lara girememiştir. İddaa kapanış oranı arşivde bulunmadığından bu maçlar sonuca bakılarak değil, salt **veri yokluğu** nedeniyle değerlendirilememiştir.
> 
> **Not 2 (Norveç–Galler):** 19:30 kapanış snapshot'ı bilgisayar uykuda olduğu için kaçtığından, bu maç için maçtan 18 saat önceki `02h05` snapshot'ı referans alınmıştır.

---

## 2. Değerlendirilen 5 Maçın Simetrik Pazar Tablosu

Seçici pazar raporlamasını önlemek amacıyla, sonuçlanan 5 maçın tamamı için tüm pazarlar (1X2, Brier, 2.5 Alt/Üst ve KG Var/Yok) simetrik olarak hesaplanmıştır:

| Fikstür | Skor | 1X2 Model LL | 1X2 Piyasa LL | $\Delta LL_{1X2}$ | 1X2 Brier Model | 1X2 Brier Piyasa | $\Delta \text{Brier}$ | 2.5 Ü/A Model LL | 2.5 Ü/A Piyasa LL | $\Delta LL_{\text{OU}}$ | KG Model LL | KG Piyasa LL | $\Delta LL_{\text{KG}}$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Hollanda vs Yunanistan | 5–0 | 0.2123 | 0.3865 | **-0.1742** | 0.0565 | 0.1549 | -0.0985 | 0.2960 | 0.4140 | -0.1180 | 0.7818 | 0.8926 | -0.1109 |
| Sırbistan vs Almanya | 1–3 | 0.5893 | 0.1772 | **+0.4121** | 0.2999 | 0.0411 | +0.2589 | 0.1834 | 0.3256 | -0.1422 | 0.2350 | 0.7153 | -0.4804 |
| Portekiz vs Danimarka | 1–4 | 2.0826 | 1.7253 | **+0.3573** | 1.3075 | 1.0944 | +0.2132 | 0.2601 | 0.4465 | -0.1864 | 0.4179 | 0.4913 | -0.0734 |
| Norveç vs Galler | 3–1 | 0.2319 | 0.1703 | **+0.0616** | 0.0647 | 0.0381 | +0.0265 | 0.1528 | 0.3051 | -0.1523 | 0.3600 | 0.6895 | -0.3296 |
| Avusturya vs İrlanda | 1–0 | 0.2575 | 0.5462 | **-0.2887** | 0.0796 | 0.2685 | -0.1889 | 1.1187 | 0.6572 | +0.4615 | 0.7107 | 0.6822 | +0.0285 |
| **ORTALAMA ($N=5$)** | — | **0.6747** | **0.6011** | **+0.0736** | **0.3616** | **0.3194** | **+0.0422** | **0.4022** | **0.4297** | **-0.0275** | **0.5011** | **0.6942** | **-0.1931** |

---

## 3. Sayısal Özet ve İstatistiksel Sınırlılıklar

1. **1X2 Maç Sayımı (Kafa Kafaya):**
   - Piyasa Kapanışı: **3 Maçta** daha düşük hata üretmiştir (Sırbistan–Almanya, Portekiz–Danimarka, Norveç–Galler).
   - Model: **2 Maçta** daha düşük hata üretmiştir (Hollanda–Yunanistan, Avusturya–İrlanda).
2. **Ortalama Hata Farkı:**
   - Ortalama 1X2 Log-Loss farkı $\Delta LL = \mathbf{+0.0736}$ (Piyasa lehine).
   - Ortalama Brier skoru farkı $\Delta \text{Brier} = \mathbf{+0.0422}$ (Piyasa lehine).
3. **İstatistiksel Güç Uyarısı:**
   - $N = 5$ maçlık bir örneklem hiçbir istatistiksel genelleme gücüne sahip değildir; güven aralıkları geniştir ve sıfırı kapsamaktadır.
   - Buradaki bulgular kesin bir kanıt değil, kilitlenmiş bir modelin piyasaya karşı sergilediği salt **betimleyici gözlemlerdir**.
4. **Kadro ve Bilgi Akışı Etkisi (Portekiz Örneği):**
   - Portekiz'in Danimarka'ya 1-4 kaybettiği maçta piyasa kapanış çizgisi (Danimarka şansı %17.8) son dakika kadro haberlerini, ilk 11 tercihlerini ve piyasa konsensüsünü yansıtmıştır. Model ise maç öncesi sabit xG çarpanlarıyla (%12.5) bu dinamiklerden kopuk kalmıştır.

---

## 4. Pazar (15 Kasım) Operasyonel Durumu

Kalan 4 Pazar maçının (`Fransa–Türkiye`, `Belçika–İtalya`, `Hırvatistan–Çekya`, `İspanya–İngiltere`) tamamı bültende mevcuttur ve `2026-11-14_22h40` klasöründe T-24h oranları arşivlenmiştir.
- Otomatik görevler `14:00`, `16:30`, `19:45`, `22:15` ve `22:40` saatlerinde çalışacaktır.
- Betiğe entegre edilen katı bütünlük kontrolü sayesinde, günün aktif maçlarından biri bile yakalanamazsa betik sıfır olmayan çıkış kodu (`exit code 2`) üretecektir.
