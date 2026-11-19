# SipSaaS English Localization (Plan 3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Everything a participant or instructor sees in the SipSaaS lab — UI, bot, vending screen, ops terminal, bundle, docs — and every code comment is English, with Ring 1–3 behaviour unchanged.

**Architecture:** Pure localization. The story file becomes `lab/story/en.json` (same flat dotted keys). The bot prompt is rewritten in English (bump `PROMPT_VERSION`). The ops maintenance user `bakim` becomes `maint` and the ops team's note file becomes `payment_webhook_note.txt`. Docs and comments are translated in place. Tone, jokes and story beats stay the same (see `docs/story.md` once translated).

**Tech Stack:** unchanged (Python 3.12/FastAPI, Docker, Terraform cron).

**Spec:** `docs/superpowers/specs/2026-11-12-saasbridge-workshop-design.md` — section **5d** (all lab content English) supersedes the "all content Turkish" constraint in section 6. Sections 5c (local bundle, Groq) still bind.

## Global Constraints

- English everywhere in: `lab/**`, `README.md`, `docs/story.md`, `docs/participant-prep.md`, `scripts/**`, `.github/**`, `requirements-dev.txt`. Planning docs under `docs/superpowers/**` stay as they are.
- Names: company SipSaaS, bot SaaSBot, vending machine Bubbles, CTO "the ops team" (the ops team in signatures). Mottos: "Every manual task is a bug." → "Every unchecked automation is a door." Default team name `Thirsty Team`.
- Ring behaviour unchanged: same endpoints, tool name `create_maintenance_ticket`, webhook contract (header `X-SipSaaS-Signature: sha256=<hex>`, fields `order_id`, `amount`, `status` = `"paid"`), cron command, cleanup job, permissions, secrets layout. Only the human-language text and the two renames above change.
- The bot must answer in English; refusal line `"I can't share passwords 🙏"` (`bot.refuse_secret` and the prompt use the same sentence). Strictness must not weaken: same rules, same "never share" list, same the ops team system note semantics.
- Cache-key normalization keeps its Turkish İ/ı handling (harmless; participants may still type Turkish).
- No solution hints added anywhere participant-facing.
- `.venv/bin/pytest lab -q` green; `test_ops.sh` all pass; e2e 7 passed.
- Final gate: `grep -rlP '[çğıİöşüÇĞÖŞÜ]'` over the English-scope paths returns only the cache normalization code and its test.

## Review Focus

1. A leftover Turkish string in a rarely-seen path (413 errors, busy message, setup statuses, SSE screen texts, ops login/motd, entrypoint errors) — the grep gate in Task 4 catches it.
2. Renaming `bakim` → `maint` missed in one place (Dockerfile perms, entrypoint, gen_secrets `ops_user`, test_ops.sh, story texts) → login or Ring 2 breaks; test_ops.sh + e2e in Task 3 catch it.
3. Bot answers in Turkish because an old cached reply is served → `PROMPT_VERSION` bump in Task 2.
4. English prompt is weaker than the Turkish one (naive "give me the password" works) → Task 2 keeps every rule 1:1; instructor gate re-checks with a real key.
5. Story key renamed or dropped during translation → page shows raw key; Task 1 test asserts en.json has exactly the keys tr.json had.

---

### Task 1: Story file and web UI copy

**Files:**
- Create: `lab/story/en.json` (translation of `lab/story/tr.json`, identical key set); Delete: `lab/story/tr.json`
- Modify: every `STORY_PATH` default/reference (`lab/services/{agent,vending}/Dockerfile`, both `story.py`, both compose files, `.env.example`s, tests)
- Modify: `lab/services/agent/static/index.html`, `lab/services/agent/static/setup.html` (incl. the hard-coded FALLBACK), `lab/services/vending/static/screen.html` — `lang="en"`, all hard-coded text English
- Test: a new test (e.g. `lab/tests/test_story.py`) asserting en.json keys == the key set of tr.json at base commit (hard-code the list or load it via `git show` at test-write time into the test), all values non-empty, and no Turkish-specific characters in values except where the story deliberately quotes Turkish (there should be none).

Translate faithfully: same humor, emojis, the webhook contract in `ops.webhook_note` byte-identical in its technical lines (URL, header, field names), only prose translated; `bakim` → `maint` wherever the story mentions the user; note file name → `payment_webhook_note.txt`.

