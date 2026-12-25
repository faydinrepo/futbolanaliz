# Önceden Kayıtlı Karar Kuralı ve Değerlendirme Protokolü (Pre-Registration Protocol)
*Revizyon 3 — Kapsam, Model İzolasyonu, Kümelenmiş Bootstrap ve Çift Yönlü Karar Kuralı*

Bu belge, modelin piyasa kapanış çizgisine karşı test edilmesinden önce bağlayıcı bilimsel standartları, istatistiksel hipotezi ve karar kuralını yazılı olarak dondurur. Test çıktısı üretilmeden önce git geçmişine kilitlenmiştir.

- **Protokol İlk Kayıt:** 2026-11-13 14:05:00 (+03:00) | Commit: `d2ba18c`
- **Revizyon 2:** 2026-11-13 14:35:00 (+03:00) | Commit: `44c1f98`
- **Revizyon 3:** 2026-11-13 14:42:00 (+03:00)
- **Referans Model:** `joint_regularized_poisson_laplace_selected_v1` (Git Commit `72aadb3`, 2026-10-29)

---

## 1. Veri Kaynağı, Kapanış Doğrulaması ve Örneklem

* **Birincil Veri Kaynağı:** Pinnacle kapanış oranlarını içeren, CC BY 4.0 lisanslı açık GitHub veri seti ([`tipsaudit/track-record-public`](https://github.com/tipsaudit/track-record-public) - `tipsaudit-predictions-all.csv`).
* **Pinnacle Kapanış Hattı Doğrulaması:** 
  - Veri seti dokümantasyonunda `pin_close_*` değerlerinin maç başlama vuruşunda (`kickoff_utc`) dondurulan son oranlar olduğu belirtilmiştir.
  - 86 maçlık yerel çapraz kontrolde ortalama Pinnacle marjının %2.39 - %3.55 olduğu (keskin piyasa karakteristiği) ve yerel İddaa perakende marjından (%11.4 - %11.7) net biçimde ayrıştığı doğrulanmıştır.
* **Kapsam ve Lig Filtresi (Sonuçlara Bakılmadan Yapılan Sayım):**
  - **Premier League:** 80 maç (Ort. Marj: +%3.12)
  - **Championship:** 143 maç (Ort. Marj: +%3.55)
  - **La Liga:** 88 maç (2 ertelenen/iptal maç elenmiştir, Ort. Marj: +%3.07)
  - **Serie A:** 90 maç (Ort. Marj: +%3.21)
  - **Bundesliga:** 72 maç (Ort. Marj: +%3.27)
  - **Ligue 1:** 72 maç (Ort. Marj: +%3.22)
  - **Süper Lig:** 70 maç (Ort. Marj: +%3.72)
  - **Toplam Geçerli Maç Sayısı:** **615 maç**
* **Veri Anomalisi Düzeltmesi:** TipsAudit veri setinde `teams_reversed_after_logging = 1` olarak işaretlenen 1 maç (2026-08-23 Rennes vs PSG) ev sahibi/deplasman tersliği nedeniyle doğru takımlarla hizalanmıştır.

---

## 2. Model Seçimi ve Sızıntı Beyanı (Leakage & Blindness Statement)

* **Hiperparametre Dondurulması:** `joint_regularized_poisson_laplace_selected_v1` modelinin hiperparametreleri (`half_life`, `precision`, `temperature`, `blend`), 2026-10-29 tarihinde (Commit `72aadb3`) yalnızca önceki sezonlar (2023-24, 2024-25, 2025-26) kullanılarak optimize edilmiş ve dondurulmuştur. 2026-27 test sezonu verisi hiperparametre optimizasyonuna dahil edilmemiştir.
* **Yürüyen Pencereli Eğitim (Walk-Forward Retraining):** Model her ayın ilk maçında yeniden eğitilir (`scripts/train_joint_goal_model.py`) ve sadece o tarihten kesinlikle önceki maç sonuçlarını kullanır.
* **Açık Körlük Kısıtı (Non-Blind Test Beyanı):**
  > [!WARNING]
  > Daha önce incelenen 59 maçlık ön test (ΔLL = −0.0016) bu 615 maçlık havuzun içindedir. Karar kuralı bu ön bulgudan sonra kaleme alınmıştır. Dolayısıyla bu test geriye dönük (retrospektif out-of-sample) bir doğrulamadır; mutlak bağımsız kanıt ancak 5 Kasım 2026 sonrasında maç başlamadan önce kilitlenecek ileriye dönük (prospektif) maçlarla elde edilebilir.

---

## 3. İstatistiksel Güç Kısıtı (Underpowered Test Uyarısı)

* **Örneklem:** Eldeki geçerli maç sayısı **615**'tir.
* **Tespit Edilebilir Asgari Fark ($\delta$):** $SD \approx 0.045$ varyans ile 615 maçta %80 güçle tespit edilebilecek asgari fark $\delta \approx 0.0051$'dir. Piyasa karşısında 0.002 - 0.003 düzeyindeki ince avantajlar bu örneklemde istatistiksel gürültüden ayırt edilemeyebilir.
* **Yorum Kuralı:** Güven aralığı sıfırı keserse, sonuç "model piyasadan yetersizdir" şeklinde değil, **"eldeki örneklem boyutu piyasaya karşı üstünlüğü kanıtlamak için yetersiz güçtedir (underpowered)"** şeklinde raporlanacaktır.

---

## 4. Metodoloji ve Bootstrap Kümeleme

* **Birincil Metrik:** Çok sınıflı 1X2 Log-Loss.
* **Birincil No-Vig Yöntemi:** **Shin (1993)** yöntemi (SciPy bounded scalar optimization).
* **İkincil Duyarlılık Kontrolleri:** Power yöntemi ve orantılı (additive) normalizasyon.
* **Kümelenmiş Bootstrap (Cluster-Bootstrap):** Maçlar haftalık fikstür döngülerinde tam bağımsız olmadığından, bootstrap ($B = 10.000$) maç bazında değil, **maç günü / tarih kümesi (matchdate cluster)** bazında bloklanarak uygulanacaktır.
* **Lig Düzeyi İncelemeler:** 7 ligin tekil sonuçları yalnızca betimleyici (descriptive) olarak sunulacak; çoklu karşılaştırma (multiple testing / cherry-picking) hatasına düşmemek için karar kuralı lig bazında değil, yalnızca 615 maçlık havuzun tamamı üzerinden değerlendirilecektir.

---

## 5. Çift Yönlü Bağlayıcı Karar Kuralı (Bidirectional Decision Rule)

Eşleşmiş kümelenmiş bootstrap ($B = 10.000$) ile hesaplanan log-loss farkı:

$$\Delta LL = LL_{\text{model}} - LL_{\text{pinnacle\_shin}}$$

> [!IMPORTANT]
> **BAĞLAYICI KARAR KURALI:**
> 1. **$\text{CI}_{\text{upper}} \ge 0$ ise:** Modelin Pinnacle kapanış çizgisine karşı istatistiksel olarak anlamlı bir bilgi üstünlüğü olduğu hipotezi **DESTEKLENMEZ**. Model gerçek para bahis kararlarında bağımsız karar verici olarak **KULLANILMAZ**.
> 2. **$\text{CI}_{\text{upper}} < 0$ ise:** Modelin üstünlüğü ön bulgu olarak kaydedilir ancak model doğrudan kontrolsüz üretime alınmaz. Bulgunun kalıcılığını teyit etmek amacıyla 5 Kasım 2026 sonrası ileriye dönük (prospektif) maçlarda kilitlenerek tekrarlanması **ZORUNLUDUR**.

---

## Düzeltme Notu — 25 Aralık 2026 (kural metni değiştirilmemiştir)

* 1. bölümdeki "86 maçlık yerel çapraz kontrol" ve "yerel İddaa perakende marjı (%11.4 - %11.7)" ifadeleri geçersizdir. Karşılaştırılan yerel kayıtlar gerçek İddaa oranı değil, modelin kendi tahminine %11,5 marj eklenerek üretilmiş fiyatlardır. Canlı çekilmiş ve maç başlamadan kaydedilmiş 19 kulüp maçında (4–7 Kasım) gerçek İddaa 1X2 marjı ortalama %16,6'dır (en düşük %14,7, en yüksek %19,1).
* Karar kuralı ve 615 maçlık test etkilenmez: ikisi de yalnızca TipsAudit'teki Pinnacle oranlarını kullanır.
