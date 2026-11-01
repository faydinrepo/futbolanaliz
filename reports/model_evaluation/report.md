# Dönemsel test, hata analizi ve kalibrasyon

1 lig, 4 dönem ve 1,114 ayrı test maçı değerlendirildi.
Değerlendirme tarihi: 2026-11-01 (Europe/Istanbul). 2026/27 ara değerlendirmesi: 86 maç.

Her ligde parametreler her test sezonundan önce yeniden seçildi. Eğitim, doğrulama ve test tarih sırası korunur.
Avrupa liglerinde mevcut üretimin ortak parametreleri yerine lig bazında seçim yapılır; bu rapor yeniden eğitim yöntemini ölçer.
Değerlendirmeler geriye dönüktür. 2026/27 sezonu sürmekte olduğundan yalnız kayıtlı ve değerlendirme tarihine kadar tamamlanmış maçlarla ara değerlendirme yapılır.
Geçmişte incelenmiş maçlar yeni ileriye dönük kanıt sayılmaz. Güncel sezonun sonuçları, o sezonun parametrelerini seçmekte kullanılmaz.

Model log kaybı ve tam skor kaybında düşük değer daha iyidir. Referans, yalnız önceki sonuçlarla güncellenen lig sonucu sıklığıdır.
Kalibrasyon farkı = kalibre edilmiş model kaybı − ham model kaybı; pozitif fark kalibrasyonun bu dönemde kötüleştirdiğini gösterir.

| Lig | Test sezonu | Maç | Model kaybı | Referans kaybı | Tam skor kaybı | Kalibrasyon farkı |
|---|---|---:|---:|---:|---:|---:|
| Süper Lig | 2023-24 | 380 | 0.9835 | 1.0707 | 2.9537 | +0.0000 |
| Süper Lig | 2024-25 | 342 | 0.9521 | 1.0514 | 2.9865 | -0.0012 |
| Süper Lig | 2025-26 | 306 | 1.0010 | 1.0877 | 2.8388 | -0.0003 |
| Süper Lig | 2026-27 (ara) | 86 | 0.9832 | 1.0561 | 3.0808 | +0.0000 |

## Süper Lig

2026-27 döneminde ortalama beraberlik olasılığı %23.7; gerçekleşen beraberlik oranı %17.4. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](tff_superlig_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](tff_superlig_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.1282, -0.0569] | [+0.0000, +0.0000] |
| 2024-25 | [-0.1515, -0.0535] | [-0.0038, +0.0005] |
| 2025-26 | [-0.1243, -0.0623] | [-0.0051, +0.0029] |
| 2026-27 | [-0.2295, +0.0128] | [+0.0000, +0.0000] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %23.2 | %26.3 |
| 2024-25 | %22.3 | %23.4 |
| 2025-26 | %23.1 | %29.1 |
| 2026-27 | %23.7 | %17.4 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 35 | 1.0695 | 1.0815 | hayır |
| Favori olasılığı | %60 ve üzeri | 20 | 0.7065 | 0.9812 | evet |
| Favori olasılığı | %45 altı | 31 | 1.0644 | 1.0759 | hayır |
| En az takım geçmişi (maç) | 0-4 | 14 | 1.0806 | 1.0231 | evet |
| En az takım geçmişi (maç) | 20+ | 58 | 0.9706 | 1.0695 | hayır |
| En az takım geçmişi (maç) | 5-19 | 14 | 0.9384 | 1.0339 | evet |
| Sezon aşaması | İlk 5 takım maçı | 45 | 1.0787 | 1.0711 | hayır |
| Sezon aşaması | Sonraki maçlar | 41 | 0.8785 | 1.0397 | hayır |
| Önceki sezon kaydı eksik takım | Hayır | 58 | 0.9706 | 1.0695 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 28 | 1.0095 | 1.0285 | evet |
| Gerçekleşen sonuç | Deplasman | 31 | 1.0632 | 1.2282 | hayır |
| Gerçekleşen sonuç | Beraberlik | 15 | 1.4383 | 1.3147 | evet |
| Gerçekleşen sonuç | Ev sahibi | 40 | 0.7507 | 0.8258 | hayır |
| Gerçekleşen toplam gol | 0-1 | 20 | 1.1093 | 1.1029 | evet |
| Gerçekleşen toplam gol | 2-3 | 39 | 0.9870 | 1.0266 | hayır |
| Gerçekleşen toplam gol | 4+ | 27 | 0.8844 | 1.0642 | evet |
| Gerçek sonuca %20 altı olasılık | Hayır | 84 | 0.9627 | 1.0520 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 2 | 1.8461 | 1.2301 | evet |

## Yorumlama ve yeniden üretim

- Güven aralıkları, aynı maçlardaki kayıp farklarını dört haftalık hareketli bloklarla yeniden örnekler; yaklaşık belirsizlik ölçüsüdür.
- Geçmiş kalibrasyon çizimleri üç tamamlanmış test sezonunu birleştirir; 2026/27 ayrı çizilir. Boş kutular sıfır başarı diye gösterilmez.
- Kaynak tabloda bulunmayan sonuçlar bu komutla indirilmez. Yeni sonuçlar kaynaklara eklendikten sonra aynı komut raporu günceller; otomatik zamanlama kurulmaz.
- actual_result, realized_total ve surprise maç sonrasında bilinir; yalnız teşhis içindir, tahmin özelliği değildir.
- no_previous_season_history, önceki sezon bu ligde kaydı olmayan takım göstergesidir; yükselme durumunun doğrulanmış etiketi değildir.
- Teknik direktör değişimi, maç öncesi sakatlık ve kadro değişimi etiketleri bu veri kapsamıyla ölçülmez.
- Aday modeli seçmek için bu hata dilimlerine tekrar tekrar uyum sağlamak yeni bir seçim yanlılığı oluşturabilir; sonuçlar keşif amaçlıdır.
- Ana model dosyaları ve tahmin katsayıları değiştirilmez. Yeni, maç öncesinde kilitlenmiş tahmin dönemi ayrıca gereklidir.

```powershell
python scripts/evaluate_goal_model.py --league all --plots
python -m unittest discover -s tests
```
