# Tahmin Performansı ve Veri Kalitesi Paneli

Raporlama Zamanı: 2026-12-29 14:48:01 (TSİ)  
Kapsanan Ligler: 8 Lig • 35 Oynanmamış Fikstür (29.12.2026 – 01.01.2027)

## 1. Yürütme ve Arşiv Özeti

| Durum | Tahmin Sayısı | Oran | Not |
|---|---:|---:|---|
| Bekleyen (Pending) | 140 | %35.1 | Hafta sonu maçlarının tamamlanması ve resmî skor teyidi bekleniyor |
| Sonuçlanan (Scored) | 248 | %62.2 | Resmî 90 dakika sonucu eşleşen ve ölçülen tahminler |
| Dışlanan (Excluded) | 11 | %2.8 | Hash eşleşmeli geçersizlik veya mükerrer grup kayıtları |
| Ertelenen (Postponed) | 0 | %0.0 | Resmî erteleme |
| Veri Hatası (Data Error) | 0 | %0.0 | Şema veya olasılık toplamı hatası |
| **Toplam Arşiv Dosyası** | **399** | **%100.0** | 8 lig için üretilmiş tüm arşiv kayıtları |

## 2. Model Aileleri ve Performans Benchmark'ları

| Model Ailesi | Bekleyen | Benchmark Log Loss | Benchmark Brier | Benchmark İsabet | Canlı Log Loss | Canlı Brier | Canlı İsabet | Seçim & Kalibrasyon |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baz Model (Zaman Ağırlıklı Poisson) | 35 | 0.9982 | 0.5962 | %51.1 | 0.9287 | 0.5467 | %65.8 | Sabit yarılanma ömrü & baz sıcaklık |
| Uyarlamalı Skor Karışımı | 35 | 0.9978 | 0.5961 | %51.1 | 0.9238 | 0.5412 | %64.9 | Dinamik uzman ağırlığı karışımı |
| Düzenlileştirilmiş Ortak Gol Modeli (Seçilmiş) | 35 | 0.9985 | 0.5964 | %51.2 | 0.9238 | 0.5431 | %63.2 | Doğrulama karışım katsayısı + sıcaklık |
| Ortak Gol Modeli (Ham Araştırma) | 0 | 0.9982 | 0.5962 | %51.1 | 0.9794 | 0.5812 | %57.9 | Ham araştırma (karışımsız) |
| Harmanlanmış Topluluk Modeli (Uyarlamalı + Ortak) | 35 | - | - | - | Bekliyor | Bekliyor | Bekliyor | %50 Uyarlamalı + %50 Seçilmiş Ortak |

## 3. Lig Bazında Model Kıyaslama

| Lig | Fikstür | Bekleyen | Baz Model LL | Uyarlamalı LL | Ortak Model LL | En İyi Doğrulama | Canlı Durum |
|---|---:|---:|---:|---:|---:|---|---|
| Premier League | 11 | 44 | 0.9959 | 0.9955 | 0.9959 | Uyarlamalı | 30 sonuçlandı / 44 bekliyor |
| Championship | 24 | 96 | 1.0495 | 1.0495 | 1.0495 | Baz Model | 36 sonuçlandı / 96 bekliyor |
| La Liga | 0 | 0 | 0.9710 | 0.9703 | 0.9705 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Bundesliga | 0 | 0 | 0.9984 | 0.9982 | 0.9981 | Ortak Model | 27 sonuçlandı / 0 bekliyor |
| Serie A | 0 | 0 | 0.9790 | 0.9786 | 0.9796 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Ligue 1 | 0 | 0 | 1.0010 | 1.0011 | 1.0011 | Baz Model | 18 sonuçlandı / 0 bekliyor |
| Süper Lig | 0 | 0 | 0.9740 | 0.9731 | 0.9745 | Uyarlamalı | 37 sonuçlandı / 0 bekliyor |
| Türkiye 1. Lig | 0 | 0 | 0.9895 | 0.9891 | 0.9916 | Uyarlamalı | 40 sonuçlandı / 0 bekliyor |

## 4. Veri Kalitesi ve Kaynak Tazeliği Matrisi

