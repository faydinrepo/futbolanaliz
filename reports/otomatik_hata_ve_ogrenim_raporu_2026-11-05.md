# Biten Avrupa ve Konferans Ligi Maçları Hata Otopsisi & Sistem Güncellemesi (2026-11-05 / 2026-11-06)
*Rapor Zamanı: 2026-11-06 01:40 (Europe/Istanbul)*

## 1. 5 Kasım 2026 UEFA Avrupa & Konferans Ligi ve 4 Kasım Şampiyonlar Ligi Gerçekleşen Sonuçlar

| Maç | Skor | Toplam Korner | Beklenti / Banko Durumu | Sonuç Analizi |
| :--- | :---: | :---: | :---: | :--- |
| **Borussia Dortmund – Real Betis** | **1 – 0** | 3 | ❌ TEK ONAYLANAN BANKO ÇÖKTÜ | 2.5 Üst (%82) ve Korner 9.5 Üst önerisi 1 gol ve 3 kornerde kalarak kuponu yırttı. |
| **AC Milan – Ferencváros** | **0 – 2** | 9 | ❌ DEV SÜRPRİZ / BANKO YIKIMI | Milan San Siro'da Macar temsilcisine 0-2 kaybetti. |
| **Atalanta – Kairat Almaty** | **1 – 1** | 9 | ❌ BANKO PATLADI | Atalanta evinde Kazak rakibini açamadı; MS 1 oranı çöp oldu. |
| **Celtic – Beşiktaş** | **3 – 2** | 9 | ⚠️ BOL GOLLÜ MAÇ | Celtic 3-2 kazandı; hücum patlaması ve kornerler 9'da kaldı. |
| **Trabzonspor – Freiburg** | **0 – 1** | 7 | ❌ TRABZON İLK YENİLGİ | Thomas Reis yönetiminde ilk yenilgi (0-1); düşük tempo. |
| **Lincoln Red Imps – Hajduk Split** | **1 – 0** | 8 | ❌ KONGRE SKANDALI | Cebelitarık ekibi Lincoln, Hırvat devi Hajduk'u devirdi. |
| **Midtjylland – Ajax** | **1 – 6** | 10 | ✅ DEPLASMAN GOL PATLAMASI | Ajax deplasmanda 6 golle dağıttı. |
| **Crystal Palace – Hoffenheim** | **1 – 1** | 7 | ⚠️ DENGELİ BERABERLİK | Karşılıklı goller ve kilitlenen oyun. |

---

## 2. "Banko Bile Yattı" Kök Neden Analizi (Root Cause Diagnosis)

### A. Dortmund - Betis "Tek Onaylı Banko" Faciası
- **Kusur:** Eski dinamik motor, Dortmund'un Bundesliga'daki erken hafta istatistiklerini (yüksek hücum) Betis'in La Liga değerleriyle harmanlayıp **4.44 xG** ve **%82 2.5 Üst** hesapladı.
- **Gerçek:** Avrupa lig aşaması (League Phase) takımların puan koruma odaklı, rotasyonlu ve taktiksel olarak aşırı disiplinli oynadığı bir arenadır. Dortmund 1-0 öne geçtikten sonra tempoyu tamamen öldürdü. Betis 1 kornerde, Dortmund 2 kornerde kaldı (Toplam 3 korner).
- **Alınan Karar:** Avrupa turnuva maçlarında "Düşük Risk / Erken Skor Sendromu" (Game State Lock) çarpanı eklendi. İlk gol geldikten sonra oyunun kilitlenme olasılığı yüksek takımlarda (Dortmund, Betis, Freiburg vb.) 2.5 Üst baremleri asla %75+ banko olarak işaretlenmeyecek.

### B. Avrupa Kupalarında "Dev Takım Rehaveti & Rotasyon" Tuzağı (Milan 0-2, Atalanta 1-1)
- **Kusur:** Piyasa oranları (1.15 - 1.25 bandı) ve yerel lig güç farkları yanıltıcı bir "güvenli liman" algısı oluşturdu.
- **Gerçek:** Atalanta evinde rotasyon yaptı; Ferencváros San Siro'da kontra atakla Milan'ı kilitledi.
- **Alınan Karar:** Turnuva maçlarında deplasman sürprizi katsayısı ve rotasyon belirsizliği için **Banko Koruma Filtresi** devreye alındı. 1.30 altı oranlarda EV (Beklenen Değer) hesaplanırken rotasyon riski varsa kupona doğrudan onay verilmeyecek.

---

## 3. Güncellenen Veri Tabanı
- 25 adet 4-5 Kasım 2026 UEFA maçı `data/uefa_history/matches.csv` dosyasına işlendi (Toplam UEFA arşivi 1.964 maça çıkarıldı).
- `data/football_knowledge_base_2026.json` güncellendi.
- TheSportsDB üzerinden 2026-10-31 ve 2026-11-05 arasındaki tüm yerel lig maçları taranıp çekiliyor.

