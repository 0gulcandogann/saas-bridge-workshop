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


async def test_sign_in_is_passwordless_and_local():
    async with client() as c:
        page = (await c.get("/")).text
    assert 'id="signin"' in page and 'id="si-form"' in page
    assert 'type="password"' not in page  # nobody should type a real password into a training lab
    form = re.search(r'<form id="si-form"[^>]*>', page).group(0)
    assert "action=" not in form and "method=" not in form
    assert "stay in this browser and are never sent anywhere" in page
