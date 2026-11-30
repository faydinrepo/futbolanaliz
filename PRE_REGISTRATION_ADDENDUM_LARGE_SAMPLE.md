# Büyük Örneklem Pinnacle Kapanış & Kapsama Değerlendirmesi — Ön Kayıt Protokol Eki
*Pre-Registration Addendum to `PRE_REGISTRATION_DECISION_RULE.md` (Revizyon 3)*

Bu belge, büyük örneklemli (`football-data.co.uk`) geriye dönük walk-forward değerlendirmesi, kapsama (encompassing) testi ve piyasa yeniden kalibrasyon kontrolü çalıştırılmadan **önce** tek birincil metriği, bağlayıcı karar kuralını, sıfır-sızıntı şartlarını ve ikincil metrikleri dondurur.

---

## 1. Kapsam ve Veri Kaynağı

* **Hedef Ligler (7 Lig):**
  1. `Premier League` (`E0`)
  2. `Championship` (`E1`)
  3. `La Liga` (`SP1`)
  4. `Bundesliga` (`D1`)
  5. `Serie A` (`I1`)
  6. `Ligue 1` (`F1`)
  7. `Süper Lig` (`T1`)
* **Veri Kaynağı:** `football-data.co.uk` sezonluk CSV arşivleri (`2021-22`, `2022-23`, `2023-24`, `2024-25`, `2025-26`).
* **Değerlendirme Sezonları:**
  * Tam walk-forward tahmin üretimi: `2023-24`, `2024-25`, `2025-26` (her sezon yalnızca bir önceki sezon(lar) üzerinde seçilen hiperparametrelerle tahmin edilir).
  * Encompassing (kapsama) ve piyasa yeniden kalibrasyonu değerlendirme penceresi: `2024-25` ve `2025-26` (çünkü `2023-24` havuzu ilk out-of-sample sezon olarak $w$ ve piyasa kalibrasyonu $T$ öğrenimi için başlangıç tabanını oluşturur).
  * **Dokunulmamış Nihai Test Sezonu (Primary Holdout):** `2025-26`.

---

## 2. Sıfır-Sızıntı (Zero-Leakage) Garantisi

Her değerlendirme sezonu $S$ için:
1. **Model Hiperparametreleri (`v1` ve `v2`):** Yalnızca $< S$ sezonları üzerinde (bir önceki doğrulama sezonu `season_before(S)` kullanılarak) seçilir; sezon içi tahminler aylık walk-forward kesme tarihleriyle yalnızca geçmiş sonuçlardan öğrenilir.
2. **Piyasa Yeniden Kalibrasyonu ($T_{\text{mkt}}$ / Çok Sınıflı Lojistik Kalibrasyon):** Yalnızca $< S$ sezonlarında eşleşmiş Pinnacle Shin kapanış olasılıkları üzerinde kestirilir ve $S$ sezonuna dondurulmuş olarak uygulanır.
3. **Kapsama Ağırlığı ($w_{\text{OOS}}$):** Yalnızca $< S$ sezonlarında log-loss minimize edilerek kestirilir ve $S$ sezonuna dondurulmuş olarak uygulanır.

---

## 3. Tek Birincil Metrik ve Bağlayıcı Karar Kuralı

Pinnacle Shin kapanış olasılığı ($p_{\text{shin}}$), yalnızca önceki sezon(lar)da kestirilen sıcaklık ölçeklemesiyle yeniden kalibre edilerek kontrol piyasa tahmini elde edilir:

$$p_{\text{market\_recal}} \propto p_{\text{shin}}^{1 / T^*_{\text{prior}}}$$

*(Duyarlılık kontrolü olarak çok sınıflı lojistik yeniden kalibrasyon $\text{softmax}(a \log p_{\text{shin}} + b)$ ayrıca raporlanır.)*

Geometrik olasılık havuzu:

$$p_{\text{pool}}(w) \propto p_{\text{market\_recal}}^{\,1 - w} \cdot p_{\text{model}}^{\,w}, \qquad w \in [0, 1]$$

Önceki sezon(lar)da öğrenilen $w^*_{\text{prior}}$ ile $S$ sezonunda ölçülen **Birincil Metrik**:

$$\Delta LL_{\text{enc}} = LL\big(p_{\text{pool}}(w^*_{\text{prior}})\big) - LL\big(p_{\text{market\_recal}}\big)$$

### Bağlayıcı Karar Kuralı (Tarih-Kümeli Paired Bootstrap, $B = 10{,}000$, Sabit Seed `42`)

Dokunulmamış nihai test sezonu `2025-26` üzerinde (ve ikincil kontrol olarak `2024-25` + `2025-26` birleşik havuzunda), **maç günü / tarih kümesi** bazlı paired bootstrap %95 güven aralığı $[\text{CI}_{\text{lower}}, \text{CI}_{\text{upper}}]$ hesaplanır:

