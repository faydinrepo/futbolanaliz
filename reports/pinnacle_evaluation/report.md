# Pinnacle Kapanış Çizgisi Walk-Forward Değerlendirme Raporu
*Model: `joint_regularized_poisson_laplace_selected_v1` (Commit `72aadb3`)*  
*Protokol: `PRE_REGISTRATION_DECISION_RULE.md` (Commit `38dced5`)*  
*Tarih: 2026-11-13 14:46:00 (+03:00) | Revizyon 2*

---

## Yönetici Özeti ve Nihai Karar

Önceden tescil edilmiş protokol (`PRE_REGISTRATION_DECISION_RULE.md`, Revizyon 3) kapsamında yürütülen 615 maçlık walk-forward testinin sonuçları aşağıdadır:

| Kapsam | Örneklem ($N$) | Küme ($K$) | Model Log-Loss | Pinnacle Shin Log-Loss | $\Delta LL$ Farkı | %95 Kümelenmiş Bootstrap GA | Bağlayıcı Karar Kuralı |
|---|---:|---:|---:|---:|---:|:---:|:---:|
| **Tüm Örneklem (Tam Küme)** | **615** | 57 | **0.98393** | **0.96176** | **+0.02217** | **[+0.00594, +0.03664]** | **DESTEKLENMEZ** |
| **Kilitli Alt Küme (29 Ekim Öncesi)** | **537** | 53 | **0.99253** | **0.96754** | **+0.02500** | **[+0.00838, +0.04005]** | **DESTEKLENMEZ** |

> [!IMPORTANT]
> **BAĞLAYICI KARAR KURALI ÇIKTISI:**  
> $\Delta LL$ kümelenmiş bootstrap güven aralığının üst sınırı sıfırdan küçük değildir ($\text{CI}_{\text{upper}} = +0.03664 \ge 0$).  
> Aksine, %95 güven aralığının tamamı pozitif bölgededir (`[+0.00594, +0.03664]`).  
> **HİPOTEZ DESTEKLENMEZ.**  
> Test edilen kulüp modelinin (`joint_regularized_poisson_laplace_selected_v1`) Pinnacle kapanış çizgisine kıyasla daha yüksek log-loss ve daha zayıf kalibrasyona sahip olduğu ölçülmüştür. Model, gerçek para bahis kararlarında bağımsız bir karar verici olarak **kullanılamaz**.

---

## 1. Veri Seti, Kapsam ve Tahmin Türü Ayrımı

### A. Tahmin Kümelerinin Şeffaf Ayrımı
Test havuzundaki 615 maç iki farklı kategoriden oluşmaktadır:
1. **Retrospektif Kilitli Tahminler ($N = 537$ maç):** 2026-10-29 tarihinde depoya kaydedilmiş olan `reports/joint_goal_model/{league}_predictions.csv` dosyalarında dondurulmuş tahminlerdir. 14 Ağustos – 28 Ekim 2026 arasındaki maçları kapsar.
2. **Geriye Dönük Yürüyen Pencereli Tahminler ($N = 78$ maç):** 2026-10-29 ile 2026-11-04 arasında oynanan ve dondurulmuş CSV dosyalarında yer almayan maçlardır. Bu maçlar, modelin aylık yürüyen pencereli kuralı (`train_joint_goal_model.py`) birebir taklit edilerek, yalnızca maç tarihinden önceki sonuçlarla sonradan üretilmiştir.
Her iki kümede de (%95 GA tamamen pozitif) karar kuralı aynı sonucu vermektedir.

