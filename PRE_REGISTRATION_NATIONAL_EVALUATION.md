# Önceden Kayıtlı Milli Maç Değerlendirme Protokolü (Pre-Registration Protocol)
*Belge:* `PRE_REGISTRATION_NATIONAL_EVALUATION.md`  
*Tarih:* 2026-11-13 15:15:00 (+03:00)  
*Referans Kilitli Tahminler:* `reports/national_evaluation/pre_kickoff_predictions_locked.json` (Commit `6c9b378`)

Bu belge, bu akşam (13 Kasım 2026) ve takip eden günlerde (14-16 Kasım 2026) oynanacak 12 UEFA Uluslar Ligi maçının taktiksel motor tahminlerinin piyasa kapanış oranları ve nihai maç sonuçlarıyla nasıl kıyaslanacağını maçlar başlamadan önce bağlayıcı biçimde dondurur.

---

## 1. Örneklem Boyutu ve İstatistiksel Sınır Uyarısı

* **Örneklem:** Toplam 12 maç (Bu akşam 4 maç, 14 Kasım'da 3 maç, 15 Kasım'da 4 maç, 16 Kasım'da 1 maç).
* **İstatistiksel Güç Kısıtı:** 12 maçlık bir örneklem, herhangi bir istatistiksel hipotez testi veya model üstünlüğü iddiası için **tamamen yetersiz güçtedir (severely underpowered)**. Bu örneklem boyutuyla model ile piyasa arasındaki farkın istatistiksel olarak anlamlı biçimde ayırt edilmesi matematiksel olarak imkansızdır.
* **Raporun Niteliği:** Değerlendirme **yalnızca betimleyici (descriptive)** sapma, kalibrasyon gözlemi ve log-loss ölçümü olarak sunulacaktır. Kesin hüküm veya "model kanıtlandı/çöktü" iddiası üretilmeyecektir.

---

## 2. Metodolojik Kurallar ve Metrikler

1. **Birincil Karşılaştırma Tabanı (Benchmark):**
   - İddaa kapanış çizgisi (22:15 ve 22:40 çekimleri).
   - Marjdan arındırma: **Shin (1993)** no-vig yöntemi.
   - İkincil duyarlılık: Power ve orantılı normalizasyon.
2. **Kullanılacak Metrikler:**
   - Çok sınıflı 1X2 Log-Loss ($LL = -\ln(p_{\text{gerçekleşen}})$).
   - 2.5 Gol Üst/Alt Log-Loss.
   - Brier Skoru ($\sum (p_i - y_i)^2$).
   - Piyasa Sapması (Mean Absolute Deviation - MAD): $\frac{1}{3} \sum |p_{\text{model}} - p_{\text{shin\_fair}}|$.
3. **Kupon Tutturma / Kasa / PnL Yasağı:**
   - 12 maçlık örneklemde kupon tutturma oranı, getiri yüzdesi (ROI) veya kar/zarar (P/L) hesabı **kesinlikle raporlanmayacaktır**.
   - Küçük örneklemlerde kuponun tutması veya yatması tamamen rastgele varyanstır; modelin kalitesine dair hiçbir bilimsel bilgi taşımaz.
4. **EV İfadelerinin Tanımı:**
   - İlk çıktılarda görülen "+%25 ile +%131 arası EV" ifadeleri bir finansal getiri vaadi değil; modelin sübjektif varsayımları ile piyasa konsensüsü arasındaki sapmanın büyüklüğünü gösteren bir göstergedir.

---

## 3. Operasyonel Zaman Çizelgesi ve Çekimler

Bu akşam oynanacak 4 maç (Hollanda-Yunanistan, Sırbistan-Almanya, Slovenya-İsviçre, İskoçya-K. Makedonya) için:
- **T-3h Çekimi (19:45):** İlk erken oran hareketi ve pazar doluluk kontrolü.
- **T-30m Kapanış Çekimi (22:15):** Ana perakende kapanış çizgisi.
- **T-5m Nihai Çekim (22:40):** Maç başlamadan hemen önceki son likidite/kadro yansıması.
- **Sonuç Girişi (Maç Sonu):** Resmi skorlar girilerek log-loss ve Brier skorları betimleyici olarak raporlanacaktır.

