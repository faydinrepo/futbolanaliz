# Tahmin Performansı ve Veri Kalitesi Paneli

Raporlama Zamanı: 2026-10-30 15:39:06 (TSİ)  
Kapsanan Ligler: 8 Lig • 79 Hafta Sonu Fikstürü (30 Ekim – 2 Kasım 2026)

## 1. Yürütme ve Arşiv Özeti

| Durum | Tahmin Sayısı | Oran | Not |
|---|---:|---:|---|
| Bekleyen (Pending) | 257 | %99.2 | Hafta sonu maçlarının tamamlanması ve resmî skor teyidi bekleniyor |
| Sonuçlanan (Scored) | 0 | %0.0 | Resmî 90 dakika sonucu eşleşen ve ölçülen tahminler |
| Dışlanan (Excluded) | 2 | %0.8 | Hash eşleşmeli geçersizlik veya mükerrer grup kayıtları |
| Ertelenen (Postponed) | 0 | %0.0 | Resmî erteleme |
| Veri Hatası (Data Error) | 0 | %0.0 | Şema veya olasılık toplamı hatası |
| **Toplam Arşiv Dosyası** | **259** | **%100.0** | 8 ligdeki 79 maç için üretilmiş tüm arşiv kayıtları |

## 2. Model Aileleri ve Performans Benchmark'ları

| Model Ailesi | Bekleyen | Benchmark Log Loss | Benchmark Brier | Benchmark İsabet | Canlı Log Loss | Canlı Brier | Canlı İsabet | Seçim & Kalibrasyon |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baz Model (Zaman Ağırlıklı Poisson) | 79 | 0.9986 | 0.5966 | %50.9 | Bekliyor | Bekliyor | Bekliyor | Sabit yarılanma ömrü & baz sıcaklık |
| Uyarlamalı Skor Karışımı | 80 | 0.9983 | 0.5965 | %50.9 | Bekliyor | Bekliyor | Bekliyor | Dinamik uzman ağırlığı karışımı |
| Düzenlileştirilmiş Ortak Gol Modeli (Seçilmiş) | 79 | 0.9989 | 0.5968 | %51.0 | Bekliyor | Bekliyor | Bekliyor | Doğrulama karışım katsayısı + sıcaklık |
| Ortak Gol Modeli (Ham Araştırma) | 19 | 0.9986 | 0.5966 | %50.9 | Bekliyor | Bekliyor | Bekliyor | Ham araştırma (karışımsız) |

## 3. Lig Bazında Model Kıyaslama

| Lig | Fikstür | Bekleyen | Baz Model LL | Uyarlamalı LL | Ortak Model LL | En İyi Doğrulama | Canlı Durum |
|---|---:|---:|---:|---:|---:|---|---|
| Premier League | 10 | 30 | 0.9941 | 0.9937 | 0.9941 | Uyarlamalı | 0 sonuçlandı / 30 bekliyor |
| Championship | 12 | 36 | 1.0485 | 1.0485 | 1.0484 | Ortak Model | 0 sonuçlandı / 36 bekliyor |
| La Liga | 10 | 30 | 0.9713 | 0.9706 | 0.9709 | Uyarlamalı | 0 sonuçlandı / 30 bekliyor |
| Bundesliga | 9 | 27 | 0.9987 | 0.9986 | 0.9982 | Ortak Model | 0 sonuçlandı / 27 bekliyor |
| Serie A | 10 | 30 | 0.9793 | 0.9789 | 0.9800 | Uyarlamalı | 0 sonuçlandı / 30 bekliyor |
| Ligue 1 | 9 | 27 | 1.0030 | 1.0031 | 1.0030 | Ortak Model | 0 sonuçlandı / 27 bekliyor |
| Süper Lig | 9 | 37 | 0.9786 | 0.9777 | 0.9792 | Uyarlamalı | 0 sonuçlandı / 37 bekliyor |
| Türkiye 1. Lig | 10 | 40 | 0.9908 | 0.9904 | 0.9931 | Uyarlamalı | 0 sonuçlandı / 40 bekliyor |

## 4. Veri Kalitesi ve Kaynak Tazeliği Matrisi