### B. Eşleşme ve Veri Temizliği
- **Taranan Maç:** 7 hedef ligde 617 maç.
- **Elenen Maç:** 2 maç (La Liga'da ertelenen/iptal edilen maçlar).
- **Geçerli Maç:** 615 maç (537 kilitli + 78 yürüyen pencereli).
- **Eşleşmeyen Maç:** 0 maç (Tüm 615 maç model takımlarıyla birebir eşleştirilmiştir).
- **Düzeltme:** TipsAudit veri setinde `teams_reversed_after_logging = 1` olan 1 maç (2026-08-23 Rennes vs PSG) ev sahibi/deplasman düzeltmesi yapılarak doğru takımlarla hizalanmıştır.
- **Pinnacle Kapanış Doğrulaması:** 86 maçlık yerel İddaa arşiviyle yapılan çapraz kontrolde Pinnacle marjının ortalama %2.39 – %3.55 aralığında olduğu teyit edilmiştir.
  - *Düzeltme (25 Aralık 2026):* Bu çapraz kontroldeki yerel kayıtlar gerçek İddaa oranı değil, modelden türetilmiş fiyatlardır; kontrol bağımsız bir doğrulama sayılmaz. Pinnacle oranları ve 615 maçlık sonuç etkilenmez.

### C. Kapsam ve Sınırlılıklar
- **Test Edilen Model Sınırı:** Bu test yalnızca kulüp ligleri modelini (`joint_poisson`) test etmiştir. Taktiksel çarpanlar (`def_absence_penalty`, `motivation_factor`) içeren milli maç motoru (`comprehensive_iddaa_engine.py`) bu test kapsamında değildir.
- **Körlük Kısıtı:** 59 maçlık ön test bu pencerenin içinde yer aldığı için, bu çalışma retrospektif out-of-sample niteliğindedir. Asıl bağımsız kanıt ileriye dönük kilitlenecek maçlarla sağlanabilir.

---

## 2. No-Vig Duyarlılık Analizi

Piyasa oranlarından marjı arındırma yöntemlerinin log-loss farkına etkisi:

| Arındırma Yöntemi | Pinnacle Log-Loss | $\Delta LL$ (Model − Piyasa) | %95 Kümelenmiş Bootstrap GA |
|---|---:|---:|:---:|
| **Shin (1993) [Birincil]** | **0.96176** | **+0.02217** | **[+0.00594, +0.03664]** |
| **Power Yöntemi** | 0.96132 | +0.02261 | [+0.00634, +0.03709] |
| **Orantılı (Proportional)** | 0.96273 | +0.02120 | [+0.00513, +0.03542] |

*Bulgu:* Düşük marjlı keskin piyasada yöntem tercihi sonucu etkilememektedir. Her üç yöntemde de %95 güven aralığı tamamen pozitif bölgededir.

---

## 3. İkincil Metrikler ve Kalibrasyon Kalitesi

### Brier Skoru
* **Model Brier Skoru:** 0.5848
* **Pinnacle Shin Brier Skoru:** 0.5702
* **$\Delta \text{Brier}$:** **+0.01458** (%95 GA: `[+0.00414, +0.02419]`)

### Beklenen Kalibrasyon Hatası (ECE)
* **Top-1 Model ECE:** **%4.64** (Sınıf-Bazlı ECE: **%2.83**)
* **Top-1 Pinnacle Shin ECE:** **%3.04** (Sınıf-Bazlı ECE: **%3.10**)

Modelin en yüksek olasılıklı (Top-1) tahmin kalibrasyon hatası Pinnacle kapanış çizgisine kıyasla belirgin biçimde daha yüksektir (`%4.64` vs `%3.04`).

---

## 4. Lig Bazlı Betimleyici Dağılım

*Not: Protokolün 4. maddesi uyarınca lig bazlı sonuçlar karar kuralını etkilemez; 70-90 maçlık alt örneklemlerin tümü yüksek varyans içerir.*

| Lig | Maç Sayısı | Model LL | Pinnacle Shin LL | $\Delta LL$ | Model Brier | Pinnacle Brier |
|---|---:|---:|---:|---:|---:|---:|
| **Süper Lig** | 70 | 0.94897 | 0.90226 | +0.04672 | 0.56146 | 0.52788 |
| **Championship** | 143 | 1.05532 | 1.01767 | +0.03765 | 0.63716 | 0.61016 |
| **La Liga** | 88 | 0.93233 | 0.89898 | +0.03335 | 0.54923 | 0.52930 |
| **Ligue 1** | 72 | 0.94798 | 0.92495 | +0.02303 | 0.55777 | 0.54240 |
| **Premier League** | 80 | 1.04302 | 1.02866 | +0.01436 | 0.62505 | 0.61761 |
| **Serie A** | 90 | 0.91549 | 0.90821 | +0.00728 | 0.53189 | 0.52685 |
| **Bundesliga** | 72 | 0.99503 | 1.01467 | -0.01964 | 0.59551 | 0.61156 |

*Metodolojik Not:*  
Bundesliga'daki negatif fark ($\Delta LL = -0.0197$) gibi, Süper Lig'deki yüksek pozitif fark da ($\Delta LL = +0.0535$) 70-72 maçlık küçük alt örneklemlerdeki örneklem varyansını yansıtmaktadır. Ayrıca Süper Lig'de resmi TFF kulüp adları ile veri seti adları arasındaki karmaşık eşleştirme süreci potansiyel eşleştirme gürültüsünü artırmaktadır. Karar kuralı cherry-picking'i engellemek için yalnızca 615 maçın tamamı üzerinden verilmiştir.

---

## 5. Çıkarımlar ve Bahis Stratejisi Açısından Anlamı

1. **Kulüp Modeli Bahis Kararlarında Kullanılamaz:**  
   Pinnacle kapanış çizgisine karşı pozitif log-loss farkı üreten bu modelin, İddaa'nın %11–15'lik perakende marjını yenme olasılığı çok düşüktür. Model piyasa kapanışının gerisinde kaldığı için İddaa bülteninde bağımsız pozitif EV aramak için ampirik bir gerekçe sunmamaktadır.
2. **Kalibrasyon Açığı:**  
   Modelin ECE'sinin (%4.74) Pinnacle'dan (%3.04) belirgin derecede kötü olması, model olasılıklarının güvenilirlik eksiğini göstermektedir. Bu eksiğin favori-plase yanlılığı (FLB), eksik değişkenler veya Poisson modelinin kuyruk sınırlılıklarından mı kaynaklandığı bu testle ayrıştırılamaz; ancak pratik sonucu modelin olasılıklarına doğrudan güvenilemeyeceğidir.
3. **Altyapının Değeri:**  
   Bu çalışmanın asıl katma değeri, önceden tescilli karar kuralı, no-vig kapanış hattı doğrulaması, kümelenmiş bootstrap ve yürüyen pencereli test mimarisinin kurulmuş olmasıdır. Bu altyapı gelecekte geliştirilecek yeni modeller için tarafsız bir denetim standardı oluşturmaktadır.
