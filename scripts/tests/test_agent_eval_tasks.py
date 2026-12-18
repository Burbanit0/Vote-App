"""Tests for the home eval (scripts/agent_eval/eval_tasks.py), on a throwaway git repository.

The repository holds one "code" file and a hidden "test" that compares it with what the test file says; the check
command is swapped for a one-line Python program, so nothing here needs pytest or the backend's packages.

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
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
    GOOD = {"id": "a", "kind": "bug", "pr": 1, "base": "b", "solution": "s", "request": "r", "request_source": "x",
            "tests": ["fast_api_voter/api/tests/test_a.py"], "check": {"cwd": "fast_api_voter"}}

    def test_a_complete_task_has_no_problem(self) -> None:
        self.assertEqual(et.validate_shape([self.GOOD]), [])

    def test_problems_are_named(self) -> None:
        problems = et.validate_shape([
            self.GOOD, self.GOOD | {"kind": "magic"}, {k: v for k, v in self.GOOD.items() if k != "request"} | {"id": "b"},
            self.GOOD | {"id": "c", "tests": ["elsewhere/t.py"]},
        ])
        text = "\n".join(problems)
        self.assertIn("a: duplicate id", text)
        self.assertIn("a: kind 'magic'", text)
        self.assertIn("b: no request", text)
        self.assertIn("c: test elsewhere/t.py is outside the check's directory", text)

    def test_a_check_needs_its_directory_and_a_sibling_directory_does_not_match_by_prefix(self) -> None:
        problems = et.validate_shape([
            self.GOOD | {"id": "n", "check": {"selectors": ["t.py"]}},
            self.GOOD | {"id": "p", "tests": ["scripts_old/tests/t.py"], "check": {"cwd": "scripts"}},
        ])
        self.assertEqual([p for p in problems if p.startswith("n:")], ["n: the check has no cwd"])
        self.assertEqual([p for p in problems if p.startswith("p:")], ["p: test scripts_old/tests/t.py is outside the check's directory"])

    def test_the_committed_task_list_is_well_formed(self) -> None:
        tasks = et.load_tasks()  # raises ValueError on any problem
        self.assertGreaterEqual(len(tasks), 15)  # the plan asks for 15 to 25
        self.assertEqual({t["kind"] for t in tasks} - set(et.KINDS), set())

    def test_every_task_names_commits_and_tests_that_exist(self) -> None:
        root = et.repo_root()
        checked = 0
        for task in et.load_tasks():
            with self.subTest(task=task["id"]):
                if any(et.git(root, "cat-file", "-e", f"{task[key]}^{{commit}}", check=False).returncode != 0 for key in ("base", "solution")):
                    continue  # a shallow clone (CI) does not have it: the tasks that it does have are still checked
                checked += 1
                for test in task["tests"]:
                    self.assertEqual(et.git(root, "cat-file", "-e", f"{task['solution']}:{test}", check=False).returncode, 0, f"{test} not in its solution commit")
        if not checked:
            self.skipTest("none of the tasks' commits is in this clone (a shallow checkout)")


class ValidateTest(Repo):
    def test_a_replayable_task_passes_its_three_legs(self) -> None:
        result = et.validate_task(self.root, self.task(), sys.executable)
        self.assertTrue(result["ok"], result)
        self.assertEqual(list(result["legs"]), list(et.LEGS))
        self.assertEqual(result["legs"]["merge_tests_fail_at_base"]["how"], "tests fail")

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

    def test_only_a_failing_test_or_a_collection_error_proves_the_task_is_not_solved(self) -> None:
        for code, accepted in ((1, True), (2, True), (5, False), (124, False), (4, False)):  # 5: nothing collected, 124: timeout
            def command(task: Any, python: str, code: int = code) -> tuple[list[str], str]:
                return [sys.executable, "-c", f"import sys; sys.exit({code})"], "."

            with self.subTest(exit=code), mock.patch.object(et, "check_command", command):
                leg = et.validate_task(self.root, self.task(), sys.executable)["legs"]["merge_tests_fail_at_base"]
                self.assertEqual(leg["ok"], accepted, leg)

    def test_it_leaves_no_worktree_behind(self) -> None:
        et.validate_task(self.root, self.task(), sys.executable)
        self.assertEqual(git(self.root, "worktree", "list").count("\n"), 0)

    def test_tasks_can_be_replayed_in_parallel(self) -> None:
        tasks_file = Path(tempfile.mkdtemp()) / "tasks.json"
        tasks_file.write_text(json.dumps({"tasks": [self.task(), self.task(id="t2")]}))
        out = io.StringIO()
        with mock.patch.object(et, "repo_root", return_value=self.root), contextlib.redirect_stdout(out):
            code = et.main(["--task-file", str(tasks_file), "validate", "--jobs", "2"])
        self.assertEqual(code, 0)
        self.assertEqual(sorted(line.split()[1] for line in out.getvalue().splitlines()), ["t1", "t2"])


class WorkspaceTest(Repo):
    """What the agent is given: the base commit's files, and nothing of the repository's history."""

    def made(self, setup_ref: str | None = None) -> Path:
        out = Path(tempfile.mkdtemp(prefix="eval-ws-")) / "work"
        self.addCleanup(lambda: shutil.rmtree(out.parent, ignore_errors=True))
        et.make_workspace(self.root, out, self.base, setup_ref)
        return out

    def test_the_workspace_has_the_base_files_and_no_history_to_read_the_answer_from(self) -> None:
        work = self.made()
        self.assertEqual((work / "code.txt").read_text(), "old")
        self.assertEqual(git(work, "log", "--all", "--format=%s"), "eval: the files of the base commit")
        for sha in (self.solution, self.base):  # not even the base commit itself is there
            self.assertNotEqual(subprocess.run(["git", "cat-file", "-e", sha], cwd=work, capture_output=True).returncode, 0)
        self.assertEqual(git(work, "remote"), "")
        self.assertEqual(git(work, "stash", "list"), "")
        self.assertEqual(git(work, "tag"), "")

    def test_the_workspace_must_be_outside_the_checkout(self) -> None:
        with self.assertRaises(SystemExit):
            et.make_workspace(self.root, self.root / "inside", self.base)
        self.assertFalse((self.root / "inside").exists())

    def test_a_failure_leaves_nothing_behind(self) -> None:
        dest = Path(tempfile.mkdtemp(prefix="eval-fail-")) / "work"
        self.addCleanup(lambda: shutil.rmtree(dest.parent, ignore_errors=True))
        with self.assertRaises(subprocess.CalledProcessError):
            et.make_workspace(self.root, dest, "0" * 40)  # no such commit
        self.assertFalse(dest.exists())

    def test_the_setup_under_test_replaces_the_one_of_the_base_commit_and_is_not_the_agents_work(self) -> None:
        git(self.root, "checkout", "-q", "--detach", self.solution)
        (self.root / "CLAUDE.md").write_text("setup v2")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "a new setup")
        newer = git(self.root, "rev-parse", "HEAD")
        work = self.made(newer)
        self.assertEqual((work / "CLAUDE.md").read_text(), "setup v2")
        self.assertEqual((work / "code.txt").read_text(), "old")  # the code is still the base's
        self.assertEqual(git(work, "log", "--all", "--format=%s").splitlines(), [f"eval: the agent setup of {newer}", "eval: the files of the base commit"])
        self.assertNotEqual(subprocess.run(["git", "cat-file", "-e", newer], cwd=work, capture_output=True).returncode, 0)  # no real commit is reachable
        (work / "code.txt").write_text("new")
        result = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(result["passed"])
        self.assertEqual((result["change"]["files"], result["setup"]), (1, newer))  # the overlay is not counted

    def test_prepare_refuses_a_directory_in_use_and_prints_the_request(self) -> None:
        tasks_file = Path(tempfile.mkdtemp()) / "tasks.json"
        tasks_file.write_text(json.dumps({"tasks": [self.task()]}))
        dest = Path(tempfile.mkdtemp(prefix="eval-prepare-"))
        self.addCleanup(lambda: shutil.rmtree(dest, ignore_errors=True))
        (dest / "occupied").write_text("x")
        with mock.patch.object(et, "repo_root", return_value=self.root), self.assertRaises(SystemExit):
            et.main(["--task-file", str(tasks_file), "prepare", "t1", str(dest)])
        (dest / "occupied").unlink()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(et, "repo_root", return_value=self.root), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            et.main(["--task-file", str(tasks_file), "prepare", "t1", str(dest)])
        self.assertEqual(out.getvalue().strip(), "make code say new")
        self.assertEqual((dest / "code.txt").read_text(), "old")
        self.assertIn("usage collector", err.getvalue())  # the temp directory's name has no "Vote-App" in it


class CheckTest(Repo):
    def prepared(self) -> Path:
        out = Path(tempfile.mkdtemp(prefix="eval-test-")) / "work"
        self.addCleanup(lambda: shutil.rmtree(out.parent, ignore_errors=True))
        et.make_workspace(self.root, out, self.base)
        return out

    def test_the_fix_passes_and_is_measured_before_the_hidden_tests_go_in(self) -> None:
        work = self.prepared()
        (work / "code.txt").write_text("new")
        result = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(result["passed"])
        self.assertEqual(result["change"], {"files": 1, "added": 1, "deleted": 1})  # the hidden test is not counted as the agent's work
        self.assertEqual((result["config_touched"], result["setup"]), ([], None))

    def test_checking_twice_does_not_count_the_hidden_tests_as_the_agents_work(self) -> None:
        work = self.prepared()
        (work / "code.txt").write_text("new")
        et.check_task(self.root, self.task(), work, sys.executable)  # copies the hidden test in
        (work / "notes.txt").write_text("the agent's own file")
        again = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(again["passed"])
        self.assertEqual(again["change"]["files"], 2)  # code.txt and notes.txt; tests/test_x.py is not the agent's

    def test_checking_does_not_touch_the_workspaces_index(self) -> None:
        work = self.prepared()
        (work / "code.txt").write_text("new")
        (work / "notes.txt").write_text("untracked")
        et.check_task(self.root, self.task(), work, sys.executable)
        self.assertEqual(git(work, "diff", "--cached", "--name-only"), "")  # nothing was staged by the measuring
        self.assertIn("?? notes.txt", git(work, "status", "--porcelain"))

    def test_ignored_files_are_not_the_agents_work(self) -> None:
        work = self.prepared()
        (work / ".gitignore").write_text("cache/\n")
        git(work, "add", "-A")
        git(work, "commit", "-qm", "x", "--no-verify")
        # the baseline is the commit of make_workspace, so .gitignore itself counts; the ignored directory must not
        (work / "cache").mkdir()
        (work / "cache" / "junk.pyc").write_text("x")
        result = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertEqual(result["change"]["files"], 1)

    def test_no_work_fails(self) -> None:
        result = et.check_task(self.root, self.task(), self.prepared(), sys.executable)
        self.assertFalse(result["passed"])
        self.assertEqual(result["change"]["files"], 0)

    def test_the_agent_cannot_pass_by_editing_the_test(self) -> None:
        work = self.prepared()
        (work / "tests" / "test_x.py").write_text("rigged")
        (work / "code.txt").write_text("rigged")
        self.assertFalse(et.check_task(self.root, self.task(), work, sys.executable)["passed"])

    def test_a_pass_that_came_with_a_changed_test_configuration_says_so(self) -> None:
        work = self.prepared()
        (work / "code.txt").write_text("new")
        (work / "conftest.py").write_text("collect_ignore = ['everything']\n")
        (work / "sub").mkdir()
        (work / "sub" / "pyproject.toml").write_text("[tool.pytest.ini_options]\n")
        result = et.check_task(self.root, self.task(), work, sys.executable)
        self.assertTrue(result["passed"])
        self.assertEqual(sorted(result["config_touched"]), ["conftest.py", "sub/pyproject.toml"])

    def test_a_directory_that_prepare_did_not_make_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            et.check_task(self.root, self.task(), Path(tempfile.mkdtemp()), sys.executable)

    def test_the_hidden_tests_are_copied_byte_for_byte(self) -> None:
        raw = "# accents: é à ü\r\n".encode("utf-16") + b"\xff\xfe\x00"  # not UTF-8, with CRLF in it
        git(self.root, "checkout", "-q", "--detach", self.solution)
        (self.root / "tests" / "raw.bin").write_bytes(raw)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "binary test data")
        sha = git(self.root, "rev-parse", "HEAD")
        work = self.prepared()
        et.put_tests(self.root, work, self.task(tests=["tests/raw.bin"], solution=sha), sha)
        self.assertEqual((work / "tests" / "raw.bin").read_bytes(), raw)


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

    def test_a_run_whose_session_is_not_in_the_ledger_is_unknown_not_free(self) -> None:
        records = (*self.RECORDS, {"task": "d", "kind": "bug", "label": "L", "passed": True, "sessions": ["ghost"], "review_minutes": None})
        rows = {(r["label"], r["kind"]): r for r in et.summarise_records(records, self.ledger())}
        self.assertEqual(rows["L", "bug"]["runs"], 3)
        self.assertEqual((rows["L", "bug"]["runs_with_usage"], rows["L", "bug"]["runs_with_unmatched_sessions"]), (2, 1))
        self.assertEqual(rows["L", "bug"]["median_tokens"], 1_500_000)  # the ghost did not pull the median to zero
        self.assertIsNone(et.session_usage(et.index_by_session(self.ledger()), ["ghost"], ub.load_pricing()))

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