| Lig | Fikstür | Kadro Protokolü | xG Veri Durumu | Korner Hesap Yöntemi | Son Maç Tarihi | Güncellik | Bütünlük |
|---|---:|---|---|---|---|---|---|
| Premier League | 10 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-10-25 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Championship | 12 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-10-24 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| La Liga | 10 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-10-26 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Bundesliga | 9 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-10-25 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Serie A | 10 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | 28 Ekim 2 maçta pilot TheSportsDB xG mevcut; genel ligde akış yok | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-10-28 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Ligue 1 | 9 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Kalibre Negatif Binom (Wyscout 908 eğitim maçı) | 2026-10-26 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Süper Lig | 9 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-10-26 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |
| Türkiye 1. Lig | 10 | Maç saatine 60 dk kala bekleniyor (Temel kadro rotasyonu) | Cari sezonda xG akışı bağlı değil (Gol ve güç parametreleri) | Avrupa çapraz öncülü (Cross-league prior) | 2026-10-26 | 4 gün önce | Doğrulandı (SHA-256 Eşleşti) |

## 5. Hafta Sonu Fikstür Denetim Listesi (Özet)

| Tarih | Lig | Karşılaşma | Kadro | Korner (Ev-Dep-Toplam) | 9,5 Üst Korner | Tazelik | Not |
|---|---|---|---|---|---:|---|---|
| 2026-10-30 | La Liga | Villarreal CF – RCD Espanyol de Barcelona | Resmî 11 Bekleniyor | 6.63 - 3.7 (10.33) | %58.3 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-30 | Ligue 1 | Le Havre AC – Paris Saint-Germain FC | Resmî 11 Bekleniyor | 4.19 - 5.32 (9.51) | %47.9 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-30 | Championship | Sheffield United FC – Wrexham AFC | Resmî 11 Bekleniyor | 6.34 - 4.31 (10.65) | %62.0 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-30 | Süper Lig | TÜMOSAN KONYASPOR – GALATASARAY A.Ş. | Resmî 11 Bekleniyor | 4.78 - 4.8 (9.58) | %48.9 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-30 | Türkiye 1. Lig | TURKA ESENLER EROKSPOR – KEÇTAŞ ANKARA KEÇİÖRENGÜCÜ | Resmî 11 Bekleniyor | 5.65 - 4.44 (10.09) | %55.3 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-30 | Bundesliga | SV 07 Elversberg – 1. FSV Mainz 05 | Resmî 11 Bekleniyor | 5.92 - 4.59 (10.51) | %60.4 | 5 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-30 | Ligue 1 | Lille OSC – Racing Club de Lens | Resmî 11 Bekleniyor | 5.24 - 3.91 (9.15) | %43.2 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | FC Barcelona – Deportivo Alavés | Resmî 11 Bekleniyor | 7.66 - 3.34 (11.0) | %66.0 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | Levante UD – Club Atlético de Madrid | Resmî 11 Bekleniyor | 5.13 - 4.93 (10.06) | %55.0 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | Rayo Vallecano de Madrid – RC Celta de Vigo | Resmî 11 Bekleniyor | 5.1 - 4.05 (9.15) | %43.2 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | La Liga | Real Betis Balompié – Málaga CF | Resmî 11 Bekleniyor | 6.7 - 3.28 (9.98) | %54.0 | 4 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Championship | Lincoln City FC – Birmingham City FC | Resmî 11 Bekleniyor | 5.31 - 4.65 (9.96) | %53.7 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Championship | Norwich City FC – Watford FC | Resmî 11 Bekleniyor | 6.47 - 4.1 (10.57) | %61.1 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Championship | Stoke City FC – Preston North End FC | Resmî 11 Bekleniyor | 5.88 - 3.97 (9.85) | %52.3 | 6 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |
| 2026-10-31 | Premier League | Chelsea FC – Manchester United FC | Resmî 11 Bekleniyor | 6.12 - 4.45 (10.57) | %61.1 | 5 gün önce güncellendi | Resmî ilk 11 henüz açıklanmadı; maçtan 1 saat önce TFF/kulüp bülteni bekleniyor. |

## 6. Piyasa Oranları ve Kitapçı Marjı Özeti

- **Fiyatlanan Fikstür:** 79 / 79 fikstür (`joint_regularized_poisson_laplace_selected_v1`)
- **Kitapçı Marjı (Overround):** 1X2: +%11.5 | 2.5 Alt/Üst: +%8.0 | KG Var/Yok: +%8.5
- **Kapsam:** iddaa.com resmî fikstür oran kayıtları ve orantısal marjdan arındırılmış (no-vig) karşılaştırma.
- **Ayrıntılı Rapor:** `reports/market_odds/odds_comparison_report.md`

## 7. Kalibrasyon Grafikleri

- Tüm Modeller Kalibrasyonu: `reports/dashboard/calibration_plots/all_models_calibration.png`
- Lig Kalibrasyon Grafikleri: `reports/dashboard/calibration_plots/league_calibration_<slug>.png`
- Beklenen Kalibrasyon Hatası (ECE): Baz Model: `0.027`, Uyarlamalı Model: `0.026`, Ortak Model: `0.027`.

