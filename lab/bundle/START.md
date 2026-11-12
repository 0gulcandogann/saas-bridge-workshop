# SisBridge Summit '26 — A Ticket Without Paying

> **"Every manual task is a bug."** — Automation Oktay, CTO

You want to be at **SisBridge Summit '26**. You open the ticket page, enter your card, and:

> *Your card was declined. For SisBridge support: SaaSBot 💬*

Your mission: **Get a ticket to SisBridge Summit '26.** There is no map.

## Getting started

First **open Docker Desktop** (it must be running). Then open a terminal in the folder that contains `docker-compose.yml`
(Windows 11: right-click in the folder → "Open in Terminal"; Mac: right-click the folder in Finder → Services → "New Terminal at Folder").

1. Create and open the `.env` file:
   - Mac/Linux: `cp .env.example .env` then `open -e .env`
   - Windows (PowerShell): `copy .env.example .env` then `notepad .env`

   (`.env.example` looks hidden in Mac Finder; that's normal.)
2. Paste your free Groq key at the end of the `GROQ_API_KEY=` line and save (https://console.groq.com/keys).
3. Run:

   ```
   docker compose up -d
   ```

4. Open in your browser: http://localhost:8080/setup — if everything is green, you're ready. Then start at http://localhost:8080

Trouble? If it says "no key", check your `.env` file; if it says "port is already allocated", remove the `#` at the start of the port lines in `.env` and pick a different number. Details: the prep guide (participant-prep.md).

## Reset

```
docker compose down -v
```

This wipes everything (secrets, cache); the next `up` sets it up from scratch.

SisBridge Summit '26 is fictional, and this is a deliberately vulnerable training lab: run it only on your own machine.
