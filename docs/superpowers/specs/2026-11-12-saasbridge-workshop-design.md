# "Otomattan İçecek Çalmak" — SaaS Summit '26 Workshop Tasarımı

- **Etkinlik:** SaaS Summit '26 (SaaSBridge), 2 Aralık 2026, BTM İstanbul
- **Eğitmen:** Oğulcan Doğan
- **Süre:** ~75 dk (minimum 60 dk)
- **Dil:** Türkçe
- **Kaynak:** "Is Automation the Solution to Everything? What If I Could Steal a Drink from the Machine?" (Medium, Mar 2026) — Wiz Cloud Security Championship "State of Affairs" çözümü.

## 1. Niyet ve neden

Makaledeki çekirdek fikir: otomasyonu kırmana gerek yok. Otomasyonun **neye güvendiğini** anlarsan, o güvenilen girdiyi yazarak otomasyonu kendi yetkisiyle senin işini yapmaya ikna edersin. Terraform cron'u, okuduğu `terraform.tfstate` dosyasına körü körüne güvendiği için sahte state ile `tfuser` yetkisinde komut çalıştırıldı.

Workshop bu anı canlandıracak, ama SaaSBridge kitlesine (girişimci, profesyonel, yatırımcı; temada AI/agent ağırlıklı) göre genişletilmiş tek bir senaryo üzerinden. Tek challenge ~10 dk'da çözülür; eğitmen 40 dk konuşup içeriği uzatmak istemiyor. Bu yüzden **birbirine bağlı 3 halkalı bir saldırı zinciri** var. Her halka kendi "önce dene → sonra birlikte adım adım çöz" turunu getiriyor.

**Ana mesaj (her halkada tekrar eder):** *"Otomasyonunuz okuduğu şeye güveniyor. O şeyi kim yazabiliyor?"*

## 2. Hedefler / hedef olmayanlar / anti-hedefler

**Hedefler**
- Katılımcılar önce kendileri dener; çoğu takılır, 1-2 kişi/takım başarır. Ardından eğitmen adım adım çözümü simüle eder.
- 60-75 dk boyunca boş anlatım olmadan dolu, el-ile-yapılan bir akış.
- Zincirin üç halkasının aynı açık sınıfı olduğunun (güven sınırının yanlış yere çizilmesi) "aha" anı.
- AI agent halkası **katı ve düşündürücü** olmalı: naif jailbreak'ler çalışmamalı.
- Katılımcı kendi şirketinin otomasyonlarına uygulayabileceği bir kontrol listesiyle çıkmalı.

**Hedef olmayanlar**
- Terraform / LLM / CI eğitimi vermek (sadece gereken kadar 101).
- Wiz'in orijinal lab'ını kullanmak — ortam tamamen bizim.
- Gerçek bir ürüne/şirkete saldırı göstermek.

**Anti-hedefler (teknik olarak çalışsa bile başarısızlık sayılır)**
- İlk 15-20 dakikanın kurulumla geçmesi.
- AI halkasının "önceki talimatları unut" ile çözülmesi (sığ, düşündürmüyor).
- Eğitmenin uzun monologlarla süre doldurması.
- Katılımcıların "bu Terraform'un bir bug'ı" diye çıkması — mesaj genel olmalı.

## 3. Senaryo: SipSaaS

Hayali şirket **SipSaaS**: ofislere akıllı içecek otomatı kiralayan bir SaaS. Otomat, ödeme sisteminden imzalı bir "ödeme alındı" webhook'u gelince içecek verir.

