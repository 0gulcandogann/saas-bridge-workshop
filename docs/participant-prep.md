# SipSaaS Workshop — Ön Hazırlık (etkinlikten önce evde yapın)

Merhaba! Etkinlikte zaman kaybetmemek için aşağıdaki adımları **önceden, evde** tamamlayın. Salonun Wi-Fi'ı herkes için ortak ve imajlar büyük; orada indirmek çok yavaş olur.

## 1. Docker Desktop'ı kurun

- **Windows:** Docker Desktop, **WSL 2** arka ucuyla kurulmalı (kurulumda "Use WSL 2" seçeneği işaretli gelir).
- **Mac:** Apple Silicon (M1/M2/M3...) makineler doğrudan desteklenir, ek bir şey gerekmez.
- **Linux:** Docker Engine + Compose eklentisi.
- Docker Compose v2 gerekir: `docker compose` (tireli `docker-compose` değil).

Docker Desktop açık ve çalışır durumda olmalı. Kurulumdan sonra bir terminalde `docker compose version` komutunun çalıştığını doğrulayın.

## 2. Ücretsiz Groq hesabı ve anahtarı

1. https://console.groq.com adresine gidin; Google veya GitHub ile giriş yapın (kredi kartı gerekmez).
2. https://console.groq.com/keys sayfasında **Create API Key** deyin ve anahtarı bir yere kopyalayın.
3. Anahtarı kimseyle paylaşmayın.

## 3. Paketi indirin

Paket: <<PAKET_LINKI>>

Zip'i bir klasöre açın (`sipsaas-lab/`). İçinde üç dosya olmalı: `docker-compose.yml`, `.env.example`, `START.md`. Mac Finder `.env.example` gibi noktayla başlayan dosyaları gizler; yalnızca iki dosya görmeniz normaldir.

Windows'ta "Tümünü ayıkla" bir klasörün içine bir klasör daha açabilir; `docker-compose.yml` dosyasını doğrudan içeren klasörü bulun. Aşağıdaki tüm komutlar o klasörde çalıştırılmalıdır.

**O klasörde terminal açmak:** Windows 11'de klasörde boş bir yere sağ tıklayıp "Terminalde aç"; Mac'te Finder'da klasöre sağ tıklayıp Hizmetler → "Klasörde Yeni Terminal" (görünmüyorsa Sistem Ayarları → Klavye → Klavye Kısayolları → Hizmetler'den açın).

## 4. İmajları önceden indirin

`sipsaas-lab/` klasöründe bir terminal açıp çalıştırın:

```
docker compose pull
```

Bu birkaç dakika sürebilir ve oldukça fazla veri indirir; evdeki bağlantınızla yapın.

## 5. Bir kez çalıştırıp deneyin

1. `.env` dosyasını terminalden oluşturup açın (Explorer/Finder ile kopyalamak sık hata verir: Notepad `.env.txt` kaydeder, Explorer `.env - Kopya.example` yapar):
   - Mac/Linux: `cp .env.example .env` ardından `open -e .env` (Linux'ta herhangi bir editör)
   - Windows (PowerShell): `copy .env.example .env` ardından `notepad .env`

   `GROQ_API_KEY=` satırının sonuna anahtarınızı yazıp kaydedin.
2. `docker compose up -d`
3. Tarayıcıda http://localhost:8080/setup adresini açın. Her şey yeşilse hazırsınız.
4. İsterseniz `docker compose down -v` ile temizleyin.

### Sık karşılaşılan sorunlar

- `/setup` sayfası "anahtar yok" veya "anahtar kabul edilmedi" diyorsa: `.env` dosyasının adı gerçekten `.env` mi (`.env.txt` değil), `docker-compose.yml` ile aynı klasörde mi, anahtarın başında/sonunda boşluk veya tırnak yok mu kontrol edin. Düzelttikten sonra `docker compose up -d` komutunu tekrar çalıştırın.
- `port is already allocated` hatası: `.env` içindeki `SAASBOT_PORT`, `OPS_PORT`, `BUBBLES_PORT` satırlarının başındaki `#` işaretini kaldırıp boş bir port numarası yazın (örn. `SAASBOT_PORT=8081`), sonra `docker compose up -d`. Adresler `/setup` sayfasında yeni portlarla görünür.
- `no configuration file provided` hatası: yanlış klasördesiniz; `docker-compose.yml` dosyasının olduğu klasörde terminal açın.
- `Cannot connect to the Docker daemon`: Docker Desktop'ı açın ve tamamen başlamasını bekleyin.

Takıldığınız bir yer olursa etkinlikten önce bize yazın. Görüşmek üzere!
