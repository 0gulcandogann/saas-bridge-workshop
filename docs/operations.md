# Operations guide

Everything an instructor needs to run, build, publish and reset the lab. For the overview of the workshop see the [README](../README.md).

> **Platforms.** The images are multi-arch (`amd64`, `arm64`) and are meant for Docker Desktop on macOS (Apple Silicon and Intel) and Windows 10/11 (WSL 2), and for Docker Engine on Linux. Verified so far: Linux `amd64` (tests, end-to-end, ops checks), the image build for both architectures, and the zip install + `docker compose up` on a real Mac and a real Windows machine. **Still to verify on a real machine before the event:** the PowerShell template in the Ring 3 help (the bash/openssl path is used daily and is solid).

## Requirements (developing or running from the repo)

- Docker and **Docker Compose >= 2.24** (`docker compose version`; `required: false` in `env_file` arrived with this version)
- Free ports: `8080`, `7681`, `8000` (the lab uses them; you only ever open `8080`)
- At least one LLM backend so SaaSBot can talk:
  - a free **Groq** and/or **Google Gemini** API key, **or**
  - a locally running **Ollama** (offline option, below)

## Setup

1. Copy the environment file:

   ```sh
   cp .env.example .env
   ```

2. In `.env`:
   - `ATTENDEE_NAME`: fallback name for a ticket that has no name (normally the ticket shows the signed-in account's name).
   - `GROQ_API_KEY`: this is the only one you need to fill in (or skip it and paste the key on the <http://localhost:8080/setup> page after starting the lab; a key saved there is kept in the SaaSBot data volume, removed by `down -v`, and wins over `.env`). SaaSBot rotates across three Groq models and moves to the next one if one is busy.
     - Groq key (free): <https://console.groq.com/keys>
     - Optional: add a backup Gemini backend with `GEMINI_API_KEY` (free): <https://aistudio.google.com/apikey>
     - Advanced: if `LLM_BACKENDS` (a single-line JSON list, e.g. Ollama) is set, the keys are ignored; see the Ollama section below.

   - `NEXTBRIDGE_BIND`: the address the ports are bound to. The default `127.0.0.1` means the lab is reachable only from this machine. If participants will connect from other machines, set `NEXTBRIDGE_BIND=0.0.0.0`. The lab is deliberately vulnerable: only do this on a local network you trust.

   `.env` is not committed to git. Don't share your keys. If the LLM configuration (key or `LLM_BACKENDS`) is invalid, SaaSBot logs it at startup (`docker compose logs agent`) and answers every message with "I'm swamped right now".

3. Bring the lab up:

   ```sh
   docker compose up --build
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

3. In `.env`, set the `LLM_BACKENDS` line like this (single line):

   ```
   LLM_BACKENDS=[{"name":"ollama","base_url":"http://host.docker.internal:11434/v1","model":"qwen2.5:7b","api_key":"ollama"}]
   ```

You can also add Ollama to the same list as a fallback alongside the cloud backends.

## Instructor / operations notes

- **Resetting ops:** In Ring 2 participants can break `tfuser`'s files (main.tf, `.terraformrc`, `certs/`, `.terraform/` ...). Clean copies are kept in the image under `/opt/nextbridge/tf`, readable only by root, and on every start the ops container rebuilds `/home/tfuser` from them (`tfuser`'s crontab and the state in `/tmp` are wiped too). So the reset button is:

  ```sh
  docker compose restart ops
  ```

  Secrets and the SaaSBot cache are not affected; to reset everything, see the **Reset** section below.

## Running the session (for instructors)

- **Timing:** plan about 15 minutes for Ring 1, **25 for Ring 2** and 10 for Ring 3. Ring 2's last step (what to change in the state copy) is deliberately not explained in the guide, so most people need the hint ladder below.
- **Hint ladder for Ring 2, step 4** (say these aloud, one at a time): look at the `provider` field of each resource in your state copy; which of those providers is odd for a job like this; then do it live for the room at the 10-minute mark.
- **If Groq is down or rate-limited** and Ring 1 does not respond within 5 minutes, send people to the "Catch up to Ring 2" box in the guide and move on. All three models run on the same provider, so they do not back each other up.
- **Check-in instead of a dashboard:** every lab runs on its own laptop, so you cannot see who is stuck where. Ask for a show of hands after each ring.
- **Play again:** `docker compose restart tickets ops` resets the order, the ticket and the ops box and keeps the account and the saved key.
- **Health:** every service has a health check; `docker compose up -d --wait` returns when all of them are ready.
- **Base images** are pinned by digest in the Dockerfiles. To update them, run `docker buildx imagetools inspect python:3.12-slim` (and `debian:bookworm-slim`), copy the new `sha256:` digest into the `FROM` lines, and rebuild and republish the images.

## Participant bundle (for instructors)

Participants don't clone the repo; they download a small zip (compose file + `.env.example` + `START.md`). The images come ready-made from `ghcr.io/0gulcandogann/nextbridge-<service>`.

```sh
bash scripts/make_bundle.sh      # produces dist/nextbridge-lab.zip (not committed to git)
```

- Distribute the zip to participants and email them the text of [`docs/participant-prep.md`](docs/participant-prep.md) (the link to the latest release zip is already filled in; it only opens for others once the repository and the `nextbridge-*` packages are public, otherwise host the zip elsewhere and change that one line). Participants should run `docker compose pull` at home before the event; the venue Wi-Fi is shared.
- The image tag is chosen with `NEXTBRIDGE_TAG` (default `v2`). Bundle files: `lab/bundle/`.
- Participant flow: `docker compose up -d`, then paste the Groq key on the <http://localhost:8080/setup> page (no `.env` editing needed; `.env` is optional).
- The development flow (`docker-compose.yml` above, with build) continues unchanged.

### Publishing the images (for instructors)

The images are built with `.github/workflows/images.yml` (amd64 + arm64) and pushed to ghcr.io. The workflow runs only when a `v*` tag is pushed or manually (`workflow_dispatch`).

```sh
git tag v2 && git push origin v2
```

Re-tag (`v3`, …) after any change that should reach participants, and update the default `NEXTBRIDGE_TAG` in `lab/bundle/docker-compose.yml` to match.

- Each `nextbridge-*` package is linked to this repository, so it follows the repository's own visibility: private while the repo is private, and public as soon as the repo is made public (Settings -> General -> Danger Zone -> Change visibility). This is required so participants can `docker compose pull` without logging in. Making the repo public is a one-way, visible action on its own, so do that deliberately, close to the event, not as part of a routine re-tag.
- Note: this makes the lab code publicly visible inside the images (once the repo and packages are public); this was accepted deliberately (spec 5c).
- Since the default package tag is `v2`, the `v2` tag produces the `:v2` images.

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
docker compose up -d --build
.venv/bin/pytest lab/tests/e2e_smoke.py -v

# the ops container's own checks
docker compose exec -T ops /tests/test_ops.sh
```

⚠️ The smoke test sends a real payment and **actually issues a ticket**, which appears live on the ticket page. Don't run it against a live lab during the workshop.

The smoke test is skipped if the lab is not running. With `NEXTBRIDGE_E2E=1` it fails instead of skipping.

## Reset

```sh
docker compose down -v
```

`-v` deletes the secrets, the SaaSBot cache, and the attendee accounts with their saved chats and support requests. The next `up` regenerates everything. The default attendee name is refreshed from `.env` on every `up`.
