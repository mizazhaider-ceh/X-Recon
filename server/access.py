"""Who may use the dashboard: only the person who started it.

The server listens on this computer, but every website open in the same
browser can also send requests to it. So each request has to pass:

1. Host: the address must be 127.0.0.1 or localhost (stops foreign names that
   point at this computer).
2. Session: a cookie that is only given in exchange for a one-time launch link
   printed in the terminal.
3. Origin: sockets, and requests that change something, must come from a page
   of X-Recon itself. Browsers do not apply cross-site rules to sockets, so
   this check cannot be left to them.
"""

import re
import secrets

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import cookie_parser
from starlette.responses import HTMLResponse, JSONResponse

CONTROL_HEADER = "X-XRecon-Control"
OPEN_PATH = "/open"
LINK_PATH = "/api/launch-link"

_HOST = re.compile(r"(?:127\.0\.0\.1|localhost)(?::\d{1,5})?")
_SAFE_METHODS = {"GET", "HEAD"}
_LOCKED_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>X-Recon is locked</title>
<style>body{background:#050505;color:#f0f0f0;font:16px/1.6 system-ui,sans-serif;max-width:34rem;margin:15vh auto;padding:0 1.5rem}
h1{color:#00f3ff;font-size:1.5rem}code{color:#00ff9d}</style></head>
<body><h1>Open X-Recon from the terminal</h1>
<p>This page only opens through the link that X-Recon prints when it starts. Each link works once.</p>
<p>For a new link, start <code>python main.py</code> and choose <code>SERVER</code>, then <code>Open dashboard</code>.</p>
</body></html>"""


class Access:
    def __init__(self, port: int):
        self.port = port
        self.session = secrets.token_urlsafe(32)
        self.control_token = secrets.token_urlsafe(32)
        # Cookies are shared between all ports of a host, so the name holds the port
        self.cookie_name = f"xrecon_{port}"
        self._links: set[str] = set()

    def new_launch_link(self) -> str:
        key = secrets.token_urlsafe(32)
        self._links.add(key)
        return f"http://127.0.0.1:{self.port}{OPEN_PATH}?key={key}"

    def use_launch_key(self, key: str) -> bool:
        if key in self._links:
            self._links.remove(key)
            return True
        return False

    def has_session(self, headers: Headers) -> bool:
        value = cookie_parser(headers.get("cookie", "")).get(self.cookie_name, "")
        return secrets.compare_digest(value.encode(), self.session.encode())

    def refusal(self, scope) -> int | None:
        """The status code to refuse this request with, or None to let it in."""
        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        if len(hosts) != 1 or not _HOST.fullmatch(hosts[0]):
            return 400
        origin = headers.get("origin")
        path, method = scope["path"], scope.get("method", "GET")

        if scope["type"] == "http" and path == OPEN_PATH and method in _SAFE_METHODS:
            return None  # the route checks the key
        if scope["type"] == "http" and path == LINK_PATH and method == "POST":
            # Used by the server manager, never by a web page
            token = headers.get(CONTROL_HEADER, "")
            allowed = origin is None and secrets.compare_digest(token.encode(), self.control_token.encode())
            return None if allowed else 403

        if not self.has_session(headers):
            return 403
        changes_something = scope["type"] == "websocket" or method not in _SAFE_METHODS
        if changes_something and origin != f"http://{hosts[0]}":
            return 403
        return None


class AccessMiddleware:
    """Applies `Access` to every request and socket, and adds the safety headers."""

    def __init__(self, app, access: Access):
        self.app = app
        self.access = access

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        status = self.access.refusal(scope)
        if scope["type"] == "websocket":
            if status is None:
                await self.app(scope, receive, send)
            else:
                await receive()
                await send({"type": "websocket.close", "code": 1008})
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in page_headers(Headers(scope=scope).get("host", "")).items():
                    headers.setdefault(name, value)
            await send(message)

        if status is None:
            await self.app(scope, receive, send_with_headers)
        else:
            await self._refuse(scope, status)(scope, receive, send_with_headers)

    def _refuse(self, scope, status):
        wants_page = "text/html" in Headers(scope=scope).get("accept", "")
        if wants_page or scope["path"] in ("/", OPEN_PATH):
            return HTMLResponse(_LOCKED_PAGE, status)
        return JSONResponse({"detail": "Open X-Recon from the terminal"}, status)


def locked_page() -> HTMLResponse:
    return HTMLResponse(_LOCKED_PAGE, 403)


def page_headers(host: str) -> dict[str, str]:
    socket_source = f" ws://{host}" if _HOST.fullmatch(host) else ""
    return {
        "Content-Security-Policy": (
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            f"font-src 'self'; connect-src 'self'{socket_source}; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'"),
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cache-Control": "no-store",
    }
