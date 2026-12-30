#!/usr/bin/env python3
"""PostToolUse hook (PLAN_AI_TOOLING_2026-12, B2): a fast lane after each edit.

After an Edit/Write/MultiEdit of a backend Python file, run `mypy` on that file
and the test file that goes with it, and tell the agent only when one fails.
It never blocks (the edit already happened) and prints nothing when everything
passes, when the file is not backend Python, or when it cannot run here.

What it runs, for a touched `fast_api_voter/api/**.py`:
  - a source file under `api/` (not `api/tests/`): `mypy <file>`, showing the errors
    reported in that file (and a count of those mypy found in the files it imports),
    and the tests paired with it: `api/tests/test_<name>.py` and
    `api/tests/test_<folder>_<name>.py` (`domain/polity/config.py` is tested by
    `test_polity_config.py`) when they exist;
  - a test file `api/tests/test_*.py`: that file, with `-o addopts=""` so the
    coverage gate does not apply to a single file (full coverage stays CI's job).

When it cannot run (no interpreter at the version `mypy.ini` asks for, no
backend dependencies, or the budget runs out) it stays silent: a
quiet skip is not a pass, and CI and `scripts/fast-gate.sh` remain the checks.

Set FAST_LANE=0 to turn it off. FAST_LANE_PYTHON names the only interpreter to try;
FAST_LANE_TIMEOUT (seconds, default 90) bounds the whole run, not each command.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from guardlib import ROOT, checkout_of, context, read_payload, rel_path  # noqa: E402

BACKEND = "fast_api_voter"
TAIL_LINES = 25
MODULES = ("fastapi", "pydantic", "mypy", "pytest")


def targets(rel: str) -> tuple[bool, list[str]] | None:
    """(run mypy on it, test files to run), for a repo-relative path; None when
    the file is outside the fast lane."""
    if not rel.startswith(f"{BACKEND}/api/") or not rel.endswith(".py"):
        return None
    inner = rel[len(BACKEND) + 1:]  # api/...
    path = Path(inner)
    if inner.startswith("api/tests/"):
        return (False, [inner]) if path.name.startswith("test_") else None
    if path.name == "__init__.py":
        return None
    names = [f"test_{path.name}", f"test_{path.parent.name}_{path.name}"]
    return (True, [f"api/tests/{n}" for n in names if (ROOT / BACKEND / "api/tests" / n).is_file()])


def wanted_python() -> tuple[int, int]:
    text = (ROOT / BACKEND / "mypy.ini").read_text(encoding="utf-8") if (ROOT / BACKEND / "mypy.ini").is_file() else ""
    m = re.search(r"^python_version\s*=\s*(\d+)\.(\d+)", text, re.MULTILINE)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def probe_code(need: tuple[int, int], modules: tuple[str, ...]) -> str:
    """Exit 0 when this interpreter is new enough and can import every module (found, not imported:
    cheap), 3 when it is too old, 4 when a module is missing."""
    return (
        "import sys, importlib.util as u\n"
        f"if sys.version_info[:2] < {need!r}: sys.exit(3)\n"
        f"sys.exit(0 if all(u.find_spec(m) for m in {modules!r}) else 4)\n"
    )


def find_python(deadline: float) -> str | None:
    """An interpreter that is new enough for mypy.ini and has the backend deps."""
    forced = os.environ.get("FAST_LANE_PYTHON", "")
    venv = ROOT / BACKEND / ".venv" / "bin" / "python"
    candidates = [forced] if forced else [str(venv) if venv.is_file() else "", "python3"]
    code = probe_code(wanted_python(), MODULES)
    for py in (c for c in candidates if c):
        left = deadline - time.monotonic()
        if left <= 0:
            return None
        try:
            res = subprocess.run([py, "-c", code], capture_output=True, timeout=left, cwd=ROOT / BACKEND)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if res.returncode == 0:
            return py
    return None


def run(cmd: list[str], deadline: float) -> tuple[int, str] | None:
    """(exit code, output); None when it could not finish within the budget."""
    left = deadline - time.monotonic()
    if left <= 0:
        return None
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=left, cwd=ROOT / BACKEND)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.returncode, (res.stdout + res.stderr)


def mypy_report(code: int, output: str, inner: str) -> str:
    """What mypy found: the errors in the touched file, a count of those in the files it imports,
    or the tail of its output when it did not run to the end (exit 2: config or crash)."""
    if code == 0:
        return ""
    errors = [ln for ln in output.splitlines() if ": error:" in ln]
    own = [ln for ln in errors if ln.startswith(inner + ":")]
    if code != 1 and not errors:
        return f"mypy did not finish (exit {code}):\n" + tail(output)
    text = "\n".join(own[:TAIL_LINES])
    if len(own) > TAIL_LINES:
        text += f"\n({len(own) - TAIL_LINES} more error(s) in this file not shown)"
    if len(errors) > len(own):
        text += ("\n" if text else "") + f"({len(errors) - len(own)} more error(s) in files this one imports: run mypy api/)"
    return "mypy (strict) reports:\n" + text if text else ""


def tail(text: str) -> str:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return "\n".join(lines[-TAIL_LINES:])


def check(rel: str, budget: float) -> list[str]:
    """Failure reports for one edited file; empty when it passes or cannot run."""
    plan = targets(rel)
    if plan is None:
        return []
    want_mypy, tests = plan
    if not want_mypy and not tests:
        return []
    deadline = time.monotonic() + budget
    py = find_python(deadline)
    if py is None:
        return []
    inner = rel[len(BACKEND) + 1:]
    out: list[str] = []
    if want_mypy:
        got = run([py, "-m", "mypy", inner, "--config-file", "mypy.ini"], deadline)
        if got is not None:
            report = mypy_report(got[0], got[1], inner)
            if report:
                out.append(report)
    if tests:
        got = run([py, "-m", "pytest", *tests, "-o", "addopts=", "-q", "-x", "-p", "no:cacheprovider"], deadline)
        # pytest: 0 passed, 5 no tests collected; anything else is a failure to show.
        if got is not None and got[0] not in (0, 5):
            out.append(f"pytest {' '.join(tests)} failed (exit {got[0]}):\n" + tail(got[1]))
    return out


def main() -> None:
    if os.environ.get("FAST_LANE", "1") == "0":
        return
    try:
        timeout = float(os.environ.get("FAST_LANE_TIMEOUT", "90"))
    except ValueError:
        timeout = 90.0
    payload = read_payload()
    if payload.get("hook_event_name", "PostToolUse") != "PostToolUse":
        return
    tool_input = payload.get("tool_input")
    path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(path, str):
        return
    rel = rel_path(path)
    # Its checks run in this checkout, so a file of another worktree is left to the fast gate.
    if not rel or (Path(path).is_absolute() and checkout_of(Path(path)) != ROOT):
        return
    reports = check(rel, timeout)
    if reports:
        context(
            f"Fast lane after editing {rel} (non-blocking; the edit stands. If you are partway through a change, this may be the half not done yet):\n\n"
            + "\n\n".join(reports),
            event="PostToolUse",
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 -- a hook must never crash the session
        print(json.dumps({"systemMessage": f"fast_lane hook failed to run: {exc!r}"}))
