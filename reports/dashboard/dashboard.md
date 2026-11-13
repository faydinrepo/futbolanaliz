# Tahmin Performansı ve Veri Kalitesi Paneli

Raporlama Zamanı: 2026-11-07 01:33:11 (TSİ)  
Kapsanan Ligler: 8 Lig • 79 Hafta Sonu Fikstürü (30 Ekim – 2 Kasım 2026)

## 1. Yürütme ve Arşiv Özeti

| Durum | Tahmin Sayısı | Oran | Not |
|---|---:|---:|---|
| Bekleyen (Pending) | 69 | %26.6 | Hafta sonu maçlarının tamamlanması ve resmî skor teyidi bekleniyor |
| Sonuçlanan (Scored) | 188 | %72.6 | Resmî 90 dakika sonucu eşleşen ve ölçülen tahminler |
| Dışlanan (Excluded) | 2 | %0.8 | Hash eşleşmeli geçersizlik veya mükerrer grup kayıtları |
| Ertelenen (Postponed) | 0 | %0.0 | Resmî erteleme |
| Veri Hatası (Data Error) | 0 | %0.0 | Şema veya olasılık toplamı hatası |
| **Toplam Arşiv Dosyası** | **259** | **%100.0** | 8 ligdeki 79 maç için üretilmiş tüm arşiv kayıtları |

## 2. Model Aileleri ve Performans Benchmark'ları

| Model Ailesi | Bekleyen | Benchmark Log Loss | Benchmark Brier | Benchmark İsabet | Canlı Log Loss | Canlı Brier | Canlı İsabet | Seçim & Kalibrasyon |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baz Model (Zaman Ağırlıklı Poisson) | 20 | 0.9986 | 0.5966 | %50.9 | 0.9321 | 0.5494 | %67.8 | Sabit yarılanma ömrü & baz sıcaklık |
| Uyarlamalı Skor Karışımı | 20 | 0.9983 | 0.5965 | %50.9 | 0.9250 | 0.5426 | %66.7 | Dinamik uzman ağırlığı karışımı |
| Düzenlileştirilmiş Ortak Gol Modeli (Seçilmiş) | 20 | 0.9989 | 0.5968 | %51.0 | 0.9261 | 0.5452 | %64.4 | Doğrulama karışım katsayısı + sıcaklık |
| Ortak Gol Modeli (Ham Araştırma) | 9 | 0.9986 | 0.5966 | %50.9 | 0.9710 | 0.5743 | %60.0 | Ham araştırma (karışımsız) |

## 3. Lig Bazında Model Kıyaslama

| Lig | Fikstür | Bekleyen | Baz Model LL | Uyarlamalı LL | Ortak Model LL | En İyi Doğrulama | Canlı Durum |
|---|---:|---:|---:|---:|---:|---|---|
| Premier League | 0 | 0 | 0.9941 | 0.9937 | 0.9941 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Championship | 0 | 0 | 1.0485 | 1.0485 | 1.0484 | Ortak Model | 36 sonuçlandı / 0 bekliyor |
| La Liga | 8 | 24 | 0.9713 | 0.9706 | 0.9709 | Uyarlamalı | 6 sonuçlandı / 24 bekliyor |
| Bundesliga | 0 | 0 | 0.9987 | 0.9986 | 0.9982 | Ortak Model | 27 sonuçlandı / 0 bekliyor |
| Serie A | 0 | 0 | 0.9793 | 0.9789 | 0.9800 | Uyarlamalı | 30 sonuçlandı / 0 bekliyor |
| Ligue 1 | 3 | 9 | 1.0030 | 1.0031 | 1.0030 | Ortak Model | 18 sonuçlandı / 9 bekliyor |
| Süper Lig | 4 | 16 | 0.9787 | 0.9777 | 0.9792 | Uyarlamalı | 21 sonuçlandı / 16 bekliyor |
| Türkiye 1. Lig | 5 | 20 | 0.9908 | 0.9904 | 0.9931 | Uyarlamalı | 20 sonuçlandı / 20 bekliyor |

## 4. Veri Kalitesi ve Kaynak Tazeliği Matrisi

