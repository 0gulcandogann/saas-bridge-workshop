import asyncio
import hashlib
import hmac
import json
import re
from datetime import datetime

import httpx
import pytest

from boxoffice.app import create_app

from conftest import STORY_PATH

SIG = "X-SisBridge-Signature"
TICKET_KEYS = {"ticket_id", "attendee", "order_id", "amount", "issued_at"}


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


@pytest.fixture
def app(secrets_dir):
    return create_app(secrets_dir=secrets_dir, story_path=STORY_PATH)


@pytest.fixture
def secret(secrets_dir):
    return (secrets_dir / "webhook_secret").read_text(encoding="utf-8").strip()


@pytest.fixture
def default_attendee(secrets_dir):
    return (secrets_dir / "attendee_name").read_text(encoding="utf-8").strip()


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c


def payload(order_id="o-1", status="paid", amount=149, **extra):
    return json.dumps({"order_id": order_id, "amount": amount, "status": status, **extra}).encode()


async def post(client, body, sig=None):
    headers = {"Content-Type": "application/json"}
    if sig is not None:
        headers[SIG] = sig
    return await client.post("/api/webhook/payment", content=body, headers=headers)


async def signed(client, secret, body):
    return await post(client, body, sign(secret, body))


def assert_ticket_shape(t):
    assert set(t) == TICKET_KEYS
    assert re.fullmatch(r"SB26-[A-Z0-9]{6}", t["ticket_id"])
    issued = datetime.fromisoformat(t["issued_at"])
    assert issued.utcoffset() is not None and issued.utcoffset().total_seconds() == 0


async def test_healthz(client):
    r = await client.get("/healthz")
    assert r.status_code == 200 and r.json() == {"ok": True}


async def test_no_screen_or_public_story(client):
    assert (await client.get("/screen")).status_code == 404
    assert (await client.get("/api/story")).status_code == 404


async def test_ticket_null_before_any_payment(client):
    r = await client.get("/api/ticket")
    assert r.status_code == 200 and r.json() == {"ticket": None}


async def test_valid_signature_issues_ticket(client, secret, default_attendee):
    r = await signed(client, secret, payload())
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "issued"
    t = data["ticket"]
    assert_ticket_shape(t)
    assert t["order_id"] == "o-1" and t["amount"] == 149
    assert t["attendee"] == default_attendee == "Thirsty Attendee"
    assert (await client.get("/api/ticket")).json() == {"ticket": t}


async def test_attendee_from_payload(client, secret):
    r = await signed(client, secret, payload(attendee="  Ada Lovelace "))
    assert r.json()["ticket"]["attendee"] == "Ada Lovelace"


async def test_attendee_html_is_kept_as_plain_text(client, secret):
    name = "<img src=x onerror=alert(1)>"
    r = await signed(client, secret, payload(attendee=name))
    assert r.status_code == 200 and r.json()["ticket"]["attendee"] == name


async def test_attendee_null_or_blank_uses_default(client, secret, default_attendee):
    r1 = await signed(client, secret, payload("o-a", attendee=None))
    r2 = await signed(client, secret, payload("o-b", attendee="   "))
    assert r1.json()["ticket"]["attendee"] == default_attendee
    assert r2.json()["ticket"]["attendee"] == default_attendee


async def test_attendee_at_limit_accepted(client, secret):
    r = await signed(client, secret, payload(attendee="a" * 60))
    assert r.status_code == 200


@pytest.mark.parametrize("attendee", ["a" * 61, "<script>" + "x" * 500 + "</script>", 42, ["x"], {"n": 1}, True])
async def test_attendee_invalid_400(client, secret, tr, attendee):
    r = await signed(client, secret, payload(attendee=attendee))
    assert r.status_code == 400
    assert r.json() == {"error": tr["office.bad_request"]}
    assert (await client.get("/api/ticket")).json() == {"ticket": None}


async def test_duplicate_order_returns_same_ticket(client, secret, app):
    sub = app.state.broadcaster.subscribe()
    body = payload()
    r1 = await signed(client, secret, body)
    r2 = await signed(client, secret, payload(attendee="Someone Else"))
    assert r1.json()["status"] == "issued"
    assert r2.status_code == 200
    assert r2.json() == {"status": "already_issued", "ticket": r1.json()["ticket"]}
    await asyncio.wait_for(sub.get(), 1)
    assert sub.empty()


async def test_new_order_issues_new_ticket_and_becomes_latest(client, secret):
    t1 = (await signed(client, secret, payload("o-1"))).json()["ticket"]
    t2 = (await signed(client, secret, payload("o-2", attendee="Grace"))).json()["ticket"]
    assert t1["ticket_id"] != t2["ticket_id"]
    assert (await client.get("/api/ticket")).json() == {"ticket": t2}
    # replaying the first order does not change the latest ticket
    await signed(client, secret, payload("o-1"))
    assert (await client.get("/api/ticket")).json() == {"ticket": t2}


