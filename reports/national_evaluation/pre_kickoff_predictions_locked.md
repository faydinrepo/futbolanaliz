# Kilitli Milli Maç Motoru Tahminleri (Pre-Kickoff Frozen Predictions)
*Model: `comprehensive_iddaa_engine_v1` (`scripts/comprehensive_iddaa_engine.py`)*  
*Kilitlenme Tarihi:* 2026-11-13 14:55:00 (+03:00) | UTC: 2026-11-13 11:55:00Z  
*Durum:* **Tüm maçlar başlama vuruşu öncesi kilitlenmiştir (Hiçbir maç başlamamıştır).**

Bu belge, UEFA Uluslar Ligi maçları için taktiksel parametreler (`base_att`, `base_def`, `def_absence_penalty`, `motivation_factor`) kullanılarak üretilen tahminleri maçlar başlamadan önce dondurur. Bu tahminler daha sonra İddaa kapanış çizgisi ve maç sonuçlarıyla betimleyici olarak kıyaslanacaktır.

---

## 1. Fikstür ve Başlama Durumu Tablosu

| ID | Maç | Tarih & Saat (TSİ) | Turnuva | Başlama Durumu | Model xG (Ev - Dep) | Model MS Olasılıkları (1 / X / 2) | Model 2.5 Üst | Model KG Var |
|---|---|---|---|:---:|:---:|:---:|:---:|:---:|
| **UNL_01** | Hollanda vs Yunanistan | 2026-11-13 22:45 | Uluslar A Ligi | **BAŞLAMADI** (7s 50dk var) | 3.07 - 0.83 | %80.9 / %12.4 / %6.7 | %74.4 | %54.2 |
| **UNL_02** | Sırbistan vs Almanya | 2026-11-13 22:45 | Uluslar A Ligi | **BAŞLAMADI** (7s 50dk var) | 1.86 - 2.71 | %25.8 / %18.7 / %55.5 | %83.2 | %79.1 |
| **UNL_03** | Slovenya vs İsviçre | 2026-11-13 22:45 | Uluslar A Ligi | **BAŞLAMADI** (7s 50dk var) | 1.39 - 1.20 | %40.7 / %27.8 / %31.5 | %47.9 | %53.2 |
| **UNL_04** | İskoçya vs K. Makedonya | 2026-11-13 22:45 | Uluslar B Ligi | **BAŞLAMADI** (7s 50dk var) | 3.09 - 0.83 | %81.1 / %12.3 / %6.6 | %74.6 | %54.3 |
| **UNL_05** | Portekiz vs Danimarka | 2026-11-14 22:45 | Uluslar A Ligi | **BAŞLAMADI** (31s 50dk var) | 2.90 - 1.18 | %71.9 / %15.7 / %12.5 | %77.1 | %65.8 |
| **UNL_06** | Norveç vs Galler | 2026-11-14 20:00 | Uluslar B Ligi | **BAŞLAMADI** (29s 05dk var) | 3.60 - 1.26 | %79.3 / %11.8 / %8.9 | %85.8 | %69.8 |
| **UNL_07** | Avusturya vs İrlanda | 2026-11-14 22:45 | Uluslar B Ligi | **BAŞLAMADI** (31s 50dk var) | 2.70 - 0.78 | %77.3 / %14.8 / %7.9 | %67.3 | %50.9 |
| **UNL_08** | Fransa vs Türkiye | 2026-11-15 22:45 | Uluslar A Ligi | **BAŞLAMADI** (55s 50dk var) | 4.50 - 0.86 | %91.6 / %5.7 / %2.7 | %89.3 | %56.9 |
| **UNL_09** | Belçika vs İtalya | 2026-11-15 22:45 | Uluslar A Ligi | **BAŞLAMADI** (55s 50dk var) | 2.55 - 2.27 | %45.1 / %19.3 / %35.6 | %85.8 | %82.9 |
| **UNL_10** | İspanya vs İngiltere | 2026-11-15 22:45 | Uluslar A Ligi | **BAŞLAMADI** (55s 50dk var) | 2.81 - 1.64 | %61.6 / %17.8 / %20.6 | %81.9 | %76.0 |
| **UNL_11** | Hırvatistan vs Çekya | 2026-11-15 22:45 | Uluslar A Ligi | **BAŞLAMADI** (55s 50dk var) | 2.62 - 1.14 | %68.4 / %17.5 / %14.1 | %72.4 | %63.6 |
| **UNL_12** | Almanya vs Hollanda | 2026-11-16 22:45 | Uluslar A Ligi | **BAŞLAMADI** (79s 50dk var) | 3.18 - 1.97 | %61.2 / %16.6 / %22.2 | %88.5 | %82.6 |

---

