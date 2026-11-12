import json

import httpx
import pytest

from saasbot.router import AllBackendsBusy, Backend, LLMRouter, load_backends


OK = {"choices": [{"message": {"content": "merhaba"}}]}


def backends(n=2):
    return [Backend(f"b{i+1}", f"https://h{i+1}.test/v1", f"m{i+1}", f"k{i+1}") for i in range(n)]


def make(handler, n=2):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return LLMRouter(backends(n), client)


@pytest.mark.asyncio
async def test_falls_through_on_429():
    def h(req):
        if req.url.host == "h1.test":
            return httpx.Response(429)
        return httpx.Response(200, json=OK)

    r = await make(h).complete([{"role": "user", "content": "x"}], None)
    assert r.backend == "b2" and r.content == "merhaba" and r.tool_calls == []


@pytest.mark.asyncio
async def test_all_busy_raises():
    r = make(lambda req: httpx.Response(429))
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)


@pytest.mark.asyncio
async def test_round_robin():
    r = make(lambda req: httpx.Response(200, json=OK))
    a = await r.complete([], None)
    b = await r.complete([], None)
    assert a.backend != b.backend


@pytest.mark.asyncio
async def test_sends_temperature_zero_and_auth():
    seen = {}

    def h(req):
        seen["body"] = json.loads(req.content)
        seen["auth"] = req.headers["authorization"]
        seen["url"] = str(req.url)
        return httpx.Response(200, json=OK)

    await make(h).complete([{"role": "user", "content": "x"}], None)
    assert seen["body"]["temperature"] == 0
    assert "tools" not in seen["body"]
    assert seen["auth"] == "Bearer k1"
    assert seen["url"] == "https://h1.test/v1/chat/completions"


@pytest.mark.asyncio
async def test_parses_tool_calls():
    tc = [{"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}}]
    body = {"choices": [{"message": {"content": None, "tool_calls": tc}}]}
    seen = {}

    def h(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json=body)

    r = await make(h).complete([], [{"type": "function"}])
    assert r.tool_calls == tc and r.content is None
    assert seen["body"]["tools"] == [{"type": "function"}]


@pytest.mark.asyncio
async def test_falls_through_on_5xx_timeout_and_bad_key():
    def h(req):
        host = req.url.host
        if host == "h1.test":
            return httpx.Response(503)
        if host == "h2.test":
            raise httpx.ConnectTimeout("t")
        if host == "h3.test":
            return httpx.Response(401)
        return httpx.Response(200, json=OK)

    r = await make(h, 4).complete([], None)
    assert r.backend == "b4"


@pytest.mark.asyncio
async def test_empty_pool_raises():
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda q: httpx.Response(200)))
    with pytest.raises(AllBackendsBusy):
        await LLMRouter([], client).complete([], None)


def test_load_backends():
    assert load_backends("") == []
    got = load_backends(json.dumps([{"name": "a", "base_url": "u", "model": "m", "api_key": "k"}]))
    assert got == [Backend("a", "u", "m", "k")]
