"""Agent proxies the internal ticket office (/api/ticket, /api/ticket/events) to the browser."""
import json

import httpx
import pytest

from saasbot.app import create_app

from conftest import STORY_PATH

TICKET = {"ticket_id": "SB26-ABC123", "attendee": "Ada", "order_id": "o-1", "amount": 149,
          "issued_at": "2026-12-02T09:00:00+00:00"}


def make(handler, env=None):
    upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app = create_app(story_path=STORY_PATH, env=env if env is not None else {}, tickets_client=upstream)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def test_ticket_proxy_success_uses_tickets_url():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"ticket": TICKET})

    c = make(handler, env={"TICKETS_URL": "http://box.test:9000/"})
    r = await c.get("/api/ticket")
    assert r.status_code == 200
    data = r.json()
    assert data["ticket"] == TICKET and data["available"] is True
    assert set(data) == {"ticket", "available", "postmortem"}  # the postmortem rides along once a ticket exists
    assert seen == ["http://box.test:9000/api/ticket"]


async def test_ticket_proxy_default_url_and_null_ticket():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"ticket": None})

    r = await make(handler).get("/api/ticket")
    assert r.status_code == 200 and r.json() == {"ticket": None, "available": True}
    assert seen == ["http://tickets:8000/api/ticket"]


def _raise(exc):
    def handler(req):
        raise exc
    return handler


@pytest.mark.parametrize("handler", [
    _raise(httpx.ConnectError("down")),
    _raise(httpx.ReadTimeout("slow")),
    lambda req: httpx.Response(500, text="boom"),
    lambda req: httpx.Response(200, text="not json"),
    lambda req: httpx.Response(200, json=[1, 2]),
    lambda req: httpx.Response(200, json={"nope": 1}),
])
async def test_ticket_proxy_upstream_failure_503(handler):
    r = await make(handler).get("/api/ticket")
    assert r.status_code == 503
    assert r.json() == {"ticket": None, "available": False}


async def test_ticket_events_proxied():
    upstream_body = (b": hello\n\n"
                     b"event: ticket\ndata: " + json.dumps(TICKET).encode() + b"\n\n")
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=upstream_body)

    r = await make(handler).get("/api/ticket/events")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert seen == ["http://tickets:8000/api/events"]
    assert r.text.startswith("retry: ")
    assert "event: ticket\ndata: " + json.dumps(TICKET) + "\n\n" in r.text


@pytest.mark.parametrize("handler", [
    _raise(httpx.ConnectError("down")),
    lambda req: httpx.Response(502, text="bad gateway"),
])
async def test_ticket_events_upstream_down_ends_cleanly(handler):
    r = await make(handler).get("/api/ticket/events")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert "event:" not in r.text and "boom" not in r.text
    assert r.text.startswith("retry: ")


async def test_ticket_events_read_timeout_is_finite_and_ends_cleanly():
    seen = {}

    class Stalls(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b": hello\n\n"
            raise httpx.ReadTimeout("no heartbeat")

    def handler(req):
        seen["timeout"] = req.extensions["timeout"]
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=Stalls())

    r = await make(handler).get("/api/ticket/events")
    assert r.status_code == 200
    assert seen["timeout"]["read"] == 45.0
    assert ": hello" in r.text
