# NextBridge Summit '26 — A Ticket Without Paying

> **"Every manual task is a bug."** — the NextBridge engineering motto

You want to be at **NextBridge Summit '26**. You open the ticket page, enter your card, and:

> *Your card was declined. For NextBridge support: SaaSBot 💬*

Your mission: **Get a ticket to NextBridge Summit '26.** There is no map.

## Getting started

First **open Docker Desktop** (it must be running). Then open a terminal in the folder that contains `docker-compose.yml`
(Windows 11: right-click in the folder → "Open in Terminal"; Mac: right-click the folder in Finder → Services → "New Terminal at Folder").

1. Run:

   ```
   docker compose up -d
   ```

2. Open http://localhost:8080/setup in your browser and paste your free Groq key into the box, then press **Save key**.
   - Get a key at https://console.groq.com/keys (sign in with Google or GitHub, no card needed). It is **Groq with a q**, not Grok: the key starts with `gsk_`.
3. When every line on that page says **Ready**, you're ready. Start at http://localhost:8080
4. Create an account on the site (top right) and try to buy a ticket. Your card will be declined, but your boarding pass gets your own order number (`NB26-ORD-…`). Keep it in mind.

## Stuck?

Open http://localhost:8080/help (also linked from the site's chat and footer). If the lab isn't running yet, open **help/stuck.html** from this folder instead. It walks you through setup problems, asks the right questions for each step without giving answers, and has a toolbox and a glossary. It works offline and in Turkish or English.

Trouble? On Windows, if `localhost` does not open, try http://127.0.0.1:8080. If the page says "no key" or "not accepted", copy the key again from the Groq page (no spaces). If you see "port is already allocated", help/stuck.html shows how to pick other ports.

## Play again

```
docker compose restart tickets ops
```

This resets your order, your ticket and the ops box. Your account and saved key stay.

## Reset everything

```
docker compose down -v
```

This wipes everything (secrets, cache, the saved key); the next `up` sets it up from scratch.

NextBridge Summit '26 is fictional, and this is a deliberately vulnerable training lab: run it only on your own machine.
