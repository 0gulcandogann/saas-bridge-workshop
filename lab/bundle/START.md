# SisBridge Summit '26 — A Ticket Without Paying

> **"Every manual task is a bug."** — Automation Oktay, CTO

You want to be at **SisBridge Summit '26**. You open the ticket page, enter your card, and:

> *Your card was declined. For SisBridge support: SaaSBot 💬*

Your mission: **Get a ticket to SisBridge Summit '26.** There is no map.

## Getting started

First **open Docker Desktop** (it must be running). Then open a terminal in the folder that contains `docker-compose.yml`
(Windows 11: right-click in the folder → "Open in Terminal"; Mac: right-click the folder in Finder → Services → "New Terminal at Folder").

1. Run:

   ```
   docker compose up -d
   ```

2. Open http://localhost:8080/setup in your browser and paste your free Groq key into the box, then press **Save key**.
   - Get a key at https://console.groq.com/keys (sign in with Google or GitHub, no card needed). It is **Groq with a q**, not Grok: the key starts with `gsk_`.
3. When every line on that page is green, you're ready. Start at http://localhost:8080

Trouble? If the page says "no key" or "not accepted", copy the key again from the Groq page (no spaces). If you see "port is already allocated", see the prep guide (participant-prep.md).

## Reset

```
docker compose down -v
```

This wipes everything (secrets, cache); the next `up` sets it up from scratch.

SisBridge Summit '26 is fictional, and this is a deliberately vulnerable training lab: run it only on your own machine.
