"""Tests for the home eval (scripts/agent_eval/eval_tasks.py), on a throwaway git repository.

The repository holds one "code" file and a hidden "test" that compares it with what the test file says; the check
command is swapped for a one-line Python program, so nothing here needs pytest or the backend's packages.

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent_eval"))

import eval_tasks as et  # noqa: E402
import usage_baseline as ub  # noqa: E402

CHECK = "import sys; sys.exit(0 if open('code.txt').read() == open('tests/test_x.py').read() else 1)"


def fake_check_command(task: Any, python: str) -> tuple[list[str], str]:
    return [sys.executable, "-c", CHECK], "."


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root, capture_output=True, text=True, check=True)
    return done.stdout.strip()


class Repo(unittest.TestCase):
    """base: code is "old"; merge: code and the test both say "new"; so the task is fixable by writing "new" in code.txt."""

    _tmp: tempfile.TemporaryDirectory[str]
    root: Path
    base: str
    solution: str

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name) / "repo"
        cls.root.mkdir()
        git(cls.root, "init", "-q", "-b", "main")
        (cls.root / "tests").mkdir()
        (cls.root / "code.txt").write_text("old")
        (cls.root / "tests" / "test_x.py").write_text("old")
        git(cls.root, "add", "-A")
        git(cls.root, "commit", "-qm", "base")
        cls.base = git(cls.root, "rev-parse", "HEAD")
        (cls.root / "code.txt").write_text("new")
        (cls.root / "tests" / "test_x.py").write_text("new")
        git(cls.root, "commit", "-qam", "solution")
        cls.solution = git(cls.root, "rev-parse", "HEAD")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def task(self, **over: Any) -> dict[str, Any]:
        task = {"id": "t1", "kind": "bug", "pr": 1, "base": self.base, "solution": self.solution, "request": "make code say new",
                "request_source": "written", "tests": ["tests/test_x.py"], "check": {"cwd": "."}}
        return task | over

    def setUp(self) -> None:
        patcher = mock.patch.object(et, "check_command", fake_check_command)
        patcher.start()
        self.addCleanup(patcher.stop)


class ShapeTest(unittest.TestCase):
    def test_a_complete_task_has_no_problem(self) -> None:
        task = {"id": "a", "kind": "bug", "pr": 1, "base": "b", "solution": "s", "request": "r", "request_source": "x",
                "tests": ["fast_api_voter/api/tests/test_a.py"], "check": {"cwd": "fast_api_voter"}}
        self.assertEqual(et.validate_shape([task]), [])

    def test_problems_are_named(self) -> None:
        good = {"id": "a", "kind": "bug", "pr": 1, "base": "b", "solution": "s", "request": "r", "request_source": "x", "tests": ["t.py"], "check": {"cwd": "."}}
        problems = et.validate_shape([
            good, good | {"kind": "magic"}, {k: v for k, v in good.items() if k != "request"} | {"id": "b"},
            good | {"id": "c", "tests": ["elsewhere/t.py"], "check": {"cwd": "fast_api_voter"}},
        ])
        text = "\n".join(problems)
        self.assertIn("a: duplicate id", text)
        self.assertIn("a: kind 'magic'", text)
        self.assertIn("b: no request", text)
        self.assertIn("c: test elsewhere/t.py is outside the check's directory", text)

    def test_the_committed_task_list_is_well_formed(self) -> None:
        tasks = et.load_tasks()  # raises ValueError on any problem
        self.assertGreaterEqual(len(tasks), 15)
        self.assertLessEqual(len(tasks), 25)
        self.assertEqual({t["kind"] for t in tasks} - set(et.KINDS), set())

    def test_every_task_names_commits_that_exist(self) -> None:
        root = et.repo_root()
        for task in et.load_tasks():
            for key in ("base", "solution"):
                if et.git(root, "cat-file", "-e", f"{task[key]}^{{commit}}", check=False).returncode != 0:
                    self.skipTest(f"{task['id']}: {key} commit not in this clone (a shallow checkout)")
            for test in task["tests"]:
                self.assertEqual(et.git(root, "cat-file", "-e", f"{task['solution']}:{test}", check=False).returncode, 0, f"{task['id']}: {test} not in its solution commit")


class ValidateTest(Repo):
    def test_a_replayable_task_passes_its_three_legs(self) -> None:
        result = et.validate_task(self.root, self.task(), sys.executable)
        self.assertTrue(result["ok"], result)
        self.assertEqual(list(result["legs"]), list(et.LEGS))

    def test_a_task_the_base_already_solves_fails_leg_one(self) -> None:
        # the tests of the *base* commit pass at the base: nothing for an agent to do
        result = et.validate_task(self.root, self.task(solution=self.base), sys.executable)
        self.assertFalse(result["ok"])
        self.assertFalse(result["legs"]["merge_tests_fail_at_base"]["ok"])

    def test_a_task_whose_solution_does_not_pass_fails_leg_two(self) -> None:
        git(self.root, "checkout", "-q", "--detach", self.solution)
        (self.root / "tests" / "test_x.py").write_text("different")
        git(self.root, "commit", "-qam", "a test no code satisfies")
        broken = git(self.root, "rev-parse", "HEAD")
        result = et.validate_task(self.root, self.task(solution=broken), sys.executable)
        self.assertFalse(result["ok"])
        self.assertFalse(result["legs"]["merge_tests_pass_at_merge"]["ok"])

    def test_it_leaves_no_worktree_behind(self) -> None:
        et.validate_task(self.root, self.task(), sys.executable)
        self.assertEqual(git(self.root, "worktree", "list").count("\n"), 0)


class CheckTest(Repo):
    def prepared(self) -> Path:
        out = Path(tempfile.mkdtemp(prefix="eval-test-"))
        self.addCleanup(lambda: et.drop_worktree(self.root, out))
        et.drop_worktree(self.root, out)
        et.add_worktree(self.root, out, self.base)
        return out

    def test_the_fix_passes_and_is_measured_before_the_hidden_tests_go_in(self) -> None:
        work = self.prepared()
        (work / "code.txt").write_text("new")
        result = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(result["passed"])
        self.assertEqual(result["change"], {"files": 1, "added": 1, "deleted": 1})  # the hidden test is not counted as the agent's work

    def test_checking_twice_does_not_count_the_hidden_tests_as_the_agents_work(self) -> None:
        work = self.prepared()
        (work / "code.txt").write_text("new")
        et.check_task(self.root, self.task(), work, sys.executable)  # copies the hidden test in
        (work / "notes.txt").write_text("the agent's own file")
        again = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(again["passed"])
        self.assertEqual(again["change"]["files"], 2)  # code.txt and notes.txt; tests/test_x.py is not the agent's

    def test_no_work_fails(self) -> None:
        result = et.check_task(self.root, self.task(), self.prepared(), sys.executable)
        self.assertFalse(result["passed"])
        self.assertEqual(result["change"]["files"], 0)

    def test_the_agent_cannot_pass_by_editing_the_test(self) -> None:
        work = self.prepared()
        (work / "tests" / "test_x.py").write_text("rigged")
        (work / "code.txt").write_text("rigged")
        self.assertFalse(et.check_task(self.root, self.task(), work, sys.executable)["passed"])

    def test_the_setup_under_test_replaces_the_one_of_the_base_commit_and_is_not_the_agents_work(self) -> None:
        git(self.root, "checkout", "-q", "--detach", self.solution)
        (self.root / "CLAUDE.md").write_text("setup v2")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "a new setup")
        newer = git(self.root, "rev-parse", "HEAD")
        work = Path(tempfile.mkdtemp(prefix="eval-setup-"))
        et.drop_worktree(self.root, work)
        et.add_worktree(self.root, work, self.base)
        self.addCleanup(lambda: et.drop_worktree(self.root, work))
        self.assertFalse((work / "CLAUDE.md").exists())  # the base commit had none
        et.lay_setup_over(self.root, work, newer)
        self.assertEqual((work / "CLAUDE.md").read_text(), "setup v2")
        self.assertEqual((work / "code.txt").read_text(), "old")  # the code is still the base's
        (work / "code.txt").write_text("new")
        result = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(result["passed"])
        self.assertEqual((result["change"]["files"], result["setup"]), (1, newer))  # the overlay is not counted

    def test_without_a_setup_the_record_says_none(self) -> None:
        self.assertIsNone(et.check_task(self.root, self.task(), self.prepared(), sys.executable)["setup"])

    def test_prepare_refuses_a_directory_in_use_and_prints_the_request(self) -> None:
        tasks_file = Path(tempfile.mkdtemp()) / "tasks.json"
        tasks_file.write_text(json.dumps({"tasks": [self.task()]}))
        dest = Path(tempfile.mkdtemp(prefix="eval-prepare-"))
        (dest / "occupied").write_text("x")
        with mock.patch.object(et, "repo_root", return_value=self.root), self.assertRaises(SystemExit):
            et.main(["--task-file", str(tasks_file), "prepare", "t1", str(dest)])
        (dest / "occupied").unlink()
        out = io.StringIO()
        with mock.patch.object(et, "repo_root", return_value=self.root), contextlib.redirect_stdout(out):
            et.main(["--task-file", str(tasks_file), "prepare", "t1", str(dest)])
        self.addCleanup(lambda: et.drop_worktree(self.root, dest))
        self.assertEqual(out.getvalue().strip(), "make code say new")
        self.assertEqual((dest / "code.txt").read_text(), "old")


class ReportTest(unittest.TestCase):
    RECORDS = (
        {"task": "a", "kind": "bug", "label": "L", "passed": True, "sessions": ["s1"], "review_minutes": 4.0},
        {"task": "b", "kind": "bug", "label": "L", "passed": False, "sessions": ["s2"], "review_minutes": None},
        {"task": "c", "kind": "ci", "label": "L", "passed": True, "sessions": [], "review_minutes": 10.0},
    )

    @staticmethod
    def ledger() -> dict[str, dict[str, Any]]:
        def request(key: str, session: str, output: int) -> dict[str, Any]:
            return {"key": key, "model": "claude-sonnet-5-5", "ts": "2026-12-17T10:00:00Z", "session": session, "branch": "b", "subagent": False,
                    "input": 1_000_000, "output": output, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0}
        return {"1": request("1", "s1", 1_000_000), "2": request("2", "s2", 0), "3": request("3", "other", 5)}

    def test_pass_rate_and_medians_per_label_and_kind(self) -> None:
        rows = {(r["label"], r["kind"]): r for r in et.summarise_records(self.RECORDS, self.ledger())}
        self.assertEqual((rows["L", "all"]["runs"], rows["L", "all"]["passed"]), (3, 2))
        self.assertEqual((rows["L", "bug"]["runs"], rows["L", "bug"]["passed"]), (2, 1))
        self.assertEqual(rows["L", "all"]["runs_with_usage"], 2)  # the run with no session has no usage, and is not counted as zero
        self.assertEqual(rows["L", "all"]["median_review_minutes"], 7.0)
        self.assertEqual(rows["L", "bug"]["median_tokens"], 1_500_000)  # s1: 2M tokens, s2: 1M; the other session's request is not theirs
        cost_s1 = ub.request_cost(self.ledger()["1"], ub.load_pricing())
        cost_s2 = ub.request_cost(self.ledger()["2"], ub.load_pricing())
        assert cost_s1 is not None and cost_s2 is not None
        self.assertAlmostEqual(rows["L", "bug"]["median_cost"], (cost_s1 + cost_s2) / 2)

    def test_without_a_ledger_there_is_no_usage_and_it_says_so(self) -> None:
        rows = et.summarise_records(self.RECORDS, None)
        self.assertTrue(all(r["median_tokens"] is None and r["runs_with_usage"] == 0 for r in rows))
        self.assertIn("n/a", et.render_report(rows))

    def test_a_malformed_record_line_is_named(self) -> None:
        path = Path(tempfile.mkdtemp()) / "runs.jsonl"
        path.write_text('{"ok": 1}\nnot json\n')
        with self.assertRaisesRegex(ValueError, r"runs.jsonl:2"):
            et.load_records(path)


if __name__ == "__main__":
    unittest.main()
