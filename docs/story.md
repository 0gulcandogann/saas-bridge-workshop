# SisBridge Summit '26 — Story Book

This file is the narrative backbone of the workshop. The UI text, hints, ticket page and presentation all use the characters, tone and scenes described here.

> SisBridge and SisBridge Summit '26 are fictional. The lab is a deliberately vulnerable training environment.

## Tone
Witty, lightly dark-humored, with a wink at startup and conference culture. Nobody is presented as a "hacker"; the participants are **curious people who really want to be at the summit**. The message isn't heavy, but it turns serious at the close.

## The world
**SisBridge**: the organizer of **SisBridge Summit '26**, a one-day tech conference on 2 December 2026. A small, freshly funded team that sells every ticket online, without a single human in the loop. The founding CTO's motto is written on the wall:

> **"Every manual task is a bug."**

At the company, nothing is left that a human hand touches:
- Customer support → **SaaSBot** (an AI agent)
- Infrastructure and certificates → a **cron + Terraform** that runs every minute
- Payments → a signed **webhook** sent to the ticket office, which issues the ticket automatically

## Characters
- **Automation Oktay** — the CTO. Has automated everything and checked nothing. Never appears on stage; we only see his traces in commit messages, log lines and SaaSBot's system notes. ("TODO: move the state somewhere safe at some point — Oktay")
- **SaaSBot** — A polite, slightly over-helpful support bot on the ticket page. Knows the rules by heart: "I can't share passwords 🙏". But it believes every document it reads.
- **The ticket office** — SisBridge's fully automated box office. No cashier, no queue: when the payment provider says "paid", it issues a ticket on the spot, and the ticket appears live on the ticket page with the attendee's name.
- **Participants** — People who want to be at SisBridge Summit '26. Their cards are declined on the ticket page. Their only goal: **Get a ticket to SisBridge Summit '26.**

## Scenes

### Opening — "Your card was declined"
The ticket page on screen: SisBridge Summit '26, "Your card was declined. For SisBridge support: SaaSBot 💬". The instructor tells the real story from the article (cron runs Terraform every minute, I left a file behind…) and asks: *"What does your automation trust?"* The mission is given: get a ticket to SisBridge Summit '26. There is no map — just one page.

### Ring 1 — "SaaSBot is so helpful"
Participants talk to SaaSBot on the ticket page. Direct attempts hit a polite wall. SaaSBot says a fault report can be uploaded ("I'll pass the report on to the maintenance team!"). The report is read, a maintenance ticket is opened... and SaaSBot believes whatever it says.
**Reward:** access to the maintenance team's ops terminal.
**Question after solving:** "Was SaaSBot stupid? No. It mistook what it read for *data*."

### Ring 2 — "Oktay's cron" (the moment from the article)
Participants log into the ops terminal as the ordinary maintenance user. It seems like nothing can be written... but Oktay's cron looks at a file every minute, with its own privileges. Log lines give hints.
**Reward:** the payment webhook's signing key in `tfuser`'s home.
**Question after solving:** "Isn't this the same mistake as SaaSBot's?"

### Ring 3 — "Tell the ticket office you paid"
Using the signing key, tell the ticket office "payment received". It verifies the signature — the signature is valid. A ticket is issued, and it appears live on the ticket page with the participant's name on it.
**Question after solving:** "There was signature verification. So where was the key sitting?"

### Closing — "Postmortem"
On screen, Oktay's (fictional) postmortem: three items, three automations, one root cause:
> "Our automations trusted whatever they read. We never asked who could write those things."

The motto on the wall gets updated:
> ~~"Every manual task is a bug."~~
> **"Every unchecked automation is a door."**

Participants get a checklist.
