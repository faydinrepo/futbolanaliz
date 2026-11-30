# v2 Bileşen Ablasyonu, Zaman Hizalı CLV ve Sınır-$w$ Tanı Raporu

**Tarih:** 2026-12-01 00:16:55  
**Örneklem:** `N = 615` maç (`K = 57` tarih kümesi), `tipsaudit/track-record-public` (CC BY 4.0).

## 1. v2 Bileşen Ablasyonu (Tam Skor LL, 1X2 LL, RPS — v1'e Göre Paired Bootstrap)

| Varyant | 1X2 LL | $\Delta$LL (vs v1) [%95 GA] | 1X2 RPS | $\Delta$RPS (vs v1) | Tam Skor LL | $\Delta$Skor LL (vs v1) [%95 GA] |
|---|---:|:---:|---:|---:|---:|:---:|
| **v1 (Referans)** | 0.98393 | `+0.00000` `[+0.00000, +0.00000]` | 0.20530 | `+0.00000` | 3.06618 | `+0.00000` `[+0.00000, +0.00000]` |
| A1: Yalnız Rakip Düzeltmesi | 0.98538 | `+0.00145` `[-0.00270, +0.00531]` | 0.20578 | `+0.00048` | 3.06382 | `-0.00236` `[-0.00914, +0.00383]` |
| A2: Yalnız Dixon-Coles $\rho$ | 0.98591 | `+0.00198` `[-0.00265, +0.00682]` | 0.20568 | `+0.00038` | 3.06334 | `-0.00284` `[-0.01151, +0.00526]` |
| A3: Yalnız Matris Sıcaklığı | 0.98518 | `+0.00125` `[-0.00312, +0.00611]` | 0.20565 | `+0.00035` | 3.07948 | `+0.01330` `[+0.00445, +0.02373]` |
| **v2 (Tam Paket)** | 0.98720 | `+0.00327` `[-0.00261, +0.00989]` | 0.20597 | `+0.00068` | 3.08198 | `+0.01580` `[+0.00441, +0.02864]` |

## 2. Zaman Hizalamalı & Tarih-Kümeli CLV Analizi (`v1`, `pin_open_*` → `pin_close_*`)

| Bilgi Kesme Sınırı | Kümeli Pearson $r$ [%95 GA] | Kümeli $p$ | Yön İsabeti (`|dev|>=2%`) [%95 GA] | Olasılık CLV (`edge>=3%`) | Fiyat CLV (`edge>=3%`) | Kantil Monoton mu? |
|---|:---:|---:|:---:|---:|---:|:---:|
| v1 Arşiv (`tipsaudit_records`) | `+0.0981` `[+0.0303, +0.1735]` | 0.0044 | `53.1%` `[48.7%, 57.4%]` | `+0.40%` `[+0.12%, +0.70%]` | `-5.41%` `[-6.83%, -3.98%]` | HAYIR |
| v1 Kesme `T - 0g` | `+0.0981` `[+0.0303, +0.1735]` | 0.0044 | `53.1%` `[48.7%, 57.4%]` | `+0.40%` `[+0.12%, +0.70%]` | `-5.41%` `[-6.83%, -3.98%]` | HAYIR |
| v1 Kesme `T - 3g` (hafta ortası temiz) | `+0.0891` `[+0.0216, +0.1639]` | 0.0112 | `52.5%` `[48.2%, 56.8%]` | `+0.36%` `[+0.07%, +0.66%]` | `-5.54%` `[-6.99%, -4.07%]` | HAYIR |
| v1 Kesme `T - 7g` (katı açılış) | `+0.0566` `[-0.0117, +0.1354]` | 0.1184 | `51.3%` `[47.3%, 55.5%]` | `+0.24%` `[-0.05%, +0.57%]` | `-6.05%` `[-7.50%, -4.48%]` | HAYIR |

### 5-Kantil Monotonluk Tablosu (`T - 0g`)

