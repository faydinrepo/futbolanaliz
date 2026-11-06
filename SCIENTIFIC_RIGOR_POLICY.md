# Bilimsel Doğruluk, Veri Kökeni ve Şeffaflık İlkesi (Scientific Rigor Policy)

Bu belge, bu projede üretilen her analizin, tahminin, oran ve olasılık hesabının uymak zorunda olduğu mutlak kuralları tanımlar.

---

## 1. Sıfır Tahmini Veri ve Sıfır İllüzyon İlkesi
* **Asla ezbere ya da hayali sayı girilemez:** Piyasa oranları, maç saatleri, sakatlıklar ve teknik direktör bilgileri asla "tahmini" olarak yazılamaz.
* **Doğrudan ve Denetlenebilir Kaynak Zorunluluğu:** 
  * Oranlar yalnızca doğrulanmış canlı API'lerden (`sportsbookv2.iddaa.com`, `vd.mackolik.com/livedata`) anlık çekilip kaydedilmelidir.
  * Her oran snapshot'ı kaynak URL, çekilme zamanı (`captured_at` ISO formatında zaman dilimiyle) ve resmi etkinlik kimliğini (`iddaa_event_id`) içermelidir.
  * Eğer bir maç için canlı oran çekilemiyorsa, oran üretilmez veya kullanıcıya "Bu maç için canlı oran doğrulanamadı" denir.

---

## 2. Epistemik Sınıflandırma ve Uyarı Zorunluluğu
Model tarafından üretilen her olasılık veya gol/korner beklentisi aşağıdaki iki kategoriden birine açıkça ve zorunlu olarak etiketlenmelidir:

### A. `[DOĞRULANMIŞ_MODEL]` (`trained_artifact`)
* **Tanım:** İlgili organizasyonun (örneğin UEFA Şampiyonlar Ligi veya Süper Lig) gerçek maç verileriyle eğitilmiş, geçmiş doğrulama setlerinde test edilmiş katsayılara sahip model çıktısı.
* **Koşul:** Her iki takımın da model parametre havuzunda doğrulanmış hücum ve savunma katsayısı olmalıdır.

### B. `[ARAŞTIRMA_ÖNCÜLÜ / PRIOR]` (`cross_league_prior` / `uncalibrated_baseline`)
* **Tanım:** Takımlardan biri veya her ikisi ilgili turnuvanın eğitim setinde yer almadığında (örneğin Şampiyonlar Ligi modelinde henüz yer almayan Süper Lig, Yunanistan Ligi veya Serie A ekipleri), genel lig ortalamalarından türetilen teorik başlangıç varsayımıdır.
* **Zorunlu Uyarı Kuralı:** Eğer bir analiz veya seçim bu kategoriye dayanıyorsa, tablo ve açıklamada **belirgin bir uyarı ikonu (⚠️) ve açık açıklama** yer almalıdır:
  > **⚠️ DİKKAT:** Bu maçtaki beklentiler doğrulanmış bir turnuva modelinden değil, çapraz lig öncüllerinden (cross-league prior) türetilmiştir. Kadro formundaki ani değişimleri veya turnuva bazlı güç farklarını tam yansıtmayabilir.

---

## 3. Matematiksel Şeffaflık ve İspat Kuralı
Paylaşılan her oransal değerlendirme matematiksel olarak doğrulanabilir olmalıdır:
* **Başabaş Olasılığı (Break-even):**
  $$P_{\text{breakeven}} = \frac{1}{\text{Oran}}$$
* **Bahisçi Kâr Marjı (Overround):**
  $$\text{Overround} = \sum_{i} \frac{1}{\text{Oran}_i} - 1$$
* **Beklenen Getiri / Matematiksel Değer (+EV / -EV):**
  $$EV = (P_{\text{model}} \times \text{Oran}) - 1$$
* **Negatif Değer Koruması:** Bir seçimin olasılığı %80 bile olsa, eğer $EV < 0$ ise bu seçimin "tuzak oran" veya "uzun vadede matematiksel olarak eksi değer" olduğu açıkça gösterilmelidir.

---

## 4. "Bilmiyorum" ve "Yetersiz Veri" İlkesi
* Bir alanda veri eksikse (örneğin korner verisi bulunmayan ligler, ilk 11'i teyit edilmemiş oyuncular), veri varmış gibi davranılamaz.
* Eksik veri açıkça beyan edilmeli; ya o seçim kapsam dışı bırakılmalı ya da veri boşluğu belirtilerek karar kullanıcıya bırakılmalıdır.

