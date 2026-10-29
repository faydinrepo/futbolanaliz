# Dönemsel test, hata analizi ve kalibrasyon

1 lig, 4 dönem ve 989 ayrı test maçı değerlendirildi.
Değerlendirme tarihi: 2026-10-28 (Europe/Istanbul). 2026/27 ara değerlendirmesi: 72 maç.

Her ligde parametreler her test sezonundan önce yeniden seçildi. Eğitim, doğrulama ve test tarih sırası korunur.
Avrupa liglerinde mevcut üretimin ortak parametreleri yerine lig bazında seçim yapılır; bu rapor yeniden eğitim yöntemini ölçer.
Değerlendirmeler geriye dönüktür. 2026/27 sezonu sürmekte olduğundan yalnız kayıtlı ve değerlendirme tarihine kadar tamamlanmış maçlarla ara değerlendirme yapılır.
Geçmişte incelenmiş maçlar yeni ileriye dönük kanıt sayılmaz. Güncel sezonun sonuçları, o sezonun parametrelerini seçmekte kullanılmaz.

Model log kaybı ve tam skor kaybında düşük değer daha iyidir. Referans, yalnız önceki sonuçlarla güncellenen lig sonucu sıklığıdır.
Kalibrasyon farkı = kalibre edilmiş model kaybı − ham model kaybı; pozitif fark kalibrasyonun bu dönemde kötüleştirdiğini gösterir.

| Lig | Test sezonu | Maç | Model kaybı | Referans kaybı | Tam skor kaybı | Kalibrasyon farkı |
|---|---|---:|---:|---:|---:|---:|
| Ligue 1 | 2023-24 | 306 | 1.0429 | 1.0887 | 2.9272 | +0.0000 |
| Ligue 1 | 2024-25 | 306 | 0.9654 | 1.0530 | 3.0018 | +0.0000 |
| Ligue 1 | 2025-26 | 305 | 1.0015 | 1.0642 | 3.0603 | +0.0025 |
| Ligue 1 | 2026-27 (ara) | 72 | 0.9996 | 1.0757 | 2.9849 | -0.0017 |

## Ligue 1

2026-27 döneminde ortalama beraberlik olasılığı %23.4; gerçekleşen beraberlik oranı %26.4. Bu fark tanı amaçlıdır; tek başına yeni bir katsayı seçmek için kullanılmaz.

Tamamlanmış test sezonları (2023/24–2025/26):

![Geçmiş kalibrasyon](ligue_1_calibration.png)

2026/27 ara değerlendirmesi:

![2026/27 kalibrasyon](ligue_1_2026_27_calibration.png)

| Test sezonu | Model − referans %95 aralığı | Kalibre − ham %95 aralığı |
|---|---:|---:|
| 2023-24 | [-0.0730, -0.0118] | [+0.0000, +0.0000] |
| 2024-25 | [-0.1134, -0.0575] | [+0.0000, +0.0000] |
| 2025-26 | [-0.0929, -0.0338] | [-0.0048, +0.0098] |
| 2026-27 | [-0.1438, -0.0138] | [-0.0087, +0.0022] |

Beraberlik olasılıklarının dönemlere göre kontrolü:

| Test sezonu | Ortalama model olasılığı | Gerçek beraberlik oranı |
|---|---:|---:|
| 2023-24 | %25.8 | %26.5 |
| 2024-25 | %23.5 | %20.3 |
| 2025-26 | %21.1 | %24.3 |
| 2026-27 | %23.4 | %26.4 |

Son test sezonundaki hata grupları (30'dan az maç küçük örneklem olarak işaretlenir):

| Grup | Değer | Maç | Model kaybı | Referans kaybı | Küçük örneklem |
|---|---|---:|---:|---:|---|
| Favori olasılığı | %45–60 | 34 | 0.9339 | 1.0772 | hayır |
| Favori olasılığı | %60 ve üzeri | 8 | 0.8940 | 1.0156 | evet |
| Favori olasılığı | %45 altı | 30 | 1.1023 | 1.0900 | hayır |
| En az takım geçmişi (maç) | 0-4 | 10 | 1.0860 | 1.1282 | evet |
| En az takım geçmişi (maç) | 20+ | 56 | 0.9883 | 1.0545 | hayır |
| En az takım geçmişi (maç) | 5-19 | 6 | 0.9615 | 1.1858 | evet |
| Sezon aşaması | İlk 5 takım maçı | 45 | 1.0613 | 1.0965 | hayır |
| Sezon aşaması | Sonraki maçlar | 27 | 0.8968 | 1.0409 | evet |
| Önceki sezon kaydı eksik takım | Hayır | 56 | 0.9883 | 1.0545 | hayır |
| Önceki sezon kaydı eksik takım | Evet | 16 | 1.0393 | 1.1498 | evet |
| Gerçekleşen sonuç | Deplasman | 21 | 0.9678 | 1.1397 | evet |
| Gerçekleşen sonuç | Beraberlik | 19 | 1.4423 | 1.4137 | evet |
| Gerçekleşen sonuç | Ev sahibi | 32 | 0.7577 | 0.8329 | hayır |
| Gerçekleşen toplam gol | 0-1 | 15 | 1.1218 | 1.1487 | evet |
| Gerçekleşen toplam gol | 2-3 | 32 | 0.9822 | 1.0386 | hayır |
| Gerçekleşen toplam gol | 4+ | 25 | 0.9486 | 1.0792 | evet |
| Gerçek sonuca %20 altı olasılık | Hayır | 70 | 0.9793 | 1.0739 | hayır |
| Gerçek sonuca %20 altı olasılık | Evet | 2 | 1.7103 | 1.1379 | evet |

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
