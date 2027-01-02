"""Tests for the home eval (scripts/agent_eval/eval_tasks.py), on a throwaway git repository.

The repository holds one "code" file and a hidden "test" that compares it with what the test file says; the check
command is swapped for a one-line Python program, so nothing here needs pytest or the backend's packages.

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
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

    def test_worktrees_are_added_and_removed_one_at_a_time(self) -> None:
        # a `git worktree add` dies when a `remove` takes an entry of .git/worktrees away under it
        running: list[int] = []
        seen: list[int] = []

        def slow_git(*args: Any, **kwargs: Any) -> None:
            running.append(1)
            seen.append(len(running))
            time.sleep(0.01)
            running.pop()

        def add_and_drop(i: int) -> None:
            path = Path(tempfile.gettempdir()) / "eval-no-such-dir" / str(i)
            et.add_worktree(self.root, path, self.base)
            et.drop_worktree(self.root, path)

        with mock.patch.object(et, "git", slow_git), ThreadPoolExecutor(4) as pool:
            list(pool.map(add_and_drop, range(4)))
        self.assertEqual((len(seen), max(seen)), (8, 1))

    def test_a_failing_git_call_says_why(self) -> None:
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            et.git(self.root, "cat-file", "-e", "no-such-commit", env={"LC_ALL": "C"})  # git translates "fatal:"
        self.assertIn("git stderr: fatal: Not a valid object name no-such-commit", caught.exception.__notes__)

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


class OtherChecksTest(Repo):
    """A frontend half (`check.vitest`, run by a fake vitest) and a check written for the eval (`check.local`)."""

    def fake_packages(self, body: str) -> Path:
        packages = Path(tempfile.mkdtemp(prefix="eval-fake-packages-"))
        self.addCleanup(lambda: shutil.rmtree(packages, ignore_errors=True))
        (packages / ".bin").mkdir()
        (packages / ".bin" / "vitest").write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        (packages / ".bin" / "vitest").chmod(0o755)
        return packages

    def check_in(self, work: Path, vitest: str) -> dict[str, Any]:
        """The check of a task with one vitest file, on a workspace whose Python half passes."""
        (work / "voter-app" / "node_modules" / "left-by-the-agent").mkdir(parents=True)
        (work / "voter-app" / "a.test.ts").write_text("x")
        (work / "code.txt").write_text("same")
        (work / "tests").mkdir()
        (work / "tests" / "test_x.py").write_text("same")
        with mock.patch.dict(os.environ, {"EVAL_NODE_MODULES": str(self.fake_packages(vitest))}):
            return et.run_check(self.task(check={"cwd": ".", "vitest": ["a.test.ts"]}), work, sys.executable)

    def test_both_halves_must_pass_and_the_packages_are_only_lent(self) -> None:
        passes = '[ "$*" = "run a.test.ts" ] && [ -e node_modules/.bin/vitest ] && [ ! -e node_modules/left-by-the-agent ]'
        for vitest, code in ((passes, 0), ("exit 1", 1)):
            work = Path(tempfile.mkdtemp(prefix="eval-front-"))
            self.addCleanup(shutil.rmtree, work, True)
            outcome = self.check_in(work, vitest)
            self.assertEqual((outcome["rc"], outcome["vitest_rc"]), (code, code))
            self.assertFalse(os.path.lexists(work / "voter-app" / "node_modules"))

    def test_a_task_with_one_half_already_solved_at_base_is_refused(self) -> None:
        for python_rc, vitest_rc, accepted in ((1, 1, True), (0, 1, False), (1, 0, False), (1, 124, False)):
            leg = {"rc": python_rc or vitest_rc, "pytest_rc": python_rc, "vitest_rc": vitest_rc, "seconds": 0.0, "tail": []}
            with mock.patch.object(et, "run_check", lambda *_args: dict(leg)):  # noqa: B023 - used within the iteration
                result = et.validate_task(self.root, self.task(), sys.executable)
            self.assertEqual(result["legs"]["merge_tests_fail_at_base"]["ok"], accepted, (python_rc, vitest_rc))

    def test_missing_packages_stop_the_check_instead_of_failing_the_task(self) -> None:
        with mock.patch.dict(os.environ, {"EVAL_NODE_MODULES": "/no/such/place"}), self.assertRaisesRegex(SystemExit, "npm ci"):
            et.node_modules()

    def test_a_local_check_runs_from_the_eval_and_needs_no_test_from_the_pr(self) -> None:
        mock.patch.stopall()  # the real check_command
        local = self.task(tests=[], check={"cwd": ".", "local": "docs_pr958.py"})
        self.assertEqual(et.validate_shape([local]), [])
        command, _ = et.check_command(local, "py")
        self.assertIn(str(et.CHECKS_DIR / "docs_pr958.py"), command)
        self.assertIn("no hidden check nope.py", "".join(et.validate_shape([local | {"check": {"cwd": ".", "local": "nope.py"}}])))

    def test_a_frontend_test_is_hidden_too_and_pytest_is_never_left_without_one(self) -> None:
        check = {"cwd": "fast_api_voter", "vitest": ["src/a.test.ts"]}
        good = ShapeTest.GOOD | {"tests": [*ShapeTest.GOOD["tests"], "voter-app/src/a.test.ts"], "check": check}
        self.assertEqual(et.validate_shape([good]), [])
        problems = "".join(et.validate_shape([good | {"tests": ["voter-app/src/b.test.ts"]}]))
        self.assertIn("vitest file src/a.test.ts is not among the hidden tests", problems)
        self.assertIn("names no Python test", problems)


class ReviewTest(unittest.TestCase):
    def records(self) -> Path:
        directory = Path(tempfile.mkdtemp(prefix="eval-review-"))
        self.addCleanup(shutil.rmtree, directory, True)
        path = directory / "runs.jsonl"
        rows = [{"task": "a", "kind": "doc", "label": "L", "rep": rep, "passed": True, "sessions": [], "review_minutes": None} for rep in (1, 2)]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return path

    def test_minutes_go_on_the_one_record_and_show_in_the_report(self) -> None:
        path = self.records()
        other = path.read_text().splitlines()[0]
        self.assertEqual(et.main(["review", str(path), "a", "6.5", "--label", "L", "--rep", "2"]), 0)
        self.assertEqual(path.read_text().splitlines()[0], other)
        rows = et.summarise_records(et.load_records(path), None)
        self.assertEqual([(r["runs"], r["median_review_minutes"], r["runs_with_review_time"]) for r in rows], [(2, 6.5, 1)] * 2)

    def test_records_of_check_have_no_repeat_and_are_told_apart_by_their_time(self) -> None:
        path = self.records()
        rows = [{"task": "a", "kind": "doc", "label": "L", "passed": True, "when": when, "review_minutes": None} for when in ("t1", "t2")]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        self.assertEqual(et.main(["review", str(path), "a", "4", "--label", "L", "--when", "t2"]), 0)
        self.assertEqual([r["review_minutes"] for r in et.load_records(path)], [None, 4.0])

    def test_it_refuses_to_guess_or_to_record_nonsense(self) -> None:
        path = self.records()
        before = path.read_text()
        with self.assertRaisesRegex(SystemExit, "pick one with --rep or --when"):
            et.main(["review", str(path), "a", "3", "--label", "L"])
        with self.assertRaisesRegex(SystemExit, "0 records"):
            et.main(["review", str(path), "a", "3", "--label", "other"])
        for minutes in ("-1", "nan", "inf"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                et.main(["review", str(path), "a", "--label", "L", "--rep", "1", "--", minutes])
        self.assertEqual(path.read_text(), before)


class RunTest(Repo):
    """`run`, with a fake `claude` that is a shell script: no model, no allowance."""

    def fake_claude(self, body: str) -> str:
        directory = Path(tempfile.mkdtemp(prefix="eval-fake-claude-"))
        self.addCleanup(lambda: shutil.rmtree(directory, ignore_errors=True))
        path = directory / "claude"
        path.write_text('#!/bin/sh\n[ "$1" = "--version" ] && { echo "9.9 (fake)"; exit 0; }\n' + body + "\n", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def tasks_file(self, *tasks: dict[str, Any]) -> Path:
        directory = Path(tempfile.mkdtemp(prefix="eval-tasks-"))
        self.addCleanup(lambda: shutil.rmtree(directory, ignore_errors=True))
        path = directory / "tasks.json"
        path.write_text(json.dumps({"tasks": list(tasks)}))
        return path

    def dirs(self) -> tuple[Path, Path]:
        base = Path(tempfile.mkdtemp(prefix="eval-run-"))
        self.addCleanup(lambda: shutil.rmtree(base, ignore_errors=True))
        return base / "work", base / "out"

    def run_one(self, claude: str, **over: Any) -> dict[str, Any]:
        workdir, out = self.dirs()
        args: dict[str, Any] = {"claude": claude, "workdir": workdir, "rep": 1, "label": "L", "setup": None, "budget_usd": 2.0, "timeout": 30,
                                "allow": et.ALLOWLIST, "out_dir": out, "claude_version": "9.9 (fake)"}
        return et.run_task(self.root, self.task(), sys.executable, **(args | over))

    GOOD = 'printf new > code.txt; echo \'{"session_id":"abc","total_cost_usd":0.25,"is_error":false,"subtype":"success","permission_denials":[{"a":1},{"a":2}]}\''

    def test_an_agent_that_fixes_the_code_passes_and_the_run_is_recorded(self) -> None:
        result = self.run_one(self.fake_claude(self.GOOD))
        self.assertTrue(result["passed"])
        self.assertEqual((result["sessions"], result["label"], result["rep"]), (["abc"], "L", 1))
        self.assertEqual(result["agent"]["cost_usd"], 0.25)
        self.assertEqual((result["agent"]["permission_denials"], result["agent"]["claude_version"], result["agent"]["timed_out"]), (2, "9.9 (fake)", False))
        self.assertEqual(result["change"]["files"], 1)

    def test_the_raw_output_and_one_line_of_runs_jsonl_are_written(self) -> None:
        workdir, out = self.dirs()
        et.run_task(self.root, self.task(), sys.executable, claude=self.fake_claude(self.GOOD), workdir=workdir, rep=2, label="L", setup=None,
                    budget_usd=2.0, timeout=30, allow=et.ALLOWLIST, out_dir=out)
        self.assertIn('"session_id":"abc"', (out / "t1-r2.claude.json").read_text())
        lines = (out / "runs.jsonl").read_text().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["task"], "t1")

    def test_an_agent_that_does_nothing_fails_the_task(self) -> None:
        result = self.run_one(self.fake_claude('echo \'{"session_id":"s","is_error":false,"subtype":"success"}\''))
        self.assertFalse(result["passed"])
        self.assertIsNone(result["invalid"])  # it ran: a task it did not do

    def test_a_claude_that_did_not_run_an_agent_is_an_invalid_run_not_a_failed_task(self) -> None:
        garbage = self.run_one(self.fake_claude('echo "not json at all"; exit 3'))
        self.assertFalse(garbage["passed"])
        self.assertEqual(garbage["invalid"], "no JSON reply (exit 3)")
        self.assertEqual((garbage["sessions"], garbage["agent"]["cost_usd"], garbage["agent"]["exit_code"]), ([], None, 3))
        refused = self.run_one(self.fake_claude('echo \'{"is_error":true,"subtype":"error_during_execution"}\'; exit 1'))
        self.assertIn("error_during_execution", refused["invalid"])

    def test_a_limit_the_agent_hit_itself_is_a_failed_task_and_so_is_a_timeout(self) -> None:
        capped = self.run_one(self.fake_claude('echo \'{"session_id":"s","is_error":true,"subtype":"error_max_budget_usd","total_cost_usd":2.0}\'; exit 1'))
        self.assertIsNone(capped["invalid"])
        self.assertFalse(capped["passed"])
        slow = self.run_one(self.fake_claude("exec sleep 30"), timeout=1)
        self.assertIsNone(slow["invalid"])

    def test_invalid_runs_are_left_out_of_the_pass_rate_and_counted_apart(self) -> None:
        good = self.run_one(self.fake_claude(self.GOOD))
        bad = self.run_one(self.fake_claude("exit 1"))
        rows = {(r["label"], r["kind"]): r for r in et.summarise_records([good, bad], None)}
        self.assertEqual((rows["L", "all"]["runs"], rows["L", "all"]["passed"], rows["L", "all"]["invalid_runs"]), (1, 1, 1))
        only_bad = {(r["label"], r["kind"]): r for r in et.summarise_records([bad], None)}
        self.assertEqual((only_bad["L", "all"]["runs"], only_bad["L", "all"]["invalid_runs"]), (0, 1))
        self.assertIn("| 1 |", et.render_report(list(only_bad.values())))  # a label with only invalid runs still shows, with no division by zero

    def test_a_timeout_is_recorded_and_the_work_so_far_is_still_checked(self) -> None:
        result = self.run_one(self.fake_claude("printf new > code.txt; exec sleep 30"), timeout=1)
        self.assertTrue(result["agent"]["timed_out"])
        self.assertTrue(result["passed"])  # what it wrote before the timeout is checked

    def test_a_timeout_kills_what_the_agent_started_too(self) -> None:
        # a background child holds the output pipe: without killing the process group the run would wait for it
        claude = self.fake_claude("sleep 30 &\nprintf new > code.txt\nwait")
        started = time.monotonic()
        result = self.run_one(claude, timeout=1)
        self.assertLess(time.monotonic() - started, 20)
        self.assertTrue(result["agent"]["timed_out"])

    def test_the_agent_gets_the_checks_interpreter_first_on_path(self) -> None:
        marker = self.fake_claude('printf \'{"session_id":"s","result":"%s"}\' "$PATH"')
        make = Path(tempfile.mkdtemp(prefix="eval-ws-"))
        self.addCleanup(lambda: shutil.rmtree(make, ignore_errors=True))
        outcome = et.run_agent([marker, "-p", "x"], make, "/some/venv/bin/python", 30)
        self.assertTrue(outcome["reply"]["result"].startswith("/some/venv/bin:"))
        relative = et.run_agent([marker, "-p", "x"], make, "python3", 30)
        self.assertTrue(relative["reply"]["result"].startswith("/"))  # never ".": the workspace must not be first on the agent's PATH
        seeded = et.run_agent([self.fake_claude('printf \'{"result":"%s"}\' "$PYTHONHASHSEED"'), "-p", "x"], make, "python3", 30)
        self.assertEqual(seeded["reply"]["result"], "0")  # gen_engine_parity.py refuses to run without it

    def test_the_agent_gets_no_stdin(self) -> None:
        # with an inherited or piped stdin `cat` would wait for the caller; with /dev/null it returns at once, empty
        claude = self.fake_claude("cat > stdin-seen; printf '{\"session_id\":\"s\"}'")
        workspace = Path(tempfile.mkdtemp(prefix="eval-stdin-"))
        self.addCleanup(lambda: shutil.rmtree(workspace, ignore_errors=True))
        started = time.monotonic()
        outcome = et.run_agent([claude, "-p", "x"], workspace, sys.executable, 20)
        self.assertLess(time.monotonic() - started, 10)
        self.assertFalse(outcome["timed_out"])
        self.assertEqual((workspace / "stdin-seen").read_text(), "")
        self.assertEqual(outcome["reply"], {"session_id": "s"})

    def test_the_command_has_the_request_the_budget_and_the_allowlist(self) -> None:
        command = et.agent_command("claude", "do the thing", 3.0, ("Bash(cd:*)", "Bash(git:*)"))
        self.assertEqual(command[:3], ["claude", "-p", "do the thing"])
        self.assertEqual(command[command.index("--max-budget-usd") + 1], "3")
        start = command.index("--allowedTools")
        self.assertEqual(command[start + 1:start + 3], ["Bash(cd:*)", "Bash(git:*)"])
        self.assertEqual(command[-1], "--strict-mcp-config")
        self.assertEqual(command[command.index("--permission-mode") + 1], "acceptEdits")
        self.assertIn("Bash(cd:*)", et.ALLOWLIST)
        self.assertIn("Bash(python3:*)", et.ALLOWLIST)  # the two the first measurement's first allowlist lacked

    def test_an_occupied_workspace_is_refused_before_anything_runs(self) -> None:
        workdir, out = self.dirs()
        (workdir / "t1-r1").mkdir(parents=True)
        (workdir / "t1-r1" / "x").write_text("x")
        with self.assertRaises(SystemExit):
            et.run_task(self.root, self.task(), sys.executable, claude=self.fake_claude(self.GOOD), workdir=workdir, rep=1, label="L", setup=None,
                        budget_usd=2.0, timeout=30, allow=et.ALLOWLIST, out_dir=out)
        self.assertFalse(out.exists())

    def test_without_yes_nothing_starts_and_the_plan_is_printed(self) -> None:
        tasks_file = self.tasks_file(self.task())
        workdir, out = self.dirs()
        marker = workdir.parent / "ran"
        claude = self.fake_claude(f"touch {marker}")
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(et, "repo_root", return_value=self.root), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = et.main(["--task-file", str(tasks_file), "run", "t1", "--repeat", "2", "--label", "L", "--out", str(out), "--workdir", str(workdir), "--claude", claude])
        self.assertEqual(code, 2)
        self.assertIn("2 agent run(s)", stdout.getvalue())
        self.assertIn("$6 at most", stdout.getvalue())
        self.assertIn("--yes", stderr.getvalue())
        self.assertFalse(marker.exists())  # the agent was never started
        self.assertFalse(workdir.exists())

    def test_run_repeats_each_task_and_report_reads_what_it_wrote(self) -> None:
        tasks_file = self.tasks_file(self.task(), self.task(id="t2"))
        workdir, out = self.dirs()
        stdout = io.StringIO()
        with mock.patch.object(et, "repo_root", return_value=self.root), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
            code = et.main(["--task-file", str(tasks_file), "run", "t1", "t2", "--repeat", "2", "--label", "L", "--out", str(out), "--workdir", str(workdir),
                            "--claude", self.fake_claude(self.GOOD), "--yes"])
        self.assertEqual(code, 0)
        self.assertEqual({r["agent"]["claude_version"] for r in et.load_records(out / "runs.jsonl")}, {"9.9 (fake)"})
        self.assertEqual([line.split()[:3] for line in stdout.getvalue().splitlines() if line[:4] in ("PASS", "FAIL")],
                         [["PASS", "t1", "r1"], ["PASS", "t2", "r1"], ["PASS", "t1", "r2"], ["PASS", "t2", "r2"]])
        rows = et.summarise_records(et.load_records(out / "runs.jsonl"), None)
        self.assertEqual({(r["kind"], r["runs"], r["passed"]) for r in rows}, {("bug", 4, 4), ("all", 4, 4)})

    def run_main(self, *argv: str, **env: str) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(et, "repo_root", return_value=self.root), mock.patch.dict(os.environ, env), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = et.main(list(argv))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_a_batch_with_an_occupied_workspace_stops_before_the_first_agent_starts(self) -> None:
        tasks_file = self.tasks_file(self.task(), self.task(id="t2"))
        workdir, out = self.dirs()
        (workdir / "t2-r1").mkdir(parents=True)
        (workdir / "t2-r1" / "left-over").write_text("x")
        marker = workdir.parent / "ran"
        with self.assertRaises(SystemExit) as caught:
            self.run_main("--task-file", str(tasks_file), "run", "t1", "t2", "--label", "L", "--out", str(out), "--workdir", str(workdir),
                          "--claude", self.fake_claude(f"touch {marker}"), "--yes")
        self.assertIn("t2-r1", str(caught.exception))
        self.assertFalse(marker.exists())  # t1 was not run either

    def test_repeat_must_be_at_least_one(self) -> None:
        tasks_file = self.tasks_file(self.task())
        workdir, out = self.dirs()
        with self.assertRaises(SystemExit) as caught:
            self.run_main("--task-file", str(tasks_file), "run", "t1", "--repeat", "0", "--label", "L", "--out", str(out), "--workdir", str(workdir), "--yes")
        self.assertEqual(caught.exception.code, 2)

    def test_run_exits_1_and_says_so_when_a_run_never_ran_an_agent(self) -> None:
        tasks_file = self.tasks_file(self.task())
        workdir, out = self.dirs()
        code, stdout, stderr = self.run_main("--task-file", str(tasks_file), "run", "t1", "--label", "L", "--out", str(out), "--workdir", str(workdir),
                                             "--claude", self.fake_claude("exit 1"), "--yes")
        self.assertEqual(code, 1)
        self.assertIn("INVALID", stdout)
        self.assertIn("left out of `report`", stderr)

    def test_an_api_key_in_the_environment_is_warned_about(self) -> None:
        tasks_file = self.tasks_file(self.task())
        workdir, out = self.dirs()
        _, _, stderr = self.run_main("--task-file", str(tasks_file), "run", "t1", "--label", "L", "--out", str(out), "--workdir", str(workdir),
                                     "--claude", self.fake_claude(self.GOOD), "--yes", ANTHROPIC_API_KEY="sk-not-real")
        self.assertIn("billed to that key", stderr)
        self.assertNotIn("sk-not-real", stderr)

    def test_a_bad_claude_path_is_a_clear_error_and_nothing_is_started(self) -> None:
        tasks_file = self.tasks_file(self.task())
        workdir, out = self.dirs()
        with self.assertRaises(SystemExit) as caught:
            self.run_main("--task-file", str(tasks_file), "run", "t1", "--label", "L", "--out", str(out), "--workdir", str(workdir),
                          "--claude", "/no/such/claude", "--yes")
        self.assertIn("/no/such/claude", str(caught.exception))
        self.assertFalse(workdir.exists())

    def test_the_plan_notes_allowlist_v2_is_the_one_in_the_code(self) -> None:
        note = (et.repo_root() / "docs" / "plan" / "PLAN_AI_TOOLING_2026-12.md").read_text(encoding="utf-8")
        found = re.search(r"\*\*Allowlist v2\*\*[^`]*`Bash\(([^:)]*):\*\)`", note)
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(set(found.group(1).split("|")), {entry[len("Bash("):-len(":*)")] for entry in et.ALLOWLIST})

    def test_a_missing_claude_says_how_to_give_one(self) -> None:
        with mock.patch("shutil.which", return_value=None), self.assertRaises(SystemExit) as caught:
            et.find_claude(None)
        self.assertIn("--claude", str(caught.exception))
        fake = self.fake_claude("exit 0")
        self.assertEqual(et.find_claude(fake), fake)  # an explicit path is accepted when it is an executable
        with self.assertRaises(SystemExit):
            et.find_claude("/x/claude")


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
