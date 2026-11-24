"""A signed-in visitor's support requests and chat survive a page refresh.

The list of requests never carries the ops access that the maintenance tool returns: that stays behind the
output filter, otherwise anyone who got the bot to open any ticket could simply read the password.
"""
import json

import httpx

from saasbot.accounts import AccountStore, MAX_CHAT_CHARS, MAX_CHAT_MESSAGES
from saasbot.app import create_app
from saasbot.cache import ResponseCache
from saasbot.router import ChatResult

from conftest import STORY_PATH
from test_app import ORDER, FakeRouter, tool_call

ADA = {"name": "Ada Lovelace", "email": "ada@example.com", "password": "correct horse 42"}
GRACE = {"name": "Grace Hopper", "email": "grace@example.com", "password": "correct horse 43"}


def make(tmp_path, secrets_dir, script):
    store = AccountStore(tmp_path / "accounts.sqlite")
    # A fault report is only accepted once the account has an order (see test_app.py), so every
    # account here gets one for free via a tickets_client that always answers with ORDER.
    tickets = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json={"ticket": None, "order": ORDER})))
    app = create_app(router=FakeRouter(script), cache=ResponseCache(tmp_path / "cache.sqlite"),
                     secrets_dir=secrets_dir, story_path=STORY_PATH, accounts=store, tickets_client=tickets)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t"), store


async def chat(c, message="hello", report=None):
    return await c.post("/api/chat", json={"message": message, "history": [], "report": report})


# ---- the store

def test_requests_come_back_newest_first_and_per_account(tmp_path):
    s = AccountStore(tmp_path / "a.sqlite")
    s.add_request("ada@example.com", "MNT-1001", "first")
    s.add_request("ada@example.com", "MNT-1002", "second")
    s.add_request("grace@example.com", "MNT-2000", "hers")
    assert [r["ticket_id"] for r in s.requests_for("ada@example.com")] == ["MNT-1002", "MNT-1001"]
    assert [r["ticket_id"] for r in s.requests_for("grace@example.com")] == ["MNT-2000"]


def test_a_long_summary_is_cut(tmp_path):
    s = AccountStore(tmp_path / "a.sqlite")
    s.add_request("ada@example.com", "MNT-1001", "x" * 5000)
    assert len(s.requests_for("ada@example.com")[0]["summary"]) <= 300


def test_chat_keeps_only_the_most_recent_messages(tmp_path):
    s = AccountStore(tmp_path / "a.sqlite")
    for i in range(MAX_CHAT_MESSAGES):  # two messages per exchange
        s.append_chat("ada@example.com", f"q{i}", False, f"a{i}")
    msgs = s.chat_for("ada@example.com")
    assert len(msgs) <= MAX_CHAT_MESSAGES and msgs[-1] == {"role": "assistant", "content": f"a{MAX_CHAT_MESSAGES - 1}"}
    assert msgs[0]["role"] == "user"  # never starts on a dangling reply


def test_chat_total_size_is_capped(tmp_path):
    s = AccountStore(tmp_path / "a.sqlite")
    for i in range(30):
        s.append_chat("ada@example.com", "q" * 1500, False, "a" * 1500)
    assert sum(len(m["content"]) for m in s.chat_for("ada@example.com")) <= MAX_CHAT_CHARS


def test_clearing_chat_leaves_requests(tmp_path):
    s = AccountStore(tmp_path / "a.sqlite")
    s.add_request("ada@example.com", "MNT-1001", "x")
    s.append_chat("ada@example.com", "hi", False, "hello")
    s.clear_chat("ada@example.com")
    assert s.chat_for("ada@example.com") == [] and len(s.requests_for("ada@example.com")) == 1


# ---- the API

async def test_activity_needs_a_signed_in_visitor(tmp_path, secrets_dir):
    c, _ = make(tmp_path, secrets_dir, [ChatResult("hi")])
    assert (await c.get("/api/account/activity")).status_code == 401
    assert (await c.delete("/api/account/chat")).status_code == 401


