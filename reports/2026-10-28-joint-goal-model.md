# Ortak gol modeli: matematik ve sonuçlar — 28 Ekim 2026

Yeni aday, gol ortalamalarını rakiplerin hücum/savunma güçleriyle birlikte
öğrenen düzenlileştirilmiş bir modeldir. Önceki düşük skor düzeltmelerinden
farklı olarak doğrudan beklenen gol hesabını da değiştirir.

## Matematiksel yapı

Ev sahibi (i), deplasman (j) için:

\[
\log\lambda_H=\mu+h+a_i+d_j,\qquad
\log\lambda_A=\mu+a_j+d_i.
\]

µ lig gol düzeyi, h ev sahibi avantajı, a hücum gücü, d gol yeme eğilimidir.
Takımların güçleri birbirlerinden bağımsız oranlar olarak hesaplanmak yerine
ortak amaç fonksiyonunda birlikte öğrenilir. Pozitif d daha fazla gol yeme
eğilimini ifade eder.

Geçmiş maçların ağırlığı (w_m=2^{-\Delta t_m/H}). En aza indirilen amaç:

\[
L(\theta)=\sum_{m,s\in\{H,A\}}w_m
  [\lambda_{ms}-y_{ms}\log\lambda_{ms}]
  +\frac12\sum_k\tau_k(\theta_k-c_k)^2.
\]

Sonuçlardan bağımsız sabit terimler optimizasyondan çıkarılmıştır. Pozitif
önsel hassasiyetleri takım etkilerini küçültür ve parametreleri tanımlı kılar.
Hessian (X^T\operatorname{diag}(w\lambda)X+\operatorname{diag}(\tau))
pozitif tanımlıdır; bu amaç fonksiyonu izin verilen parametre kutusunda
kesin dışbükeydir. Sayısal çözüm, belirtilen durma toleranslarına tabidir.

Hessian'ın tersi optimum çevresindeki parametre belirsizliğini yaklaşıklar.
İki gol ortalaması arasındaki kovaryans korunarak 3×3 Gauss–Hermite integrali
ile skor dağılımına taşınır. Bu yerel Laplace yaklaşımıdır; tam posterior
örneklemesi değildir ve yaklaşım hatası bulunabilir. Veri olmayan takımın
gücü sıfır önseline döner; belirsizliği sıfır varsayılmaz.

