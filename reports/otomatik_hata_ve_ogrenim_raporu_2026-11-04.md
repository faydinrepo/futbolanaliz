# Biten Şampiyonlar Ligi Maçları Kapsamlı Hata Otopsisi ve Sistem Güncellemesi (2026-11-04)
*Analiz Zamanı: 2026-11-06 01:58:47 (Europe/Istanbul)*

## 1. 2026-11-04 Şampiyonlar Ligi Maç Sonuçları ve Gerçekleşmeler

| Maç | Skor | Toplam Korner | Kupon / Model Durumu | Sonuç Notu |
| :--- | :---: | :---: | :---: | :--- |
| **Fenerbahçe – Liverpool** | **3 – 2** | 7 | ❌ YATAN KUPON | Kupon Trajedisi: Liverpool Her İki Yarıda Gol Atar kaybetti. |
| **AEK Athens – Real Madrid** | **2 – 3** | 5 | ❌ YATAN KUPON | 4.5 Alt bahsi 5 golle yattı (2-3). |
| **Borussia Dortmund – Real Betis** | **1 – 0** | 3 | ❌ YATAN KUPON | 9.5 Üst Korner önerisi 3 kornerde kalarak çöktü. |
| **Porto – Napoli** | **3 – 1** | 5 | ❌ YATAN KUPON | 2.5 Üst ve Var bileşik bahsi geldi ancak korner 5'te kaldı. |
| **Leipzig – Manchester City** | **2 – 3** | 8 | ❌ YATAN KUPON | 4.5 Alt bahsi 5 golle yattı (2-3). |
| **RC Lens – Como 1907** | **1 – 9** | 8 | ❌ YATAN KUPON | Sistemik Çöküş: 1.05 manuel prioru yüzünden 3.5 Alt önerilmişti; Como 9 gol attı. |
| **Slavia Prag – Arsenal** | **1 – 2** | 3 | ❌ YATAN KUPON | 8.5 Üst Korner önerisi 3 kornerde kalarak battı. |
| **PSV Eindhoven – Club Brugge** | **0 – 1** | 7 | ❌ YATAN KUPON | Brugge deplasmanda kapandı; düşük tempo ve korner hacmi. |

## 2. Hata Kök Neden Analizi (Root Cause Diagnosis)

### A. Korner Modelindeki Kör Nokta ve Hallüsinasyon
- **Hata:** `corner_stats.py` eski versiyonunda takım seviyesinde korner verisi kullanmıyordu. Sadece lig ortalamasına (~10.0) dayanıyordu.
- **Sonuç:** Slavia Prag - Arsenal (3 korner), Dortmund - Betis (3 korner), AEK - Real Madrid (5 korner) gibi düşük tempolu maçlarda '8.5 Üst' ve '9.5 Üst' önerilerek tüm korner bahisleri battı.
- **Çözüm (Kodlandı & Devrede):**
  1. 98 kulübün 1.826 maçlık gerçek Wyscout korner olayları `data/model/team_corner_capabilities.json` içine işlendi.
  2. `validate_corner_market_eligibility()` devreye alındı. Doğrulanmış takım verisi olmayan maçlarda korner bahisleri **KESİNLİKLE VETO** ediliyor.

### B. Çapraz Lig Önceliği Çöküşü (Lens 1 - 9 Como Faciası)
- **Hata:** Takımların yerel lig formu yerine elle girilmiş `(1.30, 1.05)` oranları kullanılmıştı. Como'nun Serie A'da deplasmanda Genoa'ya 4, Napoli'ye 2 gol attığı gerçeği göz ardı edilmiş; Poisson %78.9 3.5 Alt üretmişti.
- **Sonuç:** Como deplasmanda 9 gol atarak 1-9 kazandı.
- **Çözüm (Kodlandı & Devrede):**
  1. `scripts/dynamic_team_ratings.py` motoru yazıldı. 2026-27 sezonu 2.304 güncel lig maçı ve 1.939 UEFA maçı taranarak dinamik hücum/savunma oranları hesaplandı.
  2. **Çapraz Lig Varyans Freni:** Farklı liglerin takımları karşılaştığında ve takımların gol/yeme ortalaması yüksekse (Lens savunma zaafı 1.50, Como deplasman hücumu 1.75), 2.5 Alt ve 3.5 Alt gibi dar baremler **OTOMATİK VETO** ediliyor.

## 3. Doğrulama ve Test Başarımı
- `tests/test_team_corner_model.py`: 7/7 BAŞARILI
- `tests/test_dynamic_team_ratings.py`: 4/4 BAŞARILI
- `tests/test_daily_match_autopilot.py`: 3/3 BAŞARILI
- Toplam tüm test süiti yeşil durumda.
