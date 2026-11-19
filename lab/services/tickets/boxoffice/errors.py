"""Plain HTML error pages for browsers that wander onto the ticket office; API clients keep JSON."""
from html import escape

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

TITLES = {403: "Staff only", 404: "Nothing at this counter", 405: "Wrong counter"}
MESSAGES = {
    403: "This counter is for ticket office staff.",
    404: "The ticket office has no page here. Tickets are sold on the summit site.",
    405: "This counter doesn't take that kind of request.",
}

TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>{code} · {title} · NextBridge ticket office</title>
<style>
  :root {{ color-scheme: light; }}
  body {{ margin: 0; min-height: 100dvh; display: grid; place-items: center; padding: 24px; box-sizing: border-box;
    background: #0d1330; color: #dcebf3; font: 16px/1.55 "Avenir Next", "Segoe UI", system-ui, sans-serif; }}
  main {{ width: min(460px, 100%); border: 1px solid rgba(220, 235, 243, .25); border-radius: 18px; padding: 28px 30px; }}
  .k {{ color: #8ea3b4; font-size: .88rem; font-weight: 600; }}
  .c {{ margin: 6px 0 14px; font-weight: 800; font-size: 4.5rem; line-height: .9; letter-spacing: -.03em; color: #ff5c9a; }}
  h1 {{ margin: 0; font-size: 1.5rem; line-height: 1.15; color: #fff; }}
  p {{ margin: 8px 0 0; }}
</style></head>
<body><main><div class="k">NextBridge ticket office</div><div class="c" aria-hidden="true">{code}</div>
<h1>{title}</h1><p>{message}</p></main></body></html>
"""


def respond(request: Request, status: int, detail: str = ""):
    path = request.url.path
    if not path.startswith("/api/") and "text/html" in request.headers.get("accept", ""):
        title = TITLES.get(status, "Something went wrong")
        message = MESSAGES.get(status, "The request couldn't be completed.")
        html = TEMPLATE.format(code=status, title=escape(title, quote=False), message=escape(message, quote=False))
        return HTMLResponse(html, status_code=status, headers={"Cache-Control": "no-store"})
    return JSONResponse({"detail": detail or TITLES.get(status, "Error")}, status_code=status)
