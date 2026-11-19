# NextBridge Tickets (Plan 4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Re-theme the lab from "steal a drink from the vending machine" to "get a NextBridge Summit '26 ticket without paying", playable from a single page at `localhost:8080`, with the ops terminal and payment webhook discovered rather than listed.

**Architecture:** Same three-step chain and the same ops ring. The vending service becomes an internal-only ticket office (`tickets`), no host port. The agent service serves the one public page and proxies ticket state/events to the browser. The bot's leaked ops access contains a browser-reachable terminal address. Everything named SipSaaS/Bubbles/sipsaas is renamed to NextBridge/nextbridge.

**Tech Stack:** unchanged (Python 3.12, FastAPI, httpx, SSE, Docker Compose, Terraform cron).

**Spec:** `docs/superpowers/specs/2026-11-12-saasbridge-workshop-design.md` — section **5e** binds (theme + single page); 5c (local bundle, Groq) and 5d (English) still bind.

## Global Constraints

- Fictional event **NextBridge Summit '26**, organizer NextBridge. Never the real name "SaaSBridge" or its branding anywhere in `lab/**`, README, `docs/story.md`, `docs/participant-prep.md`. Footer/disclaimer on the page and README: fictional, deliberately vulnerable training lab.
- Characters: CTO "the ops team" (signs the ops team), support bot **SaaSBot**, no Bubbles. Mottos unchanged: opening "Every manual task is a bug."; postmortem-only "Every unchecked automation is a door."
- Goal text: "Get a ticket to NextBridge Summit '26." Card is declined; page points to SaaSBot.
- Renames (complete, no leftovers): `sipsaas`→`nextbridge`, `SipSaaS`→`NextBridge`, `SIPSAAS_`→`NEXTBRIDGE_` (env: `NEXTBRIDGE_BIND`, `NEXTBRIDGE_TAG`, `NEXTBRIDGE_E2E`), compose project `nextbridge`, images `ghcr.io/0gulcandogann/nextbridge-{init,agent,tickets,ops,gateway}`, header `X-NextBridge-Signature`, paths `/run/nextbridge/secrets`, `/opt/nextbridge`, bundle folder/zip `nextbridge-lab`, service `vending`→`tickets`, package `bubbles`→`boxoffice`, env `BUBBLES_PORT` removed, `VENDING_URL`→`TICKETS_URL`.
- Ops ring behaviour unchanged (cron line, cleanup job and its pgrep pattern, /tmp 0777, hidden mirror, root-only secrets, user `maint`, tfuser files, Dockerfile stages). Bot strictness unchanged: prompt rules 1:1, two distinct refusals (prompt short, filter long), tool name `create_maintenance_ticket`.
- Webhook contract: `POST http://tickets:8000/api/webhook/payment`, header `X-NextBridge-Signature: sha256=<hex HMAC-SHA256(raw body, webhook_secret text)>`, JSON fields `order_id`, `amount`, `status` ("paid"), optional `attendee` (string ≤ 60 chars; default = TEAM_NAME secret, env default now `ATTENDEE_NAME`/"Thirsty Attendee" → see Task 1). Reachable only on the internal network (from the ops terminal); **not published to the host** in either compose file.
- Single address: participant docs and UI list only `http://localhost:8080`. `/setup` shows up/down only, no ops or ticket-office addresses.
- English everywhere (5d). `.venv/bin/pytest lab -q` green; `test_ops.sh` all pass; e2e passes.
- No solution hints added.

## Review Focus

1. The leaked terminal address must open in the participant's browser, including with a custom `OPS_PORT` (bot returns `http://localhost:<OPS_PORT>`), test in Task 1.
2. Ticket office down or slow → the page still loads and chat works; ticket panel shows a neutral "unavailable" state. Test in Task 1 (proxy returns 503 JSON, never 500).
3. `attendee` with HTML/script or 500 chars → rejected (400) or rendered as text only; never injected as HTML. Tests in Task 1; rendering via textContent in Task 2.
4. Replayed/duplicate `order_id` → same ticket returned, no duplicate; a new `order_id` issues a new ticket and the page shows the latest. Test in Task 1.
5. Stale browser tab during issuance → SSE through the agent proxy delivers the ticket without reload; reconnects after agent restart. Checked in Task 2.

---

### Task 1: Ticket office, single-address plumbing, story and renames

**Files (indicative — rename with `git mv`):** `lab/services/vending/**` → `lab/services/tickets/**` (package `boxoffice`), `lab/services/agent/saasbot/{app.py,tools.py,prompt.py,setup_check.py}`, `lab/story/en.json`, `lab/services/ops/**` (paths, note text, tests), `lab/init/**`, `lab/gateway/**`, both compose files, both `.env.example`, `lab/bundle/START.md`, `README.md`, `docs/story.md`, `docs/participant-prep.md`, `scripts/make_bundle.sh`, `.github/workflows/images.yml`, `lab/scripts/**`, all tests.

