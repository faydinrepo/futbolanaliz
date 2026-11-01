# Altı maçlık kupon: geçmiş sonuçlara dayalı model analizi

Hesaplama: 2026-10-30T21:53:01.123680+03:00

Mevcut üretim modeli çalıştırıldı: tff_1lig_time_ordered_poisson_v1 ve tff_superlig_time_ordered_poisson_v1. Eğitim kaynağı TFF arşivinden doğrulanmış lig sonuçlarıdır. Son işlenen lig sonucu 26 Ekim 2026. Kaynak/model hash ve fikstür tazelik kontrolleri geçildi; --allow-stale kullanılmadı.

Gol beklentileri geçmiş atılan/yenen goller ve ligdeki ev/deplasman gol seviyesinden çıkarılır. Geçmişin ağırlığı 180 günde yarıya düşer; maç sonucu dağılımı 0,85 sıcaklık katsayısıyla kalibre edilir. Birleşik seçimler aynı skor dağılımındaki uygun skorlar toplanarak hesaplanır. Kadro ve sakatlık etkileri eklenmedi.

| Maç | Seçim | Verilen oran | Model olasılığı | Model adil oranı | Başa baş eşiği | Model beklenen getiri |
|---|---|---:|---:|---:|---:|---:|
| Bursaspor–Bandırmaspor | 1 ve KG Var | 2.90 | %22.3 | 4.48 | %34.5 | %-35.3 |
| Fenerbahçe–Göztepe | 2,5 Üst ve KG Var | 1.81 | %53.2 | 1.88 | %55.2 | %-3.7 |
| Amed–Eyüpspor | 1 ve 1,5 Üst | 1.34 | %71.3 | 1.40 | %74.6 | %-4.5 |
| Trabzonspor–Gaziantep FK | 1 ve 1,5 Üst | 1.34 | %67.2 | 1.49 | %74.6 | %-9.9 |
| Başakşehir–Samsunspor | MS 1 | 1.68 | %65.6 | 1.53 | %59.5 | %+10.1 |
| Kasımpaşa–Beşiktaş | KG Var | 1.62 | %54.8 | 1.82 | %61.7 | %-11.2 |

Pozitif model beklentisi piyasaya karşı kanıtlanmış üstünlük anlamına gelmez. Adil oran=1/p, beklenen net getiri=p×oran−1.

## Bursaspor–Bandırmaspor

Gol beklentisi (skor tahmini veya ölçülmüş xG değildir): 1.58–0.89.

### Bursaspor: son beş kayıtlı lig maçı

- 2026-09-19: BATMAN PETROL SPOR A.Ş. – BURSASPOR: 1-2
- 2026-10-11: BURSASPOR – MARDİN 1969 SPOR: 1-2
- 2026-10-15: MUĞLASPOR KULÜBÜ – BURSASPOR: 0-3
- 2026-10-19: BURSASPOR – ORFA YAPI PENDİKSPOR FUTBOL A.Ş.: 2-0
- 2026-10-25: KEÇTAŞ ANKARA KEÇİÖRENGÜCÜ – BURSASPOR: 2-4

### Bandırmaspor: son beş kayıtlı lig maçı

- 2026-09-18: BANDIRMA SPOR – EMİNEVİM ÜMRANİYESPOR: 0-1
- 2026-10-09: ARTI DEĞER VAN SPOR FUTBOL KULÜBÜ – BANDIRMA SPOR: 0-2
- 2026-10-13: BANDIRMA SPOR – EKENLER BETON SİVASSPOR: 1-1
- 2026-10-17: BODRUM FK – BANDIRMA SPOR: 2-1
- 2026-10-24: BANDIRMA SPOR – ALAGÖZ HOLDİNG IĞDIR FUTBOL KULÜBÜ: 1-2

Modelde en olası üç skor: 1-0 (%14.3), 2-0 (%11.3), 1-1 (%11.1).

## Fenerbahçe–Göztepe

Gol beklentisi (skor tahmini veya ölçülmüş xG değildir): 2.42–1.10.

### Fenerbahçe: son beş kayıtlı lig maçı

- 2026-09-14: GAZİANTEP FUTBOL KULÜBÜ A.Ş. – FENERBAHÇE A.Ş.: 0-0
- 2026-09-20: FENERBAHÇE A.Ş. – EYÜPSPOR: 8-0
- 2026-10-10: ÇAYKUR RİZESPOR A.Ş. – FENERBAHÇE A.Ş.: 0-3
- 2026-10-17: FENERBAHÇE A.Ş. – CORENDON ALANYASPOR: 3-0
- 2026-10-26: GALATASARAY A.Ş. – FENERBAHÇE A.Ş.: 2-1

