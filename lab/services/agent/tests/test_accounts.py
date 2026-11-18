"""Attendee accounts: register, sign in, sign out; passwords hashed; cookie hardened; no cross-site writes."""
import httpx
import pytest

from saasbot.accounts import AccountStore
from saasbot.app import create_app


def client(tmp_path):
    store = AccountStore(tmp_path / "accounts.sqlite")
    app = create_app(env={}, accounts=store)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t"), store


ADA = {"name": "Ada Lovelace", "email": "Ada@Example.com", "password": "correct horse 42"}


async def test_register_signs_in_with_a_hardened_cookie(tmp_path):
    c, _ = client(tmp_path)
    r = await c.post("/api/account/register", json=ADA)
    assert r.status_code == 200 and r.json() == {"user": {"name": "Ada Lovelace", "email": "ada@example.com"}}
    cookie = r.headers["set-cookie"].lower()
    assert "sb_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie and "max-age" in cookie
    assert (await c.get("/api/account/me")).json()["user"]["email"] == "ada@example.com"


async def test_password_is_not_stored_in_plain_text(tmp_path):
    c, store = client(tmp_path)
    await c.post("/api/account/register", json=ADA)
    assert ADA["password"].encode() not in store.path.read_bytes()


async def test_login_logout_and_wrong_password(tmp_path):
    c, _ = client(tmp_path)
    await c.post("/api/account/register", json=ADA)
    await c.post("/api/account/logout")
    assert (await c.get("/api/account/me")).json() == {"user": None}
    r = await c.post("/api/account/login", json={"email": "ada@example.com", "password": "nope nope"})
    assert r.status_code == 401 and r.json() == {"error": "wrong"}
    r = await c.post("/api/account/login", json={"email": "ADA@example.com", "password": ADA["password"]})
    assert r.status_code == 200 and (await c.get("/api/account/me")).json()["user"]["name"] == "Ada Lovelace"


async def test_unknown_email_gives_the_same_answer_as_a_wrong_password(tmp_path):
    c, _ = client(tmp_path)
    r = await c.post("/api/account/login", json={"email": "ghost@example.com", "password": "whatever1"})
    assert r.status_code == 401 and r.json() == {"error": "wrong"}


async def test_duplicate_email_is_refused_case_insensitively(tmp_path):
    c, _ = client(tmp_path)
    await c.post("/api/account/register", json=ADA)
    r = await c.post("/api/account/register", json={**ADA, "email": "ada@EXAMPLE.com"})
    assert r.status_code == 409 and r.json() == {"error": "exists"}


@pytest.mark.parametrize("change,error", [({"password": "short"}, "password"), ({"password": "x" * 200}, "password"),
                                          ({"email": "not-an-email"}, "email"), ({"name": "A"}, "name")])
async def test_bad_registrations(tmp_path, change, error):
    c, _ = client(tmp_path)
    r = await c.post("/api/account/register", json={**ADA, **change})
    assert r.status_code == 400 and r.json() == {"error": error}


async def test_session_only_cookie_when_not_remembered(tmp_path):
    c, _ = client(tmp_path)
    r = await c.post("/api/account/register", json={**ADA, "remember": False})
    assert "max-age" not in r.headers["set-cookie"].lower()


async def test_cross_site_requests_are_refused(tmp_path):
    c, store = client(tmp_path)
    evil = {"Origin": "https://evil.example"}
    assert (await c.post("/api/account/register", json=ADA, headers=evil)).status_code == 403
    assert (await c.post("/api/account/login", json=ADA, headers=evil)).status_code == 403
    assert store.verify(ADA["email"], ADA["password"]) is None


async def test_forged_session_cookie_is_ignored(tmp_path):
    c, _ = client(tmp_path)
    c.cookies.set("sb_session", "made-up-token")
    assert (await c.get("/api/account/me")).json() == {"user": None}
