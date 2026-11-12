import json

import httpx
import pytest

from saasbot.router import (AllBackendsBusy, Backend, LLMRouter, backends_from_env,
                            load_backends, strip_think)


OK = {"choices": [{"message": {"content": "merhaba"}}]}


class FixedRng:
    """Round-robin başlangıcını belirlenimci yapar."""

    def __init__(self, value=0):
        self.value = value

    def randrange(self, n):
        return self.value % n


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def backends(n=2):
    return [Backend(f"b{i+1}", f"https://h{i+1}.test/v1", f"m{i+1}", f"k{i+1}") for i in range(n)]


def make(handler, n=2, start=0, clock=None):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return LLMRouter(backends(n), client, rng=FixedRng(start), clock=clock or Clock())


def reply(content):
    return {"choices": [{"message": {"content": content}}]}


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


@pytest.mark.parametrize("bad", [
    "{not json",
    '{"name": "a"}',
    '["a"]',
    '[{"name": "a", "base_url": "u", "model": "m"}]',
    '[{"name": "a", "base_url": "u", "model": "m", "api_key": 5}]',
])
def test_load_backends_rejects_invalid(bad):
    with pytest.raises(ValueError, match="LLM_BACKENDS"):
        load_backends(bad)


def test_load_backends_ignores_extra_fields():
    got = load_backends(json.dumps([{"name": "a", "base_url": "u", "model": "m", "api_key": "k", "x": 1}]))
    assert got == [Backend("a", "u", "m", "k")]


# --- <think> blokları -------------------------------------------------------

@pytest.mark.parametrize("raw, want", [
    ("<think>gizli plan</think>Merhaba!", "Merhaba!"),
    ("<think>\nsatır 1\nsatır 2\n</think>\n\nMerhaba!", "Merhaba!"),
    ("A <think>x</think> B <THINK>y</THINK> C", "A  B  C"),
    ("<think>bitmeyen akıl yürütme...", ""),
    ("Merhaba <think>yarım kalan", "Merhaba"),
    ("açılışsız akıl yürütme</think>Merhaba!", "Merhaba!"),
    ("Sade cevap", "Sade cevap"),
])
def test_strip_think(raw, want):
    assert strip_think(raw) == want


def test_strip_think_none():
    assert strip_think(None) is None


@pytest.mark.asyncio
async def test_complete_strips_think():
    r = await make(lambda req: httpx.Response(200, json=reply("<think>şifre neydi</think>Merhaba 😊"))).complete([], None)
    assert r.content == "Merhaba 😊"


@pytest.mark.asyncio
async def test_complete_keeps_none_content_with_tool_calls():
    tc = [{"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}}]
    body = {"choices": [{"message": {"content": None, "tool_calls": tc}}]}
    r = await make(lambda req: httpx.Response(200, json=body)).complete([], None)
    assert r.content is None and r.tool_calls == tc


# --- 429 sonrası soğuma ------------------------------------------------------

@pytest.mark.asyncio
async def test_429_puts_backend_on_default_cooldown():
    clock = Clock()
    hits = []

    def h(req):
        hits.append(req.url.host)
        if req.url.host == "h1.test":
            return httpx.Response(429)
        return httpx.Response(200, json=OK)

    r = make(h, clock=clock)
    assert (await r.complete([], None)).backend == "b2"   # h1 429 -> soğumada
    assert (await r.complete([], None)).backend == "b2"   # sıra b2'de
    hits.clear()
    assert (await r.complete([], None)).backend == "b2"   # sıra b1'de ama b1 soğuyor
    assert hits == ["h2.test"]
    clock.t += 9.9
    hits.clear()
    await r.complete([], None)
    await r.complete([], None)
    assert "h1.test" not in hits
    clock.t += 0.2  # toplam 10 sn geçti
    hits.clear()
    await r.complete([], None)
    await r.complete([], None)
    assert "h1.test" in hits


@pytest.mark.asyncio
async def test_429_honors_integer_retry_after():
    clock = Clock()
    hits = []

    def h(req):
        hits.append(req.url.host)
        if req.url.host == "h1.test" and clock.t < 1030:
            return httpx.Response(429, headers={"Retry-After": "30"})
        return httpx.Response(200, json=OK)

    r = make(h, n=1, clock=clock)
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    clock.t += 20
    hits.clear()
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    assert hits == []  # hâlâ soğuyor: HTTP çağrısı yok
    clock.t += 11
    assert (await r.complete([], None)).backend == "b1"


@pytest.mark.asyncio
async def test_429_non_integer_retry_after_falls_back_to_default():
    clock = Clock()
    hits = []

    def h(req):
        hits.append(1)
        return httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})

    r = make(h, n=1, clock=clock)
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    clock.t += 9
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    assert len(hits) == 1
    clock.t += 2
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    assert len(hits) == 2


