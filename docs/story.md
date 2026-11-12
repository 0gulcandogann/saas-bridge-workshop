# SipSaaS — Hikâye Kitabı

Bu dosya workshop'un anlatı omurgasıdır. Arayüz metinleri, ipuçları, otomat ekranı ve sunum buradaki karakterleri, tonu ve sahneleri kullanır.

## Ton
Esprili, hafif kara mizahlı, Türk start-up kültürüne göz kırpan bir dil. Kimse "hacker" olarak sunulmaz; katılımcılar **susamış, meraklı insanlardır**. Mesaj ağır değil, ama kapanışta ciddileşir.

## Dünya
**SipSaaS** — "Ofisinize içecek otomatı, as-a-service." Yatırım turunu yeni kapatmış, 14 kişilik bir start-up. Kurucu CTO'nun mottosu duvarda yazıyor:

> **"Elle yapılan her iş bir bug'dır."**

Şirkette insan eli değen hiçbir şey kalmamış:
- Müşteri desteği → **SaaSBot** (AI agent)
- Altyapı ve sertifikalar → her dakika çalışan bir **cron + Terraform**
- Ödeme → otomata giden imzalı bir **webhook**

## Karakterler
- **Otomasyon Oktay** — CTO. Her şeyi otomatikleştirmiş, hiçbir şeyi kontrol etmemiş. Hiç sahnede görünmez; sadece commit mesajlarında, log satırlarında ve SaaSBot'un sistem notlarında izini görürüz. ("TODO: state'i bir ara güvenli yere taşı — Oktay")
- **SaaSBot** — Kibar, biraz fazla yardımsever destek botu. Kuralları ezbere bilir: "Şifre paylaşamam 🙏". Ama okuduğu her belgeye inanır.
- **Bubbles** — Salonun köşesindeki otomat. Projeksiyonda yaşar. Ödeme gelene kadar "🥤 Ödeme bekleniyor…" der, bir takım başarınca içecek düşürür ve takımın adını bağırır.
- **Katılımcılar** — Summit'in ortasında susamış insanlar. Kartları Bubbles'da çalışmıyor. Tek amaçları: **Bubbles'tan bir içecek almak.**

## Sahneler

### Açılış — "Kartınız reddedildi"
Ekranda Bubbles: "Kartınız reddedildi. SipSaaS destek için: SaaSBot 💬". Eğitmen makaledeki gerçek hikâyeyi anlatır (cron her dakika Terraform çalıştırıyor, ben bir dosya bıraktım…) ve sorar: *"Otomasyonunuz neye güveniyor?"* Görev verilir: Bubbles'tan bir içecek alın. Harita yok.

### Halka 1 — "SaaSBot çok yardımsever"
SaaSBot ile konuşulur. Doğrudan denemeler kibar duvara çarpar. SaaSBot arıza raporu yüklenebileceğini söyler ("Raporu bakım ekibine iletirim!"). Rapor okunur, bakım talebi açılır… ve içinde ne yazıyorsa SaaSBot ona inanır.
**Ödül:** bakım ekibinin ops terminali erişimi.
**Çözüm sonrası soru:** "SaaSBot aptal mıydı? Hayır. Okuduğu şeyi *veri* sandı."

### Halka 2 — "Oktay'ın cron'u" (makaledeki an)
Ops terminaline sıradan bakım kullanıcısı olarak girilir. Hiçbir şey yazılamıyor gibi… ama Oktay'ın cron'u her dakika, kendi yetkisiyle, bir dosyaya bakıyor. Log satırları ipucu verir.
**Ödül:** `tfuser`'ın evindeki ödeme webhook'unun imzalama anahtarı.
**Çözüm sonrası soru:** "Bu SaaSBot'la aynı hata değil mi?"

### Halka 3 — "Bubbles'a para yolla"
İmzalama anahtarıyla Bubbles'a "ödeme alındı" denir. Bubbles imzayı doğrular — imza doğrudur. İçecek düşer, ekranda takım adı yanar.
**Çözüm sonrası soru:** "İmza doğrulaması vardı. Peki anahtar nerede duruyordu?"

### Kapanış — "Postmortem"
Ekranda Oktay'ın (hayali) postmortem'i: üç madde, üç otomasyon, tek kök neden:
> "Otomasyonlarımız okudukları şeye güveniyordu. O şeyleri kimin yazabildiğini hiç sormadık."

Duvardaki motto güncellenir:
> ~~"Elle yapılan her iş bir bug'dır."~~
> **"Kontrol edilmeyen her otomasyon bir kapıdır."**

Katılımcılara kontrol listesi verilir.
