"""Branded error pages for people browsing the site; API clients keep getting JSON."""
from html import escape as _escape
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

def escape(text: str) -> str:
    """Text nodes only: &, < and > are enough there."""
    return _escape(text, quote=False)


PAGES = {
    401: ("Sign in first", "Signed in only",
          "This page needs an account. Sign in from the summit page and try again."),
    403: ("Staff only", "Denied",
          "This door is for the NextBridge crew. Your ticket doesn't open it."),
    404: ("This gate doesn't exist", "No such gate",
          "The page isn't on the departures board. Check the address, or head back to the summit."),
    405: ("Wrong door", "Wrong door",
          "This address exists, but it doesn't take that kind of request."),
    500: ("We're running late", "Delayed",
          "Something broke on our side. Try again in a minute, or check that your lab is running."),
}
GENERIC = ("Something went wrong", "Halted", "The request couldn't be completed. Head back to the summit and try again.")

# Addresses scanners and curious visitors try first. They answer 403 instead of 404.
STAFF_ONLY = ("/admin", "/administrator", "/wp-admin", "/wp-login.php", "/.env", "/.git", "/config",
              "/backup", "/server-status", "/phpmyadmin", "/internal")


def is_staff_only(path: str) -> bool:
    p = path.rstrip("/").lower() or "/"
    return any(p == s or p.startswith(s + "/") for s in STAFF_ONLY)


def wants_html(request: Request) -> bool:
    path = request.url.path
    if path.startswith("/api/") or path.startswith("/static/"):
        return False
    return "text/html" in request.headers.get("accept", "")


class ErrorPages:
    def __init__(self, template: Path):
        self.template = template.read_text(encoding="utf-8")

    def render(self, status: int, path: str) -> str:
        title, stamp, message = PAGES.get(status, GENERIC)
        extra = ""
        if status == 500:
            extra = '<a class="link" href="/setup">Check your setup</a>'
        shown = path if len(path) <= 32 else path[:31] + "…"
        return (self.template.replace("__CODE__", str(status)).replace("__TITLE__", escape(title))
                .replace("__STAMP__", escape(stamp)).replace("__MESSAGE__", escape(message))
                .replace("__PATH__", escape(shown)).replace("__EXTRA__", extra))

    def respond(self, request: Request, status: int, detail: str = ""):
        if wants_html(request):
            return HTMLResponse(self.render(status, request.url.path), status_code=status,
                                headers={"Cache-Control": "no-store"})
        return JSONResponse({"detail": detail or PAGES.get(status, GENERIC)[0]}, status_code=status)
