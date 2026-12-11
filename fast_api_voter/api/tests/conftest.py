"""Shared pytest fixtures for api/tests/.

`client` is a plain `TestClient(app)`: 31 test modules each defined that same
fixture. `CANDS` is the three-candidate spatial trio the /api/v2/election
perturber suites all posted (7 identical copies).

slowapi's rate-limit counters live in a process-global `Limiter` (in-memory
storage by default — see api/core/ratelimit.py), so without a reset they
accumulate across the whole test session. Every test that hits a rate-limited
route (the /api/v1 public API, and since the v2 rate-limit rollout, every
/api/v2/simulations and /api/v2/election route) shares one counter per path,
so a test file with many calls to the same endpoint can trip a limit meant
for real per-IP abuse, not a fast local test run.
"""
from __future__ import annotations

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

import api.core.worker_dispatch as wd
from api.core.ratelimit import limiter
from api.main import app

from api.tests.route_bodies import CANDS  # noqa: F401  (the tests import it from here)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture(autouse=True)
def _fresh_worker_semaphore(monkeypatch: pytest.MonkeyPatch) -> None:
    """`worker_dispatch._semaphore` is a module singleton that binds to the first event loop which
    has to *wait* on it (Python >= 3.10), and pytest-asyncio gives every test its own loop. A slot
    held by an earlier test's worker thread (a timed-out `_sleepy`, a cancelled busy loop, the
    live server in test_sockets) made the next test wait, bind or hit the stale binding, and fail
    with "is bound to a different event loop" on a loaded runner. A fresh one per test cuts that
    coupling; threads from earlier tests release into the semaphore they were started with."""
    monkeypatch.setattr(wd, "_semaphore", asyncio.Semaphore(wd.MAX_CONCURRENT_WORKERS))


@pytest.fixture(scope="session")
def flagship() -> Any:
    """scripts/run_polity_flagship.py, imported once as a module (it is a script, not a package)."""
    import importlib.util
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "run_polity_flagship.py"
    spec = importlib.util.spec_from_file_location("run_polity_flagship", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_polity_flagship"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def seed_sweep() -> Any:
    """scripts/run_polity_seed_sweep.py, imported once as a module (it is a script, not a package)."""
    import importlib.util
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "run_polity_seed_sweep.py"
    spec = importlib.util.spec_from_file_location("run_polity_seed_sweep", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_polity_seed_sweep"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def neutrality() -> Any:
    """scripts/check_agent_prompt_neutrality.py, imported once as a module (it is a script, not a package)."""
    import importlib.util
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "check_agent_prompt_neutrality.py"
    spec = importlib.util.spec_from_file_location("check_agent_prompt_neutrality", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_agent_prompt_neutrality"] = module
    spec.loader.exec_module(module)
    return module
