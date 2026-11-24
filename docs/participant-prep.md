# NextBridge Summit '26 Lab: Prep Guide (do this at home, before the event)

Hi! To avoid losing time at the event, complete the steps below **in advance, at home**. The venue Wi-Fi is shared by everyone and the images are large; downloading them there would be very slow.

## 1. Install Docker Desktop

- **Windows:** Docker Desktop must be installed with the **WSL 2** backend (the "Use WSL 2" option is checked by default during setup).
- **Mac:** Apple Silicon (M1/M2/M3...) machines are supported directly, nothing extra is needed.
- **Linux:** Docker Engine + the Compose plugin.
- Docker Compose v2 is required: `docker compose` (not the hyphenated `docker-compose`).

Docker Desktop must be open and running. After installing, verify in a terminal that the `docker compose version` command works.

## 2. Free Groq account and key

1. Go to https://console.groq.com and sign in with Google or GitHub (no credit card needed).
2. On https://console.groq.com/keys click **Create API Key** and copy the key somewhere.
3. Don't share the key with anyone.

## 3. Download the bundle

Bundle: https://github.com/0gulcandogann/saas-bridge-workshop/releases/latest/download/nextbridge-lab.zip

Extract the zip into a folder (`nextbridge-lab/`). It should contain three files: `docker-compose.yml`, `.env.example`, `START.md`. Mac Finder hides files that start with a dot, like `.env.example`; seeing only two files is normal.

On Windows, "Extract All" may create a folder inside a folder; find the folder that directly contains `docker-compose.yml`. All the commands below must be run in that folder.

**Opening a terminal in that folder:** on Windows 11, right-click an empty spot in the folder and choose "Open in Terminal"; on Mac, right-click the folder in Finder and choose Services → "New Terminal at Folder" (if you don't see it, enable it under System Settings → Keyboard → Keyboard Shortcuts → Services).

## 4. Download the images in advance

Open a terminal in the `nextbridge-lab/` folder and run:

```
docker compose pull
```

This can take a few minutes and downloads quite a lot of data; do it on your home connection.

## 5. Run it once to try it

1. `docker compose up -d`
2. Open http://localhost:8080/setup in your browser, paste your free Groq key into the box and press **Save key**. The page checks the key right away. (No file editing needed.)
3. If everything is green, you're ready.
4. If you like, clean up with `docker compose down -v` (this also forgets the saved key).

### Common problems

- If the `/setup` page says "not accepted": copy the key again from the Groq page, with no space at the start or end. It must be a **Groq** key (Groq with a q) that starts with `gsk_`; a Grok key from x.ai starts with `xai-` and will not work.
- If the key box says it could not reach Groq: check your internet connection and try again.
- `port is already allocated` error: create the `.env` file (Mac/Linux: `cp .env.example .env` then `open -e .env`; Windows PowerShell: `copy .env.example .env` then `notepad .env`), remove the `#` at the start of the `SAASBOT_PORT`, `OPS_PORT`, `TICKETS_PORT` lines and enter a free port number (e.g. `SAASBOT_PORT=8081`), then `docker compose up -d`. If you changed `SAASBOT_PORT`, open the page on that port instead of 8080 (e.g. http://localhost:8081/setup).
- `no configuration file provided` error: you're in the wrong folder; open a terminal in the folder that contains `docker-compose.yml`.
- `Cannot connect to the Docker daemon`: open Docker Desktop and wait for it to start fully.

If you get stuck anywhere, write to us before the event. See you there!