[Hiyerarşik futbol modelleri: Baio ve Blangiardo](https://doi.org/10.1080/02664760802684177)
bu yaklaşım ailesine bir araştırma referansıdır; buradaki uygulama makaledeki
modelin birebir yeniden üretimi değildir.
[Optimizasyon aracı: SciPy minimize](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize.html).

## Seçim ve zaman sırası

Her lig ve test dönemi için 217 seçenek karşılaştırılır: üç yarı ömür, üç
takım hassasiyeti, nokta tahmini veya belirsizlik integrali, üç kalibrasyon
sıcaklığı ve dört birleşim ağırlığı; ayrıca mevcut modelin aynısını veren
sıfır ağırlık. Seçim yalnız önceki doğrulama sezonunun maç sonucu kaybına
dayanır; doğrulamada tam skor kaybını kötüleştiren seçenekler elenir.

Aylık yeniden eğitim, ilgili ayın ilk değerlendirilen maç tarihinden
kesinlikle önceki sonuçları kullanır. Ay içindeki sonuçlar sonraki yeniden
eğitime kadar yeni modele katılmaz. Mevcut karşılaştırma modeli kendi
günlük güncellemesini sürdürür; iki modelin güncelleme sıklığı aynı değildir.
2026/27 ayarları 2025/26'da seçilir. Test sonuçlarına bakılarak ayar değiştirilmez.

## Bulgular

Sekiz ligde 32 dönem ve 9.726 aynı test maçı değerlendirildi. 2026/27'nin
741 maçı ara değerlendirmedir. Kayıplarda düşük değer daha iyidir.

| 2026/27 ligi | Maç | Mevcut maç sonucu kaybı | Yeni kayıp | Mevcut tam skor kaybı | Yeni kayıp |
|---|---:|---:|---:|---:|---:|
| Süper Lig | 81 | 0,98268 | 0,98268 | 3,07427 | 3,07427 |
| Türkiye 1. Lig | 119 | 1,08793 | 1,08793 | 2,97579 | 2,97579 |
| Premier League | 80 | 1,02312 | 1,02312 | 3,00885 | 3,00885 |
| Championship | 144 | 1,08301 | 1,08160 | 3,00261 | 3,00380 |
| La Liga | 99 | 0,94992 | 0,94610 | 2,99453 | 2,99363 |
| Bundesliga | 63 | 0,97990 | 0,98293 | 3,32797 | 3,33318 |
| Serie A | 83 | 0,90113 | 0,89416 | 3,00611 | 2,99365 |
| Ligue 1 | 72 | 0,99964 | 0,99882 | 2,98489 | 2,98401 |

La Liga'da son üç test döneminde hem maç sonucu hem tam skor kaybı azaldı.
2026/27'de maç sonucu farkı −0,00382; dört haftalık bloklarla yaklaşık %95
aralık [−0,00909, −0,00039]. Tam skor farkının aralığı sıfırı içeriyor ve
KG Brier ölçüsü 0,24200'den 0,24285'e kötüleşiyor.

Serie A 2026/27'de maç sonucu, tam skor, 2,5 üst ve KG ölçüleri birlikte
iyileşti. Ancak önceki test dönemlerinde tutarlı üstünlük yok ve güncel
tam skor farkının aralığı sıfırı içeriyor. Bundesliga güncel döneminde
iki ana ölçü de kötüleşti. Dolayısıyla bütün liglerde üstün bir model veya
kusursuza yakın tahmin başarısı elde edildiği söylenemez.

Süper Lig'in güncel döneminde doğrulama sıfır birleşim seçti; bu dönemde
yeni matematiksel yapının ana tahmine katkısı gösterilmedi. Hiçbir ligde
varsayılan model otomatik değiştirilmedi.

[Tüm dönemlerin sonuçları, belirsizlik aralıkları ve kalibrasyon grafikleri](joint_goal_model/report.md).

## Matematiksel ve yazılımsal doğrulama

- Analitik gradyan sayısal sonlu farklarla karşılaştırıldı.
- Ters Hessian, amaç fonksiyonunun sayısal ikinci türeviyle doğrulandı.
- Skor dağılımının pozitif ve normalize olduğu; beklenen gollerin bu dağılımdan hesaplandığı denetlendi.
- Temsil edilmeyen skor kuyruğu (10^{-7})'yi aşarsa tahmin hata verir.
- Kovaryansın simetrik ve pozitif yarı tanımlı olduğu kontrol edilir.
- Sıfır kovaryansta belirsizlik integrali nokta tahminine döner.
- Sıfır birleşim, mevcut modelin bütün ölçülerini aynen korur.
- Aynı ayın ve gelecek ayların skorları önceki tahminlere sızamaz.
- Optimizasyon başarısızlığı model olarak sessizce kaydedilmez.
- Model durumu geri yüklenince aynı tahmin üretilir.

**92 test geçti.** İlave sayısal denetim, tamsayıyla verilen önsel
hassasiyetinin kayan noktalı hesapta korunmasını sağlayan bir düzeltmeyi de
tetikledi. Son deney kullanılan nihai kod sürümüyle yeniden üretildi.

## Yeniden üretim ve sınırlar

Bu makinede Python 3.14.6, NumPy 2.5.0, SciPy 1.18.1 ve Matplotlib 3.11.2
kullanıldı. Araştırma bağımlılıkları `requirements-joint-model.txt` dosyasındadır.
Mevcut temel tahmin komutları standart kütüphaneyle çalışmaya devam eder.

```powershell
python scripts/train_joint_goal_model.py --league all --as-of 2026-10-28 --plots
python -m unittest discover -s tests
```

Model, skor geçmişindeki bilgiyi daha kapsamlı kullanır. Güncel xG,
maç öncesi kadro/eksik oyuncu bilgisi ve piyasa oranı eklenmedi.
Parametre veya maç sonucu belirsizliğinin tamamını kapsadığı ileri sürülmez.
Geçmiş dönemler daha önce incelendiği için bu karşılaştırma geriye dönük
araştırmadır; küçük farklar ve çok sayıda aday denemesi temkinli yorumlanmalıdır.
Yeni maçlar başlamadan kaydedilmiş tahminlerle ayrıca sınanmalıdır.

Araştırma model dosyaları ayrıca tarih sınırına kadarki bütün uygun geçmişle
yeniden kurulur; bu son durum, geriye dönük testte kullanılan aylık yeniden
eğitim takvimiyle aynı zaman noktası değildir. Gelecekte kullanımında yeniden
eğitim sıklığı açıkça sabitlenmeli ve maç öncesi tahminleri ayrı arşivlenmelidir.
