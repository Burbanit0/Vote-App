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
    """A stand-in interpreter: `-c` is the probe, `-m mypy` and `-m pytest` print what the test says
    (kept in files, so quotes in a message cannot break the script)."""
    d = Path(directory)
    (d / "mypy.out").write_text(mypy_out + "\n")
    (d / "pytest.out").write_text(pytest_out + "\n")
    path = d / "fakepy"
    path.write_text(
        "#!/bin/sh\n"
        'echo "$@" >> "$0.calls"\n'
        'case "$1" in\n'
        f"  -c) exit {probe_rc} ;;\n"
        "  -m) case \"$2\" in\n"
        f"    mypy) cat '{d}/mypy.out'; exit {mypy_rc} ;;\n"
        f"    pytest) cat '{d}/pytest.out'; exit {pytest_rc} ;;\n"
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
    def test_source_file_gets_mypy_and_the_test_named_after_its_folder(self):
        # domain/polity/config.py is tested by test_polity_config.py (folder_name), not test_config.py
        self.assertEqual(fast_lane.targets(SRC), (True, ["api/tests/test_polity_config.py"]))
        self.assertEqual(fast_lane.targets("fast_api_voter/api/domain/polity/checkpoint.py"),
                         (True, ["api/tests/test_polity_checkpoint.py"]))

    def test_source_file_without_a_test_still_gets_mypy(self):
        self.assertEqual(fast_lane.targets("fast_api_voter/api/domain/polity/no_such_module_xyz.py"), (True, []))

    def test_package_init_is_left_alone(self):
        self.assertIsNone(fast_lane.targets("fast_api_voter/api/domain/polity/__init__.py"))

    def test_test_file_gets_only_itself(self):
        self.assertEqual(fast_lane.targets(TEST), (False, ["api/tests/test_polity_config.py"]))

    def test_helper_in_tests_directory_is_not_a_test(self):
        self.assertIsNone(fast_lane.targets("fast_api_voter/api/tests/conftest.py"))

    def test_outside_the_backend_is_left_alone(self):
        for rel in ("voter-app/src/lib/playgroundVoting.ts", "fast_api_voter/scripts/gen_engine_parity.py",
                    "scripts/check_x.py", "docs/README.md", "fast_api_voter/api/engine/data.json"):
            self.assertIsNone(fast_lane.targets(rel), rel)


class MypyReport(unittest.TestCase):
    OWN = "api/domain/polity/config.py"

    def test_clean_run_says_nothing(self):
        self.assertEqual(fast_lane.mypy_report(0, "Success", self.OWN), "")

    def test_own_errors_are_shown_and_notes_are_not(self):
        out = f"{self.OWN}:12: error: bad  [misc]\n{self.OWN}:13: note: hint\n"
        text = fast_lane.mypy_report(1, out, self.OWN)
        self.assertIn(f"{self.OWN}:12: error: bad", text)
        self.assertNotIn("hint", text)

    def test_errors_in_imported_files_are_counted_not_hidden(self):
        out = "api/domain/polity/legislation.py:128: error: other  [index]\n"
        text = fast_lane.mypy_report(1, out, self.OWN)
        self.assertIn("1 more error(s) in files this one imports", text)

    def test_a_mypy_that_did_not_finish_is_reported_not_taken_for_a_pass(self):
        text = fast_lane.mypy_report(2, "mypy: can't read file 'api/x.py': No such file or directory", self.OWN)
        self.assertIn("did not finish (exit 2)", text)
        self.assertIn("can't read file", text)


class Probe(unittest.TestCase):
    """The probe is real code: run it with this interpreter."""

    def run_probe(self, need, modules):
        return subprocess.run([sys.executable, "-c", fast_lane.probe_code(need, modules)]).returncode

    def test_new_enough_with_its_modules(self):
        self.assertEqual(self.run_probe((3, 0), ("json", "unittest")), 0)

    def test_too_old(self):
        self.assertEqual(self.run_probe((99, 0), ("json",)), 3)

    def test_missing_module_is_refused_even_when_the_version_is_fine(self):
        self.assertEqual(self.run_probe((3, 0), ("json", "no_such_module_for_fast_lane")), 4)


class Registration(unittest.TestCase):
    def test_settings_run_the_hook_after_every_kind_of_edit_with_a_timeout_above_the_budget(self):
        settings = json.loads((fast_lane.ROOT / ".claude/settings.json").read_text())
        found = [(group["matcher"], h) for group in settings["hooks"]["PostToolUse"] for h in group["hooks"]
                 if "fast_lane.py" in h["command"]]
        self.assertEqual(len(found), 1)
        matcher, entry = found[0]
        self.assertEqual(set(matcher.split("|")), {"Edit", "Write", "MultiEdit"})
        self.assertGreater(entry["timeout"], 90)  # the hook's own budget (FAST_LANE_TIMEOUT) must fit inside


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

    def test_a_quote_in_a_message_survives(self):
        out = hook(str(fast_lane.ROOT / SRC),
                   self.env(mypy_out="api/domain/polity/config.py:12: error: Name 'x' is not defined  [name-defined]"))
        self.assertIn("Name 'x' is not defined", out["hookSpecificOutput"]["additionalContext"])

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
        # FAST_LANE_PYTHON is the only interpreter tried, so a venv on this machine cannot leak in
        env = self.env(probe_rc=3, mypy_out="api/domain/polity/config.py:12: error: bad")
        self.assertIsNone(hook(str(fast_lane.ROOT / SRC), env))
        self.assertNotIn("-m mypy", self.calls())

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
