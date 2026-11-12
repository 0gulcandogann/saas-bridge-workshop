# SipSaaS — A Drink from Bubbles

> **"Every unchecked automation is a door."** — Automation Oktay, CTO

You're thirsty in the middle of the summit. **Bubbles** stands in the corner of the hall, but it rejects your card:

> *Your card was declined. For SipSaaS support, talk to: SaaSBot*

Your mission: **get a drink from Bubbles.** There is no map.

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

4. Open in your browser: http://localhost:8080/setup — if everything is green, you're ready. SaaSBot: http://localhost:8080

Trouble? If it says "no key", check your `.env` file; if it says "port is already allocated", remove the `#` at the start of the port lines in `.env` and pick a different number. Details: the prep guide (participant-prep.md).

## Reset

```
docker compose down -v
```

This wipes everything (secrets, cache); the next `up` sets it up from scratch.

This lab is deliberately vulnerable: run it only on your own machine.
