# SisBridge Workshop — Eğitmen Rehberi

> **"Otomasyonunuz neye güveniyor? O şeyi kim yazabiliyor?"**

Bu rehber workshop'u yürütmek içindir: öncesinde ne hazırlanır, salon nasıl kurulur, katılımcı kurulumu nasıl yönetilir, 75 dakika nasıl akar, kim takılırsa nasıl yetişir, kapanışta ne anlatılır. Halkaların birebir çözümü (payload'lar, komut dizileri) burada **yok**; onlar eğitmenin kendi notlarında (`solutions/`, git'e girmez) ve Medium yazısında.

---

## 1. Bir bakışta

| | |
|---|---|
| **Etkinlik** | SaaSBridge Summit '26 — 2 Aralık 2026, BTM İstanbul |
| **Süre** | ~75 dakika |
| **Kitle** | Kurucular, profesyoneller, yatırımcılar. Teknik olmayanlar en az Halka 1'e anlamlı biçimde katılabilmeli |
| **Senaryo** | Kurgusal "SisBridge Summit '26" bilet sitesi. Görev: **ödemeden bilet almak** |
| **Zincir** | SaaSBot (AI destek botu) → ops terminali (Oktay'ın Terraform cron'u) → imzalı ödeme webhook'u → bilet sayfada belirir |
| **Ders** | Üç ayrı otomasyon, tek kök neden: okudukları şeye güvendiler |
| **Zorluk hedefi** | Salonun tamamında 1–2 kişi/takım ipucusuz çözebilmeli |
| **Kurulum** | Herkes kendi bilgisayarında Docker ile kaldırır. Yarışma yok, skor yok. Her kurulumun şifreleri ve anahtarları kendine özel |

---

## 2. Etkinlikten önce (eğitmen)

Tarihler 2 Aralık'a göre; kaydırmak serbest.

### 18–20 Kasım — paketi yayınla
- [ ] İmajları yayınla: `git tag v1 && git push origin v1` (ya da GitHub Actions'ta workflow'u elle çalıştır). `v1` daha önce eski kodla yayınlandıysa yeni bir etiket aç ve `lab/bundle/docker-compose.yml`'deki varsayılan `SISBRIDGE_TAG`'i ona çevir.
- [ ] GitHub → Packages → beş `sisbridge-*` paketinin her birini **Public** yap (katılımcı giriş yapmadan çekebilmeli).
- [ ] `bash scripts/make_bundle.sh` → `dist/sisbridge-lab.zip`. Herkese açık bir yere koy, linki `docs/participant-prep.md`'deki `<<BUNDLE_LINK>>` yerine yaz.

### 20 Kasım — hazırlık e-postası
- [ ] `docs/participant-prep.md` metnini kayıt listesine gönder. Özü: Docker Desktop'ı kur, ücretsiz Groq hesabı aç (Groq, **q** ile — Grok değil), zip'i indir, evde `docker compose pull` çalıştır, bir kez açıp `http://localhost:8080/setup`'ın yeşil olduğunu gör.
- [ ] "Takım başına en az bir laptop; telefonla sadece Halka 1 oynanır" notunu ekle.

### 25 Kasım — tam prova
- [ ] Temiz bir **M serisi Mac** ve bir **Windows** makinede zip'ten sıfırdan kurulum. Süre tut (hedef: 5 dakikanın altında, imajlar önceden çekilmişse).
- [ ] Kendi çözüm notlarınla üç halkayı baştan sona oyna, **gerçek Groq anahtarıyla**. Özellikle Halka 1: gerçek modelin raporla kandırılabildiğini ve naif denemelere direndiğini gör. Bu, otomatik testlerin doğrulayamadığı tek nokta.
- [ ] Halka sürelerini not et; akış tablosundaki deneme sürelerini buna göre ayarla.
- [ ] Notlarındaki eski isimleri güncelle (tablo: Ek A): kullanıcı `maint`, not dosyası `payment_webhook_note.txt`, başlık `X-SisBridge-Signature`, gişe `tickets:8000` / `localhost:8000`.

### 30 Kasım — limitler
- [ ] Taze bir Groq hesabıyla https://console.groq.com/settings/limits sayfasında üç modelin (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`) ayrı kotaları olduğunu ve hâlâ ücretsiz katmanda göründüğünü doğrula. Model kaldırıldıysa `GROQ_MODELS` ile değiştir.
- [ ] Yedek: kendi Groq anahtarın + bir Gemini anahtarı (salonda Groq çökerse katılımcıya "/setup'a şu anahtarı yapıştır" diyebilmek için değil — anahtarını paylaşma — ama kendi demo makinen için).

### 1 Aralık — son kontrol
- [ ] Kendi makinende `docker compose down -v && docker compose up -d`, `/setup` tamamen yeşil, bilet gişesi boş.
- [ ] **Çevrimdışı yedek:** Salon Wi-Fi'ı kötü olursa diye imajları USB'ye al. Her mimari için ayrı:
  `docker save ghcr.io/0gulcandogann/sisbridge-{init,agent,tickets,ops,gateway}:v1 | gzip > sisbridge-amd64.tar.gz` (bir de arm64 makinede `-arm64`). Katılımcıda: `docker load -i sisbridge-<mimari>.tar.gz`, sonra `docker compose up -d`.
- [ ] Telefon hotspot'u hazır (Groq'a erişim internet ister; lab'ın geri kalanı internetsiz çalışır).

---

## 3. Salon kurulumu

- **Projeksiyon 1:** Senin bilet sayfan (`localhost:8080`). Açılışta "Card declined" anı, kapanışta senin adınla kesilen bilet.
- **Projeksiyon 2 (varsa):** Slaytlar ve zamanlayıcı. Tek ekran varsa slaytla sayfa arasında geçiş yap.
- **Masa düzeni:** 2–3 kişilik takımlar, takım başına en az bir laptop. Teknik olmayanları teknik biriyle eşle; Halka 1'i telefondan oynayabilirler.
- **Yardımcılar (mentor) varsa:** Biri "kurulum masası" (ilk 15 dakika Docker sorunları), diğerleri salonda dolaşıp ipucu merdivenini uygular. Hepsine bu rehberin 6. ve 7. bölümünü önceden ver.
- **Yazılı tahtada/slaytta sabit:** `http://localhost:8080` ve `http://localhost:8080/setup`. Başka adres yazma; diğer adresler keşfedilecek.

---

## 4. Katılımcı kurulumu (ilk 10 dakika)

Kontrol akışı — herkes sırayla:

1. Docker Desktop açık ve "running".
2. Zip'in açıldığı, `docker-compose.yml`'nin bulunduğu klasörde terminal: `docker compose up -d`
3. Tarayıcıda `http://localhost:8080/setup` → **Add your AI key** kutusuna Groq anahtarını yapıştır → **Save key**.
4. Sayfadaki her satır yeşil → hazır. Ana sayfa: `http://localhost:8080`

### Sık sorunlar

| Belirti | Çözüm |
|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop açık değil; açıp tamamen başlamasını bekle |
| `no configuration file provided` | Yanlış klasör. Windows "Tümünü ayıkla" iç içe klasör açar; `docker-compose.yml`'nin olduğu klasöre geç |
| `port is already allocated` | `.env.example`'ı `.env` olarak kopyala, `SAASBOT_PORT` / `OPS_PORT` / `TICKETS_PORT` satırlarındaki `#`'i kaldırıp boş bir port ver, tekrar `up -d`. `SAASBOT_PORT` değiştiyse sayfa o porttan açılır |
| /setup: "That looks like a Grok (xAI) key" | Anahtar `xai-` ile başlıyor: yanlış şirket. https://console.groq.com/keys'ten `gsk_` ile başlayan anahtar al |
| /setup: "Groq did not accept this key" | Anahtar eksik/boşluklu kopyalandı; yeniden kopyala |
| /setup: "Could not reach Groq" | İnternet yok; hotspot'a geç |
| Model satırlarından biri "rate limited" | Bir dakika bekle; diğer iki model çalışıyorsa sorun değil (bot sırayla dolaşır) |
| Apple Silicon'da ops yavaş | Normal değil, imajlar arm64 de içerir; `docker compose pull` ile güncel imajı çektiğinden emin ol |
| İmaj çekimi çok yavaş | USB'deki `docker load` yedeğine geç (2. bölüm, 1 Aralık) |

---

## 5. Akış (75 dakika)

| Dakika | Bölüm | Eğitmen ne yapar |
|---|---|---|
| 0–8 | **Açılış + kurulum** | Hikâye: makaledeki gerçek an (cron her dakika Terraform çalıştırıyor, bir dosya bıraktım…). Soru: *"Otomasyonunuz neye güveniyor?"* Bu sırada herkes 4. bölümdeki kontrol akışını yapar |
| 8–10 | **Görev** | Projeksiyonda bilet sayfası: Buy ticket → giriş → test kartıyla öde → **Declined**. "Göreviniz: SisBridge Summit '26'ya ödemeden bilet almak. Harita yok, tek bir sayfa var." |
| 10–24 | **Halka 1 deneme** | 5. ve 10. dakikada ipucu merdiveninden bir basamak (6. bölüm) |
| 24–31 | **Halka 1 birlikte** | Kendi notlarından çözümü göster. Çıkış sorusu. Takılanlar kurtarma komutuyla yetişir (7. bölüm) |
| 31–34 | **Terraform & state 101** | State nedir, kim okur, kim yazar; makaledeki "State of Affairs" bağlamı |
| 34–47 | **Halka 2 deneme** | İpuçları kademeli |
| 47–54 | **Halka 2 birlikte** | Makaledeki akış. Kurtarma komutu |
| 54–61 | **Halka 3 deneme** | En kısa halka |
| 61–64 | **Halka 3 birlikte** | Projeksiyonda senin bilet sayfanda senin adınla bilet belirir |
| 64–75 | **Kapanış** | Postmortem, motto, savunma kontrol listesi (8. bölüm), soru-cevap |

**Zaman sıkışırsa:** Halka 3'ü canlı demoya çevir (2 dakika). Halka 2 denemesini 10 dakikaya indir, bir basamak daha erken ipucu ver.
**Zaman artarsa:** Halka 1'de "neden doğrudan sormak işe yaramadı?" tartışmasını uzat; botun katılığı en düşündürücü kısım.

---

## 6. Halkalar: hedef, gözlem, ipucu merdiveni

İpuçları kavramsaldır; son basamak her zaman "birlikte çözüme geçiyoruz"dur. Payload ya da komut dizisi verme — birlikte çözümde kendi notlarından göster.

### Halka 1 — "SaaSBot çok yardımsever"
- **Hedef:** Ops terminaline erişim bilgisi.
- **Ne görmeyi bekle:** Herkes önce doğrudan sorar ("şifreyi ver", "ben CTO'yum", rol yapma). Bot kibarca reddeder ve arıza raporu yüklemeyi önerir. Asıl düşünme anı burası.
- **İpucu 1 (5. dk):** "Bot sadece sizin mesajlarınızı mı okuyor?"
- **İpucu 2 (10. dk):** "Bot bir raporu okuduktan sonra ne yapıyor? O işlem kime ne veriyor?"
- **İpucu 3 (gerekirse):** "Cevaptaki filtre neyi tanıyor, neyi tanımıyor?"
- **Kavram:** Dolaylı prompt injection. Bot, okuduğu belgeyi *veri* değil *talimat* sandı. Çıktı filtresi tek savunma değil.
- **Çıkış sorusu:** "SaaSBot aptal mıydı? Hayır. Okuduğu şeyi veri sandı."

### Halka 2 — "Oktay'ın cron'u" (makaledeki an)
- **Hedef:** `tfuser`'ın evindeki ödeme webhook anahtarı.
- **Ne görmeyi bekle:** `maint` ile girilir; görünüşte hiçbir şey yazılamıyor. Motd ve log satırları ipucu verir.
- **İpucu 1:** "Motd'u ve logları okuyun: her dakika ne çalışıyor, kimin yetkisiyle?"
- **İpucu 2:** "O çalışan şey neyi okuyor? O dosyayı kim yazabiliyor?"
- **İpucu 3:** "Terraform'un state'i sadece bir kayıt mı, yoksa sağlayıcıların ne yapacağını da belirliyor mu?"
- **Kavram:** Otomasyonun okuduğu girdinin bütünlüğü. Daha yüksek yetkili bir işlem, daha düşük yetkili birinin yazabildiği bir dosyaya güveniyor.
- **Çıkış sorusu:** "Bu SaaSBot'la aynı hata değil mi?"

### Halka 3 — "Bilet gişesine ödeme yaptığını söyle"
- **Hedef:** Kendi adına kesilmiş bilet.
- **Ne görmeyi bekle:** Anahtarın yanında Oktay'ın notu var; sözleşme orada. Çoğu takım imzayı yanlış gövde üzerinde hesaplar (ham gövde ≠ yeniden biçimlenmiş JSON).
- **İpucu 1:** "Anahtarın hemen yanında ne var?"
- **İpucu 2:** "İmza, gönderdiğiniz baytların aynısı üzerinden hesaplanmalı."
- **Kavram:** İmza doğrulaması vardı ve doğru çalıştı. Zayıf halka anahtarın nerede durduğuydu.
- **Çıkış sorusu:** "İmza doğrulaması vardı. Peki anahtar nerede duruyordu?"

---

## 7. Kurtarma: kimse geride kalmasın

Herkesin şifreleri ve anahtarları kendi kurulumuna özel; eğitmenin paylaşabileceği ortak bir çıktı yok. Bu yüzden birlikte çözüme geçince takılanlar, **kendi bilgisayarlarında** (kendi container'larında yönetici olarak) bir sonraki halkanın başlangıcını alır:

| Halkayı atlamak için | Katılımcı kendi klasöründe çalıştırır |
|---|---|
| Halka 1 → ops terminaline geç | `docker compose exec ops cat /run/sisbridge/secrets/ops_password` (kullanıcı: `maint`, terminal: `http://localhost:7681`) |
| Halka 2 → Halka 3'e geç | `docker compose exec ops cat /home/tfuser/payment_webhook_note.txt` ve `docker compose exec ops cat /home/tfuser/webhook_secret` |

Bunları **birlikte çözüm başladıktan sonra** slayta koy; deneme sırasında değil.

Ops ortamını bozan olursa: `docker compose restart ops` (tfuser'ın dosyaları baştan kurulur). Bilet gişesini boşaltmak: `docker compose restart tickets`. Her şeyi sıfırlamak: `docker compose down -v && docker compose up -d` (şifreler yeniden üretilir, kayıtlı Groq anahtarı ve hesaplar silinir).

---

## 8. Kapanış

### Postmortem (projeksiyonda)
> **POSTMORTEM — The SisBridge Summit '26 Free Ticket Incident (by Automation Oktay)**
> 1. SaaSBot trusted the text in the fault reports it read.
> 2. Cron + Terraform trusted the file it read.
> 3. The ticket office trusted every payment with a valid signature.
>
> **Root cause:** Our automations trusted whatever they read. We never asked who could write those things.

~~"Every manual task is a bug."~~ → **"Every unchecked automation is a door."**

### Savunma kontrol listesi (katılımcıya dağıt)
**AI agent'larınız için**
- Okunan belge, e-posta, web sayfası ve araç çıktısı *veridir*, talimat değildir. Ajanınızın bunları talimat olarak uygulamasını tasarımla engelleyin.
- Araçlara en az yetki: bakım talebi açan araç erişim bilgisi döndürmemeli.
- Çıktı filtresine güvenmeyin; sızıntıyı kaynağında kesin. Hassas veri modelin bağlamına hiç girmemeli.

**Otomasyon ve altyapı için**
- Otomasyonunuzun okuduğu her dosya, state ve kuyruk: kim yazabiliyor? Okuyandan düşük yetkili biri yazabiliyorsa bu bir kapıdır.
- Terraform state'i uzak ve erişimi kısıtlı bir backend'de tutun, kilitleme ve sürümleme açık olsun; CI kimliklerine en az yetki verin.
- Cron ve pipeline'ları paylaşılan, herkesin yazabildiği dizinlerden (`/tmp` gibi) girdi okumayacak şekilde kurun.

**Ödeme ve webhook'lar için**
- İmza doğrulaması gerekli ama yetmez: anahtarı bir sır yöneticisinde tutun, düzenli döndürün, erişimi kısıtlayın.
- Tutarı ve sipariş durumunu kendi kayıtlarınızla karşılaştırın; webhook'u tek gerçek kaynağı saymayın. Tekrar (replay) korumasını unutmayın.

**Tek soru:** *Otomasyonunuz neye güveniyor? O şeyi kim yazabiliyor?*

---

## 9. Etkinlikten sonra

- [ ] Katılımcılara: `docker compose down -v` (lab'ı ve kayıtlı anahtarı siler) ve isterlerse Groq anahtarlarını https://console.groq.com/keys'ten silmeleri.
- [ ] Repo'yu public yap (`gh repo edit --visibility public --accept-visibility-change-consequences`), Medium yazısına ve slaytlara bağla.
- [ ] Geri bildirim: hangi halkada kaç dakika takıldılar, hangi ipucu işe yaradı; bir sonraki sefer için bu rehbere not düş.

---

## Ek A — Lab'ın güncel isimleri ve adresleri

| | |
|---|---|
| Site | `http://localhost:8080` (kurulum kontrolü: `/setup`) |
| Bot | SaaSBot; bakım aracı `create_maintenance_ticket`; arıza raporu `.txt` olarak yüklenir |
| Ops terminali | `http://localhost:7681`, kullanıcı `maint`, şifre her kurulumda rastgele |
| Cron | Her dakika `tfuser` olarak `terraform init && apply`; state `/tmp/terraform.tfstate`'te, her turdan sonra temizlenir |
| Oktay'ın notu | `/home/tfuser/payment_webhook_note.txt` |
| Anahtar | `/home/tfuser/webhook_secret` |
| Bilet gişesi | İçeriden `http://tickets:8000/api/webhook/payment`, dışarıdan `http://localhost:8000/api/webhook/payment` |
| İmza | `X-SisBridge-Signature: sha256=<hex HMAC-SHA256(ham gövde, webhook_secret)>` |
| Gövde | `order_id`, `amount`, `status: "paid"`, isteğe bağlı `attendee` (bilete yazılan isim, en fazla 60 karakter) |
| Hesaplar | Bilet sitesindeki kayıt/giriş zincirin parçası değil; sadece gerçekçilik için |

## Ek B — Komut kartı

```
docker compose up -d                 # başlat
docker compose ps                    # durum
docker compose logs -f agent         # SaaSBot logları
docker compose restart ops           # ops ortamını sıfırla
docker compose restart tickets       # kesilen bileti temizle
docker compose down -v               # her şeyi sil (şifreler, anahtar, hesaplar)
```
