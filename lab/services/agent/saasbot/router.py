"""Free-tier resource pool: round-robin + failover across OpenAI-compatible endpoints."""
import json
import logging
import random
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, field

import httpx

log = logging.getLogger("saasbot.router")

TIMEOUT_S = 15.0
COOLDOWN_DEFAULT_S = 10.0
COOLDOWN_MAX_S = 300.0
BACKEND_FIELDS = ("name", "base_url", "model", "api_key")

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_DEFAULT_MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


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
    """Validates the LLM_BACKENDS JSON; raises a descriptive ValueError if it is invalid."""
    if not env_json or not env_json.strip():
        return []
    try:
        data = json.loads(env_json)
    except ValueError as e:
        raise ValueError(f"LLM_BACKENDS is not valid JSON: {e}") from None
    if not isinstance(data, list):
        raise ValueError("LLM_BACKENDS must be a JSON list of backend objects")
    out = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"LLM_BACKENDS[{i}] must be an object")
        bad = [k for k in BACKEND_FIELDS if not isinstance(item.get(k), str)]
        if bad:
            raise ValueError(
                f"LLM_BACKENDS[{i}] needs string fields {', '.join(BACKEND_FIELDS)}; "
                f"missing or not a string: {', '.join(bad)}"
            )
        out.append(Backend(**{k: item[k] for k in BACKEND_FIELDS}))
    return out


def _clean(value: str | None) -> str:
    """Strips whitespace (including CR) and a single surrounding pair of quotes."""
    v = (value or "").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v.strip()


clean_key = _clean  # public name for the /setup page


def backends_from_env(env: Mapping[str, str]) -> list[Backend]:
    """Configuration from the key alone; if LLM_BACKENDS is set, it wins."""
    explicit = env.get("LLM_BACKENDS")
    if explicit and explicit.strip():
        return load_backends(explicit)
    out: list[Backend] = []
    groq_key = _clean(env.get("GROQ_API_KEY"))
    if groq_key:
        models = [m.strip() for m in (env.get("GROQ_MODELS") or "").split(",") if m.strip()]
        for model in models or GROQ_DEFAULT_MODELS:
            out.append(Backend(f"groq:{model}", GROQ_BASE_URL, model, groq_key))
    gemini_key = _clean(env.get("GEMINI_API_KEY"))
    if gemini_key:
        model = _clean(env.get("GEMINI_MODEL")) or GEMINI_DEFAULT_MODEL
        out.append(Backend("gemini", GEMINI_BASE_URL, model, gemini_key))
    return out


def strip_think(content: str | None) -> str | None:
    """Strips the <think>...</think> blocks of reasoning models (e.g. qwen3)."""
    if content is None:
        return None
    content = _THINK_BLOCK.sub("", content)
    lower = content.lower()
    close = lower.rfind("</think>")
    if close != -1:  # closing tag with no opener: everything before it is reasoning
        content = content[close + len("</think>"):]
        lower = content.lower()
    open_ = lower.find("<think>")
    if open_ != -1:  # unclosed block: everything after it is reasoning
        content = content[:open_]
    return content.strip()


def _retry_after(resp: httpx.Response) -> float:
    raw = (resp.headers.get("retry-after") or "").strip()
    if raw.isdigit():
        return min(float(raw), COOLDOWN_MAX_S)
    return COOLDOWN_DEFAULT_S


class LLMRouter:
    def __init__(self, backends: list[Backend], client: httpx.AsyncClient,
                 rng: random.Random | None = None, clock=time.monotonic):
        self.backends = backends
        self.client = client
        self._clock = clock
        self._cool_until: dict[int, float] = {}
        # Random start: restarts should not always hammer the first backend.
        self._next = (rng or random.Random()).randrange(len(backends)) if backends else 0

    def _cooling(self, idx: int, now: float) -> bool:
        return self._cool_until.get(idx, 0.0) > now

    async def complete(self, messages: list[dict], tools: list[dict] | None) -> ChatResult:
        n = len(self.backends)
        if n == 0:
            raise AllBackendsBusy("no backends configured")
        start = self._next % n
        self._next = (start + 1) % n
        for i in range(n):
            idx = (start + i) % n
            b = self.backends[idx]
            if self._cooling(idx, self._clock()):
                log.info("backend %s cooling down, skipped", b.name)
                continue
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
            if resp.status_code == 429:
                wait = _retry_after(resp)
                self._cool_until[idx] = self._clock() + wait
                log.info("backend %s rate-limited, cooling for %.0fs", b.name, wait)
                continue
            if resp.status_code >= 500:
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
            content = msg.get("content")
            return ChatResult(strip_think(content) if isinstance(content, str) else content,
                              msg.get("tool_calls") or [], b.name)
        raise AllBackendsBusy("all backends failed")
