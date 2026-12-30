"""api.routes.admin: the owner's local admin page (ADR-054).

The admin right is being at the computer: no account, no password. `mount_admin` puts `admin_app`
at /admin only when POLITY_ADMIN=1, and the lock sits in front of everything under it, so a wrong
method, a trailing slash, a WebSocket or a route added later is refused like the page itself.
Being a mounted app, it is in neither the API description nor the engine in the browser.

The lock reads the request, so it cannot see a relay that leaves no trace in it (an SSH or TCP
tunnel, a proxy that adds no header and rewrites Host).
"""
from __future__ import annotations

import ipaddress
import re

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.requests import HTTPConnection
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

_LOCAL_HOST = re.compile(r"(localhost|127\.0\.0\.1)(:[0-9]+)?", re.IGNORECASE)
_RELAY_HEADERS = {"forwarded", "via", "x-real-ip"}
_NOT_FOUND = JSONResponse({"detail": "Not Found"}, status_code=404)


def is_local(connection: HTTPConnection) -> bool:
    """True when the request comes from a loopback address, names this computer as its Host and
    carries no forwarding header. All three: a proxy on this computer connects from loopback, and
    a page elsewhere can point a domain name at 127.0.0.1."""
    # ASGI header names are lower-cased.
    if any(name in _RELAY_HEADERS or name.startswith("x-forwarded-") for name in connection.headers.keys()):
        return False
    hosts = connection.headers.getlist("host")
    if len(hosts) != 1 or not _LOCAL_HOST.fullmatch(hosts[0]):
        return False
    try:
        return ipaddress.ip_address(connection.client.host if connection.client else "").is_loopback
    except ValueError:
        return False


class LocalOnly:
    """The lock, as plain ASGI so that it holds WebSockets too."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket") and not is_local(HTTPConnection(scope)):
            refusal = WebSocketClose() if scope["type"] == "websocket" else _NOT_FOUND
            await refusal(scope, receive, send)
            return
        await self.app(scope, receive, send)


admin_app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
admin_app.add_middleware(LocalOnly)


@admin_app.get("/atlas", response_class=HTMLResponse)
def atlas() -> str:
    """Step 1: an empty page."""
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Atlas</title></head><body></body></html>'


def mount_admin(app: FastAPI, enabled: bool) -> None:
    """Put the admin page on `app`, if the flag is on. Call before any "/" mount, which would
    answer for it."""
    if not enabled:
        return
    # The mount matches /admin/..., so the bare /admin would get the router's redirect to
    # /admin/ before the lock, telling anyone that the page is on. (A response as the endpoint
    # answers every method.)
    app.router.routes.append(Route("/admin", _NOT_FOUND, include_in_schema=False))
    app.mount("/admin", admin_app)