### Göztepe: son beş kayıtlı lig maçı

- 2026-09-12: CORENDON ALANYASPOR – GÖZTEPE A.Ş.: 2-2
- 2026-09-20: GÖZTEPE A.Ş. – ÇAYKUR RİZESPOR A.Ş.: 2-2
- 2026-10-12: EYÜPSPOR – GÖZTEPE A.Ş.: 0-4
- 2026-10-18: KOCAELİSPOR – GÖZTEPE A.Ş.: 1-2
- 2026-10-25: GÖZTEPE A.Ş. – ARCA ÇORUM FK: 2-0

Modelde en olası üç skor: 2-1 (%10.3), 2-0 (%9.3), 3-1 (%8.3).

## Amed–Eyüpspor

Gol beklentisi (skor tahmini veya ölçülmüş xG değildir): 2.54–0.76.

### Amed: son beş kayıtlı lig maçı

- 2026-09-13: AMED SPORTİF FAALİYETLER – İSTANBUL BAŞAKŞEHİR FK: 5-0
- 2026-09-20: AMED SPORTİF FAALİYETLER – BEŞİKTAŞ A.Ş.: 3-2
- 2026-10-10: GENÇLERBİRLİĞİ – AMED SPORTİF FAALİYETLER: 2-2
- 2026-10-17: AMED SPORTİF FAALİYETLER – TÜMOSAN KONYASPOR: 1-0
- 2026-10-24: SAMSUNSPOR A.Ş. – AMED SPORTİF FAALİYETLER: 1-2

### Eyüpspor: son beş kayıtlı lig maçı

- 2026-09-12: EYÜPSPOR – ÇAYKUR RİZESPOR A.Ş.: 0-2
- 2026-09-20: FENERBAHÇE A.Ş. – EYÜPSPOR: 8-0
- 2026-10-12: EYÜPSPOR – GÖZTEPE A.Ş.: 0-4
- 2026-10-17: ERZURUMSPOR FK – EYÜPSPOR: 2-0
- 2026-10-24: EYÜPSPOR – KASIMPAŞA A.Ş.: 0-1

Modelde en olası üç skor: 2-0 (%12.7), 3-0 (%10.7), 1-0 (%10.0).

## Trabzonspor–Gaziantep FK

Gol beklentisi (skor tahmini veya ölçülmüş xG değildir): 2.43–0.89.

### Trabzonspor: son beş kayıtlı lig maçı

- 2026-09-12: TÜMOSAN KONYASPOR – TRABZONSPOR A.Ş.: 1-0
- 2026-09-19: TRABZONSPOR A.Ş. – GALATASARAY A.Ş.: 4-0
- 2026-10-10: SAMSUNSPOR A.Ş. – TRABZONSPOR A.Ş.: 0-3
- 2026-10-19: TRABZONSPOR A.Ş. – BEŞİKTAŞ A.Ş.: 2-0
- 2026-10-26: ÇAYKUR RİZESPOR A.Ş. – TRABZONSPOR A.Ş.: 3-4

### Gaziantep FK: son beş kayıtlı lig maçı

- 2026-09-14: GAZİANTEP FUTBOL KULÜBÜ A.Ş. – FENERBAHÇE A.Ş.: 0-0
- 2026-09-19: KOCAELİSPOR – GAZİANTEP FUTBOL KULÜBÜ A.Ş.: 2-0
- 2026-10-11: GAZİANTEP FUTBOL KULÜBÜ A.Ş. – ARCA ÇORUM FK: 0-3
- 2026-10-18: İSTANBUL BAŞAKŞEHİR FK – GAZİANTEP FUTBOL KULÜBÜ A.Ş.: 2-1
- 2026-10-24: GAZİANTEP FUTBOL KULÜBÜ A.Ş. – ERZURUMSPOR FK: 1-3

Modelde en olası üç skor: 2-0 (%11.5), 2-1 (%10.2), 1-0 (%9.5).

## Başakşehir–Samsunspor

Gol beklentisi (skor tahmini veya ölçülmüş xG değildir): 2.06–1.03.

### Başakşehir: son beş kayıtlı lig maçı

- 2026-09-13: AMED SPORTİF FAALİYETLER – İSTANBUL BAŞAKŞEHİR FK: 5-0
- 2026-09-19: İSTANBUL BAŞAKŞEHİR FK – GENÇLERBİRLİĞİ: 4-0
- 2026-10-11: TÜMOSAN KONYASPOR – İSTANBUL BAŞAKŞEHİR FK: 0-0
- 2026-10-18: İSTANBUL BAŞAKŞEHİR FK – GAZİANTEP FUTBOL KULÜBÜ A.Ş.: 2-1
- 2026-10-26: BEŞİKTAŞ A.Ş. – İSTANBUL BAŞAKŞEHİR FK: 2-0

