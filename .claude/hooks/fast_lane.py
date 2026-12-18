#!/usr/bin/env python3
"""PostToolUse hook (PLAN_AI_TOOLING_2026-12, B2): a fast lane after each edit.

After an Edit/Write/MultiEdit of a backend Python file, run `mypy` on that file
and the test file that goes with it, and tell the agent only when one fails.
It never blocks (the edit already happened) and prints nothing when everything
passes, when the file is not backend Python, or when it cannot run here.

What it runs, for a touched `fast_api_voter/api/**.py`:
  - a source file under `api/` (not `api/tests/`): `mypy <file>`, keeping only the
    errors reported in that file (mypy also reports the files it imports), and
    `api/tests/test_<name>.py` when it exists (the same pairing as fast-gate.sh);
  - a test file `api/tests/test_*.py`: that file, with `-o addopts=""` so the
    coverage gate does not apply to a single file (full coverage stays CI's job).

When it cannot run (no interpreter at the version `mypy.ini` asks for, no
backend dependencies, or it takes longer than the budget) it stays silent: a
quiet skip is not a pass, and CI and `scripts/fast-gate.sh` remain the checks.

Set FAST_LANE=0 to turn it off. FAST_LANE_PYTHON names the interpreter to use;
FAST_LANE_TIMEOUT (seconds, default 90) bounds each command.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from guardlib import ROOT, context, read_payload, rel_path  # noqa: E402

BACKEND = "fast_api_voter"
TAIL_LINES = 25


def targets(rel: str) -> tuple[bool, list[str]] | None:
    """(run mypy on it, test files to run), for a repo-relative path; None when
    the file is outside the fast lane."""
    if not rel.startswith(f"{BACKEND}/api/") or not rel.endswith(".py"):
        return None
    inner = rel[len(BACKEND) + 1:]  # api/...
    if inner.startswith("api/tests/"):
        name = Path(inner).name
        return (False, [inner]) if name.startswith("test_") else None
    test = f"api/tests/test_{Path(inner).name}"
    return (True, [test] if (ROOT / BACKEND / test).is_file() else [])


def wanted_python() -> tuple[int, int]:
    text = (ROOT / BACKEND / "mypy.ini").read_text(encoding="utf-8") if (ROOT / BACKEND / "mypy.ini").is_file() else ""
    m = re.search(r"^python_version\s*=\s*(\d+)\.(\d+)", text, re.MULTILINE)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def find_python(timeout: float) -> str | None:
    """An interpreter that is new enough for mypy.ini and has the backend deps."""
    venv = ROOT / BACKEND / ".venv" / "bin" / "python"
    candidates = [os.environ.get("FAST_LANE_PYTHON", ""), str(venv) if venv.is_file() else "", "python3"]
    need = wanted_python()
    probe = (
        f"import sys; sys.exit(0 if sys.version_info[:2] >= {need!r} else 3)"
        if need != (0, 0) else "pass"
    ) + "\nimport fastapi, pydantic, mypy.version, pytest"
    for py in dict.fromkeys(c for c in candidates if c):
        try:
            res = subprocess.run([py, "-c", probe], capture_output=True, timeout=timeout, cwd=ROOT / BACKEND)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if res.returncode == 0:
            return py
    return None


def run(cmd: list[str], timeout: float) -> tuple[int, str] | None:
    """(exit code, output); None when it could not finish."""
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT / BACKEND)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.returncode, (res.stdout + res.stderr)


def mypy_errors(output: str, inner: str) -> list[str]:
    """The error lines mypy reports in the touched file only."""
    return [ln for ln in output.splitlines() if ln.startswith(inner + ":") and ": error:" in ln]


def tail(text: str) -> str:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return "\n".join(lines[-TAIL_LINES:])


def check(rel: str, timeout: float) -> list[str]:
    """Failure reports for one edited file; empty when it passes or cannot run."""
    plan = targets(rel)
    if plan is None:
        return []
    want_mypy, tests = plan
    if not want_mypy and not tests:
        return []
    py = find_python(timeout)
    if py is None:
        return []
    inner = rel[len(BACKEND) + 1:]
    out: list[str] = []
    if want_mypy:
        got = run([py, "-m", "mypy", inner, "--config-file", "mypy.ini"], timeout)
        if got is not None:
            errors = mypy_errors(got[1], inner)
            if errors:
                out.append("mypy (strict) reports in this file:\n" + "\n".join(errors[:TAIL_LINES]))
    if tests:
        got = run([py, "-m", "pytest", *tests, "-o", "addopts=", "-q", "-x", "-p", "no:cacheprovider"], timeout)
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
    if not rel:
        return
    reports = check(rel, timeout)
    if reports:
        context(
            f"Fast lane after editing {rel} (non-blocking; the edit stands, fix it or say why not):\n\n"
            + "\n\n".join(reports),
            event="PostToolUse",
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 -- a hook must never crash the session
        print(json.dumps({"systemMessage": f"fast_lane hook failed to run: {exc!r}"}))
