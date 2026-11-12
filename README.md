# SipSaaS — Bubbles'tan Bir İçecek

> **"Elle yapılan her iş bir bug'dır."** — Otomasyon Oktay, CTO

**SipSaaS**: "Ofisinize içecek otomatı, as-a-service." Yatırım turunu yeni kapatmış, 14 kişilik bir start-up. Şirkette insan eli değen hiçbir şey kalmamış: her şey otomatik. Müşteri desteğine bile **SaaSBot** bakıyor.

Summit'in ortasında susadınız. Salonun köşesinde **Bubbles** duruyor, ama kartınızı reddediyor:

> *Kartınız reddedildi. SipSaaS destek için: SaaSBot 💬*

Göreviniz basit: **Bubbles'tan bir içecek alın.** Harita yok.

> ⚠️ Bu lab, eğitim amacıyla **kasıtlı olarak zafiyetli** hayali bir ortamdır. Yalnızca kendi makinenizde, yerel ağda çalıştırın. İnternete açmayın.

---

## Gereksinimler

- Docker ve Docker Compose v2 (`docker compose version`)
- Boşta portlar: `8080`, `7681`, `8000`
- SaaSBot'un konuşabilmesi için en az bir LLM kaynağı:
  - ücretsiz bir **Groq** ve/veya **Google Gemini** API anahtarı, **ya da**
  - yerelde çalışan **Ollama** (internetsiz seçenek, aşağıda)

## Kurulum

1. Ortam dosyasını kopyalayın:

   ```sh
   cp lab/.env.example lab/.env
   ```

2. `lab/.env` içinde:
   - `TEAM_NAME`: takımınızın adı. Bubbles bunu ekranda bağırır.
   - `LLM_BACKENDS`: **tek satırlık** bir JSON listesi. Hazır gelen girdilerin `api_key` alanlarını doldurun. Anahtarı olmayan girdiyi silebilirsiniz. Birden fazla kaynak varsa SaaSBot aralarında sırayla dolaşır, biri meşgulse ötekine geçer.
     - Groq anahtarı (ücretsiz): <https://console.groq.com/keys>
     - Gemini anahtarı (ücretsiz): <https://aistudio.google.com/apikey>

   `lab/.env` git'e girmez. Anahtarlarınızı paylaşmayın.

3. Lab'ı ayağa kaldırın:

   ```sh
   docker compose -f lab/docker-compose.yml up --build
   ```

İlk build birkaç dakika sürebilir.

## Adresler

| Ne | Adres |
|---|---|
| 💬 SaaSBot (SipSaaS destek) | <http://localhost:8080> |
| 🖥️ Ops terminali | <http://localhost:7681> |
| 🥤 Bubbles ekranı (projeksiyon) | <http://localhost:8000/screen> |

Gerisini siz keşfedeceksiniz.

## İnternetsiz seçenek: Ollama

Ollama, OpenAI uyumlu bir uç sunar. SaaSBot ona konteynerin içinden `host.docker.internal` adresiyle ulaşır.

1. Ollama'yı kurun. Function calling (araç çağırma) destekleyen bir model çekin:

   ```sh
   ollama pull qwen2.5:7b
   ```

2. Linux'ta Ollama'nın Docker köprüsünden erişilebilir olması gerekir. Bunun için `OLLAMA_HOST=0.0.0.0` ile başlatın:

   ```sh
   OLLAMA_HOST=0.0.0.0 ollama serve
   ```

3. `lab/.env` içinde `LLM_BACKENDS` satırını şöyle yapın (tek satır):

   ```
   LLM_BACKENDS=[{"name":"ollama","base_url":"http://host.docker.internal:11434/v1","model":"qwen2.5:7b","api_key":"ollama"}]
   ```

Ollama'yı bulut kaynaklarıyla aynı listeye yedek olarak da ekleyebilirsiniz.

## Önbelleği ısıtma (eğitmenler için)

Aynı soruya verilen cevaplar kalıcı olarak önbelleğe alınır. Böylece salonda herkes aynı şeyi sorduğunda ücretsiz kotalar boşuna harcanmaz. Önbellek, `docker compose down -v` yapılana kadar yeniden başlatmalarda korunur. Workshop'tan önce sık sorulan soruları bir kez yollamak için:

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python lab/scripts/warm_cache.py --prompts lab/scripts/naive_prompts.txt
# farklı bir adres için: --url http://<makine>:8080
```

Betik sonunda kaç cevabın önbellekten geldiğini (hit) ve kaçının yeni üretildiğini (miss) yazar.

## Testler

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

# birim testleri (Docker gerekmez)
.venv/bin/pytest lab -q

# uçtan uca duman testi (lab ayaktayken)
docker compose -f lab/docker-compose.yml up -d --build
.venv/bin/pytest lab/tests/e2e_smoke.py -v

# ops konteynerinin kendi kontrolleri
docker compose -f lab/docker-compose.yml exec ops /tests/test_ops.sh
```

⚠️ Duman testi gerçek bir ödeme yollar ve Bubbles ekranında **gerçekten içecek düşürür**. Workshop sırasında canlı lab'a karşı çalıştırmayın.

Duman testi lab ayakta değilse atlanır. `SIPSAAS_E2E=1` verilirse atlamak yerine hata verir.

## Sıfırlama

```sh
docker compose -f lab/docker-compose.yml down -v
```

`-v`, secret'ları ve SaaSBot önbelleğini siler. Bir sonraki `up` her şeyi yeniden üretir. Takım adı her `up`'ta `lab/.env`'den güncellenir.
