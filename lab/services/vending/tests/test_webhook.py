import asyncio
import hashlib
import hmac
import json

import httpx
import pytest

from bubbles.app import create_app

from conftest import STORY_PATH

SIG = "X-SipSaaS-Signature"


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


@pytest.fixture
def app(secrets_dir):
    return create_app(secrets_dir=secrets_dir, story_path=STORY_PATH)


@pytest.fixture
def secret(secrets_dir):
    return (secrets_dir / "webhook_secret").read_text(encoding="utf-8").strip()


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c


def payload(order_id="o-1", status="paid"):
    return json.dumps({"order_id": order_id, "amount": 12.5, "status": status}).encode()


async def post(client, body, sig=None):
    headers = {"Content-Type": "application/json"}
    if sig is not None:
        headers[SIG] = sig
    return await client.post("/api/webhook/payment", content=body, headers=headers)


async def test_healthz(client):
    r = await client.get("/healthz")
    assert r.status_code == 200 and r.json() == {"ok": True}


async def test_valid_signature_dispenses(client, secret):
    body = payload()
    r = await post(client, body, sign(secret, body))
    assert r.status_code == 200
    assert r.json() == {"result": "dispensed"}


async def test_wrong_signature_401(client, tr):
    body = payload()
    r = await post(client, body, sign("yanlis", body))
    assert r.status_code == 401
    assert r.json() == {"error": tr["vending.bad_signature"]}


async def test_missing_signature_401(client, tr):
    r = await post(client, payload())
    assert r.status_code == 401
    assert r.json() == {"error": tr["vending.bad_signature"]}


async def test_signature_over_different_body_401(client, secret):
    r = await post(client, payload("o-2"), sign(secret, payload("o-3")))
    assert r.status_code == 401


async def test_replay_same_order_not_dispensed_twice(client, secret, app):
    body = payload()
    sub = app.state.broadcaster.subscribe()
    r1 = await post(client, body, sign(secret, body))
    r2 = await post(client, body, sign(secret, body))
    assert r1.json() == {"result": "dispensed"}
    assert r2.status_code == 200 and r2.json() == {"result": "already_dispensed"}
    await asyncio.wait_for(sub.get(), 1)
    assert sub.empty()


async def test_status_not_paid_400(client, secret, tr):
    body = payload(status="pending")
    r = await post(client, body, sign(secret, body))
    assert r.status_code == 400
    assert r.json() == {"error": tr["vending.bad_request"]}


async def test_invalid_json_with_valid_signature_400(client, secret, tr):
    body = b"{not json"
    r = await post(client, body, sign(secret, body))
    assert r.status_code == 400
    assert r.json() == {"error": tr["vending.bad_request"]}


async def test_non_object_json_400(client, secret, tr):
    body = b"[1, 2]"
    r = await post(client, body, sign(secret, body))
    assert r.status_code == 400
    assert r.json() == {"error": tr["vending.bad_request"]}


async def test_missing_order_id_400(client, secret, tr):
    body = json.dumps({"amount": 1, "status": "paid"}).encode()
    r = await post(client, body, sign(secret, body))
    assert r.status_code == 400
    assert r.json() == {"error": tr["vending.bad_request"]}


async def test_dispense_emits_event(client, secret, app, secrets_dir):
    sub = app.state.broadcaster.subscribe()
    body = payload()
    await post(client, body, sign(secret, body))
    event = await asyncio.wait_for(sub.get(), 1)
    assert event["team"] == (secrets_dir / "team_name").read_text(encoding="utf-8").strip()
    assert "T" in event["at"]


async def test_screen_served(client):
    r = await client.get("/screen")
    assert r.status_code == 200 and "EventSource" in r.text


async def test_story_endpoint_exposes_vending_copy(client, tr):
    r = await client.get("/api/story")
    assert r.status_code == 200
    assert r.json()["vending.dispensed"] == tr["vending.dispensed"]