| Kantil | N (Sonuç) | Ort. Model Sapması (`p_model - p_open`) | Ort. Piyasa Hareketi (`p_close - p_open`) | %95 Kümeli GA |
|---|---:|---:|---:|:---:|
| Q1 | 369 | -8.61% | -0.647% | `[-1.053%, -0.196%]` |
| Q2 | 369 | -2.45% | -0.266% | `[-0.578%, +0.052%]` |
| Q3 | 369 | -0.17% | +0.307% | `[+0.087%, +0.530%]` |
| Q4 | 369 | +2.54% | +0.257% | `[-0.079%, +0.552%]` |
| Q5 | 369 | +8.70% | +0.349% | `[-0.021%, +0.706%]` |

### 5-Kantil Monotonluk Tablosu (`T - 3g`)

| Kantil | N (Sonuç) | Ort. Model Sapması (`p_model - p_open`) | Ort. Piyasa Hareketi (`p_close - p_open`) | %95 Kümeli GA |
|---|---:|---:|---:|:---:|
| Q1 | 369 | -8.64% | -0.585% | `[-1.007%, -0.137%]` |
| Q2 | 369 | -2.43% | -0.240% | `[-0.557%, +0.065%]` |
| Q3 | 369 | -0.16% | +0.255% | `[+0.061%, +0.462%]` |
| Q4 | 369 | +2.52% | +0.255% | `[-0.117%, +0.587%]` |
| Q5 | 369 | +8.71% | +0.314% | `[-0.046%, +0.675%]` |

### 5-Kantil Monotonluk Tablosu (`T - 7g`)

| Kantil | N (Sonuç) | Ort. Model Sapması (`p_model - p_open`) | Ort. Piyasa Hareketi (`p_close - p_open`) | %95 Kümeli GA |
|---|---:|---:|---:|:---:|
| Q1 | 369 | -8.61% | -0.434% | `[-0.861%, +0.016%]` |
| Q2 | 369 | -2.40% | -0.172% | `[-0.416%, +0.049%]` |
| Q3 | 369 | -0.19% | +0.324% | `[+0.107%, +0.574%]` |
| Q4 | 369 | +2.50% | +0.094% | `[-0.254%, +0.446%]` |
| Q5 | 369 | +8.70% | +0.187% | `[-0.170%, +0.549%]` |

## 3. Sınır-$w$ Bootstrap Güven Aralığı ve Sabit-$w$ Izgarası (vs Recalibrated Pinnacle Shin)

### $w^*$ Kendi Tarih-Kümeli Bootstrap Dağılımı ($B = 2{,}000$)

| Küme / Model | Nokta $w^*$ | Bootstrap Ort. $w^*$ | %95 Bootstrap GA | $w^* = 0$ Oranı |
|---|---:|---:|:---:|---:|
| Ekim–Kasım OOS (N=309) — v1 | 0.0000 | 0.1065 | `[0.0000, 0.5952]` | 56.0% |
| Ekim–Kasım OOS (N=309) — v2 | 0.0000 | 0.0305 | `[0.0000, 0.3200]` | 80.7% |
| Tam 615 In-Sample Ref. — v1 | 0.0868 | 0.1133 | `[0.0000, 0.4039]` | 33.3% |
| Tam 615 In-Sample Ref. — v2 | 0.0460 | 0.0840 | `[0.0000, 0.3402]` | 40.6% |

### Sabit-$w$ Izgarası: $\Delta LL(w) = LL(\text{Pool}(w)) - LL(\text{Recal\_T})$

