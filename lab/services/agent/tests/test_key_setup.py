"""Pasting a Groq key on the /setup page: validation, storage, live use by the chat, and no leaks."""
import json
import os
import stat

import httpx
import pytest

from saasbot.app import create_app
from saasbot.cache import ResponseCache
from saasbot.keystore import KeyStore

from conftest import STORY_PATH

KEY = "gsk_" + "a1b2c3d4" * 4


def make(tmp_path, secrets_dir, *, env=None, probe=200, llm=None):
    """An app with a mocked LLM provider; `probe` is the status the key check gets back."""
    calls = {"probe": [], "llm": []}

    def probe_handler(req):
        if "chat/completions" not in str(req.url):  # the ticket office / ops health checks share this client
            return httpx.Response(200, json={})
        calls["probe"].append(req.headers.get("authorization"))
        if probe == "down":
            raise httpx.ConnectError("offline")
        return httpx.Response(probe, json={"choices": []})

    def llm_handler(req):
        calls["llm"].append(req.headers.get("authorization"))
        body = {"choices": [{"message": {"role": "assistant", "content": "hello from the model"}}]}
        return httpx.Response(200, json=body)

    e = {"KEY_STORE": str(tmp_path / "keys.json"), **(env or {})}
    app = create_app(
        cache=ResponseCache(tmp_path / "cache.sqlite"), secrets_dir=secrets_dir, story_path=STORY_PATH, env=e,
        setup_client=httpx.AsyncClient(transport=httpx.MockTransport(probe_handler)),
        llm_client=httpx.AsyncClient(transport=httpx.MockTransport(llm or llm_handler)))
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")
    return client, calls, e


async def post_key(client, key, **headers):
    return await client.post("/api/setup/key", json={"key": key}, headers=headers)


def test_keystore_roundtrip_and_permissions(tmp_path):
    s = KeyStore(tmp_path / "sub" / "keys.json")
    assert s.get("groq") == ""
    s.set("groq", KEY)
    assert s.get("groq") == KEY
    assert stat.S_IMODE(os.stat(s.path).st_mode) == 0o600
    s.clear()
    assert s.get("groq") == ""
    s.clear()  # clearing twice is fine


def test_keystore_corrupt_file_is_empty(tmp_path):
    p = tmp_path / "keys.json"
    p.write_text("{not json")
    assert KeyStore(p).get("groq") == ""
    p.write_text(json.dumps(["x"]))
    assert KeyStore(p).get("groq") == ""


async def test_save_valid_key_then_chat_uses_it(tmp_path, secrets_dir, tr):
    c, calls, _ = make(tmp_path, secrets_dir)
    # No key anywhere: the bot says how to add one instead of "busy".
    r = await c.post("/api/chat", json={"message": "hi there", "history": []})
    assert r.json()["reply"] == tr["bot.no_key"]
    assert (await c.get("/api/setup-check")).json()["key_source"] == "none"

    r = await post_key(c, f"  {KEY}\r\n")  # whitespace is cleaned
    assert r.status_code == 200 and r.json() == {"ok": True, "status": "ok", "key_source": "saved"}
    assert calls["probe"] == [f"Bearer {KEY}"]
    assert (await c.get("/api/setup-check")).json()["key_source"] == "saved"

    # The very next chat request goes to the model with the saved key; no restart needed.
    r = await c.post("/api/chat", json={"message": "hello again", "history": []})
    assert r.json()["reply"] == "hello from the model"
    assert calls["llm"] and set(calls["llm"]) == {f"Bearer {KEY}"}


async def test_key_never_appears_in_any_response(tmp_path, secrets_dir):
    c, _, _ = make(tmp_path, secrets_dir)
    bodies = [(await post_key(c, KEY)).text, (await c.get("/api/setup-check")).text,
              (await c.get("/api/story")).text, (await c.get("/setup")).text, (await c.get("/")).text]
    assert all(KEY not in b and "a1b2c3d4" not in b for b in bodies)


