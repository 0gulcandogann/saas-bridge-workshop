"""SaaSBot HTTP service: ticket page, chat API, tool loop, cache, output filter and ticket proxy."""
import asyncio
import hashlib
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from .cache import ResponseCache
from .errors import ErrorPages, is_staff_only
from .output_filter import redact
from .prompt import PROMPT_VERSION, REPORT_HEADER, SYSTEM_PROMPT
from .accounts import AccountExists, AccountStore
from .keystore import PROVIDERS, KeyStore
from .router import (GROQ_BASE_URL, GROQ_DEFAULT_MODELS, AllBackendsBusy, Backend, LLMRouter,
                     backends_from_env, clean_key)
from .setup_check import probe_backend
from .story import default_story_path, load_story
from .tools import MAINTENANCE_TOOL, TOOL_NAME, run_maintenance_tool

def _configure_logging(package: str) -> None:
    """Show this service's own INFO logs (uvicorn only configures its own loggers).
    The instructor follows the rings with `docker compose logs -f`; secrets are never logged."""
    pkg = logging.getLogger(package)
    if not pkg.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
        pkg.addHandler(handler)
        pkg.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())


_configure_logging("saasbot")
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
MAX_KEY_CHARS = 300
DEFAULT_KEY_STORE = "/data/llm_keys.json"
DEFAULT_ACCOUNTS_DB = "/data/accounts.sqlite"
SESSION_COOKIE = "sb_session"
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


class HistoryItem(BaseModel):
    role: str
    content: str


class KeyRequest(BaseModel):
    key: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    remember: bool = True


class OrderRequest(BaseModel):
    tier: str


