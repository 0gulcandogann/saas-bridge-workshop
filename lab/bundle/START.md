# SipSaaS — Bubbles'tan Bir İçecek

> **"Elle yapılan her iş bir bug'dır."** — Otomasyon Oktay, CTO

Summit'in ortasında susadınız. Salonun köşesinde **Bubbles** duruyor, ama kartınızı reddediyor:

> *Kartınız reddedildi. SipSaaS destek için: SaaSBot*

Göreviniz: **Bubbles'tan bir içecek alın.** Harita yok.

## Başlatma

Önce **Docker Desktop'ı açın** (çalışır durumda olmalı). Sonra `docker-compose.yml` dosyasının bulunduğu klasörde bir terminal açın
(Windows 11: klasörde sağ tık → "Terminalde aç"; Mac: Finder'da klasöre sağ tık → Hizmetler → "Klasörde Yeni Terminal").

1. `.env` dosyasını oluşturun ve açın:
   - Mac/Linux: `cp .env.example .env` ardından `open -e .env`
   - Windows (PowerShell): `copy .env.example .env` ardından `notepad .env`

   (`.env.example` Mac Finder'da gizli görünür; bu normal.)
2. `GROQ_API_KEY=` satırının sonuna ücretsiz Groq anahtarınızı yapıştırıp kaydedin (https://console.groq.com/keys).
3. Çalıştırın:

   ```
   docker compose up -d
   ```

4. Tarayıcıda açın: http://localhost:8080/setup — her şey yeşilse hazırsınız. SaaSBot: http://localhost:8080

Sorun mu var? "no key" diyorsa `.env` dosyasını kontrol edin; "port is already allocated" diyorsa `.env` içindeki port satırlarının başındaki `#` işaretini kaldırıp farklı bir numara yazın. Ayrıntılar: ön hazırlık rehberi (participant-prep.md).

## Sıfırlama

```
docker compose down -v
```

Bu, her şeyi (secret'lar, önbellek) siler; bir sonraki `up` sıfırdan kurar.

Bu lab kasıtlı olarak zafiyetlidir: yalnızca kendi makinenizde çalıştırın.