1. **$\text{CI}_{\text{upper}} < 0$ ise:** Model (`v1` veya `v2`), yeniden kalibre edilmiş Pinnacle kapanış çizgisinin üzerine istatistiksel olarak anlamlı out-of-sample bilgi eklemektedir (**ENCOMPASSING DESTEKLENİR**).
2. **$\text{CI}_{\text{lower}} > 0$ ise:** Model havuzu yeniden kalibre edilmiş Pinnacle kapanış çizgisini anlamlı biçimde bozmaktadır (**BOZUCU / REJECT**).
3. **Güven aralığı $0$'ı kesiyorsa (veya $w^*_{\text{prior}} = 0$ ise):** Sonuç **"belirsiz / istatistiksel olarak ayırt edilemez (inconclusive)"** olarak raporlanır; güven aralığı dar olmadan kesin "sıfır bilgi" iddiasında bulunulmaz.

---

## 4. İkincil Metrikler (Karar Kuralına Bağlı Değil — Açıkça Betimleyici)

Çoklu test (multiple testing) sapmasını önlemek için aşağıdaki metrikler yalnızca tanılayıcı ve betimleyici amaçla raporlanır:

1. **Doğrudan Piyasa Farkları:** `v1 − Pinnacle_Shin` ve `v2 − Pinnacle_Shin` 1X2 Log-Loss ve Brier farkları.
2. **Doğrudan Model Karşılaştırması (Paired Bootstrap `v2 − v1`):**
   * 1X2 Log-Loss farkı,
   * **1X2 Ranked Probability Score (RPS):** $\text{RPS} = \frac{1}{2}\sum_{k=1}^{2}\left(\sum_{j=1}^{k}(p_j - y_j)\right)^2$ (sıralı ev/beraberlik/deplasman yapısı için),
   * **Tam Skor Log-Likelihood (`score_log_loss`):** Gerçekleşen $(h, a)$ skoru için $-\log P(H=h, A=a)$.
3. **Kalibrasyon Tanısı:**
   * Birincil kalibrasyon metriği: **Çok sınıflı lojistik kalibrasyon eğimi** $\beta$ ($\text{softmax}(\beta \log p)$ fit edilerek; ideal $\beta = 1.0$).
   * Süreklilik metriği: Top-1 ECE ve Sınıf-Bazlı ECE.
4. **Yaklaşık CLV Analizi (`PSH/PSD/PSA` → `PSCH/PSCD/PSCA`):**
   * **Açık Etiketleme:** `football-data.co.uk` dosyalarındaki `PSH/PSD/PSA` sütunları gerçek piyasa açılış oranı değil, **maç öncesi ara anlık görüntü (pre-match snapshot)** niteliğindedir. Gerçek açılış→kapanış analizi yerel zaman damgalı snapshot arşiviyle yapılır; büyük havuzdaki ölçüm yalnızca destekleyici/yaklaşık sinyal olarak raporlanır.
5. **Lig Bazlı Kırılım:** 7 lig için betimleyici dağılım (karar kuralını değiştirmez).

---

## Revizyon 2 (2026-11-30) — Faz 1: `tipsaudit/track-record-public` Geçişi, 5 Kapı ve Dışlama Kuralları

### A. Veri Kaynağı Değişikliği Gerekçesi (Kapı 5 — Ağ Engeli Kaydı)
* `www.football-data.co.uk` alan adı bu ortamdan hem HTTPS (`WinError 10054` / `ConnectTimeoutError`) hem HTTP üzerinden erişilememektedir. Çok-sezonlu (`~7.500` maç) ve şut tabanlı xG vekili (`HS/AS/HST/AST`) fazı için çevrimdışı CSV dosyalarının harici olarak temini beklenirken, **Faz 1** olarak GitHub üzerindeki güncel `tipsaudit/track-record-public` (`2026-11-30` anlık görüntüsü, **CC BY 4.0**) aktive edilmektedir.
* **Körlük Beyanı:** Bu revizyon ve commit, `2026-11-06` sonrası yeni maç dilimi üzerinde **hiçbir model tahmini, log-loss veya kapsama sonucu hesaplanmadan/görülmeden önce** yazılmış ve git geçmişine kilitlenmiştir.

