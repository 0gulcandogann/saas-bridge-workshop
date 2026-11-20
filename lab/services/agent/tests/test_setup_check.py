import httpx
import pytest

from saasbot.app import create_app
from saasbot.router import Backend
from saasbot.setup_check import probe_backend

from conftest import STORY_PATH

B = Backend("groq:m", "https://h.test/v1", "m", "k-secret")


async def probe(handler):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return await probe_backend(B, client)


def status(code, text=""):
    return lambda req: httpx.Response(code, text=text)


async def test_probe_ok():
    seen = {}

    def handler(req):
        seen["auth"] = req.headers["authorization"]
        seen["url"] = str(req.url)
        seen["body"] = req.content
        return httpx.Response(200, json={"choices": []})

    assert await probe(handler) == "ok"
    assert seen["auth"] == "Bearer k-secret"
    assert seen["url"] == "https://h.test/v1/chat/completions"
    assert b'"max_tokens":16' in seen["body"].replace(b" ", b"")


async def test_probe_401_invalid():
    assert await probe(status(401)) == "invalid_key"


async def test_probe_gemini_400_api_key_invalid():
    body = ('{"error":{"message":"API key not valid. Please pass a valid API key.",'
            '"status":"INVALID_ARGUMENT"}}')
    assert await probe(status(400, body)) == "invalid_key"


async def test_probe_400_other_is_error():
    assert await probe(status(400, '{"error":"bad request"}')) == "error"


async def test_probe_429():
    assert await probe(status(429)) == "rate_limited"


async def test_probe_404():
    assert await probe(status(404)) == "model_not_found"


async def test_probe_timeout_unreachable():
    def handler(req):
        raise httpx.ConnectTimeout("t")

    assert await probe(handler) == "unreachable"


def make_app(env, handler=None):
    def default(req):
        if req.url.path == "/healthz":
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(200, json={"choices": []})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler or default))

    app = create_app(story_path=STORY_PATH, env=env, setup_client=client)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def test_setup_check_no_key():
    c = make_app({})
    r = await c.get("/api/setup-check")
    data = r.json()
    assert data["llm"] == []
    assert data["saasbot"] is True and data["tickets"] is True and data["ops"] is True
    assert "api_key" not in r.text


async def test_setup_check_with_key_never_leaks():
    c = make_app({"GROQ_API_KEY": "gsk_supersecret"})
    r = await c.get("/api/setup-check")
    assert len(r.json()["llm"]) == 3
    assert {x["status"] for x in r.json()["llm"]} == {"ok"}
    assert "gsk_supersecret" not in r.text and "api_key" not in r.text


async def test_setup_check_down_services():
    def handler(req):
        raise httpx.ConnectError("x")

    c = make_app({}, handler=handler)
    data = (await c.get("/api/setup-check")).json()
    assert data["tickets"] is False and data["ops"] is False


async def test_setup_check_shape_has_no_addresses():
    c = make_app({"SAASBOT_PORT": "9090", "OPS_PORT": "9091"})
    r = await c.get("/api/setup-check")
    assert set(r.json()) == {"saasbot", "llm", "tickets", "ops", "key_source"}
    for leak in ("localhost", "9091", "7681", "8000", "http"):
        assert leak not in r.text, leak


async def test_setup_check_probes_tickets_url():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"ok": True})

    c = make_app({"TICKETS_URL": "http://box.test:9000/"}, handler=handler)
    assert (await c.get("/api/setup-check")).json()["tickets"] is True
    assert "http://box.test:9000/healthz" in seen


async def test_setup_story_public_only():
    c = make_app({})
    data = (await c.get("/api/story")).json()
    assert "setup.llm.invalid_key" in data and "setup.title" in data


async def test_setup_page_served():
    c = make_app({})
    r = await c.get("/setup")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")


async def test_setup_check_ops_requires_http_200_from_upstream():
    # Forwarder is up but ops is not: the client connection is closed -> ops false.
    def handler(req):
        if req.url.host == "ops-gateway":
            raise httpx.RemoteProtocolError("Server disconnected without sending a response")
        return httpx.Response(200, json={"ok": True})

    c = make_app({}, handler=handler)
    data = (await c.get("/api/setup-check")).json()
    assert data["ops"] is False and data["tickets"] is True


async def test_setup_check_ops_non_200_is_false():
    def handler(req):
        if req.url.host == "ops-gateway":
            return httpx.Response(502)
        return httpx.Response(200, json={"ok": True})

    c = make_app({}, handler=handler)
    assert (await c.get("/api/setup-check")).json()["ops"] is False


async def test_page_font_is_served_locally():
    """The page works offline: its display font ships with the app, no CDN."""
    transport = httpx.ASGITransport(app=create_app(env={}))
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        r = await c.get("/static/fonts/bricolage-grotesque.woff2")
        page = (await c.get("/")).text
    assert r.status_code == 200 and r.content[:4] == b"wOF2"
    assert "https://" not in page and "http://" not in page.replace("http://www.w3.org", "")


async def test_checkout_never_posts_card_data():
    """The fake checkout is client-side only: a pre-filled, masked test card, no card inputs, no network call that could carry data."""
    import re
    transport = httpx.ASGITransport(app=create_app(env={}))
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        page = (await c.get("/")).text
    form = re.search(r'<form id="co-form"[^>]*>', page).group(0)
    assert "action=" not in form and "method=" not in form
    assert "This is a test card" in page and "never leave this page" in page
    assert "4xxx xxxx xxxx xxx2" in page  # only the first and last digit of the test card are ever shown
    assert "4242 4242 4242 4242" not in page and "4242" not in page  # the full number is not in the page at all
    assert 'name="card"' not in page and 'id="co-card"' not in page  # nothing to type a card into
    fetched = set(re.findall(r'fetch\(\s*"([^"]+)"', page))
    assert fetched <= {"/api/story", "/api/chat", "/api/ticket", "/api/account/me", "/api/account/activity",
                       "/api/account/chat", "/api/setup-check"}, fetched
    # Pay posts only the fare to /api/orders (see test_orders): no name, email or card leaves the page.
    assert re.search(r'api\("/api/orders", \{ tier: tierSel.value \}\)', page)
    endpoints = set(re.findall(r'"(/api/[^"]+)"', page))  # every API path the page knows about
    assert endpoints <= {"/api/story", "/api/chat", "/api/ticket", "/api/ticket/events", "/api/account/me", "/api/orders",
                         "/api/account/register", "/api/account/login", "/api/account/logout",
                         "/api/account/activity", "/api/account/chat", "/api/setup-check"}, endpoints
    assert "sendBeacon" not in page and "XMLHttpRequest" not in page
