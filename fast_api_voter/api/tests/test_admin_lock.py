"""The lock on the owner's local admin page (api/routes/admin.py, ADR-054).

The page exists only with POLITY_ADMIN=1, and then answers only a request from a loopback
address, with a local Host and no forwarding header. The other half, the Vite proxy saying it
is a proxy, is voter-app/src/viteConfig.test.ts.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import pytest
from fastapi import FastAPI
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from api import browser
from api.core.proxy import trust_proxies
from api.routes.admin import LocalOnly, mount_admin
from api.tests.test_browser_engine import _builder

BACKEND = Path(__file__).resolve().parents[2]
PAGE = "/admin/atlas"
ATLAS = "<title>Engine atlas</title>"
REMOTE = "192.168.1.18"


def ask(
    app: Any,
    path: str = PAGE,
    *,
    peer: str | None = "127.0.0.1",
    hosts: Sequence[str] = ("localhost:4434",),
    headers: Sequence[tuple[str, str]] = (),
    method: str = "GET",
) -> tuple[int, str, Any]:
    """One request as the server would hand it to `app`: status, body, and the client address
    the scope ended with. A raw scope, so that no Host, two Hosts or no client can be asked."""
    scope: dict[str, Any] = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
        "scheme": "http", "path": path, "raw_path": path.encode(), "root_path": "", "query_string": b"",
        "headers": [(b"host", h.encode()) for h in hosts] + [(k.lower().encode(), v.encode()) for k, v in headers],
        "client": (peer, 40000) if peer is not None else None,
        "server": ("127.0.0.1", 4434),
    }
    status, body, asked = 0, b"", False

    async def receive() -> dict[str, Any]:
        nonlocal asked
        if asked:
            await asyncio.Event().wait()  # the client stays connected
        asked = True
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Any) -> None:
        nonlocal status, body
        if message["type"] == "http.response.start":
            status = message["status"]
        else:
            body += message.get("body", b"")

    asyncio.run(app(scope, receive, send))
    return status, body.decode(), scope["client"]


def _mounted(enabled: bool = True) -> FastAPI:
    """An app with the admin page put on it as api/main.py does."""
    app = FastAPI()
    mount_admin(app, enabled)
    return app


# ── the flag, as api/main.py reads it (at import, so in a fresh interpreter) ────

_PROBE = """
import json
from api.main import app, fastapi_app
from api.tests.test_admin_lock import REMOTE, ask
print()
print(json.dumps({
    "admin": [f"{type(r).__name__} {r.path}" for r in fastapi_app.routes if getattr(r, "path", "").startswith("/admin")],
    "openapi": [p for p in fastapi_app.openapi()["paths"] if "admin" in p],
    "local": ask(app)[:2],
    "remote": ask(app, peer=REMOTE)[:2],
    "unknown": ask(app, "/nothing-here")[:2],
}))
"""


def _served(tmp_path: Path, **settings: str) -> dict[str, Any]:
    """What api.main serves with these settings. Run from an empty folder, so no .env is read."""
    env = {k: v for k, v in os.environ.items() if k not in {"POLITY_ADMIN", "FRONTEND_DIR", "POLITY_RUN_ROOTS"}}
    env |= {"PYTHONPATH": str(BACKEND), "REDIS_URL": "", "TRUSTED_PROXIES": "", **settings}
    run = subprocess.run([sys.executable, "-c", _PROBE], capture_output=True, text=True, env=env, cwd=tmp_path)
    assert run.returncode == 0, run.stderr
    answer: dict[str, Any] = json.loads(run.stdout.strip().splitlines()[-1])
    return answer


@pytest.mark.parametrize("flag", [{}, {"POLITY_ADMIN": "0"}], ids=["unset", "0"])
def test_without_the_flag_the_page_does_not_exist(tmp_path, flag):
    served = _served(tmp_path, **flag)
    assert served["admin"] == []
    assert served["local"][0] == 404


def test_with_the_flag_this_computer_gets_the_page_and_it_is_in_no_api_description(tmp_path):
    served = _served(tmp_path, POLITY_ADMIN="1")
    # Nothing under /admin but the locked app, and the 404 on the bare path.
    assert served["admin"] == ["Route /admin", "Mount /admin"]
    status, page = served["local"]
    assert status == 200 and ATLAS in page
    assert served["remote"][0] == 404
    assert served["openapi"] == []


def test_where_the_server_also_serves_the_app_the_page_is_not_the_app_shell(tmp_path):
    """The single-container deploy: the "/" mount answers every unknown path with index.html."""
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("APP-SHELL")

    on = _served(tmp_path, FRONTEND_DIR=str(dist), POLITY_ADMIN="1")
    assert ATLAS in on["local"][1]
    assert on["remote"][0] == 404 and "APP-SHELL" not in on["remote"][1]

    off = _served(tmp_path, FRONTEND_DIR=str(dist))
    assert off["local"] == off["unknown"] == [200, "APP-SHELL"]


def test_the_page_is_mounted_only_when_enabled():
    assert ask(_mounted(enabled=False))[0] == 404
    assert ask(_mounted(enabled=True))[0] == 200


# ── the lock ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("peer", ["127.0.0.1", "127.0.1.1", "::1", "::ffff:127.0.0.1"])
def test_every_loopback_address_is_this_computer(peer):
    assert ask(_mounted(), peer=peer)[0] == 200


@pytest.mark.parametrize("peer", [
    REMOTE,
    "172.17.0.1",  # a published Docker port
    "100.101.102.103",  # Tailscale
    "2001:db8::1",
    "::ffff:192.168.1.18",
    "testclient",  # not an address
    None,  # a Unix socket
])
def test_any_other_address_is_refused(peer):
    assert ask(_mounted(), peer=peer)[0] == 404


@pytest.mark.parametrize("host", ["localhost", "localhost:4434", "LocalHost:4434", "127.0.0.1", "127.0.0.1:9999"])
def test_a_local_host_name_is_accepted(host):
    assert ask(_mounted(), hosts=[host])[0] == 200


@pytest.mark.parametrize("hosts", [
    ["evil.example"], ["evil.example:4434"], [f"{REMOTE}:4434"],
    ["localhost.evil.example"], ["127.0.0.1.nip.io"], ["evil.example@localhost"], ["localhost@evil.example"],
    ["localhost."], ["[::1]:4434"], ["localhost:80:80"], ["localhost "], [""],
    [],  # none
    ["localhost", "evil.example"],  # two
])
def test_any_other_host_is_refused(hosts):
    assert ask(_mounted(), hosts=hosts)[0] == 404


@pytest.mark.parametrize("header", [
    ("X-Forwarded-For", "127.0.0.1"),  # a proxy claiming a local visitor is still a proxy
    ("X-Forwarded-For", ""),
    ("X-Forwarded-Host", "localhost"),
    ("X-Forwarded-Proto", "http"),
    ("X-Forwarded-Port", "3000"),
    ("Forwarded", "for=127.0.0.1"),
    ("X-Real-IP", "127.0.0.1"),
    ("Via", "1.1 proxy"),
])
def test_a_request_through_a_proxy_that_says_so_is_refused(header):
    assert ask(_mounted(), headers=[header])[0] == 404


@pytest.mark.parametrize(("wrap", "peer"), [
    (lambda app: trust_proxies(app, "10.0.0.5"), "10.0.0.5"),  # TRUSTED_PROXIES
    (lambda app: ProxyHeadersMiddleware(app, trusted_hosts="*"), REMOTE),  # uvicorn --forwarded-allow-ips='*'
], ids=["trusted_proxies", "forwarded_allow_ips"])
def test_rewriting_the_client_to_a_local_address_does_not_open_the_lock(wrap, peer):
    status, _, client = ask(wrap(_mounted()), peer=peer, headers=[("X-Forwarded-For", "127.0.0.1")])
    assert client[0] == "127.0.0.1"  # the address check alone would have let it in
    assert status == 404


@pytest.mark.parametrize(("path", "method", "locally"), [
    ("/admin", "GET", 404),  # not the redirect to /admin/, which would show the page is on
    ("/admin", "POST", 404),
    ("/admin/", "GET", 404),
    ("/admin/not-a-page", "GET", 404),
    ("/admin/atlas/", "GET", 307),
    ("/admin/atlas", "POST", 405),
    ("/admin/atlas", "OPTIONS", 405),
])
def test_the_lock_is_in_front_of_everything_under_admin(path, method, locally):
    """Not only of the routes it has: a wrong method or a trailing slash tells a stranger
    nothing, and a route added later is behind it too."""
    assert ask(_mounted(), path, method=method)[0] == locally
    assert ask(_mounted(), path, method=method, peer=REMOTE)[0] == 404


@pytest.mark.parametrize(("peer", "reached"), [("127.0.0.1", True), (REMOTE, False)])
def test_the_lock_holds_websockets_too(peer, reached):
    """None yet: one added later must not be open to the network."""
    seen: list[str] = []
    sent: list[str] = []

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        seen.append(scope["type"])

    async def receive() -> dict[str, Any]:
        return {"type": "websocket.connect"}

    async def send(message: Any) -> None:
        sent.append(message["type"])

    scope = {"type": "websocket", "headers": [(b"host", b"localhost:4434")], "client": (peer, 40000)}
    asyncio.run(LocalOnly(inner)(scope, receive, send))
    assert seen == (["websocket"] if reached else [])
    assert sent == ([] if reached else ["websocket.close"])


# ── the static site ─────────────────────────────────────────────────────────


def test_the_engine_in_the_browser_has_no_admin_page(tmp_path):
    assert ask(browser.app)[0] == 404
    assert "api/routes/admin.py" not in set(_builder().build(tmp_path / "engine.zip"))