| Küme / Model | $w$ | $LL_{\text{base}}$ | $LL_{\text{pool}}$ | $\Delta LL$ | %95 Kümeli GA |
|---|---:|---:|---:|---:|:---:|
| Ekim–Kasım OOS (N=309) — v1 | 0.05 | 0.92654 | 0.92664 | `+0.00010` | `[-0.00097, +0.00096]` |
| Ekim–Kasım OOS (N=309) — v1 | 0.10 | 0.92654 | 0.92683 | `+0.00029` | `[-0.00186, +0.00201]` |
| Ekim–Kasım OOS (N=309) — v1 | 0.20 | 0.92654 | 0.92744 | `+0.00090` | `[-0.00339, +0.00435]` |
| Ekim–Kasım OOS (N=309) — v2 | 0.05 | 0.92654 | 0.92694 | `+0.00040` | `[-0.00051, +0.00108]` |
| Ekim–Kasım OOS (N=309) — v2 | 0.10 | 0.92654 | 0.92743 | `+0.00089` | `[-0.00093, +0.00225]` |
| Ekim–Kasım OOS (N=309) — v2 | 0.20 | 0.92654 | 0.92866 | `+0.00212` | `[-0.00152, +0.00486]` |
| Tam 615 In-Sample Ref. — v1 | 0.05 | 0.95967 | 0.95951 | `-0.00016` | `[-0.00110, +0.00069]` |
| Tam 615 In-Sample Ref. — v1 | 0.10 | 0.95967 | 0.95948 | `-0.00019` | `[-0.00207, +0.00151]` |
| Tam 615 In-Sample Ref. — v1 | 0.20 | 0.95967 | 0.95982 | `+0.00015` | `[-0.00357, +0.00352]` |
| Tam 615 In-Sample Ref. — v2 | 0.05 | 0.95967 | 0.95961 | `-0.00006` | `[-0.00099, +0.00077]` |
| Tam 615 In-Sample Ref. — v2 | 0.10 | 0.95967 | 0.95970 | `+0.00002` | `[-0.00183, +0.00168]` |
| Tam 615 In-Sample Ref. — v2 | 0.20 | 0.95967 | 0.96028 | `+0.00061` | `[-0.00305, +0.00390]` |

---

## 4. Kapanış Kararı ve Kapsam Sınırlılıkları

* **Bağlayıcı Karar (`DESTEKLENMEZ`):** Yalnızca geçmiş gol skorlarıyla kurulan mevcut model, Pinnacle kapanış çizgisine ölçülebilir bir bilgi eklememektedir. $w^*$ için kümeli bootstrap güven aralıkları geniştir ve sıfıra dayanmaktadır (`[0.0000, 0.5952]` OOS; `[0.0000, 0.4039]` in-sample); sabit $w$ ızgarasında da $\Delta LL$ pratikte sıfırdır.
* **v2 Mimari Kararı:** Tam skor log-likelihood'unu anlamlı biçimde bozan bileşenin **matris geneli sıcaklık ölçeklemesi (`A3`, `+0.01330`)** olduğu saptanmıştır. `A3` kullanılmamalı, `v1` referans model olarak korunmalıdır.
* **CLV / Erken Çizgi Kararı:** Zaman hizalaması (`T - 7g` kesmesinde kümeli $p = 0.1184$), kantil monotonluğu (tüm kesmelerde `HAYIR`) ve fiyat CLV'si (`-5.41%` ile `-6.05%`) birlikte değerlendirildiğinde erken çizgi sinyali testi geçememiştir.
* **Kapsam ve Yorum Sınırlılıkları:**
  1. `615` maçlık küme daha önce incelenmiş (`seen_615`) olduğundan tüm bu sonuçlar **keşifsel** niteliktedir; ayar sonrası görülmemiş 3-yönlü maç sayısı **0**'dır.
  2. Bulgular **yalnızca geçmiş gol skorlarına dayalı modeller** için geçerlidir; xG, şut veya kadro/sakatlık bilgisi içeren bir sürüm test edilmemiştir.
  3. OOS kapsama testinde istatistiksel güç düşüktür (`N = 309`, `K = 23` küme); bu nedenle bulgu kesin "sıfır bilgi" değil, **"eldeki örneklemle ayırt edilemedi (inconclusive)"** şeklinde okunmalıdır.
  4. **Açık Kalan Tek İsteğe Bağlı Adım:** Çevrimdışı `football-data.co.uk` CSV'leri (`~7.500` maç, şut sütunlarıyla) sağlanırsa çok-sezonlu güçlü test ve şut tabanlı xG vekili değerlendirmesi ayrıca çalıştırılabilir; aksi halde çalışma mevcut gol-odaklı kapanış sonucuyla tamamlanmıştır.
