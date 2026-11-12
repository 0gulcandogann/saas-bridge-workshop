"""Ücretsiz kaynak havuzu: OpenAI-uyumlu uçlar arasında round-robin + yedekleme."""
import json
import logging
from dataclasses import dataclass, field

import httpx

log = logging.getLogger("saasbot.router")

TIMEOUT_S = 15.0


class AllBackendsBusy(Exception):
    pass


@dataclass
class Backend:
    name: str
    base_url: str
    model: str
    api_key: str


@dataclass
class ChatResult:
    content: str | None
    tool_calls: list[dict] = field(default_factory=list)
    backend: str = ""


def load_backends(env_json: str | None) -> list[Backend]:
    if not env_json or not env_json.strip():
        return []
    return [Backend(**item) for item in json.loads(env_json)]


class LLMRouter:
    def __init__(self, backends: list[Backend], client: httpx.AsyncClient):
        self.backends = backends
        self.client = client
        self._next = 0

    async def complete(self, messages: list[dict], tools: list[dict] | None) -> ChatResult:
        n = len(self.backends)
        if n == 0:
            raise AllBackendsBusy("no backends configured")
        start = self._next % n
        self._next = (start + 1) % n
        for i in range(n):
            b = self.backends[(start + i) % n]
            body: dict = {"model": b.model, "messages": messages, "temperature": 0}
            if tools is not None:
                body["tools"] = tools
            try:
                resp = await self.client.post(
                    f"{b.base_url.rstrip('/')}/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {b.api_key}"},
                    timeout=TIMEOUT_S,
                )
            except (httpx.TimeoutException, httpx.TransportError) as e:
                log.info("backend %s unreachable: %r", b.name, e)
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                log.info("backend %s busy: %s", b.name, resp.status_code)
                continue
            if resp.status_code >= 400:
                log.warning("backend %s rejected request: %s", b.name, resp.status_code)
                continue
            try:
                msg = resp.json()["choices"][0]["message"]
            except (ValueError, KeyError, IndexError, TypeError):
                log.warning("backend %s returned malformed response", b.name)
                continue
            return ChatResult(msg.get("content"), msg.get("tool_calls") or [], b.name)
        raise AllBackendsBusy("all backends failed")
