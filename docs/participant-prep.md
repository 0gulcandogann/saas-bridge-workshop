# SisBridge Summit '26 Lab — Prep Guide (do this at home, before the event)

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

Bundle: <<BUNDLE_LINK>>

Extract the zip into a folder (`sisbridge-lab/`). It should contain three files: `docker-compose.yml`, `.env.example`, `START.md`. Mac Finder hides files that start with a dot, like `.env.example`; seeing only two files is normal.

On Windows, "Extract All" may create a folder inside a folder; find the folder that directly contains `docker-compose.yml`. All the commands below must be run in that folder.

**Opening a terminal in that folder:** on Windows 11, right-click an empty spot in the folder and choose "Open in Terminal"; on Mac, right-click the folder in Finder and choose Services → "New Terminal at Folder" (if you don't see it, enable it under System Settings → Keyboard → Keyboard Shortcuts → Services).

## 4. Download the images in advance

Open a terminal in the `sisbridge-lab/` folder and run:

```
docker compose pull
```

This can take a few minutes and downloads quite a lot of data; do it on your home connection.

## 5. Run it once to try it

1. Create and open the `.env` file from the terminal (copying it with Explorer/Finder often goes wrong: Notepad saves `.env.txt`, Explorer makes `.env - Copy.example`):
   - Mac/Linux: `cp .env.example .env` then `open -e .env` (any editor on Linux)
   - Windows (PowerShell): `copy .env.example .env` then `notepad .env`

   Type your key at the end of the `GROQ_API_KEY=` line and save.
2. `docker compose up -d`
3. Open http://localhost:8080/setup in your browser. If everything is green, you're ready.
4. If you like, clean up with `docker compose down -v`.

### Common problems

- If the `/setup` page says "no key" or "key not accepted": check that the `.env` file is really named `.env` (not `.env.txt`), that it is in the same folder as `docker-compose.yml`, and that there is no space or quote at the start/end of the key. After fixing it, run `docker compose up -d` again.
- `port is already allocated` error: remove the `#` at the start of the `SAASBOT_PORT`, `OPS_PORT`, `TICKETS_PORT` lines in `.env` and enter a free port number (e.g. `SAASBOT_PORT=8081`), then `docker compose up -d`. If you changed `SAASBOT_PORT`, open the page on that port instead of 8080 (e.g. http://localhost:8081/setup).
- `no configuration file provided` error: you're in the wrong folder; open a terminal in the folder that contains `docker-compose.yml`.
- `Cannot connect to the Docker daemon`: open Docker Desktop and wait for it to start fully.

If you get stuck anywhere, write to us before the event. See you there!
