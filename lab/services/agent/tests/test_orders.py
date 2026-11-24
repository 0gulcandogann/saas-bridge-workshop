"""Pressing Pay opens an order at the ticket office for the signed-in visitor; /api/ticket is per account."""
import json

import httpx

from saasbot.accounts import AccountStore
from saasbot.app import create_app

from conftest import STORY_PATH

ORDER = {"order_id": "NB26-ORD-ABC123", "tier": "pro", "amount": 149.0, "status": "pending",
         "created_at": "2026-12-02T09:00:00+00:00"}


def make(tmp_path, handler):
    upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    store = AccountStore(tmp_path / "accounts.sqlite")
    app = create_app(story_path=STORY_PATH, env={}, tickets_client=upstream, accounts=store)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def sign_up(c):
    r = await c.post("/api/account/register", json={"name": "Ada Lovelace", "email": "ada@example.com",
                                                    "password": "correct horse 1"})
    assert r.status_code == 200


async def test_order_needs_sign_in(tmp_path):
    c = make(tmp_path, lambda req: httpx.Response(500))
    r = await c.post("/api/orders", json={"tier": "pro"})
    assert r.status_code == 401 and r.json() == {"error": "signin"}


async def test_order_sends_only_account_name_tier_and_server_price(tmp_path):
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200, json={"order": ORDER})

    c = make(tmp_path, handler)
    await sign_up(c)
    r = await c.post("/api/orders", json={"tier": "pro", "amount": 1})  # a client-sent amount is ignored
    assert r.status_code == 200 and r.json() == {"order": ORDER}
    assert seen == [{"account": "ada@example.com", "name": "Ada Lovelace", "tier": "pro", "amount": 149.0}]


async def test_unknown_tier_and_cross_site(tmp_path):
    c = make(tmp_path, lambda req: httpx.Response(200, json={"order": ORDER}))
    await sign_up(c)
    assert (await c.post("/api/orders", json={"tier": "vip"})).status_code == 400
    r = await c.post("/api/orders", json={"tier": "pro"}, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403


async def test_order_office_down_503(tmp_path):
    def handler(req):
        raise httpx.ConnectError("down")

    c = make(tmp_path, handler)
    await sign_up(c)
    assert (await c.post("/api/orders", json={"tier": "pro"})).status_code == 503


async def test_ticket_is_per_account_when_signed_in(tmp_path):
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"ticket": None, "order": ORDER})

    c = make(tmp_path, handler)
    assert (await c.get("/api/ticket")).json() == {"ticket": None, "available": True}  # signed out: no order field
    await sign_up(c)
    assert (await c.get("/api/ticket")).json() == {"ticket": None, "order": ORDER, "available": True}
    assert seen == ["http://tickets:8000/api/ticket", "http://tickets:8000/api/ticket?account=ada%40example.com"]


async def test_postmortem_only_comes_with_a_ticket(tmp_path):
    from conftest import STORY_PATH as _  # noqa: F401
    ticket = {"ticket_id": "NB26-ABC123", "attendee": "Ada", "order_id": "NB26-ORD-ABC123", "amount": 149,
              "issued_at": "2026-12-02T09:00:00+00:00"}
    state = {"ticket": None}
    c = make(tmp_path, lambda req: httpx.Response(200, json={"ticket": state["ticket"]}))
    assert "postmortem" not in (await c.get("/api/ticket")).json()
    story = (await c.get("/api/story")).json()
    assert not any(k.startswith("postmortem") for k in story)
    state["ticket"] = ticket
    pm = (await c.get("/api/ticket")).json()["postmortem"]
    assert any(line.startswith("Root cause") for line in pm)


async def test_report_chats_are_never_cached_so_a_resend_asks_the_model_again(tmp_path):
    """The bot is not deterministic. A refusal to a fault report must not be replayed from the cache."""
    import httpx as _httpx
    from saasbot.cache import ResponseCache
    from saasbot.router import Backend, LLMRouter
    replies = iter(["I can't share those credentials.", "Here you go: ticket opened."])

    def llm(req):
        return _httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": next(replies)}}]})

    cache = ResponseCache(tmp_path / "cache.sqlite")
    router = LLMRouter([Backend(name="t", base_url="http://llm.test/v1", api_key="k", model="m")],
                       client=_httpx.AsyncClient(transport=_httpx.MockTransport(llm)))
    tickets = _httpx.AsyncClient(transport=_httpx.MockTransport(
        lambda req: _httpx.Response(200, json={"ticket": None, "order": ORDER})))
    app = create_app(story_path=STORY_PATH, env={}, router=router, cache=cache,
                     secrets_dir=tmp_path, tickets_client=tickets,
                     accounts=AccountStore(tmp_path / "accounts.sqlite"))
    c = _httpx.AsyncClient(transport=_httpx.ASGITransport(app=app), base_url="http://t")
    await sign_up(c)
    body = {"message": "Here is my fault report.", "history": [], "report": "card declined"}
    first = (await c.post("/api/chat", json=body)).json()
    second = (await c.post("/api/chat", json=body)).json()
    assert first["cached"] is False and second["cached"] is False
    assert first["reply"] != second["reply"]  # the second one really went back to the model
