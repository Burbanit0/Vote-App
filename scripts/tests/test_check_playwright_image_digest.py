"""check_playwright_image_digest.sh against a stub `curl` (no network).

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "check_playwright_image_digest.sh"
PINNED = "sha256:" + "a" * 64
PIN = f"    image: &playwright-image mcr.microsoft.com/playwright:v1.0.0-noble@{PINNED}\n"


@unittest.skipIf(os.name == "nt", "a shell script with a shell stub")
class ImageDigest(unittest.TestCase):
    def run_check(self, served: str, pin: str = PIN) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            curl = Path(tmp, "curl")
            curl.write_text(f"#!/bin/sh\nprintf 'HTTP/2 200\\r\\n{served}\\r\\n'\n")
            curl.chmod(0o755)
            workflow = Path(tmp, "e2e.yml")
            workflow.write_text(pin)
            return subprocess.run(
                ["bash", str(SCRIPT), str(workflow)],
                env={**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ['PATH']}"},
                capture_output=True, text=True,
            )

    def test_served_digest_matches(self):
        res = self.run_check(f"Docker-Content-Digest: {PINNED}")
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_re_pushed_tag_fails(self):
        res = self.run_check("docker-content-digest: sha256:" + "b" * 64)
        self.assertEqual(res.returncode, 1)
        self.assertIn("was re-pushed", res.stdout)

    def test_no_digest_in_the_answer_fails(self):
        res = self.run_check("content-length: 0")
        self.assertEqual(res.returncode, 1)
        self.assertIn("Could not read", res.stdout)

    def test_pin_without_a_digest_fails(self):
        res = self.run_check("", pin="    image: mcr.microsoft.com/playwright:v1.0.0-noble\n")
        self.assertEqual(res.returncode, 1)
        self.assertIn("No Playwright image pinned", res.stdout)


if __name__ == "__main__":
    unittest.main()