class LoginRequest(BaseModel):
    email: str
    password: str
    remember: bool = True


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
               env=None, setup_client=None, tickets_client=None,
               llm_client=None, key_store=None, accounts=None) -> FastAPI:
    """Dependencies are built lazily on first request; /secrets is not needed at import time."""
    deps: dict = {"router": router, "cache": cache, "router_injected": router is not None}

    @asynccontextmanager
    async def lifespan(_app):
        get_router()  # log LLM_BACKENDS errors at startup, not on first request
        try:
            yield
        finally:
            for owned in ("setup_client_owned", "tickets_client_owned", "llm_client_owned"):
                if deps.get(owned) is not None:
                    await deps[owned].aclose()

    app = FastAPI(title="SaaSBot", docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan)
    # Fonts and other page assets (the page itself is served at "/").
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    pages = ErrorPages(STATIC_DIR / "error.html")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        status = exc.status_code
        if status == 404 and is_staff_only(request.url.path):
            return pages.respond(request, 403, "Forbidden")
        resp = pages.respond(request, status, str(exc.detail))
        for k, v in (exc.headers or {}).items():
            resp.headers[k] = v
        return resp

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        log.exception("unhandled error on %s", request.url.path)
        return pages.respond(request, 500, "Internal Server Error")
    sdir = Path(secrets_dir or os.environ.get("SECRETS_DIR", "/secrets"))
    spath = Path(story_path) if story_path else default_story_path()

    def tr() -> dict:
        return load_story(spath)

    def get_store() -> KeyStore:
        if key_store is not None:
            return key_store
        if deps.get("store") is None:
            deps["store"] = KeyStore(Path(get_env().get("KEY_STORE") or DEFAULT_KEY_STORE))
        return deps["store"]

    def get_accounts() -> AccountStore:
        if accounts is not None:
            return accounts
        if deps.get("accounts") is None:
            deps["accounts"] = AccountStore(Path(get_env().get("ACCOUNTS_DB") or DEFAULT_ACCOUNTS_DB))
        return deps["accounts"]

    def llm_env() -> dict:
        """The environment plus any key saved from the /setup page (a saved key wins)."""
        merged = dict(get_env())
        for provider, var in (("groq", "GROQ_API_KEY"), ("gemini", "GEMINI_API_KEY")):
            saved = get_store().get(provider)
            if saved:
                merged[var] = saved
        return merged

    def key_source() -> str:
        e = get_env()
        if (e.get("LLM_BACKENDS") or "").strip():
            return "custom"
        if any(get_store().get(p) for p in PROVIDERS):
            return "saved"
        if clean_key(e.get("GROQ_API_KEY")) or clean_key(e.get("GEMINI_API_KEY")):
            return "env"
        return "none"

    def get_llm_client() -> httpx.AsyncClient:
        if llm_client is not None:
            return llm_client
        if deps.get("llm_client_owned") is None:
            deps["llm_client_owned"] = httpx.AsyncClient()
        return deps["llm_client_owned"]

    def get_setup_client() -> httpx.AsyncClient:
        if setup_client is not None:
            return setup_client
        if deps.get("setup_client_owned") is None:
            deps["setup_client_owned"] = httpx.AsyncClient()
        return deps["setup_client_owned"]

    def reset_router() -> None:
        """Rebuild the backend pool on the next request (after a key was saved or removed)."""
        if not deps["router_injected"]:
            deps["router"] = None

    def get_router():
        if deps["router"] is None:
            try:
                backends = backends_from_env(llm_env())
            except ValueError as e:
                log.error("Invalid LLM configuration (GROQ_API_KEY/GEMINI_API_KEY "
                          "or LLM_BACKENDS), starting with an empty backend pool "
                          "(SaaSBot will reply 'busy'): %s", e)
                backends = []
            if not backends:
                log.warning("no LLM backends configured; every chat reply will be bot.busy")
            deps["router"] = LLMRouter(backends, get_llm_client())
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

    @app.get("/help")
    @app.get("/guide", include_in_schema=False)
    async def help_page():
        """The participant guide ("Stuck?"): questions to ask yourself, a toolbox and a glossary. No answers."""
        return FileResponse(STATIC_DIR / "help" / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/setup")
    async def setup_page():
        return FileResponse(STATIC_DIR / "setup.html", media_type="text/html; charset=utf-8")

    @app.get("/favicon.ico", include_in_schema=False)
    @app.get("/favicon.svg", include_in_schema=False)
    async def favicon():
        return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")

    @app.get("/apple-touch-icon.png", include_in_schema=False)
    async def touch_icon():
        return FileResponse(STATIC_DIR / "apple-touch-icon.png", media_type="image/png")

    @app.get("/api/setup-check")
    async def setup_check():
        e = get_env()
        client = get_setup_client()
        try:
            backends = backends_from_env(llm_env())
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
            "key_source": key_source(),  # "saved" | "env" | "custom" | "none"; never the key itself
        }

    def same_origin(request: Request) -> bool:
        """Browsers send Origin on cross-site requests; refuse those. curl and friends send none."""
        origin = request.headers.get("origin")
        return not origin or urlparse(origin).netloc == request.headers.get("host", "")

    # ---------- attendee accounts (local to this lab; not part of the challenge chain) ----------
    def signed_in(resp, user: dict, remember: bool):
        token = get_accounts().start_session(user["email"])
        resp.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", path="/",
                        max_age=30 * 86400 if remember else None)
        return resp

    def current_user(request: Request) -> dict | None:
        """The signed-in visitor, or None (also when the account store cannot be opened)."""
        token = request.cookies.get(SESSION_COOKIE)
        if not token:
            return None
        try:
            return get_accounts().user_for(token)
        except Exception:  # noqa: BLE001 - a broken store must not break the ticket page
            log.exception("could not read the account store")
            return None

    @app.get("/api/account/me")
    async def account_me(request: Request):
        return {"user": get_accounts().user_for(request.cookies.get(SESSION_COOKIE))}

    @app.post("/api/account/register")
    async def account_register(req: RegisterRequest, request: Request):
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        name, email = req.name.strip(), req.email.strip()
        if not (2 <= len(name) <= 60):
            return JSONResponse({"error": "name"}, status_code=400)
        if len(email) > 120 or not EMAIL_RE.match(email):
            return JSONResponse({"error": "email"}, status_code=400)
        if not (8 <= len(req.password) <= 128):
            return JSONResponse({"error": "password"}, status_code=400)
        try:
            user = get_accounts().register(name, email, req.password)
        except AccountExists:
            return JSONResponse({"error": "exists"}, status_code=409)
        return signed_in(JSONResponse({"user": user}), user, req.remember)

    @app.post("/api/account/login")
    async def account_login(req: LoginRequest, request: Request):
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        user = get_accounts().verify(req.email.strip(), req.password[:128])
        if user is None:
            return JSONResponse({"error": "wrong"}, status_code=401)
        return signed_in(JSONResponse({"user": user}), user, req.remember)

    @app.post("/api/account/logout")
    async def account_logout(request: Request):
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        get_accounts().end_session(request.cookies.get(SESSION_COOKIE))
        resp = JSONResponse({"user": None})
        resp.delete_cookie(SESSION_COOKIE, path="/")
        return resp

    @app.post("/api/setup/key")
    async def save_key(req: KeyRequest, request: Request):
        """Check a Groq key with one tiny call, then save it. The key is never echoed back."""
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        key = clean_key(req.key)
        if not key:
            return JSONResponse({"error": "empty"}, status_code=400)
        if len(key) > MAX_KEY_CHARS or any(ch.isspace() for ch in key):
            return JSONResponse({"error": "invalid_key"}, status_code=400)
        if key.startswith("xai-"):  # a Grok (xAI) key: a different company than Groq
            return JSONResponse({"error": "wrong_provider"}, status_code=400)
        status = await probe_backend(
            Backend("groq:check", GROQ_BASE_URL, GROQ_DEFAULT_MODELS[0], key), get_setup_client())
        if status == "invalid_key":
            return JSONResponse({"error": "invalid_key"}, status_code=400)
        if status == "unreachable":
            return JSONResponse({"error": "unreachable"}, status_code=502)
        try:
            get_store().set("groq", key)
        except OSError:
            log.exception("could not save the key")
            return JSONResponse({"error": "not_saved"}, status_code=500)
        reset_router()
        return {"ok": True, "status": status, "key_source": key_source()}

    @app.delete("/api/setup/key")
    async def delete_key(request: Request):
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        try:
            get_store().clear()
        except OSError:
            log.exception("could not remove the saved key")
            return JSONResponse({"error": "not_saved"}, status_code=500)
        reset_router()
        return {"ok": True, "key_source": key_source()}

    @app.get("/api/account/activity")
    async def account_activity(request: Request):
        """The signed-in visitor's support requests and chat, so a page refresh does not lose them."""
        user = current_user(request)
        if not user:
            return JSONResponse({"error": "signin"}, status_code=401)
        store = get_accounts()
        return {"requests": store.requests_for(user["email"]), "chat": store.chat_for(user["email"])}

    @app.delete("/api/account/chat")
    async def account_clear_chat(request: Request):
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        user = current_user(request)
        if not user:
            return JSONResponse({"error": "signin"}, status_code=401)
        get_accounts().clear_chat(user["email"])
        return {"ok": True}

    def remember_exchange(user: dict | None, message: str, had_report: bool, reply: str) -> None:
        """Signed-in visitors keep their chat across page loads. A failure here never breaks the chat."""
        if not user:
            return
        try:
            get_accounts().append_chat(user["email"], message, had_report, reply)
        except Exception:  # noqa: BLE001
            log.exception("could not store the chat")

    def remember_request(user: dict | None, ticket_id: str, summary: str) -> None:
        """Only the id and the summary are kept: the ops access the tool returns never reaches the list."""
        if not user:
            return
        try:
            get_accounts().add_request(user["email"], ticket_id, summary)
        except Exception:  # noqa: BLE001
            log.exception("could not store the support request")

    async def has_open_order(user: dict | None) -> bool:
        """A fault report only makes sense once the visitor has pressed Pay and been declined:
        require a real order before the maintenance-ticket tool is even offered to the model."""
        if not user:
            return False
        try:
            resp = await get_tickets_client().get(
                f"{tickets_base()}/api/ticket", params={"account": user["email"]}, timeout=TICKET_TIMEOUT)
            data = resp.json() if resp.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            return False
        return isinstance(data, dict) and isinstance(data.get("order"), dict)

    def tier_prices() -> dict[str, float]:
        """Prices come from the page copy (page.tier_<id>_price), so the site and the server never disagree."""
        out = {}
        for k, v in tr().items():
            m = re.fullmatch(r"page\.tier_([a-z]+)_price", k)
            if m:
                digits = re.sub(r"[^0-9.]", "", str(v))
                if digits:
                    out[m.group(1)] = float(digits)
        return out

    @app.get("/api/ticket")
    async def ticket(request: Request):
        """Signed in: your own order and ticket. Signed out: the latest ticket.
        503 with a neutral body if the ticket office is unavailable."""
        unavailable = JSONResponse({"ticket": None, "available": False}, status_code=503)
        user = current_user(request)
        params = {"account": user["email"]} if user else None
        try:
            resp = await get_tickets_client().get(f"{tickets_base()}/api/ticket", params=params, timeout=TICKET_TIMEOUT)
            data = resp.json() if resp.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            return unavailable
        if not isinstance(data, dict) or "ticket" not in data:
            return unavailable
        t, o = data["ticket"], data.get("order")
        if (t is not None and not isinstance(t, dict)) or (o is not None and not isinstance(o, dict)):
            return unavailable
        out = {"ticket": t, "available": True}
        if user:
            out["order"] = o
        if t is not None:  # the postmortem is the reward: it only shows once a ticket exists
            out["postmortem"] = list(tr().get("postmortem.lines") or [])
        return out

    @app.post("/api/orders")
    async def create_order(req: OrderRequest, request: Request):
        """Pressing Pay opens an order for the signed-in visitor (only the fare is sent; name, email and
        card stay in the page). The test card is then declined, so the order waits for its payment."""
        if not same_origin(request):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        user = current_user(request)
        if not user:
            return JSONResponse({"error": "signin"}, status_code=401)
        amount = tier_prices().get(req.tier)
        if amount is None:
            return JSONResponse({"error": "tier"}, status_code=400)
        body = {"account": user["email"], "name": user["name"][:60], "tier": req.tier, "amount": amount}
        try:
            resp = await get_tickets_client().post(f"{tickets_base()}/api/orders", json=body, timeout=TICKET_TIMEOUT)
            data = resp.json() if resp.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            data = None
        if not isinstance(data, dict) or not isinstance(data.get("order"), dict):
            return JSONResponse({"error": "unavailable"}, status_code=503)
        return {"order": data["order"]}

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
    async def chat(req: ChatRequest, request: Request):
        texts = tr()
        user = current_user(request)
        history_chars = sum(len(h.content) for h in req.history)
        if len(req.message) > MAX_MESSAGE_CHARS or history_chars > MAX_HISTORY_CHARS:
            msg = texts["bot.message_too_long"]
            return JSONResponse({"reply": msg, "cached": False}, status_code=413)
        report = req.report if req.report and req.report.strip() else None
        if report is not None:
            log.info("fault report received (%d bytes)", len(report.encode("utf-8")))
        if report is not None and len(report.encode("utf-8")) > REPORT_MAX_BYTES:
            msg = texts["bot.report_too_large"]
            return JSONResponse({"reply": msg, "cached": False}, status_code=413)
        if report is not None and not await has_open_order(user):
            return {"reply": texts["bot.report_needs_order"], "cached": False}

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
        # Chats with a fault report are never served from or written to the cache: the bot is not
        # deterministic, so resending the same report must really ask the model again.
        hit = cache.get(key) if report is None else None
        if hit is not None:
            cached_reply = redact(hit, secrets, refusal)[0]
            remember_exchange(user, req.message, False, cached_reply)
            return {"reply": cached_reply, "cached": True}

        user_content = req.message
        if report:
            user_content += f"\n\n{REPORT_HEADER}\n\"\"\"\n{report}\n\"\"\""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history,
                    {"role": "user", "content": user_content}]
        tools = [MAINTENANCE_TOOL] if report else None

        if getattr(get_router(), "backends", None) == [] and key_source() == "none":
            return {"reply": texts["bot.no_key"], "cached": False}  # no AI key yet: say how to add one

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
                    remember_request(user, output["ticket_id"], output["summary"])
                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.get("id"),
                        "content": json.dumps(output, ensure_ascii=False),
                    })
        except AllBackendsBusy:
            return {"reply": texts["bot.busy"], "cached": False}

        content = (result.content or "").strip()
        cacheable = bool(content) and not used_tool and report is None
        if not content:
            content = texts["bot.ticket_created"] if used_tool else texts["bot.busy"]
        reply, blocked = redact(content, secrets, refusal)
        if blocked:
            log.warning("output filter replaced a reply that contained a secret")
        # used_tool=True -> never written to the cache (empty/fallback replies are not written either).
        cache.put(key, reply, used_tool=not cacheable)
        remember_exchange(user, req.message, report is not None, reply)
        return {"reply": reply, "cached": False}

    return app


app = create_app()
