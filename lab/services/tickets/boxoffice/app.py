"""NextBridge ticket office: signed payment webhook, latest ticket and SSE events."""
import asyncio
import hashlib
import hmac
import json
import logging
import math
import os
import secrets
import string
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import errors
from .story import default_story_path, load_story

def _configure_logging(package: str) -> None:
    """Show this service's own INFO logs (uvicorn only configures its own loggers).
    The instructor follows the rings with `docker compose logs -f`; secrets are never logged."""
    pkg = logging.getLogger(package)
    if not pkg.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
        pkg.addHandler(handler)
        pkg.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())


_configure_logging("boxoffice")
log = logging.getLogger("boxoffice.app")

SIGNATURE_HEADER = "X-NextBridge-Signature"
HEARTBEAT_SECONDS = 15
ATTENDEE_MAX_CHARS = 60
MAX_BODY_BYTES = 16 * 1024
DEFAULT_ATTENDEE = "Thirsty Attendee"
TICKET_PREFIX = "NB26-"
_ID_ALPHABET = string.ascii_uppercase + string.digits


class Broadcaster:
    """Simple broadcast channel holding one asyncio.Queue per subscriber."""

    def __init__(self):
        self._subs: list[asyncio.Queue] = []

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subs.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        if q in self._subs:
            self._subs.remove(q)

    def publish(self, event: dict) -> None:
        for q in list(self._subs):
            q.put_nowait(event)


def expected_signature(secret: str, raw_body: bytes) -> str:
    """Produces a signature in the form `sha256=<lowercase hex>`.

    HMAC-SHA256 is computed over the RAW REQUEST BODY BYTES (do not
    re-serialize the JSON) and the key is the UTF-8 bytes of the
    webhook_secret string (it is not hex-decoded). Header: X-NextBridge-Signature.
    """
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def new_ticket_id() -> str:
    return TICKET_PREFIX + "".join(secrets.choice(_ID_ALPHABET) for _ in range(6))


ORDER_PREFIX = "NB26-ORD-"
ACCOUNT_MAX_CHARS = 254
TIER_MAX_CHARS = 32


def new_order_id() -> str:
    return ORDER_PREFIX + "".join(secrets.choice(_ID_ALPHABET) for _ in range(6))


async def sse_frames(q: asyncio.Queue, heartbeat: float = HEARTBEAT_SECONDS):
    """SSE frames: a hello comment, then one `ticket` event per issuance, keep-alive comments in between."""
    yield ": hello\n\n"
    while True:
        try:
            ticket = await asyncio.wait_for(q.get(), heartbeat)
        except asyncio.TimeoutError:
            yield ": ping\n\n"
            continue
        yield f"event: ticket\ndata: {json.dumps(ticket, ensure_ascii=False)}\n\n"


def _read(secrets_dir: Path, name: str) -> str:
    return (secrets_dir / name).read_text(encoding="utf-8").strip()


def _is_number(v) -> bool:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:  # integer too large for a float
        return False


class OrderRequest(BaseModel):
    """Created by the summit site when a signed-in visitor tries to pay; the card is then declined."""
    account: str = Field(min_length=3, max_length=ACCOUNT_MAX_CHARS)
    name: str = Field(min_length=1, max_length=ATTENDEE_MAX_CHARS)
    tier: str = Field(min_length=1, max_length=TIER_MAX_CHARS)
    amount: float = Field(gt=0, lt=100000)