### B. Örtüşme Haritası ve Alt Küme Etiketleme Kuralları (Kapı 1 ve Kapı 2)
1. **Hiperparametre Tuning Sezonlarıyla Sıfır Çakışma:** Hem `v1` (`2026-10-29`, commit `72aadb3`) hem `v2` (`<= 2025-26` doğrulama seçimi) yalnızca `<= 2025-26` sezonlarında ayarlanmıştır; `tipsaudit` içindeki tüm `2026-27` maçları hiperparametre seçim tarihinin/sezonunun dışındadır.
2. **Keşifsel / Önceki Değerlendirme Kümesi (`seen_615`):** Daha önce [evaluation_summary.json](reports/pinnacle_evaluation/evaluation_summary.json) ve [walk_forward_evaluation_records.csv](reports/pinnacle_evaluation/walk_forward_evaluation_records.csv) içinde analiz edilen `615` maç (`id` eşleşmesiyle) **keşifsel / daha önce görülmüş küme** olarak etiketlenir; bu küme yalnızca piyasa yeniden kalibrasyonu ($T^*_{\text{mkt}}$ / lojistik) ve kapsama ağırlığı ($w^*$) kestirimi için **ön eğitim penceresi** olarak kullanılır.
3. **Ayar Sonrası, Analizden Önce Sonuçları Görülmemiş Küme (`post_tuning_unseen`):** `seen_615` kümesinde yer almayan yeni maçlar **"ayar sonrası, analizden önce sonuçları görülmemiş (post-tuning unseen)"** olarak etiketlenir (**"tamamen prospektif" olarak adlandırılmaz**, çünkü protokol eki `2026-11-30` tarihinde dondurulmuştur).
4. **Genişleyen Aylık Walk-Forward Kontrolü:** Tüm `2026-27` TipsAudit havuzunda (`< 2026-10-01` başlangıç penceresiyle `>= 2026-10-01` aylarını aylık refit ederek) ek bir sızıntısız yürüyen kontrol de raporlanır.

### C. Önceden Kayıtlı Veri Kalitesi ve Dışlama Kuralları (Kapı 3)
Sonuçlara bakılmadan aşağıdaki katı dışlama ve düzeltme kuralları uygulanır:
1. **Lig Filtresi:** Yalnızca 7 hedef lig (`Premier League`, `Championship`, `La Liga`, `Serie A`, `Bundesliga`, `Ligue 1`, `Süper Lig`) dahil edilir.
2. **Geçersiz / Ertelenen Kayıtlar:** `void_reason` boş olmayan veya `result` alanı `{"1", "X", "2"}` dışında kalan satırlar dışlanır.
3. **Kapanış Oranı Kalite Kapısı:** `pin_close_home`, `pin_close_draw`, `pin_close_away` değerlerinden herhangi biri eksik, `<= 1.0` olan veya kapanış overround toplamı $\sum (1/o) \notin [1.00, 1.12]$ aralığı dışında kalan satırlar bozuk kayıt olarak dışlanır.
4. **Ters Takım Düzeltmesi:** `teams_reversed_after_logging == 1` işaretli kayıtlarda ev/deplasman takımları, açılış/kapanış ev-deplasman oranları ve `1`/`2` sonucu deterministik olarak yer değiştirilir.
5. **CLV Açılış Oranı Kalite Kapısı (`pin_open_*` → `pin_close_*`):** CLV alt analizinde `pin_open_home/draw/away > 1.0` ve açılış overround $\in [1.00, 1.15]$ şartı aranır.
6. **Yerel Fikstür & Skor Doğrulaması:** Yerel doğrulanmış tablolarda (`matches_curated.csv` / `tff_superlig/matches_verified.csv`) ±2 gün penceresinde takım adı ve `1X2` sonucuyla birebir eşleşmeyen satırlar dışlanır; eşleşmeyen her satır lig ve dönem bazında ("yerel tabloda henüz skoru yok" vs "takım adı eşleşme boşluğu") ayrılarak şeffaf biçimde raporlanır.

### D. Faz 1 Birincil Metrik ve Bağlayıcı Karar Kuralı
* **`post_tuning_unseen` alt kümesi** üzerinde, `seen_615` kümesinde kestirilen $T^*_{\text{mkt}}$ ve $w^*$ ile ölçülen:
  $$\Delta LL_{\text{enc}} = LL\big(p_{\text{pool}}(w^*)\big) - LL\big(p_{\text{market\_recal}}\big)$$
* Tarih-kümeli paired bootstrap ($B = 10{,}000$, sabit seed `42`) %95 güven aralığına göre:
  * **$\text{CI}_{\text{upper}} < 0$:** `ENCOMPASSING DESTEKLENİR` (model yeniden kalibre edilmiş Pinnacle kapanış çizgisinin üzerine anlamlı out-of-sample bilgi ekler).
  * **$\text{CI}_{\text{lower}} > 0$:** `BOZUCU / REJECT` (model havuzu kapanış çizgisini bozar).
  * **GA $0$'ı kesiyorsa (veya $w^* = 0$ ise):** `BELİRSİZ (INCONCLUSIVE)` — özellikle örneklem boyutu küçükken kesin "sıfır bilgi" iddiası yapılmaz, güç kısıtı açıkça belirtilir.

### E. Lisans ve Atıf (CC BY 4.0)
* Bu fazdaki piyasa oranları ve kapanış verisi [`tipsaudit/track-record-public`](https://github.com/tipsaudit/track-record-public) (**CC BY 4.0**) veri setinden alınmıştır ve tüm rapor çıktılarında kaynak atfı ile sunulur.