### Samsunspor: son beş kayıtlı lig maçı

- 2026-09-12: SAMSUNSPOR A.Ş. – ARCA ÇORUM FK: 1-5
- 2026-09-20: ERZURUMSPOR FK – SAMSUNSPOR A.Ş.: 1-0
- 2026-10-10: SAMSUNSPOR A.Ş. – TRABZONSPOR A.Ş.: 0-3
- 2026-10-18: KASIMPAŞA A.Ş. – SAMSUNSPOR A.Ş.: 4-1
- 2026-10-24: SAMSUNSPOR A.Ş. – AMED SPORTİF FAALİYETLER: 1-2

Modelde en olası üç skor: 2-1 (%10.7), 2-0 (%10.3), 1-0 (%10.1).

## Kasımpaşa–Beşiktaş

Gol beklentisi (skor tahmini veya ölçülmüş xG değildir): 1.28–1.44.

### Kasımpaşa: son beş kayıtlı lig maçı

- 2026-09-13: GENÇLERBİRLİĞİ – KASIMPAŞA A.Ş.: 1-2
- 2026-09-18: KASIMPAŞA A.Ş. – TÜMOSAN KONYASPOR: 0-0
- 2026-10-09: GALATASARAY A.Ş. – KASIMPAŞA A.Ş.: 3-1
- 2026-10-18: KASIMPAŞA A.Ş. – SAMSUNSPOR A.Ş.: 4-1
- 2026-10-24: EYÜPSPOR – KASIMPAŞA A.Ş.: 0-1

### Beşiktaş: son beş kayıtlı lig maçı

- 2026-09-11: BEŞİKTAŞ A.Ş. – ERZURUMSPOR FK: 3-0
- 2026-09-20: AMED SPORTİF FAALİYETLER – BEŞİKTAŞ A.Ş.: 3-2
- 2026-10-11: BEŞİKTAŞ A.Ş. – KOCAELİSPOR: 2-1
- 2026-10-19: TRABZONSPOR A.Ş. – BEŞİKTAŞ A.Ş.: 2-0
- 2026-10-26: BEŞİKTAŞ A.Ş. – İSTANBUL BAŞAKŞEHİR FK: 2-0

Modelde en olası üç skor: 1-1 (%11.5), 0-1 (%9.8), 1-2 (%9.0).

## Kupon

- Toplam oran: 25.65136
- Maçlar arası bağımsızlık varsayımıyla model olasılığı: %2.04
- Model adil oranı: 48.91
- Model beklenen net getiri: %-47.6
- 50 TL için kazanırsa brüt dönüş: 1282.57 TL
- 50 TL için modelin uzun dönem ortalama brüt dönüş hesabı: 26.22 TL. Bu tutar tek kuponun ödeme senaryosu değildir.

Model belirsizliği ve maçlar arası ortak hatalar kupon çarpımına dahil değildir. Tutarlar kesinti/bonus öncesidir.

## Geçmiş testin sınırları

2025/26 ayrı testinde Süper Lig 306 maçta maç sonucu log kaybı 1,0010, basit zaman sıralı lig referansı 1,0877; 1. Lig 380 maçta 0,9453 ve 1,0700. Düşük kayıp daha iyidir; bu sayılar başarı yüzdesi değildir. Pazar bazındaki ayrı lig sıklığı referansına karşı Süper Lig KG Var/Yok log kaybı modelde 0,70120, referansta 0,68963; 2,5 Üst/Alt + KG birleşimi 1,27790 ve 1,27660. Bu iki pazarda model referanstan daha iyi çıkmadı. 1 ve 1,5 Üst birleşimi için bu çıktıda ayrı pazar testi yoktur.

## Kaynak ve yeniden hesaplama

- Yerel TFF kaynak tabloları: data/tff_1lig/matches_verified.csv ve data/tff_superlig/matches_verified.csv. Tam dağılım, kaynak/model hash bilgileri ve model görüntüleri eşlik eden JSON dosyasındadır.
- [Beşiktaş resmi fikstürü: 26 Ekim Başakşehir maçı](https://bjk.com.tr/tr/fikstur/1/1/704/668)
- [Bursaspor–Bandırmaspor resmi bilet ve maç zamanı](https://ssrprod.passo.com.tr/en/event/futbol-bursaspor-bandirmaspor-matli-stadyumu-passo/13763319)
