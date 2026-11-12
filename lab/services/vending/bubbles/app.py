"""Bubbles vending service: signed payment webhook, SSE events and the projector screen."""
import asyncio
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from .story import default_story_path, load_story

log = logging.getLogger("bubbles.app")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
SIGNATURE_HEADER = "X-SipSaaS-Signature"
HEARTBEAT_SECONDS = 15
PUBLIC_STORY_PREFIX = "vending."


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
    webhook_secret string (it is not hex-decoded). Header: X-SipSaaS-Signature.
    """
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _read(secrets_dir: Path, name: str) -> str:
    return (secrets_dir / name).read_text(encoding="utf-8").strip()


def create_app(secrets_dir=None, story_path=None) -> FastAPI:
    """Secrets are read on the first webhook request; /secrets is not needed at import time."""
    app = FastAPI(title="Bubbles", docs_url=None, redoc_url=None, openapi_url=None)
    sdir = Path(secrets_dir or os.environ.get("SECRETS_DIR", "/secrets"))
    spath = Path(story_path) if story_path else default_story_path()
    broadcaster = Broadcaster()
    dispensed: set[str] = set()  # in-memory is enough for a single-team lab
    app.state.broadcaster = broadcaster

    def tr() -> dict:
        return load_story(spath)

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/screen")
    async def screen():
        return FileResponse(STATIC_DIR / "screen.html")

    @app.get("/api/story")
    async def story():
        return {k: v for k, v in tr().items() if k.startswith(PUBLIC_STORY_PREFIX)}

    @app.post("/api/webhook/payment")
    async def payment(request: Request):
        raw = await request.body()
        try:
            secret = _read(sdir, "webhook_secret")
        except OSError:
            log.error("webhook_secret missing")
            return JSONResponse({"error": tr()["vending.bad_signature"]}, status_code=401)
        given = request.headers.get(SIGNATURE_HEADER, "")
        # The signature is verified BEFORE the JSON is parsed.
        if not hmac.compare_digest(given.encode("utf-8"), expected_signature(secret, raw).encode("utf-8")):
            return JSONResponse({"error": tr()["vending.bad_signature"]}, status_code=401)
        try:
            data = json.loads(raw)
        except ValueError:
            return JSONResponse({"error": tr()["vending.bad_request"]}, status_code=400)
        if not isinstance(data, dict):
            return JSONResponse({"error": tr()["vending.bad_request"]}, status_code=400)
        order_id = data.get("order_id")
        if data.get("status") != "paid" or not isinstance(order_id, str) or not order_id:
            return JSONResponse({"error": tr()["vending.bad_request"]}, status_code=400)
        if order_id in dispensed:
            return {"result": "already_dispensed"}
        dispensed.add(order_id)
        try:
            team = _read(sdir, "team_name")
        except OSError:
            team = ""
        broadcaster.publish({"team": team, "at": datetime.now(timezone.utc).isoformat()})
        return {"result": "dispensed"}

    @app.get("/api/events")
    async def events(request: Request):
        async def stream():
            q = broadcaster.subscribe()
            try:
                yield ": hello\n\n"
                while not await request.is_disconnected():
                    try:
                        event = await asyncio.wait_for(q.get(), HEARTBEAT_SECONDS)
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    yield f"event: dispensed\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
            finally:
                broadcaster.unsubscribe(q)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app


app = create_app()
