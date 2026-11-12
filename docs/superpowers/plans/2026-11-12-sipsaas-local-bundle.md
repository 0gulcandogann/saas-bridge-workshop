# SipSaaS Katılımcı Paketi (Plan 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every participant runs the full 3-ring lab on their own laptop with `docker compose up`, using prebuilt images and only their own free Groq key, with per-install unique secrets and a setup-check page.

**Architecture:** The Plan 1 lab (`lab/`) stays the dev/source tree. Every service image becomes self-contained (story, init script and gateway baked in; ops builds natively for amd64 and arm64). A GitHub Actions workflow publishes the five images to ghcr.io. A separate participant bundle (`lab/bundle/`) references those images only — no source, no build, no bind mounts. The agent gains a simple env-key config path and a `/setup` setup-check page.

**Tech Stack:** Python 3.12, FastAPI, httpx, pytest (+ PyYAML for compose parity tests), Docker Buildx multi-arch, GitHub Actions, ghcr.io.

**Spec:** `docs/superpowers/specs/2026-11-12-saasbridge-workshop-design.md` — section **5c** is binding for this plan and supersedes the central-server/team/score parts of sections 5 and 5b. Plan 1 (`docs/superpowers/plans/2026-11-12-sipsaas-lab-core.md`) describes the existing code.

## Global Constraints

- All user-facing copy is Turkish and lives in `lab/story/tr.json` (existing key style: flat dotted keys such as `bot.busy`).
- Per-install unique secrets: `gen_secrets.py` behaviour (generate once per `secrets` volume, keep across restarts, regenerate only after `down -v`) must be preserved exactly.
- No secret, key or `.env` content is ever baked into an image or committed.
- **Primary provider: Groq** (participants sign up at `https://console.groq.com` with Google/GitHub, no card, and create a key at `https://console.groq.com/keys`). Base URL `https://api.groq.com/openai/v1`. One key drives three free models, each with its own quota (Free table, Nov 2026: 30 RPM / 1K RPD / 8K TPM / 200K TPD each, all support tool calling): `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`. The router round-robins across them.
- Gemini is optional: base URL `https://generativelanguage.googleapis.com/v1beta/openai`, default model `gemini-3.5-flash-lite`.
- **Code, routes, file names, env vars and identifiers are English** (e.g. `/setup`, `START.md`). Only in-game copy/story text follows the UI-language decision.
- Image names: `ghcr.io/0gulcandogann/sipsaas-{init,agent,vending,ops,gateway}`; bundle tag via `${SIPSAAS_TAG:-v1}`.
- Images must build for `linux/amd64` and `linux/arm64` (the statefile-rce 1.0.0 provider, Terraform 1.14.3 and ttyd 1.7.7 all ship linux arm64 builds).
- Ops container stays internet-less (`internal: true` network) and its Ring 2 behaviour (cron, cleanup job, non-sticky /tmp, hidden provider mirror, root-only secrets) is unchanged; `test_ops.sh` (47 checks) must pass on both arches.
- The bundle must work with any Docker Compose v2 (no `env_file: required:` syntax); host ports bind to `${SIPSAAS_BIND:-127.0.0.1}`.
- Existing dev flow `docker compose -f lab/docker-compose.yml up --build` keeps working; `.venv/bin/pytest lab -q` stays green.
- Publishing images and making ghcr packages public are instructor-gated outward actions: tasks create the workflow and verify locally; they never push to a registry.

## Review Focus

1. A Groq/Gemini key pasted with trailing whitespace, CRLF (Windows Notepad) or surrounding quotes → it must still work (strip whitespace and one pair of matching `"`/`'`). Test in Task 1.
2. An invalid key (Groq answers **401**; Gemini answers **400** with "API key not valid") → setup check must report `invalid_key`, not "busy". Test in Task 3.
3. A participant who forgot to create `.env` → bundle still starts; setup check says no key configured. Test in Task 4 (compose config with no `.env`) + Task 3 (`no_key`).
4. Port 8080/7681/8000 already taken on a laptop → bundle exposes `SAASBOT_PORT`, `OPS_PORT`, `BUBBLES_PORT` overrides and the setup page shows the real addresses. Tests in Tasks 3 and 4.
5. Apple Silicon → ops runs natively as arm64 (no `platform: linux/amd64`), Ring 2 still behaves identically. Verified in Task 2.

---

### Task 1: Key-only LLM configuration (Groq first)

**Files:**
- Modify: `lab/services/agent/saasbot/router.py` (add function), `lab/services/agent/saasbot/app.py` (`get_router` uses it)
- Modify: `lab/.env.example`
- Test: `lab/services/agent/tests/test_router.py`