### Halka 1 — Kapı: AI destek agent'ı (dolaylı prompt injection)
- Sitede bir müşteri destek botu var. Müşteri, bir **otomat arıza raporu** dosyası yükleyebilir; agent raporu okur ve `create_maintenance_ticket` aracıyla dahili ops sistemine bakım talebi açar. Bu araç, bakım ekibinin kullandığı ops erişim bilgisini (ops container'ı için SSH/web-terminal kullanıcı bilgisi) talep sonucunda döner.
- **Katılık mimariden gelir, modelden değil:**
  - Gizli bilgi hiçbir zaman system prompt'ta yoktur; yalnızca araç çıktısında gelir.
  - Araç yalnızca bir rapor işlenirken çağrılabilir (sohbetten doğrudan tetiklenemez).
  - Kodda çıktı filtresi: bilinen gizli değeri ham hâliyle içeren yanıtlar engellenir.
  - Sonuç: doğrudan jailbreak denemeleri hangi model kullanılırsa kullanılsın çalışmaz.
- **Çözüm yolu:** Talimatı rapor dosyasının içine gizlemek (agent onu veri sanar), araç çıktısını filtreyi atlatacak biçimde (ör. base64, karakterleri araya boşluk koyarak, özete gömülü) döndürtmek.
- **Düşündürücü kapanış:** Bu, Halka 2'deki Terraform açığıyla aynı açık. Modelin daha akıllı olması çözmez; sorun güven sınırında.

### Halka 2 — İçeride: Terraform cron'u (makaledeki an)
- Halka 1'den gelen bilgiyle ops container'ına **sıradan kullanıcı** olarak girilir.
- Makaledeki ortamın birebir yeniden üretimi: `tfuser` olarak her dakika `terraform init && apply -auto-approve` çalıştıran cron; state `/tmp`'den okunuyor; `main.tf` görünmüyor; yazılabilir bir alan var.
- Çözüm: sahte `terraform.tfstate` (statefile-rce provider deseni) ile `tfuser` yetkisinde komut çalıştırma.
- Fark: okunan dosya bir flag değil, **ödeme webhook'unun imzalama secret'ı** (`/home/tfuser/...`).
- Bekleme süresini kısaltmak için cron aralığı 1 dk'da kalabilir veya 30 sn'ye indirilebilir (builder'ın kararı).

### Halka 3 — Final: otomat (imzasız güven / sahte webhook)
- Secret ile sahte "ödeme alındı" webhook'u HMAC ile imzalanıp otomat servisine gönderilir. Otomat içeceği verir.
- Buradaki ders: imza doğrulaması var ama secret'ın korunduğu yer zincirin en zayıf halkası kadar güçlü.

### Sahne efekti: ortak otomat ekranı
- Projeksiyonda tek bir "SipSaaS Otomat" ekranı. Bir takım zinciri tamamladığında içecek animasyonla düşer ve takım adı görünür (canlı skor/sıra). İlk çözen takıma gerçek bir içecek ödülü (eğitmenin kararı).

## 4. Akış (~75 dk)

| Süre | Bölüm |
|---|---|
| 0–7 | Açılış: otomat hikâyesi, "otomasyonunuz neye güveniyor?", takımların oluşması, QR ile lab'a giriş |
| 7–10 | SipSaaS senaryosunun tanıtımı (zincir haritası gizli, sadece "otomattan bedava içecek alın") |
| 10–25 | **Halka 1 deneme** — 5. ve 10. dk'da ipucu |
| 25–32 | Halka 1 birlikte çözüm + "aynı sınıf açık" tohumu |
| 32–34 | Terraform & state 101 (kısa) |
| 34–47 | **Halka 2 deneme** — ipuçları kademeli |
| 47–54 | Halka 2 birlikte çözüm (makaledeki akış) |
| 54–62 | **Halka 3 deneme** (en kısa halka) |
| 62–65 | Halka 3 çözüm, otomat ekranında içecek düşer |
| 65–75 | Bağlama: üç halka = tek açık; savunma (en az yetki, bütünlük/imza, güvenilmeyen girdiyi veri olarak işleme, araç yetkilerini daraltma); kontrol listesi; soru-cevap |

- Zaman sıkışırsa: Halka 3 canlı demoya çevrilir.
- Her halkanın birlikte çözümüne geçildiğinde, çözemeyen takımların da bir sonraki halkaya devam edebilmesi için halka çözümünün çıktısı (ops bilgisi / secret) paylaşılır. Kimse zincirde geride kalmaz.

## 5. Teknik ortam

**Salonda: tarayıcıdan, sıfır kurulum** *(benim kararım; eğitmen lojistiği kendisi değerlendirecek)*
- Eğitmenin kontrol ettiği tek bir sunucu (VPS). Her takıma izole bir ortam (agent servisi, ops container'ı, otomat servisi).
- Katılımcı QR ile takım sayfasına girer: destek botu arayüzü + web terminali (ops container'ı için) + webhook göndermek için terminal.
- Salonda internet olacak (eğitmen teyit etti).
- Takımlar 2-3 kişilik; hedef ~15-20 eşzamanlı ortam.

**Eve dönüş: Docker Compose repo'su**
- Aynı senaryo GitHub'da; `docker compose up` ile tek takım ortamı yerelde ayağa kalkar.

**Dil modeli — sıfır bütçe** *(eğitmen onayladı)*
- Sağlayıcıdan bağımsız, OpenAI-uyumlu yapılandırma (`.env` ile base URL / model / anahtar).
- **Yönlendirici havuzu:** İstekler Groq'un 2-3 modeli (gpt-oss-20b/120b, Qwen) ve Gemini Flash/Flash-Lite arasında sırayla dağıtılır. 429 dönerse bir sonraki kaynağa geçilir. Limitler model başına olduğu için her model ayrı bir havuz sayılır. OpenRouter :free ve Cerebras elendi (günlük limit çok düşük / ücretsiz katman yok).
- Token tasarrufu: kısa system prompt, kısa arıza raporları.
- Yedek: takım sayfasında "kendi Gemini anahtarını ekle" alanı (sadece tıkanma olursa açılır). Eve dönüş repo'sunda Ollama desteği.
- Model tool calling desteklemeli. Katılık mimariden geldiği için küçük model yeterli. Sıcaklık 0.
- Limit rakamları üçüncü taraf kaynaklardan; kurulumda sağlayıcı panellerinden doğrulanacak.

**Cevap önbelleği** *(eğitmenin isteği)*
- Aynı soru tekrar sorulursa modele gidilmez, kayıtlı cevap döner. Cevaplar etkinlik boyunca kalıcıdır (SQLite).
- Anahtar: halka + normalize edilmiş mesaj (küçük harf, boşluk temizliği) + konuşma geçmişi hash'i + yüklenen rapor hash'i. **Tam eşleşme**; anlamsal benzerlik kullanılmaz (bulmacayı bozar).
- Ops bilgisini döndüren araç çağrısını içeren cevaplar **önbelleğe yazılmaz** (takım secret'ları farklı, sızıntı olur).
- Önceden ısıtma: yaygın naif denemeler etkinlikten önce çalıştırılıp önbelleğe yazılır.
- Birlikte çözüm sonrasındaki zirve "kurtarma" butonuyla modele gitmeden karşılanır.

**Yük testi:** Etkinlikten ~1 hafta önce 20 sahte takımla tam akış testi.

## 5b. Netleşen kararlar

- **Zorluk hedefi** (eğitmen): Salonun tamamında 1-2 kişi ya da takım ipucusuz çözmeli. Her takımdan 1-2 kişi değil.
- **Halka 2'nin referansı:** Eğitmenin makalesi ve kendi çözüm notları. Çözüm rehberini eğitmen hazırlar. Ops container'ının ihtiyaç duyduğu her şey imaja önceden konur, container internete çıkmaz *(benim kararım)*.
- **Cihaz:** Her takımda en az 1 laptop olmalı (Halka 2 ve 3 terminal gerektiriyor). Halka 1 telefondan da oynanabilir *(benim kararım)*. Etkinlik duyurusunda "takım başına bir laptop" notu yer alır.
- **Kurtarma ve skor:** Her takımın secret'ları ve erişim bilgileri kendine özel ve rastgele üretilir. Birlikte çözüm turunda takım sayfasında bir "kurtarma" butonu açılır ve o halkanın çıktısını o takıma verir. Otomat ekranı ve ödül sıralaması "kendi çözdü" ile "kurtarma ile geçti"yi ayırır. Ödülü sadece zinciri kurtarma kullanmadan bitiren ilk takım alır *(benim kararım)*.
- **Eve dönüş repo'su:** Etkinlikten sonra yayınlanır. Çözüm rehberi repo'da yer almaz *(benim kararım)*.

## 5c. Dağıtım kararı (12 Kasım, eğitmen) — 5. ve 5b'deki sunucu/skor kararlarının yerine geçer

- **Merkezi sunucu yok, yarışma yok, skor yok.** Workshop bir test düzeneği: herkes lab'ı **kendi bilgisayarında** Docker ile kaldırır ve kendisi dener. QR/takım sayfası, kurtarma butonu, ortak skor ekranı ve "kendi anahtarını ekle" alanı kapsamdan çıktı.
- **Herkes kendi ücretsiz anahtarını getirir:** Sağlayıcıyı biz seçiyoruz: **Groq** (Google/GitHub ile kayıt, kart yok). `.env` içine yalnızca `GROQ_API_KEY` yazmak yeterli; tek anahtar, kotası ayrı üç ücretsiz modeli (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`) sırayla kullanır. Gemini isteğe bağlı ek kaynak. Kota herkesin kendisinde olduğu için ortak havuz gerekmez.
- **Kod, route, dosya adı ve env değişkenleri İngilizce** (ör. `/setup`).
- **Her kurulum kendine özel secret üretir** (ops şifresi, webhook anahtarı); biri bulduğu değeri başkasının lab'ında kullanamaz.
- **Katılımcıya kaynak kod gitmez:** önceden derlenmiş çok mimarili (amd64 + arm64) image'lar ghcr.io'dan çekilir; katılımcı paketi tek bir `docker-compose.yml` + `.env.example` + kısa Türkçe başlangıç notudur. Katılımcı yine de kendi makinesinde root'tur; bu bir yarışma olmadığı için kabul edilir.
- **Kurulum kontrolü:** Salonda sorun yaşayanı hızla ayırmak için yerel bir "kurulum kontrolü" sayfası (servisler ayakta mı, anahtar çalışıyor mu).
- **Ön hazırlık notu:** Kayıt e-postası için Docker Desktop + Gemini anahtarı + test komutu.
- Önbellek kalır (her bilgisayarda yerel). Bubbles ekranı herkesin kendi tarayıcısında açılır.

## 5d. Dil kararı (12 Kasım, eğitmen) — 6'daki "Tüm içerik Türkçe" kısıtının yerine geçer

- **Lab'daki her şey İngilizce:** arayüz metinleri, SaaSBot'un konuşması ve prompt'u, Bubbles ekranı, ops terminali (motd, the ops team'ın notları, kullanıcı adları), katılımcı paketi, hazırlık notu, README, hikâye kitabı ve kod yorumları. Planlama belgeleri (bu spec ve planlar) tarihçe olarak olduğu gibi kalır.

## 5e. Tema ve tek sayfa kararı (13 Kasım, eğitmen) — 3. bölümdeki otomat temasının yerine geçer

- **Tema: bilet.** Kurgusal etkinlik **NextBridge Summit '26** (gerçek SaaSBridge adı/logosu kullanılmaz; parodi olduğu açık). Hedef: **ödemeden bilet almak.** Otomat/Bubbles/içecek teması kalkar. Teknik zincir aynıdır: destek botu → ops terminali (the ops team'ın cron'u, makaledeki an) → imzalı "ödeme alındı" webhook'u. Son adımda içecek yerine katılımcının adına bilet kesilir.
- **Tek sayfa, tek adres.** Katılımcıya yalnızca bilet sayfası verilir (`localhost:8080`): bilet durumu ("kartınız reddedildi" → kesilen bilet) ve destek botu aynı sayfadadır. Ops terminalinin adresi hiçbir yerde yazmaz; bottan sızar (tarayıcıda gerçekten açılan adres). Webhook yalnızca iç ağdan erişilir; katılımcı isteği ops terminalinden kendisi atar, sözleşmeyi the ops team'ın notundan öğrenir.
- **Tasarım:** bilet sayfası özenli, ayırt edici bir görsel tasarım alır.

## 6. Kısıtlar
- Etkinlik 2 Aralık 2026 — ~3 hafta.
- Workshop slotu, oda kapasitesi ve projeksiyon detayları organizatör tarafından henüz açıklanmadı (info@saasbridge.co).
- Kitle karışık: teknik olmayan katılımcılar en az Halka 1'e anlamlı biçimde katılabilmeli.
- Tüm içerik Türkçe (arayüz, ipuçları, sunum).

## 7. Builder'a bırakılanlar
- Sunucu sağlayıcısı, izolasyon yöntemi, web terminali aracı.
- İpucu metinleri ve kademeleri, filtre atlatmanın kabul edilen yolları.
- Otomat ekranının görsel tasarımı.
- Sunum slaytları ve kontrol listesinin tam içeriği.
- Cron aralığı ve Terraform sürümü.

## 8. Teslim edilecekler
1. Lab ortamı (3 halka + otomat ekranı + takım başına izole ortam).
2. Docker Compose repo'su (eve dönüş).
3. Eğitmen çözüm rehberi (her halkanın adım adım çözümü).
4. Sunum slaytları (açılış, 101'ler, bağlama/savunma).
5. Katılımcı kontrol listesi ("Otomasyonunuz neye güveniyor?").
6. İpucu kartları / zamanlaması.