| Lig | Fikstür | Kadro Protokolü | xG Veri Durumu | Korner Hesap Yöntemi | Son Maç Tarihi | Güncellik | Bütünlük |
|---|---:|---|---|---|---|---|---|
| Premier League | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-11-02 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Championship | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-11-04 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| La Liga | 8 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-11-01 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Bundesliga | 0 | TFF resmî esame listesi teyitli | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-11-01 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Serie A | 0 | TFF resmî esame listesi teyitli | 28 Ekim 2 maçta pilot TheSportsDB xG mevcut; genel ligde akış yok | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-11-02 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Ligue 1 | 3 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-11-01 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Süper Lig | 4 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-11-01 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Türkiye 1. Lig | 5 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-10-31 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |

## 5. Hafta Sonu Fikstür Denetim Listesi (Özet)

| Tarih | Lig | Karşılaşma | Kadro | Korner (Ev-Dep-Toplam) | 9,5 Üst Korner | Tazelik | Not |
|---|---|---|---|---|---:|---|---|
| 2026-10-30 | La Liga | Villarreal CF – RCD Espanyol de Barcelona | Resmî 11 Bekleniyor | 6.63 - 3.7 (10.33) | %58.3 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | Levante UD – Club Atlético de Madrid | Resmî 11 Bekleniyor | 5.13 - 4.93 (10.06) | %55.0 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | Rayo Vallecano de Madrid – RC Celta de Vigo | Resmî 11 Bekleniyor | 5.1 - 4.05 (9.15) | %43.2 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | Real Betis Balompié – Málaga CF | Resmî 11 Bekleniyor | 6.7 - 3.28 (9.98) | %54.0 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Ligue 1 | OGC Nice – Stade Rennais FC 1901 | Resmî 11 Bekleniyor | 5.51 - 4.5 (10.01) | %54.3 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Ligue 1 | FC Lorient – Stade Brestois 29 | Resmî 11 Bekleniyor | 5.52 - 4.1 (9.62) | %49.4 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Ligue 1 | Olympique Lyonnais – Angers SCO | Resmî 11 Bekleniyor | 6.29 - 3.28 (9.57) | %48.7 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | La Liga | Athletic Club – Real Sociedad de Fútbol | Resmî 11 Bekleniyor | 5.82 - 3.97 (9.79) | %51.5 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | La Liga | Elche CF – Valencia CF | Resmî 11 Bekleniyor | 5.76 - 3.94 (9.7) | %50.4 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | La Liga | Real Racing Club de Santander – Real Madrid CF | Resmî 11 Bekleniyor | 5.04 - 6.12 (11.16) | %67.7 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | Türkiye 1. Lig | EKENLER BETON SİVASSPOR – BOLUSPOR | Resmî 11 Bekleniyor | 5.95 - 3.85 (9.8) | %51.7 | 7 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | Süper Lig | TRABZONSPOR A.Ş. – GAZİANTEP FUTBOL KULÜBÜ A.Ş. | Resmî 11 Bekleniyor | 6.97 - 3.64 (10.61) | %61.6 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | Süper Lig | İSTANBUL BAŞAKŞEHİR FK – SAMSUNSPOR A.Ş. | Resmî 11 Bekleniyor | 6.46 - 3.9 (10.36) | %58.6 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | Türkiye 1. Lig | ALAGÖZ HOLDİNG IĞDIR FUTBOL KULÜBÜ – ANTALYASPOR A.Ş. | Resmî 11 Bekleniyor | 5.96 - 3.9 (9.86) | %52.4 | 7 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-11-01 | Türkiye 1. Lig | İSTANBULSPOR A.Ş. – MARDİN 1969 SPOR | Resmî 11 Bekleniyor | 4.94 - 4.69 (9.63) | %49.5 | 7 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |

## 6. Piyasa Oranları ve Kitapçı Marjı Özeti

- **Fiyatlanan Fikstür:** 79 / 79 fikstür (`joint_regularized_poisson_laplace_selected_v1`)
- **Kitapçı Marjı (Overround):** 1X2: +%11.5 | 2.5 Alt/Üst: +%8.0 | KG Var/Yok: +%8.5
- **Kapsam:** iddaa.com resmî fikstür oran kayıtları ve orantısal marjdan arındırılmış (no-vig) karşılaştırma.
- **Ayrıntılı Rapor:** `reports/market_odds/odds_comparison_report.md`

## 7. Kalibrasyon Grafikleri

- Tüm Modeller Kalibrasyonu: `reports/dashboard/calibration_plots/all_models_calibration.png`
- Lig Kalibrasyon Grafikleri: `reports/dashboard/calibration_plots/league_calibration_<slug>.png`
- Beklenen Kalibrasyon Hatası (ECE): Baz Model: `0.027`, Uyarlamalı Model: `0.026`, Ortak Model: `0.027`.