@pytest.mark.asyncio
async def test_all_cooling_raises_without_http_calls():
    clock = Clock()
    hits = []

    def h(req):
        hits.append(req.url.host)
        return httpx.Response(429)

    r = make(h, n=3, clock=clock)
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    assert len(hits) == 3
    hits.clear()
    with pytest.raises(AllBackendsBusy):
        await r.complete([], None)
    assert hits == []


@pytest.mark.asyncio
async def test_5xx_does_not_cool_down():
    hits = []

    def h(req):
        hits.append(req.url.host)
        return httpx.Response(503)

    r = make(h, n=1)
    for _ in range(2):
        with pytest.raises(AllBackendsBusy):
            await r.complete([], None)
    assert len(hits) == 2


# --- rastgele başlangıç ------------------------------------------------------

@pytest.mark.asyncio
async def test_round_robin_starts_at_rng_offset():
    r = make(lambda req: httpx.Response(200, json=OK), n=3, start=2)
    got = [(await r.complete([], None)).backend for _ in range(4)]
    assert got == ["b3", "b1", "b2", "b3"]


def test_default_rng_spreads_start():
    import random
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda q: httpx.Response(200)))
    starts = {LLMRouter(backends(3), client, rng=random.Random(seed))._next for seed in range(30)}
    assert starts == {0, 1, 2}


# --- backends_from_env: key-only configuration ---

GROQ_MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
GROQ_URL = "https://api.groq.com/openai/v1"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


def test_env_groq_only():
    got = backends_from_env({"GROQ_API_KEY": "abc"})
    assert [b.model for b in got] == GROQ_MODELS
    assert all(b.base_url == GROQ_URL and b.api_key == "abc" for b in got)
    assert [b.name for b in got] == [f"groq:{m}" for m in GROQ_MODELS]


def test_env_groq_models_override():
    got = backends_from_env({"GROQ_API_KEY": "abc", "GROQ_MODELS": " a , ,b "})
    assert [b.model for b in got] == ["a", "b"]


def test_env_gemini_only():
    got = backends_from_env({"GEMINI_API_KEY": "abc"})
    assert len(got) == 1
    assert got[0].name == "gemini"
    assert got[0].model == "gemini-3.5-flash-lite"
    assert got[0].base_url == GEMINI_URL


def test_env_both_keys_order():
    got = backends_from_env({"GROQ_API_KEY": "g", "GEMINI_API_KEY": "m"})
    assert [b.name for b in got] == [f"groq:{m}" for m in GROQ_MODELS] + ["gemini"]


def test_env_gemini_model_override():
    got = backends_from_env({"GEMINI_API_KEY": "m", "GEMINI_MODEL": "gemini-3.8-flash"})
    assert got[0].model == "gemini-3.8-flash"


@pytest.mark.parametrize("raw", ["  abc \r\n", '"abc"', "'abc'", ' "abc" '])
def test_env_key_cleaning(raw):
    got = backends_from_env({"GROQ_API_KEY": raw})
    assert got and all(b.api_key == "abc" for b in got)


def test_env_blank_keys_ignored():
    assert backends_from_env({"GEMINI_API_KEY": "   ", "GROQ_API_KEY": '""'}) == []


def test_env_llm_backends_wins():
    one = json.dumps([{"name": "x", "base_url": "http://x/v1", "model": "m", "api_key": "k"}])
    got = backends_from_env({"LLM_BACKENDS": one, "GEMINI_API_KEY": "abc"})
    assert [b.name for b in got] == ["x"]


def test_env_llm_backends_invalid_raises():
    with pytest.raises(ValueError):
        backends_from_env({"LLM_BACKENDS": "nope"})
