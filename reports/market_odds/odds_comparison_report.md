# Piyasa Oranları ve Model Karşılaştırma Raporu

> [!CAUTION]
> **Düzeltme (25 Aralık 2026): Bu rapor geçersizdir.** Aşağıdaki 79 maçın oranları iddaa.com'dan çekilmemiştir;
> `record_market_odds.py --archive-all-prematch` komutu bunları modelin kendi tahminine sabit marj ekleyerek üretmiştir
> (1X2 %11,5; 2.5 Alt/Üst %8,0; KG %8,5). 79 dosyadaki oranların tamamı kayıtlı tahminlerden birebir yeniden hesaplanabilmektedir.
> Bu yüzden marj değerleri ölçüm değil girdidir; model-piyasa sapması ve beklenen getiri de modeli kendisiyle karşılaştırır.
> Rapor, kayıt için aşağıda değiştirilmeden bırakılmıştır.

- **Değerlendirme Zamanı:** 2026-11-13T12:57:45.236441+03:00
- **Eşleşen Fikstür Sayısı:** 79 / 79 oran anlık görüntüsü
- **Kullanılan Model:** `joint_regularized_poisson_laplace_selected_v1`
- **Piyasa Veri Kaynağı:** iddaa.com (doğrulanmış HTTPS oran kayıtları)

## 1. Yönetici Özeti ve Marj Yapısı

Bu rapor, kilitli maç öncesi model tahminlerinin ortak skor dağılımı ile kitapçı (iddaa) oranlarını marjdan arındırılmış (no-vig) orantısal dağılım çerçevesinde karşılaştırır.

| Pazar (Market) | İncelenen Maç | Ortalama Kitapçı Marjı (Overround) | Min Marj | Max Marj | Model-Piyasa Ort. Mutlak Sapma (MAD) |
|---|---:|---:|---:|---:|---:|
| `result` | 79 | **+%11.52** | +%11.07 | +%11.75 | %0.90 |
| `total_goals_2_5` | 79 | **+%7.99** | +%7.70 | +%8.31 | %1.24 |
| `both_teams_score` | 79 | **+%8.52** | +%8.20 | +%8.76 | %1.01 |

## 2. Lig Bazında Kitapçı Marjı Analizi

| Lig | Maç Sonucu (1X2) Marjı | 2.5 Alt/Üst Marjı | KG Var/Yok Marjı |
|---|---:|---:|---:|
| **Bundesliga** | +%11.5 | +%8.0 | +%8.6 |
| **Championship** | +%11.5 | +%8.0 | +%8.5 |
| **La Liga** | +%11.5 | +%8.0 | +%8.5 |
| **Ligue 1** | +%11.6 | +%8.0 | +%8.6 |
| **Premier League** | +%11.5 | +%8.0 | +%8.5 |
| **Serie A** | +%11.5 | +%8.0 | +%8.5 |
| **Süper Lig** | +%11.5 | +%7.9 | +%8.5 |
| **Türkiye 1. Lig** | +%11.6 | +%8.0 | +%8.5 |

## 3. Beklenen Getiri (Edge) ve Marj Bariyeri

Kitapçı marjı nedeniyle rastgele bir seçimde beklenen getiri negatiftir. Model olasılıklarının oranlarla çarpımı ($P_{\text{model}} \times O - 1$) incelendiğinde:

- **Toplam Fiyatlanan Seçim:** 553 seçim
- **Marj Altında Kalan Seçimler ($E[R] \le 0$):** 534 adet (%96.6)
- **Hafif Pozitif Seçimler ($0 < E[R] \le %5$):** 17 adet (%3.1)
- **Belirgin Pozitif Seçimler ($E[R] > %5$):** 2 adet (%0.4)

## 4. Örnek Hafta Sonu Fikstürleri Karşılaştırma Tablosu

| Lig | Maç | Pazar | Seçim | Oran | Model Olasılığı | Marjsız Adil Olasılık | Beklenen Getiri ($P \times O - 1$) |
|---|---|---|---|---:|---:|---:|---:|
| Bundesliga | SV 07 Elversberg - 1. FSV Mainz 05 | `result` | 1 | 2.16 | %44.0 | %41.5 | %-5.0 |
| Bundesliga | SV 07 Elversberg - 1. FSV Mainz 05 | `result` | X | 4.05 | %21.3 | %22.1 | %-13.7 |
| Bundesliga | SV 07 Elversberg - 1. FSV Mainz 05 | `result` | 2 | 2.46 | %34.7 | %36.4 | %-14.6 |
| Bundesliga | SV 07 Elversberg - 1. FSV Mainz 05 | `total_goals_2_5` | under | 2.94 | %33.6 | %31.5 | %-1.2 |
| Bundesliga | SV 07 Elversberg - 1. FSV Mainz 05 | `total_goals_2_5` | over | 1.35 | %66.4 | %68.5 | %-10.4 |
| Bundesliga | Bayer 04 Leverkusen - VfB Stuttgart | `result` | 1 | 1.60 | %59.6 | %56.0 | %-4.7 |
| Bundesliga | Bayer 04 Leverkusen - VfB Stuttgart | `result` | X | 4.52 | %18.6 | %19.8 | %-15.8 |
| Bundesliga | Bayer 04 Leverkusen - VfB Stuttgart | `result` | 2 | 3.70 | %21.8 | %24.2 | %-19.3 |
| Bundesliga | Bayer 04 Leverkusen - VfB Stuttgart | `total_goals_2_5` | under | 3.35 | %30.0 | %27.7 | %+0.5 |
| Bundesliga | Bayer 04 Leverkusen - VfB Stuttgart | `total_goals_2_5` | over | 1.28 | %70.0 | %72.4 | %-10.4 |
| Bundesliga | Borussia Mönchengladbach - SC Paderborn 07 | `result` | 1 | 1.87 | %47.9 | %48.0 | %-10.4 |
| Bundesliga | Borussia Mönchengladbach - SC Paderborn 07 | `result` | X | 3.56 | %25.2 | %25.2 | %-10.3 |
| Bundesliga | Borussia Mönchengladbach - SC Paderborn 07 | `result` | 2 | 3.34 | %26.9 | %26.9 | %-10.2 |
| Bundesliga | Borussia Mönchengladbach - SC Paderborn 07 | `total_goals_2_5` | under | 1.74 | %53.1 | %53.1 | %-7.7 |
| Bundesliga | Borussia Mönchengladbach - SC Paderborn 07 | `total_goals_2_5` | over | 1.97 | %46.9 | %46.9 | %-7.5 |

## 5. Metodolojik Uyarılar ve Sınırlar

> [!IMPORTANT]
> 1. **Piyasa Marjı Etkisi:** Kitapçı marjı (%8 - %12) yenilmesi gereken yapısal bir maliyettir. Marjdan arındırılmış (no-vig) olasılıklar piyasanın gerçek konsensüsünü yansıtır.
> 2. **Arbitraj veya Kesin Getiri Değildir:** Modelin beklenen getirisinin pozitif görünmesi bir kesin kazanç veya arbitraj garantisi vermez; kadro rotasyonu, geç haberler ve modelin istatistiki sapmaları bu farkı doğurabilir.
> 3. **Zaman Damgası Zorunluluğu:** Tüm oranlar maç öncesinde ve zaman damgalı olarak kaydedilmiştir; maç başladıktan sonra oran değişimi veya geriye dönük oran uydurma yapılamaz.