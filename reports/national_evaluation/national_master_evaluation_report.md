# Uluslar Ligi Kilitli Fikstürler Ana Değerlendirme Raporu (Master Evaluation)

**Protokol:** [PRE_REGISTRATION_NATIONAL_EVALUATION.md](file:///c:/Users/Furkan/Documents/ChatGPT/idd/PRE_REGISTRATION_NATIONAL_EVALUATION.md) (Commit `a733fb3`)  
**Kilitli Tahmin Dosyası:** [pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json) (Commit `8574c57`, 12 Fikstür)  
**Değerlendirme Betiği:** [scripts/evaluate_national_master.py](file:///c:/Users/Furkan/Documents/ChatGPT/idd/scripts/evaluate_national_master.py)  
**Tarih / Saat:** 15 Kasım 2026, 02:15 TSİ  

---

## 1. Kilitli 12 Fikstürün Tam Kapsam ve Durum Tablosu

Aşağıdaki tablo, önceden kilitlenen 12 fikstürün tamamını hiçbir maç dışarıda bırakılmaksızın ve sonuçtan bağımsız olarak listelemektedir:

| ID | Tarih | Fikstür | Skor | Durum | Hat Tipi | Referans Snapshot | Model 1X2 LL | Piyasa 1X2 LL | Fark ($\Delta LL$) | 1X2 Üstün |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **UNL_01** | 13.11 | Hollanda vs Yunanistan | 5–0 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-13_22h40` | 0.2123 | 0.3865 | **-0.1742** | MODEL |
| **UNL_02** | 13.11 | Sırbistan vs Almanya | 1–3 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-13_22h40` | 0.5893 | 0.1772 | **+0.4121** | PİYASA |
| **UNL_03** | 13.11 | Slovenya vs İsviçre | 0–0 | **VERİ YOK** | — | *Kayıt Yok (Bkz. Denetim Kanıtı)* | — | — | — | — |
| **UNL_04** | 13.11 | İskoçya vs K. Makedonya | 2–1 | **VERİ YOK** | — | *Kayıt Yok (Bkz. Denetim Kanıtı)* | — | — | — | — |
| **UNL_05** | 14.11 | Portekiz vs Danimarka | 1–4 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-14_22h40` | 2.0826 | 1.7253 | **+0.3573** | PİYASA |
| **UNL_06** | 14.11 | Norveç vs Galler | 3–1 | **DEĞERLENDİRİLDİ** | **Erken Çizgi (T-18s)** | `2026-11-14_02h05` *(Bkz. Not 1)* | 0.2319 | 0.1703 | **+0.0616** | PİYASA |
| **UNL_07** | 14.11 | Avusturya vs İrlanda | 1–0 | **DEĞERLENDİRİLDİ** | Kapanış Hattı (T-5m) | `2026-11-14_22h40` *(Bkz. Not 2)* | 0.2575 | 0.5462 | **-0.2887** | MODEL |
| **UNL_08** | 15.11 | Fransa vs Türkiye | — | **BEKLİYOR** | Kapanış Bekleniyor | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_09** | 15.11 | Belçika vs İtalya | — | **BEKLİYOR** | Kapanış Bekleniyor | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_10** | 15.11 | İspanya vs İngiltere | — | **BEKLİYOR** | Kapanış Bekleniyor | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_11** | 15.11 | Hırvatistan vs Çekya | — | **BEKLİYOR** | Kapanış Bekleniyor | *15 Kasım 22:45 TSİ* | — | — | — | — |
| **UNL_12** | 16.11 | Almanya vs Hollanda | — | **BEKLİYOR** | Kapanış Bekleniyor | *16 Kasım 22:45 TSİ* | — | — | — | — |

---

### Not 1: Norveç–Galler Kapanış Hattı Değildir (T-18s Erken Çizgi)
- **Başlama Saati:** 14 Kasım 2026, 20:00 TSİ.
- **Kullanılan Snapshot:** `2026-11-14_02h05` (02:05:08 TSİ). Bu veri maçtan **17.92 saat (~18 saat)** öncesine aittir.
- **19:30 Görevi Neden Çalışmadı? (Windows Olay Günlüğü Denetimi):**
  - Windows Sistem Olay Günlüğü (`Microsoft-Windows-Kernel-Power`) incelenmiştir:
    * `14.11.2026 17:11:54` (Olay Kimliği 506): Sistem modern bekleme (Modern Standby / Sleep) konumuna girmiştir (Neden: Idle Timeout).
    * `14.11.2026 21:51:32` (Olay Kimliği 507): Sistem modern bekleme konumundan çıkmıştır (Neden: Input Mouse).
  - Bilgisayar saat 17:11 ile 21:51 arasında uykuda olduğu için 19:30:00'da hiçbir işlem yürütülememiştir.
  - Cihaz 21:51:30'da uyandığında Windows Görev Zamanlayıcısı geciken `\NationalOdds_2026-11-14_19h30` görevini çalıştırmayı denemiş, fakat oturum kilitli olduğu için görev `LastTaskResult: 3221225786` (`0xC000013A` - STATUS_CONTROL_C_EXIT) ile sonlanmıştır. Zaten 21:51'de maç bitmiş olduğundan `19h30` klasörü hiç oluşmamıştır.
- **Düzeltme:** Önceki taslak metinlerdeki "kapanış %84.3" ifadesi maddi hatadır. Bu maç gerçek bir kapanış hattı olarak kabul edilemez. Aşağıdaki analizlerde hem **Salt Kapanış Hattı ($N=4$, Norveç hariç)** hem de **Tüm Sonuçlanan Maçlar ($N=5$, Norveç T-18s dahil)** ayrı ayrı raporlanmıştır.

### Not 2: Avusturya–İrlanda Zamanlama Teyidi
- Avusturya–İrlanda maçı 14 Kasım 22:45 TSİ'de başlamıştır.
- Snapshot `2026-11-14_22h40` klasöründe 22:40:09 TSİ'de kaydedilmiştir.
- Başlama vuruşuna kalan süre: **4 dakika 51 saniye (0.08 saat)**. Bu kayıt protokol gereği tam bir T-5m kapanış hattıdır.

---

## 2. Eksik Maçların Denetim Kanıtı (Slovenya–İsviçre ve İskoçya–K. Makedonya)

Dışlamanın skorlar bilindikten sonra (0–0 ve 2–1) yapıldığı yönündeki şüpheleri gidermek amacıyla, 13 Kasım seansına ait tüm arşiv klasörleri taranmış ve fiziki dosya içerikleri doğrulanmıştır:

| Snapshot Klasörü | Toplam Dosya | İsviçre İçeriyor mu? | İskoçya İçeriyor mu? | Durum |
| :--- | :---: | :---: | :---: | :--- |
| `2026-11-13_13h30` (T-9s erken çizgi) | 13 | ❌ HAYIR (0 eşleşme) | ❌ HAYIR (0 eşleşme) | Dosya hiç oluşmamış |
| `2026-11-13_21h58` (T-45m) | 12 | ❌ HAYIR (0 eşleşme) | ❌ HAYIR (0 eşleşme) | Dosya hiç oluşmamış |
| `2026-11-13_22h15` (T-30m) | 12 | ❌ HAYIR (0 eşleşme) | ❌ HAYIR (0 eşleşme) | Dosya hiç oluşmamış |
| `2026-11-13_22h40` (T-5m) | 12 | ❌ HAYIR (0 eşleşme) | ❌ HAYIR (0 eşleşme) | Dosya hiç oluşmamış |

*(Klasörlerde geçen yegâne "Slovenya" veya "Makedonya" kaydı, 16 Kasım'da oynanacak olan `uefa_nations_league_2026-11-16_kuzey_makedonya_vs_slovenya.json` ileri tarihli bülten kaydıdır).*

**Kanıtın Özeti:** Türkçe `İ` harfi (`İsviçre`, `İskoçya`) Python'ın yerel `.lower()` işleminin `i\u0307` üretmesi sebebiyle scrapingleme filtresine takılmış ve `13h30` dahil 13 Kasım'daki hiçbir snapshot klasörüne kaydedilmemiştir. Dolayısıyla bu iki maç erken çizgide de arşivlenmemiştir; dışlama seçimsel değil, **tamamen teknik veri yokluğuna** dayanmaktadır.

---

## 3. Simetrik Pazar Değerlendirme Tablosu ($N=5$)

Seçici pazar raporlamasını önlemek amacıyla sonuçlanan 5 maçın tamamı için tüm pazarlar (1X2, Brier, 2.5 Alt/Üst ve KG Var/Yok) simetrik olarak hesaplanmıştır:

| Fikstür | Skor | Hat Tipi | 1X2 Model LL | 1X2 Piyasa LL | $\Delta LL_{1X2}$ | 1X2 Brier Model | 1X2 Brier Piyasa | $\Delta \text{Brier}$ | 2.5 Ü/A Model LL | 2.5 Ü/A Piyasa LL | $\Delta LL_{\text{OU}}$ | KG Model LL | KG Piyasa LL | $\Delta LL_{\text{KG}}$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Hollanda vs Yunanistan | 5–0 | Kapanış (T-5m) | 0.2123 | 0.3865 | **-0.1742** | 0.0565 | 0.1549 | -0.0985 | 0.2960 | 0.4140 | -0.1180 | 0.7818 | 0.8926 | -0.1109 |
| Sırbistan vs Almanya | 1–3 | Kapanış (T-5m) | 0.5893 | 0.1772 | **+0.4121** | 0.2999 | 0.0411 | +0.2589 | 0.1834 | 0.3256 | -0.1422 | 0.2350 | 0.7153 | -0.4804 |
| Portekiz vs Danimarka | 1–4 | Kapanış (T-5m) | 2.0826 | 1.7253 | **+0.3573** | 1.3075 | 1.0944 | +0.2132 | 0.2601 | 0.4465 | -0.1864 | 0.4179 | 0.4913 | -0.0734 |
| Norveç vs Galler | 3–1 | **Erken (T-18s)** | 0.2319 | 0.1703 | **+0.0616** | 0.0647 | 0.0381 | +0.0265 | 0.1528 | 0.3051 | -0.1523 | 0.3600 | 0.6895 | -0.3296 |
| Avusturya vs İrlanda | 1–0 | Kapanış (T-5m) | 0.2575 | 0.5462 | **-0.2887** | 0.0796 | 0.2685 | -0.1889 | 1.1187 | 0.6572 | +0.4615 | 0.7107 | 0.6822 | +0.0285 |

---

## 4. No-Vig Metodolojisi ve Özet Metrikler

### Kullanılan No-Vig Yöntemleri
1. **1X2 Pazarı:** Shin (1993) modeli. İçeriden bilgi sahibi bahisçi oranı $z$ sayısal optimizasyonla çözülerek favori-plase yanlılığı arındırılmıştır.
2. **2.5 Alt/Üst ve KG Var/Yok Pazarları:** İki yönlü piyasada (2-way) **Power Metodu** kullanılmıştır:
   $$\left(\frac{1}{O_1}\right)^k + \left(\frac{1}{O_2}\right)^k = 1$$
   denklemi $k$ üssü için çözülmüş ve adil olasılıklar $p_i = (1/O_i)^k$ olarak hesaplanmıştır (yakınsama sağlanamadığı durumlarda orantılı no-vig kullanılmıştır).

---

### A. Salt Kapanış Hattı Özeti ($N = 4$ Maç, Norveç Hariç)
*Hollanda, Sırbistan, Portekiz, Avusturya (T-5m Kapanış Hatları)*

- **1X2 Log-Loss:** Model `0.7854` vs Piyasa Shin `0.7088` $\rightarrow \Delta LL = \mathbf{+0.0766}$ (Piyasa lehine)
- **1X2 Brier Skoru:** Model `0.4359` vs Piyasa Shin `0.3897` $\rightarrow \Delta \text{Brier} = \mathbf{+0.0462}$ (Piyasa lehine)
- **2.5 Alt/Üst Log-Loss:** Model `0.4646` vs Piyasa `0.4608` $\rightarrow \Delta LL_{\text{OU}} = \mathbf{+0.0037}$ (Piyasa lehine)
- **KG Var/Yok Log-Loss:** Model `0.5363` vs Piyasa `0.6954` $\rightarrow \Delta LL_{\text{KG}} = \mathbf{-0.1590}$ (Model lehine)
- **1X2 Maç Başı Üstünlük:** Piyasa **2 Maç** (Sırbistan, Portekiz), Model **2 Maç** (Hollanda, Avusturya).

---

### B. Tüm Sonuçlanan Maçlar Özeti ($N = 5$ Maç, Norveç T-18s Erken Çizgisi Dahil)

- **1X2 Log-Loss:** Model `0.6747` vs Piyasa Shin `0.6011` $\rightarrow \Delta LL = \mathbf{+0.0736}$ (Piyasa lehine)
- **1X2 Brier Skoru:** Model `0.3616` vs Piyasa Shin `0.3194` $\rightarrow \Delta \text{Brier} = \mathbf{+0.0422}$ (Piyasa lehine)
- **2.5 Alt/Üst Log-Loss:** Model `0.4022` vs Piyasa `0.4297` $\rightarrow \Delta LL_{\text{OU}} = \mathbf{-0.0275}$ (Model lehine)
- **KG Var/Yok Log-Loss:** Model `0.5011` vs Piyasa `0.6942` $\rightarrow \Delta LL_{\text{KG}} = \mathbf{-0.1931}$ (Model lehine)
- **1X2 Maç Başı Üstünlük:** Piyasa **3 Maç** (Sırbistan, Portekiz, Norveç), Model **2 Maç** (Hollanda, Avusturya).

---

## 5. Dürüst İstatistiksel ve Metodolojik Yorum: "N Küçük, Çıkarım Yok"

1. **Örneklem Boyutu ve Çıkarım İmkânsızlığı:**
   - İster $N=4$ (salt kapanış) ister $N=5$ (erken çizgi dahil) alınsın, bu büyüklükteki bir örneklem **hiçbir istatistiksel genelleme gücüne sahip değildir**.
   - Standart güven aralığı hesaplandığında aralık sıfırı çok geniş bir marjla kapsar. Buradaki farklar bulgu değil, saf **betimleyici gözlemlerdir**.

2. **Gol Pazarlarındaki Farkın Sebebi (Örneklem Yanlılığı):**
   - 1X2 pazarında piyasa önde görünürken, 2.5 Alt/Üst ve KG pazarlarında modelin daha düşük hata üretmesi bir "model dehası" değildir.
   - İncelenen 5 maçın toplam gol sayıları sırasıyla: **5, 4, 5, 4 ve 1**'dir.
   - Bu maçların 4'ü (%80'i) bol gollü (Over 2.5) bitmiştir. Poisson modelimizin milli takımlar için sabitlenen baz gol parametreleri yüksek skor eğilimli olduğundan, örneklemin aşırı gollü geçmesi tesadüfen modelin bu eğilimine denk gelmiştir.
   - Başka bir hafta sonu maçlar 0–0, 1–0, 0–1 gibi kısır bittiğinde (Avusturya maçında modelin 2.5 Alt pazarında `+0.4615` gibi devasa bir ceza yemesinde görüldüğü üzere) sonuç tam tersine dönecektir.

3. **Kadro Bilgisi ve Fiyatlama (Portekiz Örneği Üzerine Hipotez):**
   - Portekiz'in 1-4 Danimarka mağlubiyetinde piyasa kapanış çizgisi (Danimarka şansı %17.8), erken bültendeki seviyelerden yukarı kaymıştır.
   - Bu kaymanın maç öncesi kadro haberlerini, ilk 11 tercihlerini veya likidite hareketlerini yansıttığı yönündeki açıklama **doğrulanmamış bir hipotezdir**; piyasa oranları neden hareket ettiğinin resmi gerekçesini beyan etmez. Bu durumu kesin bir kural gibi sunmak metodolojik bir hatadır.

---

## 6. Pazar (15 Kasım) Canlı Takip ve Operasyonel Protokol

Pazar seansında (bu akşam) oynanacak 4 maç bültende mevcuttur:
1. `Fransa vs Türkiye` (22:45 TSİ)
2. `Belçika vs İtalya` (22:45 TSİ)
3. `Hırvatistan vs Çekya` (22:45 TSİ)
4. `İspanya vs İngiltere` (22:45 TSİ)

### Zamanlanmış Görevler ve Katı Etiketleme Kuralı:
- **14:00 TSİ:** `NationalOdds_2026-11-15_14h00` (T-8s Erken Çizgi, Lead Time: 8.75h)
- **16:30 TSİ:** `NationalOdds_2026-11-15_16h30` (T-6s Erken Çizgi, Lead Time: 6.25h)
- **19:45 TSİ:** `NationalOdds_2026-11-15_19h45` (T-3s Erken Çizgi, Lead Time: 3.00h) — *Kapanış kelimesi kesinlikle kullanılmayacaktır.*
- **22:15 TSİ:** `NationalOdds_2026-11-15_22h15` (T-30dk Ara Kapanış Hattı, Lead Time: 0.50h)
- **22:30 TSİ:** `NationalOdds_2026-11-15_22h30` (**Yedek Kapanış Hattı**, Lead Time: 0.25h — *22:40 öncesi tek hata noktasını engellemek için sisteme eklenmiştir*)
- **22:40 TSİ:** `NationalOdds_2026-11-15_22h40` (T-5dk Nihai Kapanış Hattı, Lead Time: 0.08h)

> [!IMPORTANT]
> **Etiketleme Kuralı:** Yalnızca başlama vuruşundan önceki 30 dakika ile 5 dakika aralığında ($0.08 - 0.50$ saat lead time) kaydedilen çizgiler "Kapanış Hattı" olarak kabul edilecektir. 19:45 veya daha önceki çekimler istisnasız "Erken Çizgi" olarak adlandırılacaktır.

### Zamanlayıcı Doğrulama ve Emniyet Testleri:
1. **Canlı Görev Testi (`Start-ScheduledTask`):** `Test_Sched_Live` görevi zamanlayıcı ortamında çalıştırılmış, betiğin doğru Python ve çalışma diziniyle başarıyla tamamlandığı ve `LastTaskResult: 0` ürettiği doğrulanmıştır.
2. **Hata Çıkış Testi (`sys.exit(2)`):** Bütünlük hatasını simüle eden `Test_Sched_Exit2` görevi zamanlayıcıda çalıştırılmış ve Görev Zamanlayıcısı'nın `LastTaskResult: 2` değerini eksiksiz yakaladığı kanıtlanmıştır.
3. **Manuel Denetim ve Alarm:** `SNAPSHOT_ALERT.txt` yerel uyarı dosyası `.gitignore` kapsamına alınmıştır. Uyku modu riskine karşı saat 19:45, 22:15, 22:30 ve 22:40 zamanlarında ilgili klasörlerin oluşumu ve maç dosyaları manuel olarak kontrol edilecektir.