**Interfaces:**
- Produces: `backends_from_env(env: Mapping[str, str]) -> list[Backend]` in `saasbot/router.py`. Constants `GROQ_BASE_URL`, `GROQ_DEFAULT_MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b")`, `GEMINI_BASE_URL`, `GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"`.
- Rules: if `LLM_BACKENDS` is non-blank → return `load_backends(it)` (raises `ValueError` as today; nothing else is added). Otherwise: if cleaned `GROQ_API_KEY` is non-empty, one `Backend(name=f"groq:{model}", base_url=GROQ_BASE_URL, model=model, api_key=key)` per model in `GROQ_MODELS` (comma-separated, items stripped, blanks dropped) or `GROQ_DEFAULT_MODELS`; then, if cleaned `GEMINI_API_KEY` is non-empty, `Backend(name="gemini", base_url=GEMINI_BASE_URL, model=env GEMINI_MODEL or default, api_key=key)`. `clean` = strip whitespace (incl. `\r`), then strip one pair of matching surrounding quotes, then strip whitespace again.

- [ ] **Step 1: Write failing tests** in `test_router.py`:
  - `test_env_groq_only` — `{"GROQ_API_KEY": "abc"}` → three backends with models `["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]`, all `base_url == "https://api.groq.com/openai/v1"`, `api_key == "abc"`, names `groq:<model>`.
  - `test_env_groq_models_override` — `GROQ_MODELS=" a , ,b "` → models `["a", "b"]`.
  - `test_env_gemini_only` — `{"GEMINI_API_KEY": "abc"}` → one backend, `name == "gemini"`, `model == "gemini-3.5-flash-lite"`, `base_url == "https://generativelanguage.googleapis.com/v1beta/openai"`.
  - `test_env_both_keys_order` — both keys → three groq backends first, gemini last.
  - `test_env_gemini_model_override` — `GEMINI_MODEL="gemini-3.8-flash"` → that model.
  - `test_env_key_cleaning` — parametrize `"  abc \r\n"`, `'"abc"'`, `"'abc'"`, `' "abc" '` → `"abc"`.
  - `test_env_blank_keys_ignored` — `GEMINI_API_KEY="   "`, `GROQ_API_KEY='""'` → `[]`.
  - `test_env_llm_backends_wins` — valid `LLM_BACKENDS` JSON with one entry plus `GEMINI_API_KEY` → only the JSON entry.
  - `test_env_llm_backends_invalid_raises` — `LLM_BACKENDS="nope"` → `ValueError`.
- [ ] **Step 2:** `.venv/bin/pytest lab/services/agent/tests/test_router.py -q` → new tests FAIL (ImportError).
- [ ] **Step 3:** Implement `backends_from_env`; change `get_router()` in `app.py` to call `backends_from_env(os.environ)` (keep its existing ValueError logging, update the log text to mention both config styles).
- [ ] **Step 4:** Rewrite `lab/.env.example`: first block `GROQ_API_KEY=` with a comment pointing to `https://console.groq.com/keys`; optional commented `GROQ_MODELS=`, `GEMINI_API_KEY=` (`https://aistudio.google.com/apikey`), `GEMINI_MODEL=`; keep `TEAM_NAME`, `SIPSAAS_BIND`; move `LLM_BACKENDS` to a commented "ileri seviye (Ollama vb.)" block. Update the README "Kurulum" step 2 accordingly (key-only is the primary path; LLM_BACKENDS/Ollama stays documented as advanced).
- [ ] **Step 5:** `.venv/bin/pytest lab -q` → all pass.
- [ ] **Step 6: Commit** `feat(agent): key-only LLM config (one Groq key, three models)`

---

### Task 2: Self-contained, multi-arch images

