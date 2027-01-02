"""api.routes.admin: the owner's local admin page (ADR-054).

The admin right is being at the computer: no account, no password. `mount_admin` puts `admin_app`
at /admin only when POLITY_ADMIN=1, and the lock sits in front of everything under it, so a wrong
method, a trailing slash, a WebSocket or a route added later is refused like the page itself.
Being a mounted app, it is in neither the API description nor the engine in the browser.

The lock reads the request, so it cannot see a relay that leaves no trace in it (an SSH or TCP
tunnel, a proxy that adds no header and rewrites Host).
"""
from __future__ import annotations

import importlib.util
import ipaddress
import json
import re
import sys
from functools import lru_cache, partial
from pathlib import Path
from types import ModuleType
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.requests import HTTPConnection
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from api.core.config import get_settings
from api.domain.polity import atlas_flow_fr
from api.domain.polity.agents import ISSUES
from api.domain.polity.atlas_flow import flow_run, page_content
from api.domain.polity.explorer_workers import explorer_roots
from api.domain.polity.run_catalog import RunRoot, find_run, list_runs

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
_PAGE = _SCRIPTS / "engine_atlas" / "flow"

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


# ── the engine atlas: scripts/engine_atlas/flow on the runs the explorer lists ──


@lru_cache(maxsize=1)
def _tool() -> ModuleType:
    """scripts/build_engine_atlas.py: the atlas's content, and the old page with its replay of a run."""
    spec = importlib.util.spec_from_file_location("build_engine_atlas", _SCRIPTS / "build_engine_atlas.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look themselves up there
    spec.loader.exec_module(module)
    return module


def _roots() -> tuple[tuple[RunRoot, ...], int]:
    settings = get_settings()
    return explorer_roots(settings.polity_run_roots), settings.polity_explorer_max_journal_bytes


@lru_cache(maxsize=1)
def _index() -> Any:
    """The old atlas's run index, over the runs the explorer lists (its keys, and its refusal of files
    outside its folders)."""
    base: Any = _tool().RunIndex

    class CatalogIndex(base):  # type: ignore[misc]
        def found(self) -> list[tuple[str, str, str, Path, dict[str, Any]]]:
            return [(e.key, e.label, e.relative_path, e.run_dir, e.record) for e in list_runs(*_roots())]

    return CatalogIndex([])


def _file(name: str, media_type: str) -> FileResponse:
    return FileResponse(_PAGE / name, media_type=media_type, headers={"Cache-Control": "no-cache"})


@admin_app.get("/atlas")
def atlas() -> FileResponse:
    return _file("index.html", "text/html")


@admin_app.get("/atlas/flow.js")
def atlas_flow_view() -> FileResponse:
    return _file("flow.js", "text/javascript")


@admin_app.get("/atlas/fonts.css")
def atlas_font_faces() -> FileResponse:
    return _file("fonts.css", "text/css")


admin_app.mount("/atlas/fonts", StaticFiles(directory=_PAGE / "fonts"))


Lang = Literal["en", "fr"]
"""The page asks for the app's language; the old atlas stays in English."""


def _french() -> dict[str, str]:
    """The French of what the page shows of content.json and of the engine's issues, keyed by the English."""
    texts: dict[str, str] = json.loads((_PAGE / "content.fr.json").read_text(encoding="utf-8"))
    return texts


@admin_app.get("/atlas/i18n.js")
def atlas_strings() -> FileResponse:
    return _file("i18n.js", "text/javascript")


@admin_app.get("/atlas/data")
def atlas_data(lang: Lang = "en") -> Response:
    tool = _tool()
    return JSONResponse(page_content(tool.load_content(), tool.commit(), _french() if lang == "fr" else {}))


@admin_app.get("/atlas/runs")
def atlas_runs() -> Response:
    return JSONResponse(_index().listing())


@admin_app.get("/atlas/run/{key}")
def atlas_run(key: str, lang: Lang = "en") -> Response:
    roots, max_bytes = _roots()
    entry = find_run(roots, key, max_bytes)
    if entry is None:
        raise HTTPException(status_code=404, detail="no such run")
    lanes = _tool().load_content()["lanes"]
    if lang == "fr":
        texts = _french()
        issues = [texts.get(issue.name, issue.name) for issue in ISSUES]
        run = flow_run(entry.run_dir, lanes, partial(atlas_flow_fr.sentence, issues=issues))
    else:
        run = flow_run(entry.run_dir, lanes)
    return JSONResponse({**run, "key": key, "path": entry.relative_path})


@admin_app.get("/atlas/old/", response_class=HTMLResponse)
def old_atlas() -> str:
    """The atlas as it was (rules, prompts, A against B), without its links to another site's fonts."""
    page: str = _tool().render_page(None)
    return re.sub(r'<link [^>]*fonts\.(googleapis|gstatic)\.com[^>]*>\n?', "", page)


@admin_app.get("/atlas/old/runs")
def old_atlas_runs() -> Response:
    return JSONResponse(_index().listing())


@admin_app.get("/atlas/old/run")
def old_atlas_run(k: str = "") -> Response:
    roots, max_bytes = _roots()
    body = _index().replay(k) if find_run(roots, k, max_bytes) is not None else None
    if body is None:
        raise HTTPException(status_code=404, detail="no such run")
    return Response(body, media_type="application/json")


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
