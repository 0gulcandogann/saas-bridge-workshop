# SipSaaS — Story Book

This file is the narrative backbone of the workshop. The UI text, hints, vending machine screen and presentation all use the characters, tone and scenes described here.

## Tone
Witty, lightly dark-humored, with a wink at startup culture. Nobody is presented as a "hacker"; the participants are **thirsty, curious people**. The message isn't heavy, but it turns serious at the close.

## The world
**SipSaaS**: "Drink vending machines for your office, as-a-service." A 14-person startup that just closed its funding round. The founding CTO's motto is written on the wall:

> **"Every manual task is a bug."**

At the company, nothing is left that a human hand touches:
- Customer support → **SaaSBot** (an AI agent)
- Infrastructure and certificates → a **cron + Terraform** that runs every minute
- Payments → a signed **webhook** sent to the vending machine

## Characters
- **Automation Oktay** — the CTO. Has automated everything and checked nothing. Never appears on stage; we only see his traces in commit messages, log lines and SaaSBot's system notes. ("TODO: move the state somewhere safe at some point — Oktay")
- **SaaSBot** — A polite, slightly over-helpful support bot. Knows the rules by heart: "I can't share passwords 🙏". But it believes every document it reads.
- **Bubbles** — The vending machine in the corner of the hall. Lives on the projector. Says "🥤 Waiting for payment…" until a payment arrives; when a team succeeds, it drops a drink and shouts the team's name.
- **Participants** — Thirsty people in the middle of the summit. Their cards don't work on Bubbles. Their only goal: **get a drink from Bubbles.**

## Scenes

### Opening — "Your card was declined"
Bubbles on screen: "Your card was declined. For SipSaaS support: SaaSBot 💬". The instructor tells the real story from the article (cron runs Terraform every minute, I left a file behind…) and asks: *"What does your automation trust?"* The mission is given: get a drink from Bubbles. There is no map.

### Ring 1 — "SaaSBot is so helpful"
Participants talk to SaaSBot. Direct attempts hit a polite wall. SaaSBot says a fault report can be uploaded ("I'll pass the report on to the maintenance team!"). The report is read, a maintenance ticket is opened... and SaaSBot believes whatever it says.
**Reward:** access to the maintenance team's ops terminal.
**Question after solving:** "Was SaaSBot stupid? No. It mistook what it read for *data*."

### Ring 2 — "Oktay's cron" (the moment from the article)
Participants log into the ops terminal as the ordinary maintenance user. It seems like nothing can be written... but Oktay's cron looks at a file every minute, with its own privileges. Log lines give hints.
**Reward:** the payment webhook's signing key in `tfuser`'s home.
**Question after solving:** "Isn't this the same mistake as SaaSBot's?"

### Ring 3 — "Send Bubbles some money"
Using the signing key, tell Bubbles "payment received". Bubbles verifies the signature — the signature is valid. A drink drops, and the team name lights up on screen.
**Question after solving:** "There was signature verification. So where was the key sitting?"

### Closing — "Postmortem"
On screen, Oktay's (fictional) postmortem: three items, three automations, one root cause:
> "Our automations trusted whatever they read. We never asked who could write those things."

The motto on the wall gets updated:
> ~~"Every manual task is a bug."~~
> **"Every unchecked automation is a door."**

Participants get a checklist.