## 2. Girdiler ve Taktiksel Profil Parametreleri

Modelin kullandığı formül:
$$\lambda_{\text{ev}} = \text{base\_att}_{\text{ev}} \times \text{base\_def}_{\text{dep}} \times \text{def\_pen}_{\text{dep}} \times \text{mot}_{\text{ev}} \times \text{pitch\_boost} \times \bar{\mu}$$
$$\mu_{\text{dep}} = \text{base\_att}_{\text{dep}} \times \text{base\_def}_{\text{ev}} \times \text{def\_pen}_{\text{ev}} \times \text{mot}_{\text{dep}} \times \bar{\mu}$$
($\bar{\mu} = 1.35$ gol temel ölçeği)

| Maç ID | Ev Takımı | Base Att | Base Def | Def Pen | Mot | Saha | Dep Takımı | Base Att | Base Def | Def Pen | Mot |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| **UNL_01** | Hollanda | 1.45 | 0.85 | 1.05 | 1.15 | 1.18 | Yunanistan | 0.85 | 1.05 | 1.10 | 1.00 |
| **UNL_02** | Sırbistan | 1.10 | 1.15 | 1.15 | 1.10 | 1.15 | Almanya | 1.55 | 0.90 | 1.10 | 1.20 |
| **UNL_03** | Slovenya | 0.95 | 0.90 | 1.00 | 1.05 | 1.12 | İsviçre | 1.10 | 0.88 | 1.05 | 1.10 |
| **UNL_04** | İskoçya | 1.15 | 0.95 | 1.05 | 1.20 | 1.20 | K. Makedonya | 0.80 | 1.20 | 1.15 | 0.95 |
| **UNL_05** | Portekiz | 1.50 | 0.85 | 1.00 | 1.18 | 1.16 | Danimarka | 1.15 | 0.95 | 1.10 | 1.10 |
| **UNL_06** | Norveç | 1.40 | 1.10 | 1.10 | 1.22 | 1.18 | Galler | 0.90 | 1.15 | 1.15 | 1.05 |
| **UNL_07** | Avusturya | 1.25 | 0.90 | 1.05 | 1.15 | 1.15 | İrlanda | 0.75 | 1.10 | 1.10 | 1.00 |
| **UNL_08** | Fransa | 1.60 | 0.95 | 1.15 | 1.28 | 1.18 | Türkiye | 0.95 | 1.35 | 1.30 | 0.75 |
| **UNL_09** | Belçika | 1.35 | 1.10 | 1.10 | 1.25 | 1.12 | İtalya | 1.40 | 0.95 | 1.05 | 1.22 |
| **UNL_10** | İspanya | 1.55 | 0.85 | 1.05 | 1.18 | 1.15 | İngiltere | 1.45 | 0.90 | 1.10 | 1.15 |
| **UNL_11** | Hırvatistan | 1.15 | 0.90 | 1.05 | 1.15 | 1.16 | Çekya | 1.00 | 1.10 | 1.15 | 1.10 |
| **UNL_12** | Almanya | 1.55 | 0.95 | 1.10 | 1.20 | 1.15 | Hollanda | 1.45 | 1.00 | 1.10 | 1.18 |

---

## 3. Üretilen Yüksek EV / Kupon İddiaları

Modelin girdileriyle üretilen ve eleştirilere konu olan yüksek EV iddiaları:
1. **Fransa vs Türkiye:** 4.50 xG ev sahibi, MS1 %91.6, H1 %80.9 (Piyasa: 1.68, Hesaplanan EV: +%35.9).
2. **Sırbistan vs Almanya:** Toplam 4.57 xG, 2.5 Üst %83.2 (Piyasa: 1.65, EV: +%37.4), KG Var %79.1 (Piyasa: 1.68, EV: +%32.8).
3. **Norveç vs Galler:** 2.5 Üst %85.8 (Piyasa: 1.75, EV: +%50.2), H1 %62.8 (Piyasa: 2.45, EV: +%53.9).
4. **İspanya vs İngiltere:** 2.5 Üst %81.9 (Piyasa: 1.95, EV: +%59.7), MS1 %61.6 (Piyasa: 2.10, EV: +%29.3).
5. **Belçika vs İtalya:** 2.5 Üst %85.8 (Piyasa: 1.82, EV: +%56.2), KG Var %82.9 (Piyasa: 1.68, EV: +%39.3).

Bu tablodaki tüm değerler `reports/national_evaluation/pre_kickoff_predictions_locked.json` içinde makine tarafından okunabilir formatta sabitlenmiştir. Kapanış oranları çekildikçe ve maçlar tamamlandıkça motorun kapanış çizgisine göre sapması (MAD) ve log-loss farkı ölçülecektir.