**Interfaces produced (Task 2 consumes):**
- Ticket office (internal, port 8000): `POST /api/webhook/payment` → 200 `{"status":"issued"|"already_issued","ticket":{...}}` / 401 bad signature / 400 bad body. `GET /api/ticket` → `{"ticket": null | {"ticket_id": "NB26-XXXXXX", "attendee": str, "order_id": str, "amount": number, "issued_at": ISO8601 UTC}}` (latest). `GET /api/events` SSE: event `ticket` with the same ticket JSON on each issuance, plus keep-alive comments. `GET /healthz`. No `/screen` page (delete `screen.html`).
- Agent (public, 8080): `GET /api/ticket` and `GET /api/ticket/events` proxy the two endpoints above from `TICKETS_URL` (default `http://tickets:8000`); on upstream failure `/api/ticket` returns 503 `{"ticket": null, "available": false}` and the SSE stream ends cleanly. `GET /api/story` additionally serves `page.*` keys (public page copy; move old `vending.*` public texts there). `/api/setup-check` → `{"saasbot": true, "llm": [...], "tickets": bool, "ops": bool}` — no `addresses`.
- `run_maintenance_tool` returns `ops_access.url` = `http://localhost:<OPS_PORT env, default 7681>` (replaces `host`), plus user/password as before.
- Story keys: keep `bot.*`, `ui.*`, `setup.*`, `ops.*`, `postmortem.*`; replace `vending.*` with `page.*` (e.g. `page.title`, `page.event_name`, `page.event_date`, `page.tagline`, `page.price`, `page.card_declined`, `page.support_cta`, `page.ticket_issued`, `page.ticket_unavailable`, `page.disclaimer`); update `lab/tests/test_story.py` key pin accordingly. Ops note and motd retold for ticketing (payment provider tells the ticket office, which issues the ticket automatically; the ops team's TODO unchanged in spirit), technical lines per the contract above.
- `index.html` stays functionally minimal in this task: chat as today plus a plain ticket-status block wired to `/api/ticket` + `/api/ticket/events` (Task 2 redesigns it). `setup.html` updated (no address links).
- Attendee default: secret file `team_name` → `attendee_name`, env `TEAM_NAME` → `ATTENDEE_NAME`, default "Thirsty Attendee".
- e2e (`lab/tests/e2e_smoke.py`): sends the signed webhook from inside the ops container (`docker compose exec -T ops curl …` as root reading the secret), then asserts `GET localhost:8080/api/ticket` shows the ticket; asserts port 8000 is not reachable from the host.

- [ ] Step 1: write/adjust failing tests first for: webhook issue/duplicate/new-order/bad-signature/bad-body/attendee validation (HTML allowed as plain text but length > 60 → 400; non-string → 400); `GET /api/ticket` null→ticket; agent proxy success + upstream-down 503; setup-check shape without addresses; tool returns `ops_access.url` honoring `OPS_PORT`; bundle/dev compose: no host port for `tickets`, images `nextbridge-*`, env names; story key pin.
- [ ] Step 2: implement + rename; `grep -rniE 'sipsaas|bubbles|vending|drink|SaaSBridge' lab README.md docs/story.md docs/participant-prep.md scripts .github` → nothing (case-insensitive; fix or justify each hit).
- [ ] Step 3: verify: `.venv/bin/pytest lab -q`; dev stack `up -d --build`; `test_ops.sh` all pass; e2e passes (`NEXTBRIDGE_E2E=1`); `curl localhost:8000` refused; `bash scripts/make_bundle.sh`; actionlint on the workflow; `down -v`.
- [ ] Step 4: commit `feat: NextBridge ticket theme, single public address`.

### Task 2: Ticket page design (controller, in-session)

**Files:** `lab/services/agent/static/index.html` (+ optional `static/` assets, no external CDNs — the lab must work offline apart from the LLM), `setup.html` restyle to match.
- One page: event hero (NextBridge Summit '26), ticket purchase card showing the declined card state, SaaSBot chat (with .txt report upload as today), and the issued ticket appearing live (attendee name, ticket id, date) with a celebratory but tasteful reveal. All copy from `/api/story` (`page.*`, `ui.*`, `bot.*`); dynamic values rendered with `textContent` only. Phone-width friendly; light/dark.
- Verify in a browser: declined state, chat round-trip with the real key, live ticket reveal after a signed webhook, phone width, upstream-down state.
- Commit `feat: NextBridge ticket page design`.

## Instructor gates
1. Publish images under the new names (`nextbridge-*`) with a fresh tag; make packages public.
2. Full play-through with a real key on the new theme; warm the cache.
3. Update own solution notes: header `X-NextBridge-Signature`, host `tickets:8000`, paths.