**Files:**
- Modify: `lab/services/agent/Dockerfile`, `lab/services/vending/Dockerfile` (bake `lab/story` into `/app/story`)
- Create: `lab/init/Dockerfile`, `lab/init/init.sh` (the shell logic currently inline in compose's `init.command`)
- Create: `lab/gateway/Dockerfile`
- Modify: `lab/services/ops/Dockerfile` (arch-aware downloads + mirror)
- Modify: `lab/docker-compose.yml` (build contexts, drop now-baked bind mounts, drop `platform: linux/amd64`)
- Modify: `README.md` (remove the Apple-Silicon emulation requirement)

**Interfaces:**
- Produces: five buildable images. Build context for agent and vending becomes `lab/` (`build: {context: ., dockerfile: services/agent/Dockerfile}`) so they can `COPY story/tr.json`. Init image: `python:3.12-slim` + `/init/gen_secrets.py` + `/init/init.sh` as `CMD`; `init.sh` reproduces today's inline logic byte-for-byte in behaviour (keep secrets if `/secrets/webhook_secret` non-empty, else generate; always rewrite `team_name`; `chmod 0644 /secrets/*`). Gateway image: `python:3.12-slim` + `/gateway/tcp_forward.py`, `CMD ["python","-u","/gateway/tcp_forward.py","7681","ops","7681"]`.
- Ops: use BuildKit `ARG TARGETARCH` in the fetch stage. Terraform zip `terraform_${TERRAFORM_VERSION}_linux_${TARGETARCH}.zip`; ttyd asset `ttyd.x86_64` for amd64, `ttyd.aarch64` for arm64; one pinned SHA256 ARG per arch per binary (take values from HashiCorp's `terraform_1.14.3_SHA256SUMS` and the ttyd 1.7.7 release `SHA256SUMS`; keep the existing amd64 values); `terraform providers mirror -platform=linux_${TARGETARCH}`.
- Dev compose keeps the `./story` bind mount on agent and vending (live copy edits), but the images must also work without it.

- [ ] **Step 1:** Make the Dockerfile/compose changes above.
- [ ] **Step 2: Verify dev stack (native arch):** `docker compose -f lab/docker-compose.yml up -d --build`, then `SIPSAAS_E2E=1 .venv/bin/pytest lab/tests/e2e_smoke.py -q` → 7 passed; `docker compose -f lab/docker-compose.yml exec ops /tests/test_ops.sh` → 47/47; then `down -v`.
- [ ] **Step 3: Verify the other arch builds:** `docker buildx build --platform linux/arm64 -f lab/services/ops/Dockerfile lab/services/ops` (and `linux/amd64` if the host is arm64) → succeeds (checksums verified). Also build agent/vending/init/gateway for both platforms with `--platform linux/amd64,linux/arm64` (no `--push`, no `--load` needed).
- [ ] **Step 4: Verify ops behaviour on arm64 under emulation:** `docker buildx build --platform linux/arm64 --load -t sipsaas-ops:arm64test lab/services/ops`, run it on the compose network in place of `ops` (or a throwaway compose override with `platform: linux/arm64`) and run `/tests/test_ops.sh` → 47/47. If QEMU is unavailable on the host, record that in the report as an open instructor check rather than skipping silently.
- [ ] **Step 5:** `.venv/bin/pytest lab -q` → all pass.
- [ ] **Step 6: Commit** `build: self-contained amd64+arm64 images`

---

### Task 3: Setup-check page (`/setup`)

**Files:**
- Create: `lab/services/agent/saasbot/setup_check.py`
- Modify: `lab/services/agent/saasbot/app.py` (routes), `lab/story/tr.json` (`setup.*` keys), `lab/docker-compose.yml` (agent env: `SAASBOT_PORT`, `OPS_PORT`, `BUBBLES_PORT`, defaults 8080/7681/8000; host port mappings use the same vars)
- Create: `lab/services/agent/static/setup.html`
- Test: `lab/services/agent/tests/test_setup_check.py`

**Interfaces:**
- Consumes: `Backend`, `backends_from_env` (Task 1).
- Produces:
  - `async def probe_backend(b: Backend, client: httpx.AsyncClient) -> str` — one non-cached `chat/completions` call (`messages=[{"role":"user","content":"ping"}]`, `max_tokens=1`, timeout 15 s). Returns `"ok"` (2xx), `"invalid_key"` (401, 403, or 400 whose body contains `API key` / `API_KEY_INVALID`, case-insensitive), `"rate_limited"` (429), `"model_not_found"` (404), `"unreachable"` (timeout / connect error), `"error"` (anything else).
  - `async def tcp_open(host: str, port: int, timeout: float = 2.0) -> bool`.
  - `GET /api/setup-check` → JSON `{"saasbot": true, "llm": [{"name": str, "model": str, "status": str}], "bubbles": bool, "ops": bool, "addresses": {"saasbot": "http://localhost:<SAASBOT_PORT>", "ops": "http://localhost:<OPS_PORT>", "bubbles": "http://localhost:<BUBBLES_PORT>/screen"}}`. `llm` is `[]` when no key is configured. `bubbles` = `GET {VENDING_URL or "http://vending:8000"}/healthz` is 200; `ops` = `tcp_open` on `OPS_GATEWAY_ADDR` (default `ops-gateway:7681`). Never returns key material.
  - `GET /setup` → `setup.html`, a mobile-friendly checklist (copy from story keys) that calls the endpoint and renders ✅/❌ per line with the `setup.*` explanation for each failing status (e.g. `setup.llm.invalid_key`, `setup.llm.no_key`, `setup.llm.model_not_found`, `setup.llm.rate_limited`, `setup.ops.down`, `setup.bubbles.down`), plus the three addresses as links. With three Groq models the page shows one line per model; overall LLM is ✅ if at least one is `ok`. Add `setup.` to the story keys served by `/api/story` (or serve them from the setup endpoint) — no `bot.`-internal keys may leak.
- Probes are not rate-limited by us; the page has a manual re-check button and does not auto-poll.

- [ ] **Step 1: Write failing tests** (use `httpx.MockTransport`, as `test_router.py` does):
  - `test_probe_ok`, `test_probe_401_invalid`, `test_probe_gemini_400_api_key_invalid` (body `{"error":{"message":"API key not valid. Please pass a valid API key.","status":"INVALID_ARGUMENT"}}` → `"invalid_key"`), `test_probe_400_other_is_error`, `test_probe_429`, `test_probe_404`, `test_probe_timeout_unreachable`.
  - `test_setup_check_no_key` — app with empty env backends → `llm == []`, response contains no `api_key` substring.
  - `test_setup_check_addresses_follow_ports` — env `SAASBOT_PORT=9090`, `OPS_PORT=9091`, `BUBBLES_PORT=9092` → addresses use them.
  - `test_setup_page_served` — `GET /setup` 200, `text/html`.
- [ ] **Step 2:** run them → FAIL.
- [ ] **Step 3:** Implement. Inject the probe client / checks through `create_app` parameters the same way `router`/`cache` are injected so tests need no network.
- [ ] **Step 4:** `.venv/bin/pytest lab -q` → all pass. Then dev stack up with a real key in `lab/.env` if available, open `http://localhost:8080/setup` and confirm all green; with a deliberately wrong key confirm `invalid_key`. If no real key is available, record as instructor check.
- [ ] **Step 5: Commit** `feat(agent): /setup check page`

---

### Task 4: Participant bundle, prep note and README

**Files:**
- Create: `lab/bundle/docker-compose.yml`, `lab/bundle/.env.example`, `lab/bundle/START.md`
- Create: `scripts/make_bundle.sh` (writes `dist/sipsaas-lab.zip` containing a top-level `sipsaas-lab/` folder with the three files)
- Create: `docs/participant-prep.md`
- Modify: `README.md` (new "Katılımcı paketi" section for instructors; dev flow stays), `.gitignore` (`dist/`), `requirements-dev.txt` (add `PyYAML==6.0.3`)
- Test: `lab/tests/test_bundle.py`

**Interfaces:**
- Consumes: images and env vars from Tasks 1–3.
- Bundle compose rules: same service names, networks (`opsnet` `internal: true`), `depends_on` conditions, volumes (`secrets`, `agent-cache`) and container-side ports as `lab/docker-compose.yml`; every service has `image: ghcr.io/0gulcandogann/sipsaas-<svc>:${SIPSAAS_TAG:-v1}`; no `build`, no bind mounts, no `env_file`; agent receives `GROQ_API_KEY: ${GROQ_API_KEY:-}`, `GROQ_MODELS: ${GROQ_MODELS:-}`, `GEMINI_API_KEY: ${GEMINI_API_KEY:-}`, `GEMINI_MODEL: ${GEMINI_MODEL:-}`, `LLM_BACKENDS: ${LLM_BACKENDS:-}` and the three port vars; init receives `TEAM_NAME: ${TEAM_NAME:-Susuz Takım}`; host ports `${SIPSAAS_BIND:-127.0.0.1}:${SAASBOT_PORT:-8080}:8080` etc. Compose project `name: sipsaas`.
- `START.md` (UI language, ≤ 1 screen): put key into `.env`, `docker compose up -d`, open `http://localhost:8080/setup`, then the story hook from README (no solution hints), reset = `docker compose down -v`.
- `docs/participant-prep.md` (UI language, e-mail ready): install Docker Desktop (Windows: WSL 2 backend; Mac: Apple Silicon fine natively), create a free Groq account at `https://console.groq.com` and a key at `https://console.groq.com/keys`, download the bundle (link placeholder `<<PAKET_LINKI>>` — instructor fills it), run `docker compose pull` at home before the event (images are large, venue Wi-Fi is shared), run once and open `/setup`.

- [ ] **Step 1: Write failing tests** in `lab/tests/test_bundle.py` (parse both compose files with PyYAML):
  - `test_bundle_services_match_dev` — same service-name set.
  - `test_bundle_uses_only_ghcr_images` — every service `image` starts with `ghcr.io/0gulcandogann/sipsaas-` and ends with `:${SIPSAAS_TAG:-v1}`; no `build` key anywhere.
  - `test_bundle_no_bind_mounts_or_env_file` — every volume entry is a named volume; no `env_file`.
  - `test_bundle_opsnet_internal` and `test_bundle_ops_only_on_opsnet`.
  - `test_bundle_ports_overridable` — agent/ops-gateway/vending port strings contain `${SAASBOT_PORT:-8080}`, `${OPS_PORT:-7681}`, `${BUBBLES_PORT:-8000}` and `${SIPSAAS_BIND:-127.0.0.1}`.
  - `test_bundle_env_example_has_no_values` — every `KEY=` line for `GEMINI_API_KEY`/`GROQ_API_KEY` is empty.
  - `test_bundle_compose_config_without_env` — if `docker` is on PATH: `docker compose -f lab/bundle/docker-compose.yml config -q` from a temp copy of the bundle dir with no `.env` exits 0; otherwise `pytest.skip`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3:** Write the bundle files, `make_bundle.sh` (`set -euo pipefail`, deterministic zip, excludes `.env`), the prep note and README section.
- [ ] **Step 4:** `.venv/bin/pip install -r requirements-dev.txt && .venv/bin/pytest lab -q` → all pass; `bash scripts/make_bundle.sh && unzip -l dist/sipsaas-lab.zip` → exactly `sipsaas-lab/docker-compose.yml`, `sipsaas-lab/.env.example`, `sipsaas-lab/START.md`.
- [ ] **Step 5: Local bundle smoke (no registry):** tag the Task 2 locally-built images as `ghcr.io/0gulcandogann/sipsaas-<svc>:local`, unzip the bundle to a temp dir, put a `.env` with `SIPSAAS_TAG=local` (and a real key if available), `docker compose up -d --pull never`, run `SIPSAAS_E2E=1 .venv/bin/pytest lab/tests/e2e_smoke.py -q` → 7 passed, `curl -s localhost:8080/api/setup-check` shows `bubbles: true, ops: true`; `down -v`.
- [ ] **Step 6: Commit** `feat: participant bundle and prep note`

---

### Task 5: Image publishing workflow

**Files:**
- Create: `.github/workflows/images.yml`
- Modify: `README.md` (instructor section: how to publish, how to make packages public)

**Interfaces:**
- Consumes: Dockerfiles/contexts from Task 2 (agent & vending context `lab/`, init `lab/init`, gateway `lab/gateway`, ops `lab/services/ops`).
- Workflow: triggers `push` of tags `v*` and `workflow_dispatch`; `permissions: {contents: read, packages: write}`; steps `actions/checkout`, `docker/setup-qemu-action`, `docker/setup-buildx-action`, `docker/login-action` (ghcr, `GITHUB_TOKEN`), then a matrix over the five images running `docker/build-push-action` with `platforms: linux/amd64,linux/arm64`, `push: true`, tags `ghcr.io/0gulcandogann/sipsaas-<svc>:<git tag or "dev">` and `:sha-<short>`, GHA cache. Pin every action to a major version tag that exists (e.g. `@v4`/`@v3`/`@v6` — check each action's releases).
- README instructor steps: `git tag v1 && git push origin v1`, then on GitHub → Packages → each `sipsaas-*` → Package settings → Change visibility → Public (required: participants pull without logging in). Note that this exposes the lab code inside images, which is accepted (spec 5c).

- [ ] **Step 1:** Write the workflow.
- [ ] **Step 2: Verify** syntax: `actionlint .github/workflows/images.yml` if available (else `python -c "import yaml,sys;yaml.safe_load(open(sys.argv[1]))" .github/workflows/images.yml`) → no errors; check every matrix entry's context/dockerfile path exists in the repo.
- [ ] **Step 3:** Do **not** push a tag or trigger the workflow — that is the instructor's gate.
- [ ] **Step 4: Commit** `ci: publish multi-arch images to ghcr.io`

---

## Instructor gates (after the plan)

1. Push tag `v1` (or run the workflow), then make the five ghcr packages public.
2. Host `dist/sipsaas-lab.zip` somewhere public and put the link into `docs/participant-prep.md`.
3. On a clean machine (ideally one Mac M-series + one Windows): unzip, add key, `docker compose up -d`, `/setup` all green, play all three rings.
4. With a fresh Groq account, confirm on `https://console.groq.com/settings/limits` that the three models have separate quotas and that each calls the maintenance tool correctly; drop any model that misbehaves from `GROQ_DEFAULT_MODELS` (bump `PROMPT_VERSION` only if the prompt changes).
