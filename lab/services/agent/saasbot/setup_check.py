"""Kurulum kontrolü: LLM anahtarı ve servislerin ayakta olup olmadığı."""
import asyncio

import httpx

from .router import Backend

PROBE_TIMEOUT = 15.0


async def probe_backend(b: Backend, client: httpx.AsyncClient) -> str:
    """Tek, önbelleksiz chat/completions çağrısı. Anahtar asla döndürülmez."""
    try:
        resp = await client.post(
            f"{b.base_url.rstrip('/')}/chat/completions",
            json={"model": b.model, "messages": [{"role": "user", "content": "ping"}],
                  "max_tokens": 1},
            headers={"Authorization": f"Bearer {b.api_key}"},
            timeout=PROBE_TIMEOUT,
        )
    except httpx.TransportError:  # zaman aşımı, bağlantı hatası vb.
        return "unreachable"
    code = resp.status_code
    if 200 <= code < 300:
        return "ok"
    if code in (401, 403):
        return "invalid_key"
    if code == 400:
        body = resp.text.lower()
        if "api key" in body or "api_key_invalid" in body:
            return "invalid_key"
        return "error"
    if code == 429:
        return "rate_limited"
    if code == 404:
        return "model_not_found"
    return "error"


async def tcp_open(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass
    return True
