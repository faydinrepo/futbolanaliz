# Tahmin Performansı ve Veri Kalitesi Paneli

Raporlama Zamanı: 2026-12-25 11:04:45 (TSİ)  
Kapsanan Ligler: 8 Lig • 22 Oynanmamış Fikstür (25.12.2026 – 28.12.2026)

## 1. Yürütme ve Arşiv Özeti

| Durum | Tahmin Sayısı | Oran | Not |
|---|---:|---:|---|
| Bekleyen (Pending) | 0 | %0.0 | Hafta sonu maçlarının tamamlanması ve resmî skor teyidi bekleniyor |
| Sonuçlanan (Scored) | 248 | %95.8 | Resmî 90 dakika sonucu eşleşen ve ölçülen tahminler |
| Dışlanan (Excluded) | 11 | %4.2 | Hash eşleşmeli geçersizlik veya mükerrer grup kayıtları |
| Ertelenen (Postponed) | 0 | %0.0 | Resmî erteleme |
| Veri Hatası (Data Error) | 0 | %0.0 | Şema veya olasılık toplamı hatası |
| **Toplam Arşiv Dosyası** | **259** | **%100.0** | 8 lig için üretilmiş tüm arşiv kayıtları |

## 2. Model Aileleri ve Performans Benchmark'ları

| Model Ailesi | Bekleyen | Benchmark Log Loss | Benchmark Brier | Benchmark İsabet | Canlı Log Loss | Canlı Brier | Canlı İsabet | Seçim & Kalibrasyon |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baz Model (Zaman Ağırlıklı Poisson) | 0 | 0.9986 | 0.5966 | %50.9 | 0.9287 | 0.5467 | %65.8 | Sabit yarılanma ömrü & baz sıcaklık |
| Uyarlamalı Skor Karışımı | 0 | 0.9983 | 0.5965 | %50.9 | 0.9238 | 0.5412 | %64.9 | Dinamik uzman ağırlığı karışımı |
| Düzenlileştirilmiş Ortak Gol Modeli (Seçilmiş) | 0 | 0.9989 | 0.5968 | %51.0 | 0.9238 | 0.5431 | %63.2 | Doğrulama karışım katsayısı + sıcaklık |
| Ortak Gol Modeli (Ham Araştırma) | 0 | 0.9986 | 0.5966 | %50.9 | 0.9794 | 0.5812 | %57.9 | Ham araştırma (karışımsız) |

## 3. Lig Bazında Model Kıyaslama

| Lig | Fikstür | Bekleyen | Baz Model LL | Uyarlamalı LL | Ortak Model LL | En İyi Doğrulama | Canlı Durum |
|---|---:|---:|---:|---:|---:|---|---|
| Premier League | 10 | 0 | 0.9941 | 0.9937 | 0.9941 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Championship | 12 | 0 | 1.0485 | 1.0485 | 1.0484 | Ortak Model | 36 sonuçlandı / 0 bekliyor |
| La Liga | 0 | 0 | 0.9713 | 0.9706 | 0.9709 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Bundesliga | 0 | 0 | 0.9987 | 0.9986 | 0.9982 | Ortak Model | 27 sonuçlandı / 0 bekliyor |
| Serie A | 0 | 0 | 0.9793 | 0.9789 | 0.9800 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Ligue 1 | 0 | 0 | 1.0030 | 1.0031 | 1.0030 | Ortak Model | 18 sonuçlandı / 0 bekliyor |
| Süper Lig | 0 | 0 | 0.9787 | 0.9777 | 0.9792 | Uyarlamalı | 37 sonuçlandı / 0 bekliyor |
| Türkiye 1. Lig | 0 | 0 | 0.9908 | 0.9904 | 0.9931 | Uyarlamalı | 40 sonuçlandı / 0 bekliyor |

## 4. Veri Kalitesi ve Kaynak Tazeliği Matrisi

| Lig | Fikstür | Kadro Protokolü | xG Veri Durumu | Korner Hesap Yöntemi | Son Maç Tarihi | Güncellik | Bütünlük |
|---|---:|---|---|---|---|---|---|
| Premier League | 10 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-21 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: d0bafab5...) |
| Championship | 12 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-12-19 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: d0bafab5...) |
| La Liga | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-21 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: d0bafab5...) |
| Bundesliga | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-20 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: d0bafab5...) |
| Serie A | 0 | TFF resmî esame listesi teyitli | 28 Ekim 2 maçta pilot TheSportsDB xG mevcut; genel ligde akış yok | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-20 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: d0bafab5...) |
| Ligue 1 | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-13 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: d0bafab5...) |
| Süper Lig | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-12-21 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: 73bec3ba...) |
| Türkiye 1. Lig | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-12-21 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti: 9a693780...) |

## 5. Hafta Sonu Fikstür Denetim Listesi (Özet)

| Tarih | Lig | Karşılaşma | Kadro | Korner (Ev-Dep-Toplam) | 9,5 Üst Korner | Tazelik | Not |
|---|---|---|---|---|---:|---|---|
| 2026-12-26 | Championship | Bolton Wanderers FC – Burnley FC | Resmî 11 Bekleniyor | 5.01 - 4.85 (9.86) | %51.7 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Sheffield United FC – Middlesbrough FC | Resmî 11 Bekleniyor | 5.48 - 4.85 (10.33) | %57.1 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Premier League | Aston Villa FC – Leeds United FC | Resmî 11 Bekleniyor | 6.7 - 4.56 (11.26) | %66.9 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Blackburn Rovers FC – Birmingham City FC | Resmî 11 Bekleniyor | 5.32 - 4.63 (9.95) | %52.7 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Cardiff City FC – Millwall FC | Resmî 11 Bekleniyor | 5.53 - 4.26 (9.79) | %50.8 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Charlton Athletic FC – Southampton FC | Resmî 11 Bekleniyor | 4.85 - 5.13 (9.98) | %53.1 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Lincoln City FC – West Bromwich Albion FC | Resmî 11 Bekleniyor | 4.69 - 5.13 (9.82) | %51.2 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Portsmouth FC – Watford FC | Resmî 11 Bekleniyor | 5.21 - 4.71 (9.92) | %52.4 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Preston North End FC – Derby County FC | Resmî 11 Bekleniyor | 5.34 - 4.29 (9.63) | %48.9 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Queens Park Rangers FC – Bristol City FC | Resmî 11 Bekleniyor | 5.23 - 5.0 (10.23) | %56.0 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Stoke City FC – Wrexham AFC | Resmî 11 Bekleniyor | 5.16 - 4.72 (9.88) | %51.9 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | West Ham United FC – Norwich City FC | Resmî 11 Bekleniyor | 5.54 - 5.08 (10.62) | %60.3 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Championship | Wolverhampton Wanderers FC – Swansea City AFC | Resmî 11 Bekleniyor | 5.32 - 4.76 (10.08) | %54.2 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Premier League | Everton FC – Sunderland AFC | Resmî 11 Bekleniyor | 6.02 - 4.84 (10.86) | %62.8 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-12-26 | Premier League | Fulham FC – Brighton & Hove Albion FC | Resmî 11 Bekleniyor | 7.11 - 3.95 (11.06) | %64.9 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |

## 6. Kalibrasyon Grafikleri

- Tüm Modeller Kalibrasyonu: `reports/dashboard/calibration_plots/all_models_calibration.png`
- Lig Kalibrasyon Grafikleri: `reports/dashboard/calibration_plots/league_calibration_<slug>.png`
- Beklenen Kalibrasyon Hatası (ECE): Baz Model: `0.027`, Uyarlamalı Model: `0.026`, Ortak Model: `0.027`.