| Lig | Fikstür | Kadro Protokolü | xG Veri Durumu | Korner Hesap Yöntemi | Son Maç Tarihi | Güncellik | Bütünlük |
|---|---:|---|---|---|---|---|---|
| Premier League | 11 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-27 | 2 gün önce | Doğrulandı (SHA-256 Eşleşti: a3c97d53...) |
| Championship | 24 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-12-26 | 3 gün önce | Doğrulandı (SHA-256 Eşleşti: a3c97d53...) |
| La Liga | 0 | Yakın pencerede fikstür yok (Maç önü kadro protokolü) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-21 | 8 gün önce | Doğrulandı (SHA-256 Eşleşti: a3c97d53...) |
| Bundesliga | 0 | Yakın pencerede fikstür yok (Maç önü kadro protokolü) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-20 | 9 gün önce | Doğrulandı (SHA-256 Eşleşti: a3c97d53...) |
| Serie A | 0 | Yakın pencerede fikstür yok (Maç önü kadro protokolü) | 28 Ekim 2 maçta pilot TheSportsDB xG mevcut; genel ligde akış yok | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-20 | 9 gün önce | Doğrulandı (SHA-256 Eşleşti: a3c97d53...) |
| Ligue 1 | 0 | Yakın pencerede fikstür yok (Maç önü kadro protokolü) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-12-13 | 16 gün önce | Doğrulandı (SHA-256 Eşleşti: a3c97d53...) |
| Süper Lig | 0 | Yakın pencerede fikstür yok (TFF esame protokolü) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-12-21 | 8 gün önce | Doğrulandı (SHA-256 Eşleşti: ee0c19c9...) |
| Türkiye 1. Lig | 0 | Yakın pencerede fikstür yok (TFF esame protokolü) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-12-21 | 8 gün önce | Doğrulandı (SHA-256 Eşleşti: 3d1b3185...) |

## 5. Hafta Sonu Fikstür Denetim Listesi (Özet)

| Tarih | Lig | Karşılaşma | Kadro | Korner (Ev-Dep-Toplam) | 9,5 Üst Korner | Tazelik | Not |
|---|---|---|---|---|---:|---|---|
| 2026-12-29 | Championship | Wrexham AFC – Blackburn Rovers FC | Resmî 11 Bekleniyor | 6.21 - 3.91 (10.12) | %54.7 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Premier League | Hull City AFC – Leeds United FC | Resmî 11 Bekleniyor | 5.59 - 3.96 (9.55) | %48.0 | 2 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Premier League | Tottenham Hotspur FC – Brighton & Hove Albion FC | Resmî 11 Bekleniyor | 8.91 - 3.4 (12.31) | %76.0 | 2 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Birmingham City FC – Cardiff City FC | Resmî 11 Bekleniyor | 6.56 - 3.99 (10.55) | %59.5 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Bristol City FC – Stoke City FC | Resmî 11 Bekleniyor | 5.47 - 4.2 (9.67) | %49.4 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Burnley FC – Lincoln City FC | Resmî 11 Bekleniyor | 7.03 - 3.38 (10.41) | %58.0 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Derby County FC – Sheffield United FC | Resmî 11 Bekleniyor | 4.93 - 4.96 (9.89) | %52.0 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Middlesbrough FC – Bolton Wanderers FC | Resmî 11 Bekleniyor | 7.17 - 3.83 (11.0) | %64.3 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Millwall FC – Portsmouth FC | Resmî 11 Bekleniyor | 5.58 - 4.0 (9.58) | %48.3 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Norwich City FC – Charlton Athletic FC | Resmî 11 Bekleniyor | 6.72 - 3.74 (10.46) | %58.5 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Swansea City AFC – Queens Park Rangers FC | Resmî 11 Bekleniyor | 7.0 - 3.82 (10.82) | %62.4 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Watford FC – Wolverhampton Wanderers FC | Resmî 11 Bekleniyor | 5.72 - 4.7 (10.42) | %58.1 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | West Bromwich Albion FC – Preston North End FC | Resmî 11 Bekleniyor | 6.8 - 3.39 (10.19) | %55.5 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Championship | Southampton FC – West Ham United FC | Resmî 11 Bekleniyor | 7.35 - 4.35 (11.7) | %71.0 | 3 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |
| 2026-12-29 | Premier League | Everton FC – Manchester City FC | Resmî 11 Bekleniyor | 2.99 - 7.67 (10.66) | %60.7 | 2 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan ~1 saat önce kulüp/organizasyon kadro bülteni bekleniyor. |

## 6. Kalibrasyon Grafikleri

- Tüm Modeller Kalibrasyonu: `reports/dashboard/calibration_plots/all_models_calibration.png`
- Lig Kalibrasyon Grafikleri: `reports/dashboard/calibration_plots/league_calibration_<slug>.png`
- Beklenen Kalibrasyon Hatası (ECE): Baz Model: `0.027`, Uyarlamalı Model: `0.026`, Ortak Model: `0.027`.