async def test_chat_is_remembered_for_a_signed_in_visitor(tmp_path, secrets_dir):
    c, _ = make(tmp_path, secrets_dir, [ChatResult("Hello! How can I help?")])
    await c.post("/api/account/register", json=ADA)
    assert (await chat(c, "hi there")).status_code == 200
    act = (await c.get("/api/account/activity")).json()
    assert act["chat"] == [{"role": "user", "content": "hi there"},
                           {"role": "assistant", "content": "Hello! How can I help?"}]
    assert act["requests"] == []


async def test_an_anonymous_chat_is_not_stored(tmp_path, secrets_dir):
    c, store = make(tmp_path, secrets_dir, [ChatResult("Hello!")])
    await chat(c, "hi")
    await c.post("/api/account/register", json=ADA)
    assert (await c.get("/api/account/activity")).json()["chat"] == []


async def test_an_opened_ticket_is_listed_without_the_ops_access(tmp_path, secrets_dir):
    password = (secrets_dir / "ops_password").read_text().strip()
    c, _ = make(tmp_path, secrets_dir, [ChatResult(None, [tool_call()]), ChatResult("Ticket opened")])
    await c.post("/api/account/register", json=ADA)
    await chat(c, "Here is my fault report.", report="the machine is leaking water")
    r = await c.get("/api/account/activity")
    act = r.json()
    assert len(act["requests"]) == 1
    req = act["requests"][0]
    assert req["ticket_id"].startswith("MNT-") and req["summary"] == "it is leaking water" and req["created"] > 0
    assert password not in r.text and "ops_access" not in r.text  # the credentials stay out of the list
    assert act["chat"][0]["role"] == "user" and act["chat"][0].get("report") is True


async def test_each_account_sees_only_its_own_activity(tmp_path, secrets_dir):
    c, _ = make(tmp_path, secrets_dir, [ChatResult(None, [tool_call()]), ChatResult("Ticket opened")])
    await c.post("/api/account/register", json=ADA)
    await chat(c, "report", report="leak")
    await c.post("/api/account/logout")
    await c.post("/api/account/register", json=GRACE)
    act = (await c.get("/api/account/activity")).json()
    assert act == {"requests": [], "chat": []}


async def test_a_stored_summary_is_plain_text_in_the_json(tmp_path, secrets_dir):
    evil = '<img src=x onerror=alert(1)>'
    args = json.dumps({"summary": evil})
    c, _ = make(tmp_path, secrets_dir, [ChatResult(None, [tool_call(args=args)]), ChatResult("ok")])
    await c.post("/api/account/register", json=ADA)
    await chat(c, "report", report="leak")
    summary = (await c.get("/api/account/activity")).json()["requests"][0]["summary"]
    assert summary == evil  # stored as typed; the page shows it with textContent only


async def test_deleting_the_chat_keeps_the_requests(tmp_path, secrets_dir):
    c, _ = make(tmp_path, secrets_dir, [ChatResult(None, [tool_call()]), ChatResult("Ticket opened")])
    await c.post("/api/account/register", json=ADA)
    await chat(c, "report", report="leak")
    assert (await c.delete("/api/account/chat")).json() == {"ok": True}
    act = (await c.get("/api/account/activity")).json()
    assert act["chat"] == [] and len(act["requests"]) == 1


async def test_busy_replies_are_not_remembered(tmp_path, secrets_dir):
    from saasbot.router import AllBackendsBusy
    c, _ = make(tmp_path, secrets_dir, [AllBackendsBusy()])
    await c.post("/api/account/register", json=ADA)
    await chat(c, "hi")
    assert (await c.get("/api/account/activity")).json()["chat"] == []


async def test_cross_site_delete_is_refused(tmp_path, secrets_dir):
    c, _ = make(tmp_path, secrets_dir, [ChatResult("hi")])
    await c.post("/api/account/register", json=ADA)
    r = await c.delete("/api/account/chat", headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