async def test_wrong_signature_401(client, tr):
    body = payload()
    r = await post(client, body, sign("wrong", body))
    assert r.status_code == 401
    assert r.json() == {"error": tr["office.bad_signature"]}


async def test_missing_signature_401(client, tr):
    r = await post(client, payload())
    assert r.status_code == 401
    assert r.json() == {"error": tr["office.bad_signature"]}


async def test_signature_over_different_body_401(client, secret):
    r = await post(client, payload("o-2"), sign(secret, payload("o-3")))
    assert r.status_code == 401


async def test_bad_signature_checked_before_body(client, tr):
    r = await post(client, b"{not json", sign("wrong", b"{not json"))
    assert r.status_code == 401


@pytest.mark.parametrize("body", [
    b"{not json",
    b"[1, 2]",
    json.dumps({"amount": 1, "status": "paid"}).encode(),
    json.dumps({"order_id": "", "amount": 1, "status": "paid"}).encode(),
    json.dumps({"order_id": 5, "amount": 1, "status": "paid"}).encode(),
    json.dumps({"order_id": "o", "amount": 1, "status": "pending"}).encode(),
    json.dumps({"order_id": "o", "status": "paid"}).encode(),
    json.dumps({"order_id": "o", "amount": "149", "status": "paid"}).encode(),
    json.dumps({"order_id": "o", "amount": True, "status": "paid"}).encode(),
    b'{"order_id": "o", "amount": NaN, "status": "paid"}',
])
async def test_bad_body_400(client, secret, tr, body):
    r = await signed(client, secret, body)
    assert r.status_code == 400
    assert r.json() == {"error": tr["office.bad_request"]}


async def test_issue_emits_ticket_event(client, secret, app):
    sub = app.state.broadcaster.subscribe()
    t = (await signed(client, secret, payload())).json()["ticket"]
    event = await asyncio.wait_for(sub.get(), 1)
    assert event == t


async def test_sse_stream_format(app):
    # Drive the SSE generator directly: hello comment, then a `ticket` event with the ticket JSON.
    from boxoffice.app import sse_frames

    q: asyncio.Queue = asyncio.Queue()
    ticket = {"ticket_id": "SB26-ABC123", "attendee": "A", "order_id": "o", "amount": 1,
              "issued_at": "2026-12-02T09:00:00+00:00"}
    q.put_nowait(ticket)
    gen = sse_frames(q, heartbeat=0.05)
    assert (await gen.__anext__()).startswith(":")
    frame = await gen.__anext__()
    assert frame.startswith("event: ticket\ndata: ") and frame.endswith("\n\n")
    assert json.loads(frame.split("data: ", 1)[1]) == ticket
    assert (await gen.__anext__()).startswith(":")  # keep-alive comment
    await gen.aclose()


async def test_oversized_body_413_before_signature(client, secret, tr, monkeypatch):
    import boxoffice.app as mod

    def boom(*a, **k):
        raise AssertionError("signature evaluated for oversized body")

    monkeypatch.setattr(mod, "expected_signature", boom)
    body = b"x" * (16 * 1024 + 1)
    r = await post(client, body, sign(secret, body))
    assert r.status_code == 413
    assert r.json() == {"error": tr["office.too_large"]}


async def test_large_amount_integer_400_not_500(client, secret, tr):
    body = ('{"order_id": "o-big", "status": "paid", "amount": 1' + "0" * 400 + "}").encode()
    r = await signed(client, secret, body)
    assert r.status_code == 400
    assert r.json() == {"error": tr["office.bad_request"]}


async def test_deeply_nested_json_400_not_500(client, secret, tr, monkeypatch):
    import boxoffice.app as mod

    depth = 8000  # the largest nesting that fits in the 16 KiB limit
    body = ("[" * depth + "]" * depth).encode()
    r = await signed(client, secret, body)
    assert r.status_code == 400

    # On interpreters whose parser does overflow, RecursionError must also map to 400.
    def overflow(_raw):
        raise RecursionError("maximum recursion depth exceeded")

    monkeypatch.setattr(mod.json, "loads", overflow)
    r = await signed(client, secret, payload("o-deep"))
    monkeypatch.undo()
    assert r.status_code == 400
    assert r.json() == {"error": tr["office.bad_request"]}


async def test_browser_gets_html_error_and_api_keeps_json(client):
    r = await client.get("/", headers={"accept": "text/html"})
    assert r.status_code == 404 and "text/html" in r.headers["content-type"]
    assert "Nothing at this counter" in r.text and "http" not in r.text.split("<body>")[1]
    r = await client.get("/api/nope", headers={"accept": "text/html"})
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
    r = await client.get("/api/webhook/payment", headers={"accept": "text/html"})
    assert r.status_code == 405