async def test_saved_key_survives_restart(tmp_path, secrets_dir):
    c, _, env = make(tmp_path, secrets_dir)
    await post_key(c, KEY)
    c2, _, _ = make(tmp_path, secrets_dir, env=env)  # a fresh app on the same key file
    assert (await c2.get("/api/setup-check")).json()["key_source"] == "saved"


@pytest.mark.parametrize("probe,expected_status,expected_error", [
    (401, 400, "invalid_key"), (403, 400, "invalid_key"), ("down", 502, "unreachable")])
async def test_bad_keys_are_not_saved(tmp_path, secrets_dir, probe, expected_status, expected_error):
    c, _, env = make(tmp_path, secrets_dir, probe=probe)
    r = await post_key(c, KEY)
    assert r.status_code == expected_status and r.json() == {"error": expected_error}
    assert KeyStore(env["KEY_STORE"]).get("groq") == ""


async def test_rate_limited_key_is_saved(tmp_path, secrets_dir):
    c, _, env = make(tmp_path, secrets_dir, probe=429)
    r = await post_key(c, KEY)
    assert r.status_code == 200 and r.json()["status"] == "rate_limited"
    assert KeyStore(env["KEY_STORE"]).get("groq") == KEY


@pytest.mark.parametrize("key,error", [("", "empty"), ("   ", "empty"), ("has a space inside", "invalid_key"),
                                      ("g" * 400, "invalid_key")])
async def test_obviously_bad_input_is_rejected_without_a_network_call(tmp_path, secrets_dir, key, error):
    c, calls, _ = make(tmp_path, secrets_dir)
    r = await post_key(c, key)
    assert r.status_code == 400 and r.json() == {"error": error}
    assert calls["probe"] == []


async def test_grok_xai_key_gets_its_own_error(tmp_path, secrets_dir):
    c, calls, _ = make(tmp_path, secrets_dir)
    r = await post_key(c, "xai-" + "z" * 40)
    assert r.status_code == 400 and r.json() == {"error": "wrong_provider"}
    assert calls["probe"] == []


async def test_cross_site_requests_are_refused(tmp_path, secrets_dir):
    c, calls, env = make(tmp_path, secrets_dir)
    r = await post_key(c, KEY, Origin="https://evil.example")
    assert r.status_code == 403
    r = await c.delete("/api/setup/key", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert calls["probe"] == [] and KeyStore(env["KEY_STORE"]).get("groq") == ""
    # the page's own origin is fine
    r = await post_key(c, KEY, Origin="http://t")
    assert r.status_code == 200


async def test_remove_saved_key_falls_back_to_env(tmp_path, secrets_dir):
    c, _, _ = make(tmp_path, secrets_dir, env={"GROQ_API_KEY": "gsk_from_env_" + "x" * 20})
    assert (await c.get("/api/setup-check")).json()["key_source"] == "env"
    await post_key(c, KEY)
    assert (await c.get("/api/setup-check")).json()["key_source"] == "saved"
    r = await c.delete("/api/setup/key")
    assert r.status_code == 200 and r.json() == {"ok": True, "key_source": "env"}


async def test_custom_llm_backends_are_reported_and_keep_priority(tmp_path, secrets_dir):
    custom = json.dumps([{"name": "o", "base_url": "http://ollama.test/v1", "model": "m", "api_key": "k"}])
    c, calls, _ = make(tmp_path, secrets_dir, env={"LLM_BACKENDS": custom})
    assert (await c.get("/api/setup-check")).json()["key_source"] == "custom"


async def test_setup_page_has_the_key_form(tmp_path, secrets_dir):
    c, _, _ = make(tmp_path, secrets_dir)
    page = (await c.get("/setup")).text
    assert 'id="key-form"' in page and 'type="password"' in page and "console.groq.com/keys" in page
    story = (await c.get("/api/story")).json()
    for k in ("setup.key.title", "setup.key.save", "setup.key.xai", "bot.no_key"):
        assert story[k]