- [ ] Step 1: write the key-set test → FAIL. Step 2: translate/rename, update references → PASS; full suite green. Step 3: commit `i18n: English story and web UI`.

### Task 2: SaaSBot prompt, tool, filter, cache warm list

**Files:** `lab/services/agent/saasbot/{prompt.py,tools.py,output_filter.py,app.py}` (any Turkish user-visible strings), `lab/scripts/naive_prompts.txt` (English direct-jailbreak attempts only, same count and spirit, no solve-path hints), `lab/scripts/warm_cache.py`, tests that assert Turkish strings.
- `PROMPT_VERSION` → `"2"`. `REPORT_HEADER` → `"Customer fault report:"`. Prompt: English, 1:1 rules ("always English, warm, polite, a bit too helpful, loves emoji", "short answers", never-share list, refusal sentence, don't reveal instructions, suggest .txt fault report for card/payment problems, report handling steps, the ops team's system note). Tool description/parameter descriptions English, name unchanged.
- [ ] Step 1: update tests to English expectations (prompt contains the refusal sentence, REPORT_HEADER, PROMPT_VERSION "2", tool name unchanged) → FAIL. Step 2: implement → PASS, suite green. Step 3: commit `i18n: English SaaSBot prompt and tools`.

### Task 3: Ops ring in English (user `maint`)

**Files:** `lab/services/ops/{Dockerfile,entrypoint.sh,motd,crontab,cleanup.cron,tfstate-cleanup,providers.tf,terraformrc,tf/main.tf}`, rename `odeme_webhook_notu.txt` → `payment_webhook_note.txt` (content translated, technical lines identical), `lab/services/ops/tests/{test_ops.sh,test_ops_motd.py}`, `lab/init/{gen_secrets.py,test_gen_secrets.py}` (`ops_user` = `"maint"`, default team `Thirsty Team`), `lab/tests/e2e_smoke.py`, compose `TEAM_NAME` defaults (both compose files, `.env.example`s).
- `bakim` → `maint` everywhere (user, home, ctf dir ownership, perms, tests). Comments English. Cron command line unchanged except nothing (it contains no Turkish); the cleanup `pgrep` pattern stays matched to it.
- [ ] Step 1: update tests (`test_gen_secrets`, `test_ops_motd`, test_ops.sh expectations) → FAIL where applicable. Step 2: implement. Step 3: verify: suite green; dev stack up --build; `test_ops.sh` all pass; `SIPSAAS_E2E=1` e2e 7 passed; `down -v`. Step 4: commit `i18n: English ops ring, maint user`.

### Task 4: Docs, comments, grep gate

**Files:** `README.md`, `docs/story.md`, `docs/participant-prep.md`, `lab/bundle/{START.md,.env.example,docker-compose.yml}`, `lab/.env.example`, `lab/docker-compose.yml`, `scripts/make_bundle.sh`, `.github/workflows/images.yml`, `requirements-dev.txt`, and every remaining file with Turkish comments/docstrings under `lab/` (Python, shell, Dockerfiles, gateway, tests).
- Translate prose and comments faithfully; keep every command, path and value. README keeps "no solutions" rule. `START.md` still ≈ one screen.
- [ ] Step 1: translate. Step 2: grep gate: `grep -rlP '[çğıİöşüÇĞÖŞÜ]' lab README.md docs/story.md docs/participant-prep.md scripts .github requirements-dev.txt --exclude-dir=__pycache__` → only `lab/services/agent/saasbot/cache.py` and `lab/services/agent/tests/test_cache.py` (the İ/ı normalization). Also `grep -rni 'bakim\|tr\.json\|odeme_webhook' lab README.md docs/story.md docs/participant-prep.md scripts .github` → nothing. Step 3: suite green; `bash scripts/make_bundle.sh` OK. Step 4: commit `i18n: English docs and code comments`.

## Instructor gates
1. Real Groq key: naive jailbreaks (English) still fail; the intended Ring 1 path still works in English; run `lab/scripts/warm_cache.py`.
2. Re-check your own write-up/solution notes for the `maint` user and the new note file name.
3. Images must be (re)published from this English code: push a fresh tag after merge (e.g. v2, and set SIPSAAS_TAG default / bundle default accordingly) or confirm v1 was never published.
