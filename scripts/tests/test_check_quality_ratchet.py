"""check_quality_ratchet.sh: what it writes, and what it refuses to write (no tool is run).

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "check_quality_ratchet.sh"
BASE = {"vulture": 1, "radon_c_plus": 1, "deptry": 1, "knip": 2, "jscpd_clones": 3,
        "sonarjs": 4, "mypy_scripts": 5}


def reports(vulture: int = 1, sonarjs: int = 4, knip: int = 2) -> dict[str, str]:
    """Each tool's report, at BASE's counts unless said otherwise."""
    return {
        "fast_api_voter/vulture.txt": "unused thing\n" * vulture,
        "fast_api_voter/radon.txt": "a.py\n    F 1:0 f - C (11)\n",
        "fast_api_voter/deptry.txt": "a.py:1:1: DEP001 x\nFound 1 dependency issue.\n",
        "voter-app/knip.txt": f"Unused exports ({knip})\n" if knip else "",
        "jscpd.txt": "\x1b[90mFound 3 clones.\x1b[39m\n",  # coloured even when piped
        "voter-app/sonarjs.txt": f"✖ {sonarjs} problems (0 errors)\n",
        "fast_api_voter/mypy-scripts.txt": "Found 5 errors in 1 file (checked 2 source files)\n",
    }


@unittest.skipIf(os.name == "nt", "a shell script")
class Repo(unittest.TestCase):
    """A throwaway repo holding the script, a baseline and the reports."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for d in ("scripts", ".github", "fast_api_voter", "voter-app"):
            (self.root / d).mkdir()
        shutil.copy(SCRIPT, self.root / "scripts")
        self.baseline = self.root / ".github/quality-baseline.json"
        self.baseline.write_text(json.dumps(BASE, indent=2) + "\n")

    def run_ratchet(self, *args: str, **counts: int) -> subprocess.CompletedProcess[str]:
        for name, text in reports(**counts).items():
            (self.root / name).write_text(text, encoding="utf-8")
        return subprocess.run(
            ["bash", str(self.root / "scripts" / SCRIPT.name), *args],
            env={**os.environ, "PYTHON": sys.executable}, capture_output=True, text=True, encoding="utf-8",
        )

    def written(self) -> dict[str, int]:
        return json.loads(self.baseline.read_text())


class Check(Repo):
    def test_check_passes_at_the_baseline_and_fails_on_a_fall(self):
        self.assertEqual(self.run_ratchet().returncode, 0)
        res = self.run_ratchet(sonarjs=3)
        self.assertEqual(res.returncode, 1)
        self.assertIn("--lower", res.stderr)
        self.assertEqual(self.written(), BASE)

    def test_a_report_without_its_summary_is_not_zero(self):
        for name, tool in (("fast_api_voter/deptry.txt", "deptry"), ("jscpd.txt", "jscpd")):
            for path, text in reports().items():
                (self.root / path).write_text(text, encoding="utf-8")
            (self.root / name).write_text("", encoding="utf-8")
            res = subprocess.run(["bash", str(self.root / "scripts" / SCRIPT.name)],
                                 env={**os.environ, "PYTHON": sys.executable}, capture_output=True,
                                 text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 1, tool)
            self.assertIn(f"{tool}.txt has no", res.stderr)

    def test_a_tool_that_did_not_run_stops_the_measure(self):
        run = re.search(r"^run\(\) \{.*?^\}$", SCRIPT.read_text(encoding="utf-8"), re.M | re.S)[0]
        for command, ok, stops in (
            ("echo finding; exit 3", "0 3", False),
            ("exit 0", "0", False),
            ("echo oops; exit 127", "0 1", True),
            ("echo crash >&2; exit 1", "0 1", True),  # an uncaught Node error
        ):
            res = subprocess.run(
                ["bash", "-c", f"set -euo pipefail; REPO_ROOT=$PWD; {run}\n"
                 f"run r.txt . '{ok}' sh -c '{command}'; echo reached"],
                cwd=self.root, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual("reached" not in res.stdout, stops, command)
            self.assertEqual("did not measure" in res.stderr, stops, command)

    def test_no_knip_finding_left_is_a_fall_not_a_silent_stop(self):
        res = self.run_ratchet(knip=0)
        self.assertEqual(res.returncode, 1)
        self.assertIn("knip (TS dead code / unused deps): 2 → 0", res.stderr)

    def test_update_accepts_a_rise(self):
        self.assertEqual(self.run_ratchet("--update", vulture=2).returncode, 0)
        self.assertEqual(self.written(), {**BASE, "vulture": 2})

    def test_unknown_option(self):
        self.assertEqual(self.run_ratchet("--lowre").returncode, 2)

    def test_lower_and_measure_stop_when_the_tools_cannot_run(self):
        # The throwaway root has no lockfile: nothing to measure with, so nothing is judged.
        for flag in ("--lower", "--measure"):
            res = self.run_ratchet(flag, sonarjs=3)
            self.assertNotEqual(res.returncode, 0, flag)
            self.assertNotIn("Code-quality debt held", res.stdout)
            self.assertEqual(self.written(), BASE)


class Lower(Repo):
    """--lower's writing half, with the measuring step stubbed out."""

    def setUp(self):
        super().setUp()
        script = self.root / "scripts" / SCRIPT.name
        text = script.read_text(encoding="utf-8")
        assert "[[ $MEASURE -eq 1 ]] && measure\n" in text
        script.write_text(text.replace("[[ $MEASURE -eq 1 ]] && measure\n", ""), encoding="utf-8")

    def test_a_fall_is_written_down(self):
        res = self.run_ratchet("--lower", sonarjs=3)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.written(), {**BASE, "sonarjs": 3})

    def test_any_rise_writes_nothing(self):
        res = self.run_ratchet("--lower", sonarjs=3, vulture=2)
        self.assertEqual(res.returncode, 1)
        self.assertEqual(self.written(), BASE)


if __name__ == "__main__":
    unittest.main()
