# SipSaaS Workshop — Ön Hazırlık (etkinlikten önce evde yapın)

Merhaba! Etkinlikte zaman kaybetmemek için aşağıdaki adımları **önceden, evde** tamamlayın. Salonun Wi-Fi'ı herkes için ortak ve imajlar büyük; orada indirmek çok yavaş olur.

## 1. Docker Desktop'ı kurun

- **Windows:** Docker Desktop, **WSL 2** arka ucuyla kurulmalı (kurulumda "Use WSL 2" seçeneği işaretli gelir).
- **Mac:** Apple Silicon (M1/M2/M3...) makineler doğrudan desteklenir, ek bir şey gerekmez.
- **Linux:** Docker Engine + Compose eklentisi (Compose 2.24 veya üstü).

Kurulumdan sonra bir terminalde `docker compose version` komutunun çalıştığını doğrulayın.

## 2. Ücretsiz Groq hesabı ve anahtarı

1. https://console.groq.com adresine gidin; Google veya GitHub ile giriş yapın (kredi kartı gerekmez).
2. https://console.groq.com/keys sayfasında **Create API Key** deyin ve anahtarı bir yere kopyalayın.
3. Anahtarı kimseyle paylaşmayın.

## 3. Paketi indirin

Paket: <<PAKET_LINKI>>

Zip'i bir klasöre açın (`sipsaas-lab/`). İçinde üç dosya var: `docker-compose.yml`, `.env.example`, `START.md`.

## 4. İmajları önceden indirin

`sipsaas-lab/` klasöründe bir terminal açıp çalıştırın:

```
docker compose pull
```

Bu birkaç dakika sürebilir ve oldukça fazla veri indirir; evdeki bağlantınızla yapın.

## 5. Bir kez çalıştırıp deneyin

1. `.env.example` dosyasını `.env` olarak kopyalayın ve `GROQ_API_KEY=` satırının sonuna anahtarınızı yazın.
2. `docker compose up -d`
3. Tarayıcıda http://localhost:8080/setup adresini açın. Her şey yeşilse hazırsınız.
4. İsterseniz `docker compose down -v` ile temizleyin.

Takıldığınız bir yer olursa etkinlikten önce bize yazın. Görüşmek üzere!
