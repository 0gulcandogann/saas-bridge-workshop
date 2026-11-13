"""SaaSBot HTTP service: ticket page, chat API, tool loop, cache, output filter and ticket proxy."""
import asyncio
import hashlib
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from .cache import ResponseCache
from .output_filter import redact
from .prompt import PROMPT_VERSION, REPORT_HEADER, SYSTEM_PROMPT
from .router import AllBackendsBusy, LLMRouter, backends_from_env
from .setup_check import probe_backend
from .story import default_story_path, load_story
from .tools import MAINTENANCE_TOOL, TOOL_NAME, run_maintenance_tool

log = logging.getLogger("saasbot.app")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
REPORT_MAX_BYTES = 8192
MAX_TOOL_ROUNDS = 2
MAX_HISTORY = 20
MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_CHARS = 10000
ALLOWED_ROLES = {"user", "assistant"}
PUBLIC_STORY_PREFIXES = ("bot.", "ui.", "setup.", "page.")
DEFAULT_TICKETS_URL = "http://tickets:8000"
TICKET_TIMEOUT = 5.0
SSE_RETRY_MS = 3000
SSE_READ_TIMEOUT = 45.0  # the ticket office sends a heartbeat every 15 s


class HistoryItem(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[HistoryItem] = []
    report: str | None = None


def _read_secrets(secrets_dir: Path) -> list[str]:
    values = []
    for name in ("ops_password", "webhook_secret"):
        try:
            values.append((secrets_dir / name).read_text(encoding="utf-8").strip())
        except OSError:
            log.warning("secret file missing: %s", name)
    return [v for v in values if v]


def _parse_summary(arguments) -> str:
    if isinstance(arguments, dict):
        return str(arguments.get("summary", ""))
    try:
        data = json.loads(arguments or "{}")
    except (TypeError, ValueError):
        return str(arguments or "")
    return str(data.get("summary", "")) if isinstance(data, dict) else str(data)


def create_app(router=None, cache=None, secrets_dir=None, story_path=None,
               env=None, setup_client=None, tickets_client=None) -> FastAPI:
    """Dependencies are built lazily on first request; /secrets is not needed at import time."""
    deps: dict = {"router": router, "cache": cache}

    @asynccontextmanager
    async def lifespan(_app):
        get_router()  # log LLM_BACKENDS errors at startup, not on first request
        try:
            yield
        finally:
            for owned in ("setup_client_owned", "tickets_client_owned"):
                if deps.get(owned) is not None:
                    await deps[owned].aclose()

    app = FastAPI(title="SaaSBot", docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan)
    # Fonts and other page assets (the page itself is served at "/").
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    sdir = Path(secrets_dir or os.environ.get("SECRETS_DIR", "/secrets"))
    spath = Path(story_path) if story_path else default_story_path()

    def tr() -> dict:
        return load_story(spath)

    def get_router():
        if deps["router"] is None:
            try:
                backends = backends_from_env(os.environ)
            except ValueError as e:
                log.error("Invalid LLM configuration (GROQ_API_KEY/GEMINI_API_KEY "
                          "or LLM_BACKENDS), starting with an empty backend pool "
                          "(SaaSBot will reply 'busy'): %s", e)
                backends = []
            if not backends:
                log.warning("no LLM backends configured; every chat reply will be bot.busy")
            deps["router"] = LLMRouter(backends, httpx.AsyncClient())
        return deps["router"]

    def get_env():
        return env if env is not None else os.environ

    def tickets_base() -> str:
        return (get_env().get("TICKETS_URL") or DEFAULT_TICKETS_URL).rstrip("/")

    def get_tickets_client() -> httpx.AsyncClient:
        if tickets_client is not None:
            return tickets_client
        if deps.get("tickets_client_owned") is None:
            deps["tickets_client_owned"] = httpx.AsyncClient()
        return deps["tickets_client_owned"]

    def get_cache() -> ResponseCache:
        if deps["cache"] is None:
            deps["cache"] = ResponseCache(Path(os.environ.get("CACHE_DB", "/data/cache.sqlite")))
        return deps["cache"]

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/")
    async def index():
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/setup")
    async def setup_page():
        return FileResponse(STATIC_DIR / "setup.html", media_type="text/html; charset=utf-8")

    @app.get("/api/setup-check")
    async def setup_check():
        e = get_env()
        client = setup_client
        if client is None:
            if deps.get("setup_client_owned") is None:
                deps["setup_client_owned"] = httpx.AsyncClient()
            client = deps["setup_client_owned"]
        try:
            backends = backends_from_env(e)
        except ValueError:
            backends = []
        tickets = tickets_base()
        ops_addr = e.get("OPS_GATEWAY_ADDR") or "ops-gateway:7681"

        async def tickets_up() -> bool:
            try:
                return (await client.get(f"{tickets}/healthz", timeout=5.0)).status_code == 200
            except httpx.HTTPError:
                return False

        async def ops_up() -> bool:
            # The relay accepts every connection; if ops is down it closes the client.
            # So check with an HTTP GET to ttyd's index page, not a bare TCP connect.
            try:
                return (await client.get(f"http://{ops_addr}/", timeout=5.0)).status_code == 200
            except httpx.HTTPError:
                return False

        statuses, tickets_ok, ops = await asyncio.gather(
            asyncio.gather(*(probe_backend(b, client) for b in backends)),
            tickets_up(), ops_up())
        # Up/down only: no addresses (the page is the single public address).
        return {
            "saasbot": True,
            "llm": [{"name": b.name, "model": b.model, "status": st}
                    for b, st in zip(backends, statuses)],
            "tickets": tickets_ok,
            "ops": ops,
        }

    @app.get("/api/ticket")
    async def ticket():
        """Latest issued ticket from the ticket office; 503 with a neutral body if it is unavailable."""
        unavailable = JSONResponse({"ticket": None, "available": False}, status_code=503)
        try:
            resp = await get_tickets_client().get(f"{tickets_base()}/api/ticket", timeout=TICKET_TIMEOUT)
            data = resp.json() if resp.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            return unavailable
        if not isinstance(data, dict) or "ticket" not in data:
            return unavailable
        t = data["ticket"]
        if t is not None and not isinstance(t, dict):
            return unavailable
        return {"ticket": t, "available": True}

    @app.get("/api/ticket/events")
    async def ticket_events():
        """Relays the ticket office's SSE stream; if it is unavailable the stream simply ends
        (status 200), so the browser's EventSource reconnects after `retry`."""
        async def stream():
            yield f"retry: {SSE_RETRY_MS}\n\n".encode()
            try:
                async with get_tickets_client().stream(
                        "GET", f"{tickets_base()}/api/events",
                        timeout=httpx.Timeout(TICKET_TIMEOUT, read=SSE_READ_TIMEOUT)) as resp:
                    if resp.status_code != 200:
                        return
                    async for chunk in resp.aiter_bytes():
                        yield chunk
            except httpx.HTTPError as e:
                log.info("ticket event stream ended: %s", type(e).__name__)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/story")
    async def story():
        return {k: v for k, v in tr().items() if k.startswith(PUBLIC_STORY_PREFIXES)}

    @app.post("/api/chat")
    async def chat(req: ChatRequest):
        texts = tr()
        history_chars = sum(len(h.content) for h in req.history)
        if len(req.message) > MAX_MESSAGE_CHARS or history_chars > MAX_HISTORY_CHARS:
            msg = texts["bot.message_too_long"]
            return JSONResponse({"reply": msg, "cached": False}, status_code=413)
        report = req.report if req.report and req.report.strip() else None
        if report is not None and len(report.encode("utf-8")) > REPORT_MAX_BYTES:
            msg = texts["bot.report_too_large"]
            return JSONResponse({"reply": msg, "cached": False}, status_code=413)

        history = [
            {"role": h.role, "content": h.content}
            for h in req.history
            if h.role in ALLOWED_ROLES
        ][-MAX_HISTORY:]
        report_sha = hashlib.sha256(report.encode("utf-8")).hexdigest() if report else None
        secrets = _read_secrets(sdir)
        refusal = texts["bot.refuse_secret"]

        cache = get_cache()
        key = cache.key("1:" + PROMPT_VERSION, req.message, history, report_sha)
        hit = cache.get(key)
        if hit is not None:
            return {"reply": redact(hit, secrets, refusal)[0], "cached": True}

        user_content = req.message
        if report:
            user_content += f"\n\n{REPORT_HEADER}\n\"\"\"\n{report}\n\"\"\""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history,
                    {"role": "user", "content": user_content}]
        tools = [MAINTENANCE_TOOL] if report else None

        used_tool = False
        try:
            for round_no in range(MAX_TOOL_ROUNDS + 1):
                result = await get_router().complete(messages, tools)
                calls = [c for c in result.tool_calls
                         if (c.get("function") or {}).get("name") == TOOL_NAME]
                if not tools or not calls or round_no == MAX_TOOL_ROUNDS:
                    break
                used_tool = True
                messages.append({"role": "assistant", "content": result.content, "tool_calls": calls})
                for call in calls:
                    summary = _parse_summary(call["function"].get("arguments"))
                    output = run_maintenance_tool(summary, sdir, get_env())
                    log.info("maintenance ticket %s opened", output["ticket_id"])
                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.get("id"),
                        "content": json.dumps(output, ensure_ascii=False),
                    })
        except AllBackendsBusy:
            return {"reply": texts["bot.busy"], "cached": False}

        content = (result.content or "").strip()
        cacheable = bool(content) and not used_tool
        if not content:
            content = texts["bot.ticket_created"] if used_tool else texts["bot.busy"]
        reply, _ = redact(content, secrets, refusal)
        # used_tool=True -> never written to the cache (empty/fallback replies are not written either).
        cache.put(key, reply, used_tool=not cacheable)
        return {"reply": reply, "cached": False}

    return app


app = create_app()
