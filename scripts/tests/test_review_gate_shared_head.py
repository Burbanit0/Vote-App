"""The review gate's shell step, on the one case the scripts don't decide: a shared head.

A commit status belongs to the commit, so the run for one PR must not post a green over the
verdict of another PR with the same head into the other guarded branch. The step of
human-review.yml runs here as is, with `gh`, `git` and `python3` stubbed (needs bash and jq).

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/human-review.yml"

GH = f"""#!{sys.executable}
import os, subprocess, sys
a = sys.argv[1:]
url = next(x for x in a if x.startswith("repos/"))
jq = a[a.index("--jq") + 1] if "--jq" in a else ""
if "pulls?state=open" in url:
    if not os.environ["OPEN_PRS"]:
        sys.exit("HTTP 502")
    sys.exit(subprocess.run(["jq", "-r", jq], input=os.environ["OPEN_PRS"], text=True).returncode)
elif "-f" in a:
    with open(os.environ["POSTED"], "a") as out:
        out.write(next(x for x in a if x.startswith("state=")) + chr(10))
elif url.endswith("/statuses"):
    sha = url.split("/")[-2]
    print(os.environ["REVIEWED"] if sha == "abc" else os.environ["REVIEWED_BEFORE"])
elif url.endswith("/commits/abc"):
    print("old base")  # the parents of a base update of the approved head
elif "/compare/" in url:
    print("ahead")
"""


def gate_step() -> str:
    block = WORKFLOW.read_text(encoding="utf-8").split("- name: Classify the changed paths", 1)[1]
    lines = []
    for line in block.split("        run: |\n", 1)[1].split("\n"):
        if line and not line.startswith(" " * 10):
            break
        lines.append(line[10:])
    return "\n".join(lines)


def pr(base: str, sha: str = "abc") -> dict:
    return {"number": 2, "head": {"sha": sha}, "base": {"ref": base}}


class SharedHead(unittest.TestCase):
    def gate(self, others: list[dict] | None, reviewed: str = "", update_of_approved: bool = False,
             base: str = "polity") -> str:
        """The state the step posts for a clean PR into `base`; others=None: the list fails."""
        with tempfile.TemporaryDirectory() as tmp:
            # A stub git whose merge-tree and rev-parse agree: any base update looks clean.
            for name, body in (("gh", GH), ("git", "#!/bin/sh\necho tree\n"), ("python3", "#!/bin/sh\n")):
                Path(tmp, name).write_text(body)
                Path(tmp, name).chmod(0o755)
            posted = Path(tmp, "posted")
            env = {**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ['PATH']}", "POSTED": str(posted),
                   "OPEN_PRS": "" if others is None else json.dumps(others), "REVIEWED": reviewed,
                   "GATE": "gate", "GH_TOKEN": "x", "STATUS_TOKEN": "x", "APP_CONFIGURED": "false",
                   "MINT": "skipped", "APP_BOT": "", "REPO": "o/r", "PR": "1", "HEAD": "abc",
                   "BASE": base, "AUTHOR": "a", "SENDER": "o", "OWNER": "o",
                   "ACTION": "synchronize" if update_of_approved else "opened",
                   "BEFORE": "old" if update_of_approved else "",
                   "REVIEWED_BEFORE": "success" if update_of_approved else "", "RUN_URL": "u", "RUNNER_TEMP": tmp,
                   "GITHUB_STEP_SUMMARY": str(Path(tmp, "summary"))}
            res = subprocess.run(["bash", "-e", "-c", gate_step()], env=env, capture_output=True, text=True,
                                 check=False)
            self.assertEqual(res.returncode, 0, res.stderr)
            return posted.read_text().split()[-1]

    def test_held_when_an_open_pr_into_the_other_branch_has_the_head(self):
        self.assertEqual(self.gate([pr("develop")]), "state=failure")

    def test_the_run_into_develop_is_held_too(self):
        # whichever of the two runs last, its verdict is red
        self.assertEqual(self.gate([pr("polity")], base="develop"), "state=failure")

    def test_a_draft_counts_as_open(self):
        self.assertEqual(self.gate([{**pr("develop"), "draft": True}]), "state=failure")

    def test_not_held_for_other_prs(self):
        for others in ([], [pr("polity")], [pr("develop", "def")], [pr("main")]):
            with self.subTest(others=others):
                self.assertEqual(self.gate(others), "state=success")

    def test_held_when_the_open_prs_cannot_be_listed(self):
        self.assertEqual(self.gate(None), "state=failure")

    def test_the_owners_review_of_the_commit_still_releases_it(self):
        self.assertEqual(self.gate([pr("develop")], reviewed="success"), "state=success")

    def test_an_approval_is_not_carried_onto_a_shared_head(self):
        # held for its shared head only: the same update on an unshared head has nothing to hold
        self.assertEqual(self.gate([pr("develop")], update_of_approved=True), "state=failure")


if __name__ == "__main__":
    unittest.main()
