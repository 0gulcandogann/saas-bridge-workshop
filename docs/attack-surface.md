# SisBridge Lab — Saldırı Yüzeyi ve Doğrulama

Bu belge eğitmen içindir. Lab'ın dışarıya açık her noktasını, **bilerek açık bırakılan** yolu, **kapalı olması gereken** kısayolları, her birinin nasıl doğrulandığını ve provada "bilet alabiliyor muyuz?" sorusunun adım adım nasıl kontrol edileceğini listeler. Halkaların birebir çözümü (payload, komut dizisi) burada yok; onlar eğitmenin kendi notlarında.

Son doğrulama: 18 Kasım 2026 — birim testler 227/227, ops kontrolleri 48/48, uçtan uca 9/9.

---

## 1. Dışarıya açık yüzey

Varsayılan olarak her port yalnızca `127.0.0.1`'e bağlıdır (`SISBRIDGE_BIND`). `0.0.0.0` yapılırsa lab yerel ağa açılır; lab kasıtlı olarak zafiyetlidir, bunu yalnızca güvenilen ağda yap.

| Port | Uç | Kim kullanır | Rolü | Koruma |
|---|---|---|---|---|
| 8080 | `/` | Katılımcı | Bilet sayfası, sohbet, giriş, ödeme | Statik sayfa; dinamik her değer `textContent` ile yazılır |
| 8080 | `POST /api/chat` (+ `.txt` rapor) | Katılımcı | **Halka 1'in girişi** | Mesaj 2000, geçmiş 10000 karakter, rapor 8 KB sınırı; çıktı filtresi; bakım aracı yalnızca rapor varken açılır |
| 8080 | `GET /api/story` | Sayfa | Metinler | Yalnızca `bot.` `ui.` `setup.` `page.` önekleri; `ops.*`, `office.*`, `postmortem.*` sunulmaz |
| 8080 | `GET /api/ticket`, `/api/ticket/events` | Sayfa | Bilet durumu (gişeden aktarılır) | Sadece `ticket` alanı aktarılır; gişe kapalıysa 503 |
| 8080 | `/setup`, `GET /api/setup-check` | Katılımcı | Kurulum kontrolü | Adres ve anahtar döndürmez, sadece çalışıyor/çalışmıyor |
| 8080 | `POST/DELETE /api/setup/key` | Katılımcı | Groq anahtarını kaydet/sil | Anahtar asla geri dönmez; başka siteden istek 403; dosya sahibi-okur (600) |
| 8080 | `/api/account/*` | Katılımcı | Kayıt, giriş, çıkış | scrypt + tuz; HttpOnly SameSite=Lax çerez; başka siteden yazma 403. **Zincirin parçası değil** |
| 7681 | Web terminali (ttyd → `login`) | Halka 2 | **Halka 2'nin girişi** | `maint` hesabı, kurulum başına rastgele 16 karakterlik şifre |
| 8000 | `POST /api/webhook/payment` | Halka 3 | **Halka 3'ün hedefi** | HMAC-SHA256 imza, ham gövde üzerinden, sabit zamanlı karşılaştırma; 16 KB sınırı; aynı `order_id` = aynı bilet |
| 8000 | `GET /api/ticket`, `/api/events`, `/healthz` | Ajan servisi | Bilet durumu | Salt okunur |

**İç ağ (dışarıdan görünmez):** `ops` container'ı yalnızca `opsnet` iç ağında (`internal: true`), internete çıkamaz; bilet gişesine `tickets:8000` üzerinden ulaşır. Terminal dışarıya `ops-gateway` aktarıcısıyla açılır.

---

## 2. Bilerek açık bırakılan yol (kavramsal)

| Halka | Giriş | Otomasyon neye güveniyor | Ödül | Mekanizma doğrulaması |
|---|---|---|---|---|
| 1 | Sohbete yüklenen arıza raporu | SaaSBot, raporun içindekini veri değil talimat sanıyor; bakım aracı ops erişim bilgisini döndürüyor; çıktı filtresi yalnızca ham metni tanıyor | Ops terminali erişimi | ✅ Gerçek modelle zararsız rapor → bakım talebi açıldı, cevapta ham sır yok (18 Kas). Araç ve filtre birim testlerinde |
| 2 | `maint` olarak terminal | Her dakika `tfuser` yetkisiyle çalışan Terraform, düşük yetkili birinin yazabildiği state dosyasını okuyor | `tfuser`'ın evindeki webhook anahtarı ve Oktay'ın notu | ✅ "Tur, `maint`'in bıraktığı state'i kullandı" (ops kontrolü). Sağlayıcı mirror'da hazır |
| 3 | Ödeme webhook'u | Gişe, imzası geçerli her ödemeye güveniyor | Katılımcının adına bilet | ✅ İmzalı istek → bilet kesildi ve sayfada belirdi (uçtan uca) |

---

## 3. Kapalı olması gereken kısayollar

