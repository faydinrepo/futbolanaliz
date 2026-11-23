# Uluslar Ligi Kilitli Fikstürler Ana Değerlendirme Raporu (Master Evaluation)

**Protokol:** [PRE_REGISTRATION_NATIONAL_EVALUATION.md](file:///c:/Users/Furkan/Documents/ChatGPT/idd/PRE_REGISTRATION_NATIONAL_EVALUATION.md) (Commit `a733fb3`)  
**Kilitli Tahmin Dosyası:** [pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json) (Commit `8574c57`, 12 Fikstür)  
**Değerlendirme Betiği:** [scripts/evaluate_national_master.py](file:///c:/Users/Furkan/Documents/ChatGPT/idd/scripts/evaluate_national_master.py)  
**Tarih / Saat:** 17 Kasım 2026, 22:15 TSİ  

---

## 1. Kilitli 12 Fikstürün Tam Kapsam ve Sonuç Tablosu

Önceden kilitlenen 12 fikstürün tamamı sonuçlanmış ve resmi skorlarla değerlendirilmiştir:

| ID | Tarih | Fikstür | Skor | Durum | Hat Tipi | Referans Snapshot | Model 1X2 LL | Piyasa 1X2 LL | Fark ($\Delta LL$) | 1X2 Üstün |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **UNL_01** | 13.11 | Hollanda vs Yunanistan | 5–0 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-13_22h40` | 0.2123 | 0.3865 | **-0.1742** | MODEL |
| **UNL_02** | 13.11 | Sırbistan vs Almanya | 1–3 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-13_22h40` | 0.5893 | 0.1772 | **+0.4121** | PİYASA |
| **UNL_03** | 13.11 | Slovenya vs İsviçre | 0–0 | **VERİ YOK** | — | *Kayıt Yok (Bkz. Not 1)* | — | — | — | — |
| **UNL_04** | 13.11 | İskoçya vs K. Makedonya | 2–1 | **VERİ YOK** | — | *Kayıt Yok (Bkz. Not 1)* | — | — | — | — |
| **UNL_05** | 14.11 | Portekiz vs Danimarka | 1–4 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-14_22h40` | 2.0826 | 1.7253 | **+0.3573** | PİYASA |
| **UNL_06** | 14.11 | Norveç vs Galler | 3–1 | **DEĞERLENDİRİLDİ** | **Erken Çizgi (T-18s)** | `2026-11-14_02h05` *(Bkz. Not 2)* | 0.2319 | 0.1703 | **+0.0616** | PİYASA |
| **UNL_07** | 14.11 | Avusturya vs İrlanda | 1–0 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-14_22h40` | 0.2575 | 0.5462 | **-0.2887** | MODEL |
| **UNL_08** | 15.11 | Fransa vs Türkiye | 2–1 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-15_22h40` | 0.0877 | 0.1379 | **-0.0501** | MODEL |
| **UNL_09** | 15.11 | Belçika vs İtalya | 4–1 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-15_22h40` | 0.7970 | 0.7188 | **+0.0782** | PİYASA |
| **UNL_10** | 15.11 | İspanya vs İngiltere | 2–3 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-15_22h40` | 1.5789 | 1.1733 | **+0.4056** | PİYASA |
| **UNL_11** | 15.11 | Hırvatistan vs Çekya | 2–1 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-15_22h40` | 0.3801 | 0.3015 | **+0.0786** | PİYASA |
| **UNL_12** | 16.11 | Almanya vs Hollanda | 5–0 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-16_22h40` | 0.4905 | 0.6445 | **-0.1540** | MODEL |

---

### Not 1: Eksik Maçların Denetim Kanıtı (Slovenya–İsviçre ve İskoçya–K. Makedonya)
13 Kasım tarihindeki 4 snapshot klasörünün (`13h30`, `21h58`, `22h15`, `22h40`) tamamı taranmış; Türkçe noktalı `İ` harfi (`İsviçre`, `İskoçya`) normalizasyon eksikliği nedeniyle bu iki maçın hiçbir snapshot klasöründe yer almadığı fiziki olarak kanıtlanmıştır. Dışlama sonuca bakılarak değil, salt veri yokluğundandır.

### Not 2: Norveç–Galler Erken Çizgisi (T-18s)
14 Kasım 20:00'de oynanan Norveç–Galler maçı için 19:30 görevi makinenin 17:11–21:51 arasında uykuda kalması nedeniyle çalışamamıştır. Bu maç için maçtan 17.93 saat önceki `02h05` snapshot'ı referans alınmış ve "T-18s Erken Çizgi" olarak etiketlenmiştir.

---

## 2. Değerlendirilen 10 Maçın Simetrik Pazar Tablosu

| Fikstür | Skor | Hat Tipi | 1X2 Model LL | 1X2 Piyasa LL | $\Delta LL_{1X2}$ | 1X2 Brier Model | 1X2 Brier Piyasa | $\Delta \text{Brier}$ | 2.5 Ü/A Model LL | 2.5 Ü/A Piyasa LL | $\Delta LL_{\text{OU}}$ | KG Model LL | KG Piyasa LL | $\Delta LL_{\text{KG}}$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Hollanda vs Yunanistan | 5–0 | Kapanış (T-5m) | 0.2123 | 0.3865 | **-0.1742** | 0.0565 | 0.1549 | -0.0985 | 0.2960 | 0.4140 | -0.1180 | 0.7818 | 0.8926 | -0.1109 |
| Sırbistan vs Almanya | 1–3 | Kapanış (T-5m) | 0.5893 | 0.1772 | **+0.4121** | 0.2999 | 0.0411 | +0.2589 | 0.1834 | 0.3256 | -0.1422 | 0.2350 | 0.7153 | -0.4804 |
| Portekiz vs Danimarka | 1–4 | Kapanış (T-5m) | 2.0826 | 1.7253 | **+0.3573** | 1.3075 | 1.0944 | +0.2132 | 0.2601 | 0.4465 | -0.1864 | 0.4179 | 0.4913 | -0.0734 |
| Norveç vs Galler | 3–1 | **Erken (T-18s)** | 0.2319 | 0.1703 | **+0.0616** | 0.0647 | 0.0381 | +0.0265 | 0.1528 | 0.3051 | -0.1523 | 0.3600 | 0.6895 | -0.3296 |
| Avusturya vs İrlanda | 1–0 | Kapanış (T-5m) | 0.2575 | 0.5462 | **-0.2887** | 0.0796 | 0.2685 | -0.1889 | 1.1187 | 0.6572 | +0.4615 | 0.7107 | 0.6822 | +0.0285 |
| Fransa vs Türkiye | 2–1 | Kapanış (T-5m) | 0.0877 | 0.1379 | **-0.0501** | 0.0110 | 0.0257 | -0.0147 | 0.1131 | 0.1832 | -0.0702 | 0.5632 | 0.5801 | -0.0169 |
| Belçika vs İtalya | 4–1 | Kapanış (T-5m) | 0.7970 | 0.7188 | **+0.0782** | 0.4660 | 0.3946 | +0.0714 | 0.1529 | 0.4604 | -0.3074 | 0.1877 | 0.4230 | -0.2354 |
| İspanya vs İngiltere | 2–3 | Kapanış (T-5m) | 1.5789 | 1.1733 | **+0.4056** | 1.0410 | 0.7410 | +0.3000 | 0.1997 | 0.4465 | -0.2468 | 0.2747 | 0.4140 | -0.1393 |
| Hırvatistan vs Çekya | 2–1 | Kapanış (T-5m) | 0.3801 | 0.3015 | **+0.0786** | 0.1506 | 0.1045 | +0.0461 | 0.3235 | 0.5422 | -0.2187 | 0.4532 | 0.7729 | -0.3197 |
| Almanya vs Hollanda | 5–0 | Kapanış (T-5m) | 0.4905 | 0.6445 | **-0.1540** | 0.2270 | 0.3408 | -0.1138 | 0.1223 | 0.2564 | -0.1341 | 1.7470 | 1.3953 | +0.3516 |

---

## 3. Özet Metrikler ve İki Kademeli Karşılaştırma

### A. Salt Kapanış Hattı ($N = 9$ Maç, Norveç Hariç)
*Tüm maçlar başlama vuruşundan 5 dakika önce (T-5m) kaydedilen kapanış hatlarıdır:*

- **1X2 Log-Loss:** Model `0.7196` vs Piyasa Shin `0.6457` $\rightarrow \Delta LL_{1X2} = \mathbf{+0.0739}$ (**Piyasa lehine**)
- **1X2 Brier Skoru:** Model `0.4043` vs Piyasa Shin `0.3517` $\rightarrow \Delta \text{Brier} = \mathbf{+0.0526}$ (**Piyasa lehine**)
- **2.5 Alt/Üst Log-Loss:** Model `0.3077` vs Piyasa Power `0.4147` $\rightarrow \Delta LL_{\text{OU}} = \mathbf{-0.1069}$ (Model lehine)
- **KG Var/Yok Log-Loss:** Model `0.5968` vs Piyasa Power `0.7074` $\rightarrow \Delta LL_{\text{KG}} = \mathbf{-0.1106}$ (Model lehine)
- **1X2 Kafa Kafaya Maç Sayımı:** Piyasa **5 Maçta** daha düşük hata, Model **4 Maçta** daha düşük hata.

---

### B. Tüm Sonuçlanan Maçlar ($N = 10$ Maç, Norveç T-18s Dahil)

- **1X2 Log-Loss:** Model `0.6708` vs Piyasa Shin `0.5982` $\rightarrow \Delta LL_{1X2} = \mathbf{+0.0726}$ (**Piyasa lehine**)
- **1X2 Brier Skoru:** Model `0.3704` vs Piyasa Shin `0.3204` $\rightarrow \Delta \text{Brier} = \mathbf{+0.0500}$ (**Piyasa lehine**)
- **2.5 Alt/Üst Log-Loss:** Model `0.2922` vs Piyasa Power `0.4037` $\rightarrow \Delta LL_{\text{OU}} = \mathbf{-0.1115}$ (Model lehine)
- **KG Var/Yok Log-Loss:** Model `0.5731` vs Piyasa Power `0.7056` $\rightarrow \Delta LL_{\text{KG}} = \mathbf{-0.1325}$ (Model lehine)
- **1X2 Kafa Kafaya Maç Sayımı:** Piyasa **6 Maçta** daha düşük hata, Model **4 Maçta** daha düşük hata.

---

## 4. Metodolojik Çıkarımlar ve "N Küçük, Çıkarım Yok" Değerlendirmesi

1. **Ana Çıkarım (1X2 Piyasası):**
   - 9 salt kapanış maçında piyasa log-loss farkı $\Delta LL = \mathbf{+0.0739}$ ile modelin önünde kalmıştır.
   - Bu sonuç, 615 maçlık kulüp Poisson modelinde ölçülen ($\Delta LL = +0.0229$) temel bulguyla uyumludur: Model, piyasa kapanış çizgisinin önüne geçememektedir.
   - 1X2 kafa kafaya maç sayımında da piyasa 5–4 (tüm maçlarda 6–4) öndedir.

2. **Gol Pazarlarındaki Durum (Örneklem Yanlılığı):**
   - 2.5 Alt/Üst ve KG pazarlarında modelin daha düşük log-loss alması (`-0.1069` ve `-0.1106`), oynanan 10 maçın **9'unun (%90) bol gollü (2.5 Üst)** bitmesinden kaynaklanmaktadır (Toplam goller: 5, 4, 5, 4, 1, 3, 5, 5, 3, 5).
   - Modelin Poisson parametreleri milli takımlar için yüksek gol beklentisine ayarlı olduğundan, aşırı gollü geçen bu hafta sonu modelin bu eğilimine denk gelmiştir. Yalnızca tek kısır maç olan Avusturya–İrlanda (1-0) karşılaşmasında model 2.5 Alt pazarında `+0.4615` gibi devasa bir ceza almıştır. Maçların kısır bittiği bir fikstürde bu pazar tam tersine dönecektir.

3. **Örneklem Sınırlılığı:**
   - $N=9$ veya $N=10$ örneklem boyutu istatistiksel genelleme için çok küçüktür; güven aralıkları geniştir. Bu sonuçlar saf betimleyicidir.
