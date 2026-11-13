# Uluslar Ligi Snapshot Kapsam Denetimi ve Normalizasyon Raporu

**Tarih:** 14 Kasım 2026, 02:10 TSİ  
**Amaç:** Türkçe karakter normalizasyonu hatasının incelenmesi, geçmiş snapshot'lardaki eksikliklerin dürüstçe belgelenmesi, 15 $\rightarrow$ 24 fikstür listesinin tescili ve otomatik bütünlük kontrolünün devreye alınması.

---

## 1. Türkçe Karakter Normalizasyonu Düzeltmesi

Önceki betikte yer alan basit `replace("I", "ı")` ve `lower()` dönüşümü, Türkçe noktalı `İ` ve noktasız `I` karakterlerinde Python'ın Unicode Unicode birleştirici nokta (`\u0307`) üretmesi sebebiyle `'İrlanda'` adını ASCII `'irlanda'` ile eşleştiremiyordu.

### Sağlamlaştırılmış Çözüm (`canonical_name`):
Betiğe [scripts/track_national_snapshots.py](file:///c:/Users/Furkan/Documents/ChatGPT/idd/scripts/track_national_snapshots.py) aşağıdaki NFKD tabanlı kanonik normalizasyon fonksiyonu eklenmiş ve hem feed adlarına hem de hedef anahtar kelime listesine **simetrik** olarak uygulanmıştır:
```python
def canonical_name(s: str) -> str:
    # İ/I/ı varyantlarını tek tip ASCII i'ye katla
    s = s.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()
    # Aksanları ve birleştirici karakterleri NFKD ile ayıkla
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))
```
Bu fonksiyon ile `İrlanda`, `IRLANDA`, `İsveç`, `ISVEÇ`, `İspanya`, `İngiltere`, `İsviçre`, `İskoçya`, `İtalya` ve `Izlanda` varyantlarının tamamı hatasız eşleşmektedir.

---

## 2. Tespit Edilen 24 UEFA Maçının Tam Listesi ve Denetimi

Bültende tespit edilen 24 maçın tamamı incelenmiştir. Parantez içi takı (`(K)`, `(U21)`, `(E-spor)`) içeren hiçbir alt kategori maçı bültene girmemiş; 24 maçın tamamının **UEFA Uluslar Ligi A Erkek Milli Takım** maçları olduğu doğrulanmıştır:

| Kickoff (TSİ) | Ev Sahibi | Deplasman | Durum |
| :--- | :--- | :--- | :--- |
| **14.11.2026 20:00** | Gürcistan | Macaristan | Önceki snapshot'larda vardı |
| **14.11.2026 20:00** | Norveç | Galler | Önceki snapshot'larda vardı |
| **14.11.2026 22:45** | Portekiz | Danimarka | Önceki snapshot'larda vardı |
| **14.11.2026 22:45** | Romanya | Polonya | Önceki snapshot'larda vardı |
| **14.11.2026 22:45** | Avusturya | İrlanda | **Yeni Eşleşti** (İrlanda düzeltildi) |
| **14.11.2026 22:45** | Kuzey İrlanda | Ukrayna | **Yeni Eşleşti** (Kuzey İrlanda düzeltildi) |
| **14.11.2026 22:45** | İsveç | Bosna Hersek | **Yeni Eşleşti** (İsveç düzeltildi) |
| **15.11.2026 22:45** | Fransa | Türkiye | Önceki snapshot'larda vardı |
| **15.11.2026 22:45** | Hırvatistan | Çekya | Önceki snapshot'larda vardı |
| **15.11.2026 22:45** | İspanya | İngiltere | **Yeni Eşleşti** (İspanya / İngiltere düzeltildi) |
| **15.11.2026 22:45** | Belçika | İtalya | **Yeni Eşleşti** (İtalya düzeltildi) |
| **16.11.2026 18:00** | Kazakistan | Slovakya | Önceki snapshot'larda vardı |
| **16.11.2026 18:00** | Faroe Adaları | Moldova | Önceki snapshot'larda vardı |
| **16.11.2026 22:45** | Almanya | Hollanda | Önceki snapshot'larda vardı |
| **16.11.2026 22:45** | Yunanistan | Sırbistan | Önceki snapshot'larda vardı |
| **16.11.2026 22:45** | Kuzey Makedonya | Slovenya | Önceki snapshot'larda vardı |
| **16.11.2026 22:45** | İsviçre | İskoçya | **Yeni Eşleşti** (İsviçre / İskoçya düzeltildi) |
| **17.11.2026 22:45** | Danimarka | Norveç | İleri seans |
| **17.11.2026 22:45** | Macaristan | Kuzey İrlanda | İleri seans |
| **17.11.2026 22:45** | Galler | Portekiz | İleri seans |
| **17.11.2026 22:45** | Ukrayna | Gürcistan | İleri seans |
| **17.11.2026 22:45** | Bosna Hersek | Romanya | İleri seans |
| **17.11.2026 22:45** | İrlanda | Kosova | İleri seans |
| **17.11.2026 22:45** | Polonya | İsveç | İleri seans |

---

## 3. Önceki Snapshot'lardaki Kapsam Boşluğu Tablosu

13 Kasım 2026'da alınan ilk 4 snapshot'ta Türkçe 'İ' harfi içeren maçların kaydedilemediği dürüstçe belgelenmiştir:

| Fikstür | 13h30 (T-9h) | 21h58 (T-45m) | 22h15 (T-30m) | 22h40 (T-5m) | 14 Kas 02h05 (T-20h) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Hollanda vs Yunanistan | VAR | VAR | VAR | VAR | *(Bitti 5-0)* |
| Sırbistan vs Almanya | VAR | VAR | VAR | VAR | *(Bitti 1-3)* |
| Norveç vs Galler | VAR | VAR | VAR | VAR | **VAR** |
| Portekiz vs Danimarka | VAR | VAR | VAR | VAR | **VAR** |
| Romanya vs Polonya | VAR | VAR | VAR | VAR | **VAR** |
| Gürcistan vs Macaristan | VAR | VAR | VAR | VAR | **VAR** |
| **Avusturya vs İrlanda** | **YOK** | **YOK** | **YOK** | **YOK** | **VAR** |
| **İsveç vs Bosna Hersek** | **YOK** | **YOK** | **YOK** | **YOK** | **VAR** |
| **Kuzey İrlanda vs Ukrayna**| **YOK** | **YOK** | **YOK** | **YOK** | **VAR** |
| Fransa vs Türkiye | VAR | VAR | VAR | VAR | **VAR** |
| Hırvatistan vs Çekya | VAR | VAR | VAR | VAR | **VAR** |
| **İspanya vs İngiltere** | **YOK** | **YOK** | **YOK** | **YOK** | **VAR** |
| **Belçika vs İtalya** | **YOK** | **YOK** | **YOK** | **YOK** | **VAR** |
| Almanya vs Hollanda | YOK | VAR | VAR | VAR | **VAR** |
| **İsviçre vs İskoçya** | **YOK** | **YOK** | **YOK** | **YOK** | **VAR** |

- **Zaman Çizelgesi:** Düzeltme 14 Kasım saat 02:00 TSİ'de yapılmıştır.
- **Etki:** 14 Kasım 2026 Cumartesi seansındaki maçların başlama vuruşuna (20:00 ve 22:45 TSİ) yaklaşık 18-20 saat kala `2026-11-14_02h05` snapshot'ı alınmış ve Avusturya–İrlanda, İsveç–Bosna Hersek dahil tüm maçların oranları eksiksiz kaydedilmiştir.
- Bugünkü 17:00, 19:30, 19:45, 22:15 ve 22:40 görevleri diskteki güncel kod üzerinden çalışacağından bu maçların kapanış çizgileri eksiksiz toplanacaktır.

---

## 4. Otomatik Bütünlük Kontrolü (Integrity Check)

[track_national_snapshots.py](file:///c:/Users/Furkan/Documents/ChatGPT/idd/scripts/track_national_snapshots.py) betiğine, her snapshot çalıştığında [pre_kickoff_predictions_locked.json](file:///c:/Users/Furkan/Documents/ChatGPT/idd/reports/national_evaluation/pre_kickoff_predictions_locked.json) dosyasındaki kilitli fikstürleri tarayan otomatik bir denetim bloğu eklenmiştir:
- O gün oynanacak kilitli maçlardan herhangi biri feed'den çekilemezse, betik terminalde açık bir `[BÜTÜNLÜK UYARISI / INTEGRITY WARNING]` basmaktadır.
- 02:05 çekiminde yapılan testte bütünlük kontrolü:  
  `✅ [BÜTÜNLÜK DOĞRULANDI] Kilitli listedeki tüm yaklaşan maçlar snapshot'ta mevcuttur.`  
  mesajıyla başarıyla doğrulanmıştır.

---

## 5. Dış Kaynak ve Yasal Çerçeve Notu

- **Hukuki Dayanak:** Spekülatif madde numaraları yerine, Türkiye'de spor bahislerinin münhasıran Spor Toto Teşkilat Başkanlığı yetkisindeki bayiler üzerinden yürütüldüğü ve yabancı büroların BTK erişim engellerine tabi olduğu genel hukuki çerçeve olarak not edilmiştir. Durma kararının ana gerekçesi hukuki değil, **%11.5 perakende marjı karşısında negatif beklenen getiri tabanıdır**.
- **The Odds API Bilgisi:** Bilgiler 14 Kasım 2026 tarihinde `the-odds-api.com` adresinde yapılan web aramalarına dayalıdır; projede ücretli bir API aboneliği başlatılmamıştır.
