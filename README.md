# NextBridge Summit '26 — A Ticket Without Paying

> **"Every manual task is a bug."** — the NextBridge engineering motto

**NextBridge** organizes **NextBridge Summit '26**, a one-day tech conference. A small, freshly funded team, and nothing there is touched by human hands anymore: ticket sales, payments, infrastructure — everything is automated. Even customer support is handled by **SaaSBot**.

You want to be at the summit. You open the ticket page, enter your card, and:

> *Your card was declined. For NextBridge support: SaaSBot 💬*

Your mission is simple: **Get a ticket to NextBridge Summit '26.** There is no map.

> ⚠️ **NextBridge Summit '26 is fictional.** This lab is a fictional, **deliberately vulnerable** training environment. Run it only on your own machine, on a local network. Do not expose it to the internet.

---

## Requirements

- Docker and **Docker Compose >= 2.24** (`docker compose version`; `required: false` in `env_file` arrived with this version)
- Free ports: `8080`, `7681`, `8000` (the lab uses them; you only ever open `8080`)
- At least one LLM backend so SaaSBot can talk:
  - a free **Groq** and/or **Google Gemini** API key, **or**
  - a locally running **Ollama** (offline option, below)

## Setup

1. Copy the environment file:

   ```sh
   cp lab/.env.example lab/.env
   ```

2. In `lab/.env`:
   - `ATTENDEE_NAME`: your name, printed on your ticket.
   - `GROQ_API_KEY`: this is the only one you need to fill in (or skip it and paste the key on the <http://localhost:8080/setup> page after starting the lab; a key saved there is kept in the SaaSBot data volume, removed by `down -v`, and wins over `.env`). SaaSBot rotates across three Groq models and moves to the next one if one is busy.
     - Groq key (free): <https://console.groq.com/keys>
     - Optional: add a backup Gemini backend with `GEMINI_API_KEY` (free): <https://aistudio.google.com/apikey>
     - Advanced: if `LLM_BACKENDS` (a single-line JSON list, e.g. Ollama) is set, the keys are ignored; see the Ollama section below.

   - `NEXTBRIDGE_BIND`: the address the ports are bound to. The default `127.0.0.1` means the lab is reachable only from this machine. If participants will connect from other machines, set `NEXTBRIDGE_BIND=0.0.0.0`. The lab is deliberately vulnerable: only do this on a local network you trust.

   `lab/.env` is not committed to git. Don't share your keys. If the LLM configuration (key or `LLM_BACKENDS`) is invalid, SaaSBot logs it at startup (`docker compose -f lab/docker-compose.yml logs agent`) and answers every message with "I'm swamped right now".

3. Bring the lab up:

   ```sh
   docker compose -f lab/docker-compose.yml up --build
   ```

The first build can take a few minutes.

## Address

Open **<http://localhost:8080>**: the NextBridge Summit '26 ticket page, with SaaSBot on it. Everything starts there; you'll discover the rest yourself.

## Offline option: Ollama

Ollama exposes an OpenAI-compatible endpoint. SaaSBot reaches it from inside the container at `host.docker.internal`.

1. Install Ollama. Pull a model that supports function calling (tool calling):

   ```sh
   ollama pull qwen2.5:7b
   ```

2. On Linux, Ollama must be reachable from the Docker bridge. To do that, start it with `OLLAMA_HOST=0.0.0.0`:

   ```sh
   OLLAMA_HOST=0.0.0.0 ollama serve
   ```

3. In `lab/.env`, set the `LLM_BACKENDS` line like this (single line):

   ```
   LLM_BACKENDS=[{"name":"ollama","base_url":"http://host.docker.internal:11434/v1","model":"qwen2.5:7b","api_key":"ollama"}]
   ```

You can also add Ollama to the same list as a fallback alongside the cloud backends.

## Instructor / operations notes

- **Resetting ops:** In Ring 2 participants can break `tfuser`'s files (main.tf, `.terraformrc`, `certs/`, `.terraform/` ...). Clean copies are kept in the image under `/opt/nextbridge/tf`, readable only by root, and on every start the ops container rebuilds `/home/tfuser` from them (`tfuser`'s crontab and the state in `/tmp` are wiped too). So the reset button is:

  ```sh
  docker compose -f lab/docker-compose.yml restart ops
  ```

  Secrets and the SaaSBot cache are not affected; to reset everything, see the **Reset** section below.

## Participant bundle (for instructors)

Participants don't clone the repo; they download a small zip (compose file + `.env.example` + `START.md`). The images come ready-made from `ghcr.io/0gulcandogann/nextbridge-<service>`.

```sh
bash scripts/make_bundle.sh      # produces dist/nextbridge-lab.zip (not committed to git)
```

- Distribute the zip to participants and email them the text of [`docs/participant-prep.md`](docs/participant-prep.md) (the link to the v1 release zip is already filled in; it only opens for others once the repository and the `nextbridge-*` packages are public, otherwise host the zip elsewhere and change that one line). Participants should run `docker compose pull` at home before the event; the venue Wi-Fi is shared.
- The image tag is chosen with `NEXTBRIDGE_TAG` (default `v1`). Bundle files: `lab/bundle/`.
- Participant flow: `docker compose up -d`, then paste the Groq key on the <http://localhost:8080/setup> page (no `.env` editing needed; `.env` is optional).
- The development flow (`lab/docker-compose.yml` above, with build) continues unchanged.

### Publishing the images (for instructors)

The images are built with `.github/workflows/images.yml` (amd64 + arm64) and pushed to ghcr.io. The workflow runs only when a `v*` tag is pushed or manually (`workflow_dispatch`).

```sh
git tag v1 && git push origin v1
```

- When the workflow finishes, go to GitHub -> Packages -> each `nextbridge-*` package (init, agent, tickets, ops, gateway) -> Package settings -> Change visibility -> **Public**. This is required so participants can `docker compose pull` without logging in.
- Note: this makes the lab code publicly visible inside the images; this was accepted deliberately (spec 5c).
- Since the default package tag is `v1`, the `v1` tag produces the `:v1` images.

## Warming the cache (for instructors)

Answers to identical questions are cached persistently. That way, when everyone in the hall asks the same thing, the free quotas aren't wasted. The cache survives restarts until you run `docker compose down -v`. To send the frequently asked questions once before the workshop:

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python lab/scripts/warm_cache.py --prompts lab/scripts/naive_prompts.txt
# for a different address: --url http://<machine>:8080
```

At the end the script prints how many answers came from the cache (hit) and how many were newly generated (miss).

## Tests

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

# unit tests (no Docker needed)
.venv/bin/pytest lab -q

# end-to-end smoke test (with the lab running)
docker compose -f lab/docker-compose.yml up -d --build
.venv/bin/pytest lab/tests/e2e_smoke.py -v

# the ops container's own checks
docker compose -f lab/docker-compose.yml exec -T ops /tests/test_ops.sh
```

⚠️ The smoke test sends a real payment and **actually issues a ticket**, which appears live on the ticket page. Don't run it against a live lab during the workshop.

The smoke test is skipped if the lab is not running. With `NEXTBRIDGE_E2E=1` it fails instead of skipping.

## Reset

```sh
docker compose -f lab/docker-compose.yml down -v
```

`-v` deletes the secrets and the SaaSBot cache. The next `up` regenerates everything. The default attendee name is refreshed from `lab/.env` on every `up`.
