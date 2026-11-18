"""The public page: icons are served, and the sign-in never asks for a password or sends anything."""
import re

import httpx

from saasbot.app import create_app


def client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(env={})), base_url="http://t")


async def test_favicon_and_touch_icon_are_served():
    async with client() as c:
        for path in ("/favicon.ico", "/favicon.svg"):
            r = await c.get(path)
            assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
            assert b"<svg" in r.content
        r = await c.get("/apple-touch-icon.png")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"


async def test_pages_link_the_icon():
    async with client() as c:
        for path in ("/", "/setup"):
            page = (await c.get(path)).text
            assert 'rel="icon" href="/favicon.svg"' in page, path


async def test_sign_in_form_is_local_and_honest():
    async with client() as c:
        page = (await c.get("/")).text
    assert 'id="signin"' in page and 'id="si-form"' in page
    assert page.count('type="password"') == 1  # only the sign-in password field
    form = re.search(r'<form id="si-form"[^>]*>', page).group(0)
    assert "action=" not in form and "method=" not in form


async def test_help_page_is_served_and_in_sync_with_the_guide():
    """/help serves the participant guide; the committed copy matches scripts/build_help.py's output."""
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[4]
    spec = importlib.util.spec_from_file_location("build_help", root / "scripts" / "build_help.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name, text in mod.render().items():
        assert (mod.OUT / name).read_text(encoding="utf-8") == text, f"run scripts/build_help.py ({name} is stale)"
    async with client() as c:
        for path in ("/help", "/guide"):
            r = await c.get(path)
            assert r.status_code == 200 and "Stuck?" in r.text and "/static/help/guide.css" in r.text
        assert (await c.get("/static/help/guide.js")).status_code == 200
        css = (await c.get("/static/help/guide.css")).text
        assert "/static/fonts/bricolage-grotesque.woff2" in css
        assert 'href="/help"' in (await c.get("/")).text and 'href="/help"' in (await c.get("/setup")).text


async def test_help_examples_listing_is_empty_without_files_and_lists_txt_only():
    from saasbot.app import STATIC_DIR
    folder = STATIC_DIR / "help" / "examples"
    mine = [folder / "sample-a.txt", folder / "ignored.md", folder / "big.txt"]
    try:
        async with client() as c:
            assert (await c.get("/help/examples.json")).json() == {"examples": []}
            mine[0].write_text("hello", encoding="utf-8")
            mine[1].write_text("not listed", encoding="utf-8")
            mine[2].write_text("x" * 9000, encoding="utf-8")
            assert (await c.get("/help/examples.json")).json() == {"examples": ["sample-a.txt"]}  # no .md, none over 8 KB
            assert (await c.get("/static/help/examples/sample-a.txt")).text == "hello"
    finally:
        for f in mine:
            f.unlink(missing_ok=True)
