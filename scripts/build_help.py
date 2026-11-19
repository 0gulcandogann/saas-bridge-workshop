#!/usr/bin/env python3
"""Builds the in-lab copy of the participant guide ("Stuck?") served at http://localhost:8080/help.

Source of truth: guides/participant.html, guides/guide.css, guides/guide.js.
Output: lab/services/agent/static/help/ (committed; a test checks it is up to date).

    python3 scripts/build_help.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "guides"
OUT = ROOT / "lab" / "services" / "agent" / "static" / "help"


def render() -> dict[str, str]:
    page = (SRC / "participant.html").read_text(encoding="utf-8")
    page = (page
            .replace('href="../lab/services/agent/static/favicon.svg"', 'href="/favicon.svg"')
            .replace('href="guide.css"', 'href="/static/help/guide.css"')
            .replace('src="guide.js"', 'src="/static/help/guide.js"')
            .replace('<a href="index.html">NextBridge Workshop</a>', '<a href="/">NextBridge Summit \'26</a>'))
    css = (SRC / "guide.css").read_text(encoding="utf-8").replace("../lab/services/agent/static/fonts/", "/static/fonts/")
    js = (SRC / "guide.js").read_text(encoding="utf-8")
    for name, text in (("index.html", page), ("guide.css", css)):
        if "../lab/" in text:
            raise SystemExit(f"{name} still points into the repo")
    return {"index.html": page, "guide.css": css, "guide.js": js}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in render().items():
        (OUT / name).write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
