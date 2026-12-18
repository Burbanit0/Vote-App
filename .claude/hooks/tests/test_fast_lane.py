"""Tests for the fast_lane PostToolUse hook (stdlib only).

Run: python3 -m unittest discover -s .claude/hooks/tests -v
The interpreter the hook calls is replaced by a script that answers like
python would (FAST_LANE_PYTHON), so no mypy or pytest runs here.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))

import fast_lane  # noqa: E402

SRC = "fast_api_voter/api/domain/polity/config.py"
TEST = "fast_api_voter/api/tests/test_polity_config.py"


def fake_python(directory: str, *, mypy_out: str = "", mypy_rc: int = 1, pytest_out: str = "", pytest_rc: int = 0,
                probe_rc: int = 0) -> str:
    """A stand-in interpreter: `-c` is the probe, `-m mypy` and `-m pytest` print what the test says."""
    path = Path(directory, "fakepy")
    path.write_text(
        "#!/bin/sh\n"
        'echo "$@" >> "$0.calls"\n'
        'case "$1" in\n'
        f"  -c) exit {probe_rc} ;;\n"
        "  -m) case \"$2\" in\n"
        f"    mypy) printf '%s\\n' '{mypy_out}'; exit {mypy_rc} ;;\n"
        f"    pytest) printf '%s\\n' '{pytest_out}'; exit {pytest_rc} ;;\n"
        "  esac ;;\n"
        "esac\n"
    )
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


def hook(path: str, env: dict[str, str]) -> dict | None:
    payload = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": path}}
    res = subprocess.run([sys.executable, str(HOOKS / "fast_lane.py")], input=json.dumps(payload),
                         capture_output=True, text=True, timeout=60, env={**os.environ, **env})
    assert res.returncode == 0, res.stderr
    out = res.stdout.strip()
    return json.loads(out) if out else None


class Targets(unittest.TestCase):
    def test_source_file_gets_mypy_and_its_test_when_there_is_one(self):
        has_test = (fast_lane.ROOT / "fast_api_voter/api/tests/test_config.py").is_file()
        self.assertEqual(fast_lane.targets(SRC), (True, ["api/tests/test_config.py"] if has_test else []))
        self.assertEqual(fast_lane.targets("fast_api_voter/api/domain/polity/checkpoint.py"),
                         (True, ["api/tests/test_checkpoint.py"] if (fast_lane.ROOT / "fast_api_voter/api/tests/test_checkpoint.py").is_file() else []))

    def test_test_file_gets_only_itself(self):
        self.assertEqual(fast_lane.targets(TEST), (False, ["api/tests/test_polity_config.py"]))

    def test_helper_in_tests_directory_is_not_a_test(self):
        self.assertIsNone(fast_lane.targets("fast_api_voter/api/tests/conftest.py"))

    def test_outside_the_backend_is_left_alone(self):
        for rel in ("voter-app/src/lib/playgroundVoting.ts", "fast_api_voter/scripts/gen_engine_parity.py",
                    "scripts/check_x.py", "docs/README.md", "fast_api_voter/api/engine/data.json"):
            self.assertIsNone(fast_lane.targets(rel), rel)

    def test_mypy_errors_keep_only_the_touched_file(self):
        out = ("api/domain/polity/config.py:12: error: bad  [misc]\n"
               "api/domain/polity/legislation.py:128: error: other  [index]\n"
               "api/domain/polity/config.py:13: note: hint\n")
        self.assertEqual(fast_lane.mypy_errors(out, "api/domain/polity/config.py"),
                         ["api/domain/polity/config.py:12: error: bad  [misc]"])


class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def env(self, **kw) -> dict[str, str]:
        return {"FAST_LANE_PYTHON": fake_python(self.tmp.name, **kw)}

    def calls(self) -> str:
        p = Path(self.tmp.name, "fakepy.calls")
        return p.read_text() if p.exists() else ""

    def test_silent_when_everything_passes(self):
        out = hook(str(fast_lane.ROOT / SRC), self.env(mypy_out="Success: no issues found", mypy_rc=0))
        self.assertIsNone(out)
        self.assertIn("-m mypy", self.calls())

    def test_reports_a_mypy_error_in_the_touched_file(self):
        out = hook(str(fast_lane.ROOT / SRC), self.env(mypy_out="api/domain/polity/config.py:12: error: bad  [misc]"))
        spec = out["hookSpecificOutput"]
        self.assertEqual(spec["hookEventName"], "PostToolUse")
        self.assertIn("config.py:12: error: bad", spec["additionalContext"])
        self.assertNotIn("permissionDecision", spec)  # never blocks

    def test_error_in_another_file_is_not_this_edits_problem(self):
        out = hook(str(fast_lane.ROOT / SRC),
                   self.env(mypy_out="api/domain/polity/legislation.py:128: error: other  [index]"))
        self.assertIsNone(out)

    def test_reports_a_failing_test_file_with_the_tail_of_the_output(self):
        out = hook(str(fast_lane.ROOT / TEST), self.env(pytest_out="FAILED test_x - assert 1 == 2", pytest_rc=1))
        text = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("FAILED test_x", text)
        self.assertIn('-o addopts= -q -x', self.calls())
        self.assertNotIn("-m mypy", self.calls())  # mypy.ini excludes tests

    def test_no_tests_collected_is_not_a_failure(self):
        self.assertIsNone(hook(str(fast_lane.ROOT / TEST), self.env(pytest_rc=5)))

    def test_silent_and_nothing_run_outside_the_backend(self):
        self.assertIsNone(hook(str(fast_lane.ROOT / "docs/README.md"), self.env(mypy_out="x: error: y")))
        self.assertEqual(self.calls(), "")

    def test_silent_when_no_interpreter_can_run_it(self):
        env = self.env(probe_rc=3, mypy_out="api/domain/polity/config.py:12: error: bad")
        env["PATH"] = self.tmp.name  # no python3 to fall back on
        self.assertIsNone(hook(str(fast_lane.ROOT / SRC), env))

    def test_switched_off(self):
        env = self.env(mypy_out="api/domain/polity/config.py:12: error: bad")
        env["FAST_LANE"] = "0"
        self.assertIsNone(hook(str(fast_lane.ROOT / SRC), env))
        self.assertEqual(self.calls(), "")

    def test_garbage_payload_does_not_crash(self):
        res = subprocess.run([sys.executable, str(HOOKS / "fast_lane.py")], input="not json", capture_output=True,
                             text=True, timeout=60)
        self.assertEqual((res.returncode, res.stdout.strip()), (0, ""))


if __name__ == "__main__":
    unittest.main()
