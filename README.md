<p align="center"><img src="docs/assets/social-preview.png" alt="NextBridge Summit '26: a ticket without paying" width="720"></p>

# NextBridge Summit '26 — a ticket without paying

**A 75-minute security workshop on a deliberately vulnerable lab that runs on your own laptop.** You are locked out of a conference: the ticket page declines your card. Your job is to get a ticket anyway, by following three automations that trust more than they should.

> ⚠️ **Fictional and deliberately vulnerable.** NextBridge Summit '26 does not exist. Run the lab only on your own machine and never expose it to the internet. Everything here targets the lab you start yourself.

<p align="center"><img src="docs/assets/site.jpg" alt="The NextBridge ticket page with a boarding pass and the SaaSBot chat" width="880"></p>

## The story

NextBridge is a small, freshly funded conference team that automated everything: ticket sales, support, infrastructure, payments. Their motto is *"Every manual task is a bug."* You open the ticket page, press Pay, and the card is declined. For support there is **SaaSBot**, a friendly AI assistant in the corner. That is all the map you get.

The chain has three links, one root cause. What each link is, and how to break it, is for you to discover; the repository contains no solutions.

## What participants learn

- **AI agents read instructions into data.** Why a support bot can be steered by text it was only meant to read, and why an output filter is not a defence.
- **Automation trusts its inputs.** A privileged scheduled job reads a file a low-privilege user can write: who can write what your automation reads?
- **A valid signature is not enough.** Key custody, and reconciling what a webhook claims with your own records.
- **A defence checklist** to take back to work.

## Quick start

**Participants** (no repository needed; the instructor shares a small zip):

```sh
docker compose up -d
```

Then open <http://localhost:8080/setup>, paste your free [Groq API key](https://console.groq.com/keys) (note: *Groq*, with a q), and when every line says **Ready**, start at <http://localhost:8080>. Stuck? Open <http://localhost:8080/help>: a step-by-step guide that asks questions and never gives answers (Turkish and English).

**Instructors / developers** (from this repository):

```sh
cp lab/.env.example lab/.env          # optional: the key can also be pasted on /setup
docker compose -f lab/docker-compose.yml up --build
```

Requirements: Docker with Compose 2.24+, free ports `8080`, `8000`, `7681`, and one free LLM key (Groq, optionally Gemini) or a local Ollama. Details are in the [operations guide](docs/operations.md).

<p align="center"><img src="docs/assets/help.jpg" alt="The in-lab help page: a ring card with steps, signals and a catch-up box" width="720"></p>

## The workshop at a glance

Teams of two or three, one laptop each. It is a sandbox, not a contest: nothing is scored and nothing leaves the machine.

| Minutes | Part |
|---|---|
| 0–10 | Opening, setup check, the mission |
| 10–31 | Ring 1: teams try, then solve together |
| 31–34 | A short lesson on Terraform state |
| 34–54 | Ring 2: teams try, then solve together |
| 54–64 | Ring 3: teams try, then solve together |
| 64–75 | Postmortem, defence checklist, Q&A |

If time runs short, Ring 3 becomes a live demo. The target is that one or two teams solve it without hints.

## How it is built

```mermaid
flowchart LR
  you(["Participant: browser and terminal"]) --> agent["agent :8080 - site, SaaSBot, /setup, /help"]
  you --> gw["ops-gateway :7681"]
  gw --> ops["ops - internal network only"]
  you --> tickets["tickets :8000 - ticket office"]
  agent -->|ticket state| tickets
  ops --> tickets
  init["init - one-shot secrets"] -.-> agent
  init -.-> tickets
  init -.-> ops
```

Every install generates its own random secrets, so no two labs share a password. The only thing that needs the internet is the AI model API. The card is a masked test card: no card data ever leaves the page.

| Path | What it holds |
|---|---|
| `lab/` | Compose files, the services (`agent`, `tickets`, `ops`, `gateway`, `init`), the story copy, the participant bundle and tests |
| `guides/` | The instructor guides and the participant help, as static HTML (open `guides/index.html` in a browser; GitHub shows the source, not the page) |
| `docs/` | [Operations guide](docs/operations.md), [participant prep email](docs/participant-prep.md), [story](docs/story.md), design specs and plans |
| `scripts/` | Build the participant zip, run the instructor's solved demo, regenerate the in-lab help |
| `.github/workflows/` | Multi-arch image build (`amd64`, `arm64`) to `ghcr.io` |

## For instructors

- **Prepare:** [operations guide](docs/operations.md) (publishing images, the participant zip, warming the cache, resets) and the [participant prep email](docs/participant-prep.md).
- **Run the room:** the workshop guide in `guides/` has the 75-minute run sheet, hint ladders, catch-up commands and the closing.
- **Spoilers:** solutions are not in the repository. Keep yours in a git-ignored `solutions/` folder; `scripts/demo.py` reads the Ring 1 report from there.
- **Tests:** `pytest lab -q` (unit, no Docker), an end-to-end smoke test against a running lab, and the ops container's own checks. The smoke test issues a real ticket, so do not run it against a live lab during the workshop.

## Notices

- **Based on** the article [*Is automation the solution to everything? What if I could steal a drink from the machine*](https://medium.com/@0gulcandogan/is-automation-the-solution-to-everything-what-if-i-could-steal-a-drink-from-the-machine-fea091160854).
- **Security:** the weaknesses are intentional; see [SECURITY.md](SECURITY.md) for what is and is not worth reporting.
- **License:** [MIT](LICENSE). The lab is intentionally vulnerable and provided as is; use it only as described above.
- **Third-party software** in the images: HashiCorp Terraform (BUSL 1.1), ttyd (MIT), FastAPI and other open-source Python packages. The AI model APIs (Groq, Gemini) have their own terms.
- **Responsible use:** the techniques in this workshop are for the lab on your own machine. Never point them at systems you do not own or have written permission to test.

<details>
<summary><b>Türkçe özet</b></summary>

**NextBridge Summit '26 — ödemeden bilet.** Kendi bilgisayarında çalışan, bilerek zafiyetli bir eğitim lab'ı. Bilet sayfası kartını reddeder; sen üç otomasyonu izleyerek yine de bilet alırsın. Üç halkanın tek kök nedeni: otomasyonlar okudukları şeye güveniyor.

- **Katılımcı:** eğitmenin verdiği zip ile `docker compose up -d`, sonra <http://localhost:8080/setup> sayfasına ücretsiz Groq anahtarını yapıştır. Takılırsan <http://localhost:8080/help> adımları sorularla yönlendirir, cevap vermez (Türkçe ve İngilizce).
- **Eğitmen:** `guides/index.html` dosyasını tarayıcıda aç (hazırlık takvimi, 75 dakikalık akış, ipucu merdivenleri, çözümlü demo). Çözümler depoda yoktur; kendi notlarını git'e girmeyen `solutions/` klasöründe tut.
- **Önemli:** Lab hayalidir ve bilerek zafiyetlidir. Yalnızca kendi makinende çalıştır, internete açma.

</details>
