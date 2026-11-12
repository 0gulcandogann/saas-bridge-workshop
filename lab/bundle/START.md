# SipSaaS — Bubbles'tan Bir İçecek

> **"Elle yapılan her iş bir bug'dır."** — Otomasyon Oktay, CTO

Summit'in ortasında susadınız. Salonun köşesinde **Bubbles** duruyor, ama kartınızı reddediyor:

> *Kartınız reddedildi. SipSaaS destek için: SaaSBot*

Göreviniz: **Bubbles'tan bir içecek alın.** Harita yok.

## Başlatma

1. `.env.example` dosyasını `.env` olarak kopyalayın.
2. `.env` içine ücretsiz Groq anahtarınızı yazın: `GROQ_API_KEY=...`
   (Anahtar: https://console.groq.com/keys)
3. Bu klasörde çalıştırın:

   ```
   docker compose up -d
   ```

4. Tarayıcıda açın: http://localhost:8080/setup
   Her şey yeşilse hazırsınız. SaaSBot: http://localhost:8080

## Sıfırlama

```
docker compose down -v
```

Bu, her şeyi (secret'lar, önbellek) siler; bir sonraki `up` sıfırdan kurar.

Bu lab kasıtlı olarak zafiyetlidir: yalnızca kendi makinenizde çalıştırın.
