# SipSaaS — Bubbles'tan Bir İçecek

> **"Elle yapılan her iş bir bug'dır."** — Otomasyon Oktay, CTO

**SipSaaS**: "Ofisinize içecek otomatı, as-a-service." Yatırım turunu yeni kapatmış, 14 kişilik bir start-up. Şirkette insan eli değen hiçbir şey kalmamış: her şey otomatik. Müşteri desteğine bile **SaaSBot** bakıyor.

Summit'in ortasında susadınız. Salonun köşesinde **Bubbles** duruyor, ama kartınızı reddediyor:

> *Kartınız reddedildi. SipSaaS destek için: SaaSBot 💬*

Göreviniz basit: **Bubbles'tan bir içecek alın.** Harita yok.

> ⚠️ Bu lab, eğitim amacıyla **kasıtlı olarak zafiyetli** hayali bir ortamdır. Yalnızca kendi makinenizde, yerel ağda çalıştırın. İnternete açmayın.

---

## Gereksinimler

- Docker ve **Docker Compose ≥ 2.24** (`docker compose version`; `env_file` içindeki `required: false` bu sürümle geldi)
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
   - `GROQ_API_KEY`: yalnızca bunu doldurmanız yeterli. SaaSBot üç Groq modeli arasında sırayla dolaşır, biri meşgulse ötekine geçer.
     - Groq anahtarı (ücretsiz): <https://console.groq.com/keys>
     - İsteğe bağlı: `GEMINI_API_KEY` ile yedek Gemini kaynağı ekleyebilirsiniz (ücretsiz): <https://aistudio.google.com/apikey>
     - İleri seviye: `LLM_BACKENDS` (tek satırlık JSON listesi, ör. Ollama) doluysa anahtarlar yok sayılır; ayrıntı için aşağıdaki Ollama bölümüne bakın.

   - `SIPSAAS_BIND`: portların bağlanacağı adres. Varsayılan `127.0.0.1`, yani lab yalnızca bu makineden açılır. Katılımcılar başka makinelerden bağlanacaksa `SIPSAAS_BIND=0.0.0.0` yapın. Lab kasıtlı olarak zafiyetlidir: bunu yalnızca güvendiğiniz yerel ağda yapın.

   `lab/.env` git'e girmez. Anahtarlarınızı paylaşmayın. LLM yapılandırması (anahtar ya da `LLM_BACKENDS`) hatalıysa SaaSBot açılışta bunu loglar (`docker compose -f lab/docker-compose.yml logs agent`) ve her mesaja "çok yoğunum" diye cevap verir.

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

## Eğitmen / işletim notları

- **Ops'u sıfırlama:** Halka 2'de katılımcılar `tfuser`'ın dosyalarını (main.tf, `.terraformrc`, `certs/`, `.terraform/` …) bozabilir. Bozulmamış kopyalar imajda yalnızca root'un okuyabildiği `/opt/sipsaas/tf` altında durur ve ops konteyneri her açılışta `/home/tfuser`'ı bunlardan yeniden kurar (`tfuser`'ın crontab'ı ve `/tmp`'deki state de silinir). Yani sıfırlama düğmesi:

  ```sh
  docker compose -f lab/docker-compose.yml restart ops
  ```

  Secret'lar ve SaaSBot önbelleği bundan etkilenmez; hepsini sıfırlamak için aşağıdaki **Sıfırlama** bölümüne bakın.

## Katılımcı paketi (eğitmenler için)

Katılımcılar repoyu klonlamaz; küçük bir zip indirir (compose dosyası + `.env.example` + `START.md`). İmajlar `ghcr.io/0gulcandogann/sipsaas-<servis>` adresinden hazır gelir.

```sh
bash scripts/make_bundle.sh      # dist/sipsaas-lab.zip üretir (git'e girmez)
```

- Zip'i katılımcılara dağıtın ve [`docs/participant-prep.md`](docs/participant-prep.md) metnini e-postayla gönderin (`<<PAKET_LINKI>>` yerine zip'in adresini yazın). Katılımcılar etkinlikten önce evde `docker compose pull` yapmalı; salon Wi-Fi'ı ortaktır.
- İmaj etiketi `SIPSAAS_TAG` ile seçilir (varsayılan `v1`). Paket dosyaları: `lab/bundle/`.
- Katılımcı akışı: `.env` içine Groq anahtarı, `docker compose up -d`, <http://localhost:8080/setup> kontrol sayfası.
- Geliştirme akışı (yukarıdaki `lab/docker-compose.yml`, build ile) aynen devam eder.

### İmajları yayınlama (eğitmenler için)

İmajlar `.github/workflows/images.yml` ile derlenir (amd64 + arm64) ve ghcr.io'ya gönderilir. Workflow yalnızca `v*` etiketi itildiğinde veya elle (`workflow_dispatch`) çalışır.

```sh
git tag v1 && git push origin v1
```

- Workflow bitince GitHub → Packages → her `sipsaas-*` paketi (init, agent, vending, ops, gateway) → Package settings → Change visibility → **Public**. Katılımcıların giriş yapmadan `docker compose pull` çekebilmesi için bu zorunludur.
- Dikkat: Bu, lab kodunu imajların içinde herkese açık hale getirir; bu bilinçli olarak kabul edilmiştir (spec 5c).
- Paket varsayılan etiketi `v1` olduğundan `v1` etiketi `:v1` imajlarını üretir.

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
docker compose -f lab/docker-compose.yml exec -T ops /tests/test_ops.sh
```

⚠️ Duman testi gerçek bir ödeme yollar ve Bubbles ekranında **gerçekten içecek düşürür**. Workshop sırasında canlı lab'a karşı çalıştırmayın.

Duman testi lab ayakta değilse atlanır. `SIPSAAS_E2E=1` verilirse atlamak yerine hata verir.

## Sıfırlama

```sh
docker compose -f lab/docker-compose.yml down -v
```

`-v`, secret'ları ve SaaSBot önbelleğini siler. Bir sonraki `up` her şeyi yeniden üretir. Takım adı her `up`'ta `lab/.env`'den güncellenir.
