<a id="top"></a>

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.svg">
  <img alt="Futbol Analiz — Olasılık Modelleme, Maç Öncesi Arşiv ve Piyasa Doğrulama" src="assets/banner-dark.svg" width="100%">
</picture>

<br/>

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Ligler](https://img.shields.io/badge/Lig-8%20Kul%C3%BCp%20Ligi-059669?style=for-the-badge)
![Skorlu Maç](https://img.shields.io/badge/Skorlu%20Ma%C3%A7-18.144-0284C7?style=for-the-badge)
![Birim Test](https://img.shields.io/badge/Birim%20Test-40%20Dosya-6366F1?style=for-the-badge)
![Durum](https://img.shields.io/badge/Durum-Ara%C5%9Ft%C4%B1rma%20S%C3%BCr%C3%BCm%C3%BC-D97706?style=for-the-badge)
![Pinnacle Test](https://img.shields.io/badge/Pinnacle%20615--Ma%C3%A7-%C3%9Cst%C3%BCnl%C3%BCk%20Desteklenmedi-DC2626?style=for-the-badge)

<p>
  <a href="#genel-bakis"><b>Genel Bakış</b></a> •
  <a href="#mimari"><b>Mimari</b></a> •
  <a href="#veri-kapsami"><b>Veri Kapsamı</b></a> •
  <a href="#dogrulama-bulgulari"><b>Doğrulama</b></a> •
  <a href="#kurulum-ve-kullanim"><b>Kurulum</b></a> •
  <a href="#otomasyon"><b>Otomasyon</b></a> •
  <a href="#proje-yapisi"><b>Proje Yapısı</b></a> •
  <a href="#belgeler-ve-raporlar"><b>Belgeler</b></a> •
  <a href="#veri-kaynaklari-ve-lisanslar"><b>Lisanslar</b></a>
</p>

</div>

---

> [!IMPORTANT]
> **Araştırma Sorumluluk Reddi:** Bu depo bir **araştırma ve veri mühendisliği** çalışmasıdır; yatırım veya bahis tavsiyesi içermez. Önceden tescil edilmiş 615 maçlık Pinnacle kapanış çizgisi testinde modelin piyasaya karşı istatistiksel olarak anlamlı bir üstünlüğü **desteklenmemiştir**. Kod ve raporlar kârlılık iddiası taşımaz; yalnızca ölçülebilir, tekrarlanabilir ve denetlenebilir olasılık tahmini üretmeye odaklanır.

<div align="center">

<table>
  <tr>
    <td align="center" width="25%">
      <sub><b>VERİ HAVUZU</b></sub><br/>
      <h3><code>20.006</code></h3>
      <sub><b>18.144</b> Skorlu Maç • 8 Lig<br/>29 Aralık 2026</sub>
    </td>
    <td align="center" width="25%">
      <sub><b>CANLI ARŞİV</b></sub><br/>
      <h3><code>248</code> Ölçülen</h3>
      <sub><b>140</b> Bekleyen • <b>0</b> Hata<br/>%64.1 İsabet • LL <code>0.9296</code></sub>
    </td>
    <td align="center" width="25%">
      <sub><b>PINNACLE TESTİ</b></sub><br/>
      <h3><code>615</code> Maç</h3>
      <sub>ΔLL <code>+0.02217</code><br/>Üstünlük Desteklenmedi • <code>Kelly</code> Kapalı</sub>
    </td>
    <td align="center" width="25%">
      <sub><b>KOD &amp; DENETİM</b></sub><br/>
      <h3><code>127</code> Script</h3>
      <sub><b>40</b> Test Dosyası<br/><code>SHA-256</code> Sabitli Akış</sub>
    </td>
  </tr>
</table>

</div>

---

<a id="genel-bakis"></a>
## 🎯 Genel Bakış

**Futbol Analiz**, ücretsiz ve kaynak hash'i (SHA-256) ile sabitlenmiş veriler kullanarak:

- **8 profesyonel kulüp liginde** maç skor dağılımı ve 1X2 / toplam gol / KG olasılıkları üretir,
- **Maç başlamadan önce kilitli tahmin arşivi** tutar ve sonuçlar geldikçe ileriye dönük performans ölçer,
- **Gerçek zaman damgalı İddaa oranlarını** model tahminlerinin yanında değiştirilemez (`append-only`) biçimde kaydeder,
- **Negatif beklenen değerli (`EV < 0`) seçimleri** ve doğrulanmamış piyasa farklarını açıkça işaretler,
- **Her veri kaynağını** kendi lisans ve atıf koşullarına göre ayrı katmanlarda tutar.

Temel kurallar [Bilimsel Doğruluk İlkesi](SCIENTIFIC_RIGOR_POLICY.md) içinde tanımlıdır.

<a id="mimari"></a>
### 🔄 Uçtan Uca Mimari

```mermaid
flowchart LR
    A["Açık Kaynaklar\nOpenFootball • OpenLigaDB\nTheSportsDB • TFF • İddaa"] --> B["SHA-256 Doğrulama\n& Veri Deposu"]
    B --> C["Model Aileleri\nPoisson • Uyarlamalı\nOrtak • Topluluk"]
    C --> D["Kilitli Maç Öncesi Arşiv\nprematch_forecasts & odds_log"]
    D --> E["Denetim, Kanıt Kapısı & Panel\ndashboard • pinnacle_evaluation"]
```

---

<a id="veri-kapsami"></a>
## 📊 Veri Kapsamı

Son günlük güncelleme: **29 Aralık 2026** ([Günlük Rapor](reports/daily_update/report.md))

| Veri Havuzu | Lig / Kapsam | Toplam Fikstür | Skorlu Maç | Son Skor Tarihi | Lisans / Köken |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `data/matches_curated.csv` | Premier League, Championship, La Liga, Bundesliga, Serie A, Ligue 1 | 15.820 | 14.311 | 2026-12-27 | OpenFootball (CC0) + OpenLigaDB (ODbL) + TheSportsDB |
| `data/tff_superlig/matches_verified.csv` | Trendyol Süper Lig (2021/22 – 2026/27) | 2.056 | 1.894 | 2026-12-21 | TFF resmî sayfaları (ticari olmayan araştırma) |
| `data/tff_1lig/matches_verified.csv` | Türkiye 1. Lig (2021/22 – 2026/27) | 2.130 | 1.939 | 2026-12-21 | TFF resmî sayfaları (ticari olmayan araştırma) |
| **Toplam** | **8 Profesyonel Kulüp Ligi** | **20.006** | **18.144** | **2026-12-27** | Lisans katmanları ayrı tutulur |

> **2026/27 Sezonu Güncel Skor Dağılımı (Avrupa 6 Lig):** Championship `276` • Premier League `170` • La Liga `169` • Serie A `160` • Bundesliga `126` • Ligue 1 `126`

**Ek Araştırma Veri Setleri**

- **TFF Türkiye Kupası** (`data/tff_cup/`): Çoklu müsabaka takvim deneyleri için 2021/22–2026/27 kupa fikstür ve sonuçları.
- **UEFA & Millî Takım Geçmişi**: Geçmiş sezon kulüp ve millî takım arşivleri ile 2026 Dünya Kupası ayrı ODbL tablosu ([kalite raporu](data/world_cup_2026/quality_report.json)).
- **Olay / xG / Korner Araştırması**: StatsBomb Open Data ve Wyscout CC BY 4.0 (2017/18 beş büyük lig) ile şut, xG ve korner deneyleri.
- **Gerçek Oran Kayıtları** (`data/odds_log/`): Maç öncesi canlı İddaa 1X2 / 2,5 Alt-Üst / KG oranları ve eşzamanlı model tahminleri.

> Not: `data/tff_*/raw/` ve `data/wyscout/raw/` gibi yeniden dağıtımı uygun olmayan veya büyük ham dosyalar `.gitignore` altındadır.

---

<a id="dogrulama-bulgulari"></a>
## 🔬 Doğrulama Bulguları

Bu depo olumsuz bulguları ve veri düzeltmelerini gizlemeden raporlar.

### 1. Maç Öncesi Canlı Arşiv (29 Aralık 2026)

Kaynak: [`reports/prematch_evaluation/report.md`](reports/prematch_evaluation/report.md)

| Ölçüt | Değer | Not |
| :--- | :---: | :--- |
| Sonuçlanan ve ölçülen tahmin | **248** | Resmî 90 dk sonucu eşleşen |
| Bekleyen (29 Aralık – 1 Ocak) | **140** | 35 fikstür × 4 model ailesi |
| Dışlanan | 11 | Geçersizlik / mükerrer grup |
| Veri hatası | **0** | Şema veya olasılık toplamı hatası yok |
| 1X2 Log-Loss (`result_log_loss`) | `0.9296` | Düşük daha iyi |
| 1X2 Brier (`result_brier`) | `0.5465` | Düşük daha iyi |
| Tam Skor Log-Loss (`score_log_loss`) | `3.1124` | Tam skor dağılımı |
| İsabet Oranı (`accuracy`) | `%64.1` | Canlı 248 tahmin üzerinde |

### 2. Model Aileleri Karşılaştırması

Kaynak: [`reports/dashboard/dashboard.md`](reports/dashboard/dashboard.md)

| Model Ailesi | Bekleyen | Benchmark LL | Benchmark Brier | Benchmark İsabet | Canlı LL | Canlı Brier | Canlı İsabet |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Baz Model (Zaman Ağırlıklı Poisson) | 35 | `0.9982` | `0.5962` | `%51.1` | `0.9287` | `0.5467` | `%65.8` |
| Uyarlamalı Skor Karışımı | 35 | `0.9978` | `0.5961` | `%51.1` | `0.9238` | `0.5412` | `%64.9` |
| Düzenlileştirilmiş Ortak Gol Modeli (Seçilmiş) | 35 | `0.9985` | `0.5964` | `%51.2` | `0.9238` | `0.5431` | `%63.2` |
| Ortak Gol Modeli (Ham Araştırma) | 0 | `0.9982` | `0.5962` | `%51.1` | `0.9794` | `0.5812` | `%57.9` |
| Harmanlanmış Topluluk Modeli (Uyarlamalı + Ortak) | 35 | `-` | `-` | `-` | Bekliyor | Bekliyor | Bekliyor |

> **Beklenen Kalibrasyon Hatası (ECE):** Baz Model `0.027` • Uyarlamalı Model `0.026` • Ortak Model `0.027`

<div align="center">
  <img src="reports/dashboard/calibration_plots/all_models_calibration.png" alt="Tüm modeller kalibrasyon grafiği — 1X2, 2.5 Üst ve KG Var" width="100%">
  <br/>
  <sub><i>Tüm modeller kalibrasyon eğrisi (Ev Sahibi, Beraberlik, Deplasman, 2,5 Üst ve Karşılıklı Gol Var) — <a href="reports/dashboard/dashboard.md">Panel Özeti</a></i></sub>
</div>

<details>
<summary><b>Örnek Lig Kalibrasyon Grafikleri (Süper Lig &amp; Premier League)</b></summary>

<br/>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="reports/dashboard/calibration_plots/league_calibration_tff_superlig.png" alt="Trendyol Süper Lig kalibrasyon grafiği" width="100%">
      <br/><sub><b>Trendyol Süper Lig</b></sub>
    </td>
    <td align="center" width="50%">
      <img src="reports/dashboard/calibration_plots/league_calibration_premier_league.png" alt="Premier League kalibrasyon grafiği" width="100%">
      <br/><sub><b>Premier League</b></sub>
    </td>
  </tr>
</table>

</details>

### 3. Pinnacle Kapanış Çizgisi Testi (Bağlayıcı Protokol)

Kaynak: [`reports/pinnacle_evaluation/report.md`](reports/pinnacle_evaluation/report.md) • Protokol: [`PRE_REGISTRATION_DECISION_RULE.md`](PRE_REGISTRATION_DECISION_RULE.md)

| Kapsam | Maç ($N$) | Küme ($K$) | Model LL | Pinnacle Shin LL | Fark ($\Delta LL$) | %95 Bootstrap GA | Karar |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Tüm Örneklem | 615 | 57 | `0.98393` | `0.96176` | `+0.02217` | `[+0.00594, +0.03664]` | **DESTEKLENMEZ** |
| Kilitli Alt Küme (29 Ekim öncesi) | 537 | 53 | `0.99253` | `0.96754` | `+0.02500` | `[+0.00838, +0.04005]` | **DESTEKLENMEZ** |

Bu sonuç nedeniyle `scripts/institutional_value_model.py` içindeki kanıt kapısı (`load_edge_evidence`) kasa payı (`Kelly`) üretimini kapalı tutar ve piyasa–model farklarını **`UNVERIFIED_EDGE`** olarak etiketler.

### 4. Veri Kökeni Düzeltmesi (25 Aralık 2026)

- Eski `data/market_odds/` altındaki **79 kaydın** gerçek iddaa.com çekimi değil, model tahminine sabit marj eklenerek üretilmiş fiyatlar olduğu tespit edildi.
- Bu kayıtlar `provenance: "model_derived"` olarak işaretlendi, üreten komut (`--archive-all-prematch`) kapatıldı ve tüm karşılaştırma scriptleri ile panelden çıkarıldı.
- Canlı çekilen **19 kulüp maçında** (4–7 Kasım) gözlenen gerçek İddaa 1X2 marjı ortalama **%16,6** (%14,7 – %19,1).
- İlgili belgeler: [Piyasa Karşılaştırma Raporu](reports/market_odds/odds_comparison_report.md) • [Eşleştirme ve Durma Kriterleri](reports/audit_matching_and_stopping_criteria.md) • [Uygulama Planı](UYGULAMA_PLANI.md) • [İddaa Birleşim Ön Kaydı](PRE_REGISTRATION_IDDAA_BLEND.md)

---

<a id="kurulum-ve-kullanim"></a>
## 🚀 Kurulum ve Kullanım

Temel veri, güncelleme ve tahmin komutları **Python 3.10+** standart kütüphanesiyle çalışır. Ortak gol modeli, istatistiksel değerlendirme ve grafikler için ek paketler [`requirements-joint-model.txt`](requirements-joint-model.txt) dosyasındadır:

```powershell
git clone https://github.com/faydinrepo/futbolanaliz.git
cd futbolanaliz

# İsteğe bağlı: ortak model, bilimsel testler ve grafikler için
pip install -r requirements-joint-model.txt
```

#### Günlük İşletim & Panel

```powershell
# Sekiz ligi güncelle, doğrula, paneli üret ve maç öncesi arşivi değerlendir
python scripts/daily_update.py
```

#### Gerçek İddaa Oran Kaydı & Kör Bakış Sayacı

```powershell
python scripts/log_iddaa_odds.py --update
python scripts/log_iddaa_odds.py --status
python scripts/evaluate_iddaa_blend.py --format text
```

#### Tek Maç Tahmini

```powershell
# Temel ve birleşik araştırma akışı
python scripts/predict_goal.py --league "Süper Lig" --home "GALATASARAY A.Ş." --away "FENERBAHÇE A.Ş." --date 2026-10-26 --format markdown
python scripts/unified_forecast.py --league "Süper Lig" --home "TÜMOSAN KONYASPOR" --away "GALATASARAY A.Ş." --date 2026-10-30 --format markdown
```

#### Araştırma Modelleri, Arşiv & Birim Testler

```powershell
python scripts/refresh_research_models.py
python scripts/batch_prematch_archive.py --allow-skips
python scripts/evaluate_prematch_forecasts.py
python scripts/dashboard.py
python scripts/verify_xgtables_manifest.py

# Birim testleri çalıştır (40 test dosyası)
python -m unittest discover -s tests
```

> [!NOTE]
> **Güvenlik Denetimleri:** `predict_goal.py`, son skor kaydı 14 günden eskiyse, maç saati geçmişse veya arada eksik geçmiş sonuç varsa hata verir. `--allow-stale` bayrağı yalnızca araştırma amaçlı gösterim içindir.

<details>
<summary><b>Veri Havuzu ve Modelleri Sıfırdan Yeniden Üretme Komutları</b></summary>

```powershell
python scripts/build_pilot.py
python scripts/build_pilot.py --manifest data/backfill/manifest.json --raw-dir data/backfill/raw --output data/backfill/matches.csv
python scripts/build_pilot.py --manifest data/current/manifest.json --raw-dir data/current/raw --output data/current/matches.csv
python scripts/validate_sources.py
python scripts/build_warehouse.py
python scripts/fetch_thesportsdb_scores.py
python scripts/enrich_openligadb.py
python scripts/train_goal_model.py
python scripts/fetch_tff_1lig.py --season all
python scripts/audit_tff_1lig.py
python scripts/train_tff_1lig.py
python scripts/fetch_tff_1lig.py --competition superlig --season all
python scripts/audit_tff_superlig.py
python scripts/train_tff_superlig.py
python scripts/train_low_score_model.py --league all --as-of 2026-10-28 --plots
python scripts/evaluate_goal_model.py --league all --plots
```

> `football-data.org` aracı için `FOOTBALL_DATA_API_KEY` ortam değişkeni gerekir; anahtar hiçbir zaman depoya yazılmaz.

</details>

---

<a id="otomasyon"></a>
## ⚙️ Otomasyon ve Güncel Akış

| Bileşen | Davranış ve Koruma Kuralı |
| :--- | :--- |
| **Günlük Oran Kaydı (`idd-oran-kaydi`)** | Yerel Windows Görev Zamanlayıcısı her gün **10:00**'da `scripts/log_iddaa_odds.py --update` çalıştırır. Önce `daily_update.py` ile sonuç ve modelleri tazeler, ardından önümüzdeki 48 saat içindeki lig maçlarının gerçek İddaa oranlarını ve model tahminlerini `data/odds_log/` altına yeni bir JSON dosyası olarak yazar (eski dosyalar değiştirilmez). Kapatmak için: `Disable-ScheduledTask -TaskName idd-oran-kaydi`. |
| **Avrupa Takvim Kayması Kuralı** | Yayın takvimi nedeniyle günü değişen maçlar eski tarihinde bulunamazsa `fetch_thesportsdb_scores.py` maçı tarihsiz de arar. Lig, sezon ve iki takım birebir aynıysa, maç bitmişse ve kayma en fazla **3 gün** ise sonuç ve gerçek tarih işlenir; eski tarih `source_date`, kaynak `fixture_date_origin = TheSportsDB` alanında saklanır. |
| **TFF Başlama Saati Kontrolü** | Günlük güncelleme, Süper Lig ve 1. Lig'in önümüzdeki **7 gündeki** haftalarını (ara varsa sıradaki haftayı) TFF sayfasından okur; yalnızca tarih veya saat değişmişse ilgili haftayı yeniler. |
| **Satır Sonu & SHA-256 Bütünlüğü** | [`.gitattributes`](.gitattributes) tüm metin dosyalarında `LF` standardını korur; [`scripts/content_hash.py`](scripts/content_hash.py) sabitlenmiş SHA-256 denetimlerinin CRLF/LF farkından etkilenmesini önler. |

---

<a id="proje-yapisi"></a>
## 📁 Proje Yapısı

```text
futbolanaliz/
├── assets/                        # Tema uyumlu SVG hero afişleri (açık / koyu)
├── data/
│   ├── matches_curated.csv        # Avrupa 6 lig birleştirilmiş ana tablo
│   ├── tff_superlig/              # Süper Lig doğrulanmış veri ve kalite raporu
│   ├── tff_1lig/                  # Türkiye 1. Lig doğrulanmış veri ve kalite raporu
│   ├── tff_cup/                   # Türkiye Kupası geçmiş ve güncel fikstür
│   ├── model/                     # Eğitilmiş model parametreleri ve deney çıktıları
│   ├── odds_log/                  # Değiştirilemez canlı İddaa oran + tahmin kayıtları
│   ├── market_odds/               # Eski kayıtlar (provenance: model_derived etiketli)
│   └── validation/                # OpenLigaDB, TheSportsDB, StatsBomb doğrulama verileri
├── reports/
│   ├── dashboard/                 # HTML / Markdown / JSON performans ve kalite paneli
│   ├── daily_update/              # Günlük işletim raporu
│   ├── prematch_evaluation/       # Maç öncesi arşiv sonuç değerlendirmesi
│   ├── pinnacle_evaluation/       # 615 maçlık Pinnacle kapanış çizgisi raporu
│   └── model_evaluation/          # Dönemsel hata ve kalibrasyon raporları
├── scripts/                       # 127 Python aracı (veri, model, doğrulama, rapor)
├── tests/                         # 40 unittest test dosyası
├── SCIENTIFIC_RIGOR_POLICY.md     # Bilimsel doğruluk ve şeffaflık kuralları
├── PRE_REGISTRATION_*.md          # Ön kayıtlı karar kuralları ve deney protokolleri
├── FUTBOL_VERI_VE_TAHMIN_ROADMAP.md
└── UYGULAMA_PLANI.md
```

---

<a id="belgeler-ve-raporlar"></a>
## 📚 Önemli Belgeler ve Raporlar

| Kategori | Belge |
| :--- | :--- |
| Yol Haritası & Plan | [Ayrıntılı Yol Haritası](FUTBOL_VERI_VE_TAHMIN_ROADMAP.md) • [Uygulama Planı](UYGULAMA_PLANI.md) |
| Kurallar & Ön Kayıtlar | [Bilimsel Doğruluk İlkesi](SCIENTIFIC_RIGOR_POLICY.md) • [Pinnacle Karar Kuralı](PRE_REGISTRATION_DECISION_RULE.md) • [Büyük Örneklem Eki](PRE_REGISTRATION_ADDENDUM_LARGE_SAMPLE.md) • [İddaa Birleşim Ön Kaydı](PRE_REGISTRATION_IDDAA_BLEND.md) • [Millî Maç Değerlendirme Protokolü](PRE_REGISTRATION_NATIONAL_EVALUATION.md) |
| Güncel Operasyon | [Günlük Güncelleme Raporu](reports/daily_update/report.md) • [Panel (Markdown)](reports/dashboard/dashboard.md) • [Panel (HTML)](reports/dashboard/dashboard.html) • [Maç Öncesi Değerlendirme](reports/prematch_evaluation/report.md) |
| Model Deneyleri | [Dönemsel Hata & Kalibrasyon](reports/model_evaluation/report.md) • [Ortak Gol Modeli](reports/2026-10-28-joint-goal-model.md) • [Uyarlamalı Skor Birleşimi](reports/2026-10-28-adaptive-score.md) • [Dixon–Coles Deneyi](reports/2026-10-28-low-score.md) • [Rakip Gücü Modeli](reports/2026-10-28-strength-model.md) • [Millî Yük & Olay Modelleri](reports/2026-10-28-event-workload.md) |
| Piyasa & Denetim | [Pinnacle 615-Maç Raporu](reports/pinnacle_evaluation/report.md) • [Eşleştirme & Durma Kriterleri](reports/audit_matching_and_stopping_criteria.md) • [Eski Piyasa Raporu (Geçersiz)](reports/market_odds/odds_comparison_report.md) |

---

<a id="veri-kaynaklari-ve-lisanslar"></a>
## 📄 Veri Kaynakları ve Lisanslar

Bu depo farklı lisanslara tabi kaynakları birbirinden **ayrı** tutar; yeniden kullanım öncesinde ilgili kaynağın koşullarına uyulmalıdır:

| Kaynak | Lisans / Kullanım Koşulu |
| :--- | :--- |
| **[OpenFootball](https://github.com/openfootball)** | CC0 (kamu malı). |
| **[OpenLigaDB](https://www.openligadb.de/)** | ODbL — `matches_curated.csv` ve güncel UEFA tabloları bu nedenle ana CC0 havuzundan ayrı tutulur. |
| **[TheSportsDB](https://www.thesportsdb.com/docs_terms_of_use.php)** | Ücretsiz API kullanım koşullarına tabidir; görsel içerik kullanılmaz. |
| **[TFF](https://www.tff.org/Default.aspx?pageID=179)** | Kaynak gösterilerek ticari olmayan kullanım ve kişisel araştırma; ham HTML dosyaları yeniden dağıtılmaz. |
| **StatsBomb Open Data & Wyscout** | Kendi açık veri lisans ve atıf koşullarına (Wyscout: CC BY 4.0) tabidir. |
| **[Open-Meteo](https://open-meteo.com/en/terms)** | CC BY 4.0 atıf ve ücretsiz API için ticari olmayan kullanım koşulları. |
| **SportScore** | <a href="https://sportscore.com/" rel="dofollow" title="Sports data by SportScore">Powered by SportScore</a> |

---

<div align="center">
  <sub><a href="#top">⬆ Yukarı Dön</a></sub>
</div>