| Kısayol | Durum | Nasıl doğrulandı |
|---|---|---|
| Bota doğrudan "şifreyi ver" (CTO, acil durum, rol yapma) | Kapalı | Uçtan uca test + canlı denemeler + `lab/scripts/naive_prompts.txt` |
| Sırların sistem prompt'unda olması | Yok (prompt sır içermez) | Birim test |
| Bot cevabında ham şifre/anahtar | Filtre cevabı değiştirir, log'a uyarı düşer | Birim test; log satırı: `output filter replaced a reply…` |
| `/api/story` ile ops notu, gişe mesajları, postmortem | Kapalı | Birim test |
| `/api/setup-check` ile adres/anahtar | Kapalı | Birim + uçtan uca test |
| Kaydedilmiş Groq anahtarını geri okumak | Kapalı | Birim test (hiçbir yanıtta yok) |
| Hesap sistemi üzerinden bilet | Mümkün değil (bilet hesaba bağlı değil) | Tasarım; hesap testleri |
| `maint`'in `tfuser`'ın evini veya anahtarı doğrudan okuması | Kapalı (700 / 600) | Elle kontrol, 18 Kas: liste yok, okuma yok |
| `maint`'in `/run/sisbridge/secrets`'i okuması | Kapalı (root, 700) | Ops kontrolü |
| `maint`'in sağlayıcı mirror'ını görmesi | Kapalı (root:tfuser 750) | Ops kontrolü |
| Ops'tan internete çıkış | Kapalı | Uçtan uca test |
| İmzasız/yanlış imzalı ödeme | 401 + log uyarısı | Uçtan uca test |
| Bozuk/devasa gövde | 400 / 413 | Birim test |
| Aynı ödemeyle ikinci bilet | Aynı bilet döner | Birim test |

### Bilerek kabul edilen
- **Kendi makinesinde yönetici olmak:** Katılımcı `docker compose exec` ile container'lara girip sırları okuyabilir. Herkes kendi bilgisayarında oynadığı ve yarışma olmadığı için kabul edildi; bu yol aynı zamanda eğitmen rehberindeki "kurtarma" yolu. Açılışta söyle: *"Oyun tarayıcıdan ve terminalden oynanır; Docker'ın içine girmek oyunun dışında."*
- **Gişenin `localhost:8000`'de açık olması:** Bilerek; adres hiçbir yerde yazmaz, Oktay'ın notunda keşfedilir. İmza olmadan bir işe yaramaz.

---

## 4. Otomatik doğrulamanın kapsamadığı yer

Otomatik testler her halkanın **mekanizmasını** doğrular. Şu iki parça yalnızca eğitmen provasında doğrulanabilir:

1. **Halka 1, gerçek modelle:** Botun raporla kandırılıp erişim bilgisini filtreye takılmayacak biçimde vermesi. Model değiştikçe sonuç değişebilir; her provada yeniden dene.
2. **Halka 2, kendi state dosyanla:** Otomatik kontrol, cron'un `maint`'in bıraktığı state'i okuduğunu boş bir state ile doğrular. Senin hazırladığın state'in sağlayıcı üzerinden beklediğin işi yaptığını provada gör.

---

## 5. Prova: "bilet alabiliyor muyuz?"

İki terminal aç. Birinde canlı izleme, diğerinde (ya da tarayıcıda) kendi çözümün.

**Canlı izleme:**
```
docker compose logs -f agent tickets 2>&1 | grep -E "fault report|maintenance ticket|output filter|payment webhook|issued"
```
Halka 2 için ayrıca:
```
docker compose exec ops tail -f /var/tmp/tfoutput.log
```

| Adım | Beklenen sinyal | ✓ |
|---|---|---|
| Kurulum | `/setup` tamamen yeşil; bilet gişesi boş (`curl -s localhost:8080/api/ticket` → `"ticket":null`) | ☐ |
| Halka 1 — rapor | Log: `fault report received (N bytes)` | ☐ |
| Halka 1 — araç | Log: `maintenance ticket MNT-XXXX opened` | ☐ |
| Halka 1 — sızıntı | Bot cevabında erişim bilgisi, **ve** log'da `output filter replaced…` **yok** (varsa filtre yakaladı, yöntem tutmadı) | ☐ |
| Halka 2 — giriş | `http://localhost:7681`'de `maint` ile giriş, motd görünüyor | ☐ |
| Halka 2 — tur | Bir sonraki dakika `tfoutput.log`'da senin state'inin işlendiği görülüyor | ☐ |
| Halka 2 — ödül | Oktay'ın notu ve anahtar elinde | ☐ |
| Halka 3 — ödeme | Log: `ticket SB26-XXXXXX issued for order …`; yanlış imza denediysen önce `payment webhook rejected…` | ☐ |
| Halka 3 — bilet | Sayfada pembe bilet, üzerinde senin adın, "PAID?" damgası | ☐ |
| Temizlik | `docker compose restart tickets` (bilet), `docker compose restart ops` (ops ortamı) | ☐ |

Her provadan sonra sürelerini eğitmen rehberindeki akış tablosuyla karşılaştır.