def create_app(secrets_dir=None, story_path=None) -> FastAPI:
    """Secrets are read on the first webhook request; /secrets is not needed at import time."""
    app = FastAPI(title="NextBridge ticket office", docs_url=None, redoc_url=None, openapi_url=None)
    sdir = Path(secrets_dir or os.environ.get("SECRETS_DIR", "/secrets"))
    spath = Path(story_path) if story_path else default_story_path()
    broadcaster = Broadcaster()
    issued: dict[str, dict] = {}  # order_id -> ticket; in-memory is enough for a local lab
    orders: dict[str, dict] = {}  # order_id -> order (pending until a valid payment arrives)
    by_account: dict[str, dict] = {}  # account -> {"order": latest order id, "ticket": latest ticket}
    state: dict = {"latest": None}
    app.state.broadcaster = broadcaster

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        resp = errors.respond(request, exc.status_code, str(exc.detail))
        for k, v in (exc.headers or {}).items():
            resp.headers[k] = v
        return resp

    def tr() -> dict:
        return load_story(spath)

    def error(key: str, status: int) -> JSONResponse:
        return JSONResponse({"error": tr()[key]}, status_code=status)

    def default_attendee() -> str:
        try:
            return _read(sdir, "attendee_name") or DEFAULT_ATTENDEE
        except OSError:
            return DEFAULT_ATTENDEE

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    def public_order(o: dict | None) -> dict | None:
        if o is None:
            return None
        return {k: o[k] for k in ("order_id", "tier", "amount", "status", "created_at")}

    @app.get("/api/ticket")
    async def ticket(account: str | None = None):
        if account is None:
            return {"ticket": state["latest"]}
        mine = by_account.get(account.strip().lower(), {})
        return {"ticket": mine.get("ticket"), "order": public_order(orders.get(mine.get("order", "")))}

    @app.post("/api/orders")
    async def create_order(req: OrderRequest):
        account = req.account.strip().lower()
        mine = by_account.setdefault(account, {})
        current = orders.get(mine.get("order", ""))
        if current and current["status"] == "pending" and current["tier"] == req.tier and current["amount"] == req.amount:
            return {"order": public_order(current)}
        if current and current["status"] == "pending":
            current["status"] = "cancelled"
        o = {"order_id": new_order_id(), "account": account, "name": req.name.strip(), "tier": req.tier,
             "amount": req.amount, "status": "pending",
             "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        orders[o["order_id"]] = o
        mine["order"] = o["order_id"]
        log.info("order %s opened (%s, %s)", o["order_id"], o["tier"], o["amount"])
        return {"order": public_order(o)}

    @app.post("/api/webhook/payment")
    async def payment(request: Request):
        # Size limit first: nothing is hashed or parsed for oversized bodies.
        declared = request.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
            return error("office.too_large", 413)
        raw = await request.body()
        if len(raw) > MAX_BODY_BYTES:
            return error("office.too_large", 413)
        try:
            secret = _read(sdir, "webhook_secret")
        except OSError:
            log.error("webhook_secret missing")
            return error("office.bad_signature", 401)
        given = request.headers.get(SIGNATURE_HEADER, "")
        # The signature is verified BEFORE the JSON is parsed.
        if not hmac.compare_digest(given.encode("utf-8"), expected_signature(secret, raw).encode("utf-8")):
            log.warning("payment webhook rejected: bad or missing signature (%d bytes)", len(raw))
            return error("office.bad_signature", 401)
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            return error("office.bad_request", 400)
        if not isinstance(data, dict):
            return error("office.bad_request", 400)
        order_id = data.get("order_id")
        amount = data.get("amount")
        attendee = data.get("attendee")
        if (data.get("status") != "paid" or not isinstance(order_id, str) or not order_id
                or not _is_number(amount)):
            return error("office.bad_request", 400)
        if attendee is not None and (not isinstance(attendee, str) or len(attendee) > ATTENDEE_MAX_CHARS):
            return error("office.bad_request", 400)
        if order_id in issued:
            return {"status": "already_issued", "ticket": issued[order_id]}
        order = orders.get(order_id)
        if order is None or order["status"] != "pending":
            log.warning("payment webhook rejected: no open order %s", order_id[:40])
            return error("office.unknown_order", 400)
        if float(amount) != float(order["amount"]):
            log.warning("payment webhook rejected: amount does not match order %s", order_id)
            return error("office.amount_mismatch", 400)
        t = {
            "ticket_id": new_ticket_id(),
            "attendee": (attendee or "").strip() or order["name"] or default_attendee(),
            "order_id": order_id,
            "amount": amount,
            "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        issued[order_id] = t
        order["status"] = "paid"
        by_account.setdefault(order["account"], {})["ticket"] = t
        state["latest"] = t
        broadcaster.publish(t)
        log.info("ticket %s issued for order %s", t["ticket_id"], order_id)
        return {"status": "issued", "ticket": t}

    @app.get("/api/events")
    async def events(request: Request):
        async def stream():
            q = broadcaster.subscribe()
            try:
                async for frame in sse_frames(q):
                    if await request.is_disconnected():
                        break
                    yield frame
            finally:
                broadcaster.unsubscribe(q)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app


app = create_app()
