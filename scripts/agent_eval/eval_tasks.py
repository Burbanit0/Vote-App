"""A2 of docs/plan/PLAN_AI_TOOLING_2026-12.md: a small home eval, so a change to the agent setup is judged by
numbers and not by impressions.

A task is a merged PR turned into an exercise: the repository as it was before the PR (`base`), the request that
asked for it, and a check the PR's own tests provide. The check is hidden from the agent: the tests the PR added or
changed (`tests`) are copied in from the merge commit only when the work is checked. A PR that shipped no test (documentation)
gets one written for the eval in `checks/` (`check.local`), run from here against the workspace. Stdlib only, no network, no model call.

`prepare` gives the agent a **snapshot with no history**: the files of the base commit (from `git archive`) in a fresh
repository of its own, one commit deep. A `git worktree` would share the real object store, and `git log --all` or
`git show` would then hand the agent the merge commit, the hidden tests and the reference fix: the pass rate would measure
history lookup. The snapshot has no remote, and a directory inside the checkout is refused, so that no relative path leads
back. It removes the accident, not the intent: an agent that searches the disk for the real checkout can still find it, so
read a suspiciously high pass rate with the agents' commands in hand.

    python3 scripts/agent_eval/eval_tasks.py list
    python3 scripts/agent_eval/eval_tasks.py validate [TASK ...] [--jobs N]   # is every task replayable? (CPU only)
    python3 scripts/agent_eval/eval_tasks.py prepare TASK DIR --setup origin/polity   # a history-free snapshot of the base commit,
                                                                                      # with the agent setup of that ref; the request on stdout
    python3 scripts/agent_eval/eval_tasks.py check TASK DIR --label L [--session ID] [--review-minutes N] [--record FILE]
    python3 scripts/agent_eval/eval_tasks.py run TASK [TASK ...] --label L --setup origin/polity --out DIR --yes   # prepare, claude -p, check, record
    python3 scripts/agent_eval/eval_tasks.py review FILE TASK MINUTES --label L [--rep N | --when W]   # after reading a run's diff
    python3 scripts/agent_eval/eval_tasks.py report FILE [--ledger LEDGER]

`validate` is the guarantee that a task measures the agent and not the setup. Each task must satisfy three legs:
  0. the tests as they were at the base commit pass at the base commit (the environment works for this era);
  1. the tests of the merge commit **fail** at the base commit (the task is not already solved);
  2. the tests of the merge commit **pass** at the merge commit (the task can be solved, and the check is not flaky once).
A task failing a leg is reported, not repaired: fix the task or drop it.

`check` copies the merge commit's tests over the agent's work and runs them. A pass means "the check the PR shipped
with is green", which is narrower than "the work is right": a reviewer's minutes are recorded beside it because the plan
counts them as part of the cost. The reviewer measures them: `review` writes them on a record that `run` or `check` made (the run's
diff is in its workspace: `git add -N . && git diff <commit>`, with the commit in `.git/eval-setup.json`, so that new files
show; `check` has put the hidden tests over it). `report` gives the pass rate per label and kind, with tokens and
API-equivalent cost when it is given the A1 ledger and the run recorded the Claude Code session that did the work.

`run` is `prepare`, an unattended `claude -p`, `check` and `--record` in one go, with the rules of the first measurement as defaults: the
owner's own model and effort, `--max-budget-usd 3` a run, `--permission-mode acceptEdits`, the allowlist `ALLOWLIST` below (the shell commands an
agent needs to read, test and edit; the repo's own edit guard on protected files still applies, and a task that needs one cannot be finished
unattended), stdin from `/dev/null`, the backend's interpreter first on `PATH`, `PYTHONHASHSEED=0`. **It spends the logged-in account's usage allowance** (the dollar
figures `claude` reports are API list prices, not an invoice), so it refuses to start without `--yes`. It runs one task at a time, repeats with
`--repeat N`, and writes each run's raw `claude` output and one line of `runs.jsonl` into `--out` (appended: use a new `--out` for a new measurement).
**It is not a sandbox.** The agent has the caller's whole environment (any token in it included; if `ANTHROPIC_API_KEY` is set the runs may be billed
to that key) and the allowlisted shell commands, so it can read the rest of the disk, the real checkout and its `tasks.json` with the answers. Run it
where that is acceptable, and read a suspiciously high pass rate with the agents' commands in hand. A run where no agent ran at all (not logged in, allowance used up, a flag the
installed version refuses) is marked `invalid`, kept out of the pass rate and counted apart, and makes `run` exit 1; a timeout, or the agent's
own turn or budget limit, is a task it did not finish and counts as a failure. Workspaces are kept (their diffs are what a reviewer reads): remove them by hand.

Limits, by construction. The checks are Python tests of the backend and of `scripts/`, and, for a task with `check.vitest`, the
named frontend tests run with the packages of this checkout (`npm ci` in `voter-app/`, or `$EVAL_NODE_MODULES`): an old base is
tested with today's packages, which `validate` is there to catch. The agent's workspace has none, so it cannot run them. `--setup REF` replaces `CLAUDE.md`, `REVIEW.md`, `AGENTS.md` and `.claude/` with
those of REF, but not the `scripts/` that hooks in `.claude/` call, which stay as they were at the base commit: a new hook
that depends on a new script can fail inside the eval for that reason. A run passes when the hidden tests do, whatever else the
agent touched; `check` lists the pytest configuration and `conftest.py` files it changed (`config_touched`) so that a pass bought
by editing them is visible, and does not reset them, since a correct solution may legitimately edit them.
`collect` (A1) reads only transcript directories whose name matches `*Vote-App*`: keep the workspaces under a path that contains
that name (the scratchpad does, `~/Documents/Projet_Dev/Vote-App-eval/` would), or a run's tokens are not in the ledger and
`report` shows them as missing, not as zero. The request is the PR's own wording (`request_source` says which part), and a
test that needs a new name the request does not give would be unfair: every task was read for that, and `validate`
cannot see it.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from collections import defaultdict
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any

HERE = Path(__file__).resolve().parent
TASKS_FILE = HERE / "tasks.json"
CHECKS_DIR = HERE / "checks"  # hidden checks written for this eval, for a task whose PR shipped none (`check.local`)
FRONTEND = "voter-app"  # where `check.vitest` runs; its node_modules are the checkout's, lent to the workspace for the check
KINDS = ("bug", "rule", "feature", "ci", "doc")
SETUP_PATHS = ("CLAUDE.md", "REVIEW.md", "AGENTS.md", ".claude")  # what makes up "the agent setup" of a checkout
SETUP_FILE = "eval-setup.json"  # in the workspace's .git: the setup laid over it, and the commit that the agent's work is measured from
CONFIG_FILES = ("conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini",  # what can change how a test runs
                "vite.config.ts", "vitest.config.ts", "setupTests.ts", "package.json")
PROJECT_NAME = "Vote-App"  # transcripts are only collected from directories with this name in their path (usage_baseline.py)
IDENTITY = ("-c", "user.name=eval", "-c", "user.email=eval@example.invalid", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
            "-c", "init.defaultBranch=main")
# a leg 1 that "fails" must be a test failure (1) or a collection error such as a missing name (2); a timeout (124),
# "no tests collected" (5) or a usage error is a broken task, not a failing test
FAILS_AT_BASE = {1: "tests fail", 2: "collection error"}
# what an agent may run in `run`, besides its own file tools: read, search, test and edit (allowlist "v2" of the first measurement)
ALLOWLIST = tuple(f"Bash({name}:*)" for name in ("cd", "python", "python3", "pytest", "mypy", "ruff", "git", "ls", "grep", "rg", "cat", "sed", "awk",
                                                  "head", "tail", "wc", "sort", "diff"))
DEFAULT_BUDGET_USD = 3.0  # `claude --max-budget-usd` for one run: a ceiling on the reported (API-list-price) cost
DEFAULT_TIMEOUT = 1500  # seconds for one agent run
# `claude` result subtypes where the agent ran and hit one of its own limits: a failed task, not a failed run
AGENT_LIMITS = ("error_max_turns", "error_max_budget_usd")
KILL_GRACE = 15  # seconds to collect the output of a killed agent
DEFAULT_WORKDIR = Path(tempfile.gettempdir()) / f"{PROJECT_NAME}-eval"  # the name must be in the path, or A1's collector never sees the transcripts
LEGS = ("base_tests_pass_at_base", "merge_tests_fail_at_base", "merge_tests_pass_at_merge")


def run_git(args: Sequence[str], check: bool, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    """`git`, its output captured. A failure under `check=True` carries git's stderr into the traceback."""
    try:
        return subprocess.run(["git", *args], check=check, capture_output=True, **kwargs)
    except subprocess.CalledProcessError as error:
        stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else error.stderr
        if hasattr(error, "add_note"):  # Python 3.11
            error.add_note(f"git stderr: {stderr.strip()}")
        raise


def repo_root(start: Path = HERE) -> Path:
    out = run_git(["rev-parse", "--show-toplevel"], cwd=start, text=True, check=True)
    return Path(out.stdout.strip())


def git(root: Path, *args: str, check: bool = True, env: Mapping[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return run_git(args, cwd=root, text=True, check=check, env=None if env is None else {**os.environ, **env})


def load_tasks(path: Path = TASKS_FILE) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["tasks"]
    problems = validate_shape(tasks)
    if problems:
        raise ValueError("; ".join(problems))
    return tasks


def validate_shape(tasks: Sequence[Mapping[str, Any]]) -> list[str]:
    """What can be said about the task list without a repository: keys, kinds, duplicates, a check that exists."""
    problems: list[str] = []
    seen: set[str] = set()
    for task in tasks:
        name = str(task.get("id", "?"))
        check = task.get("check") or {}
        local, vitest = check.get("local"), check.get("vitest") or []
        for key in ("id", "kind", "pr", "base", "solution", "request", "request_source", "tests", "check"):
            if not task.get(key) and not (key == "tests" and local):
                problems.append(f"{name}: no {key}")
        if name in seen:
            problems.append(f"{name}: duplicate id")
        seen.add(name)
        if task.get("kind") not in KINDS:
            problems.append(f"{name}: kind {task.get('kind')!r} not in {KINDS}")
        cwd = check.get("cwd")
        if check and not cwd:
            problems.append(f"{name}: the check has no cwd")
        tests = [str(test) for test in task.get("tests") or []]
        for test in tests:
            in_frontend = vitest and PurePosixPath(test).is_relative_to(FRONTEND)
            if cwd and cwd != "." and not in_frontend and not PurePosixPath(test).is_relative_to(PurePosixPath(str(cwd))):
                problems.append(f"{name}: test {test} is outside the check's directory")
        if check and not (local or check.get("selectors") or any(test.endswith(".py") for test in tests)):
            problems.append(f"{name}: the check names no Python test, so pytest would run everything")
        if local and not (CHECKS_DIR / str(local)).is_file():
            problems.append(f"{name}: no hidden check {local} in {CHECKS_DIR.name}/")
        problems.extend(f"{name}: vitest file {file} is not among the hidden tests" for file in vitest if f"{FRONTEND}/{file}" not in tests)
    return problems


def python_for(args: argparse.Namespace | None = None) -> str:
    return str((args and getattr(args, "python", None)) or os.environ.get("EVAL_PYTHON") or sys.executable)


def check_command(task: Mapping[str, Any], python: str) -> tuple[list[str], str]:
    """The command and the directory (relative to the worktree) that run a task's check."""
    check = task["check"]
    cwd = str(check["cwd"])
    prefix = "" if cwd == "." else cwd + "/"
    if check.get("local"):  # the file stays in this checkout: pytest runs it from here, with the workspace as its directory
        selectors = [str(CHECKS_DIR / str(check["local"]))]
    else:
        selectors = check.get("selectors") or [str(test)[len(prefix):] for test in task["tests"] if str(test).endswith(".py")]
    return [python, "-m", "pytest", *selectors, "-q", "-o", "addopts=", "-p", "no:cacheprovider", "-x"], cwd


def run_command(command: Sequence[str], cwd: Path, timeout: int) -> dict[str, Any]:
    started = time.monotonic()
    try:
        done = subprocess.run(list(command), cwd=cwd, capture_output=True, text=True, timeout=timeout, env={**os.environ, "PYTHONHASHSEED": "0"})
        code, tail = done.returncode, (done.stdout + done.stderr).strip().splitlines()[-3:]
    except subprocess.TimeoutExpired:
        code, tail = 124, [f"timed out after {timeout}s"]
    return {"rc": code, "seconds": round(time.monotonic() - started, 1), "tail": tail}


def node_modules() -> Path:
    """The frontend packages that `check.vitest` borrows: those of this checkout, or `$EVAL_NODE_MODULES`."""
    found = Path(os.environ.get("EVAL_NODE_MODULES") or repo_root() / FRONTEND / "node_modules").resolve()
    if not (found / ".bin" / "vitest").exists():
        raise SystemExit(f"no vitest in {found}: run `npm ci` in {FRONTEND}/, or set EVAL_NODE_MODULES")
    return found


def run_vitest(files: Sequence[str], worktree: Path, timeout: int) -> dict[str, Any]:
    """The frontend half of a check. The workspace gets the packages only while it runs, so the agent never had them. Whatever
    the agent left at `node_modules` is removed first: it is nobody's deliverable, and it must not decide the verdict."""
    source, link = node_modules(), worktree / FRONTEND / "node_modules"
    if link.is_symlink() or link.is_file():
        link.unlink()
    elif link.is_dir():
        shutil.rmtree(link)
    link.symlink_to(source, target_is_directory=True)
    try:
        return run_command([str(source / ".bin" / "vitest"), "run", *files], worktree / FRONTEND, timeout)
    finally:
        link.unlink()


def run_check(task: Mapping[str, Any], worktree: Path, python: str, timeout: int = 900) -> dict[str, Any]:
    command, cwd = check_command(task, python)
    outcome = run_command(command, worktree / cwd, timeout)
    # a file the commit under test does not have yet is skipped (leg 0); `check` has just written every one
    files = [f for f in task["check"].get("vitest") or [] if (worktree / FRONTEND / f).is_file()]
    if not files:
        return outcome
    front = run_vitest(files, worktree, timeout)
    return {"rc": outcome["rc"] or front["rc"], "pytest_rc": outcome["rc"], "vitest_rc": front["rc"], "seconds": round(outcome["seconds"] + front["seconds"], 1),
            "tail": outcome["tail"] + front["tail"]}


def put_tests(root: Path, worktree: Path, task: Mapping[str, Any], commit: str) -> list[str]:
    """Write the tests as they are at `commit` into the worktree, byte for byte. A test the commit does not have is left as it is."""
    written: list[str] = []
    for test in task["tests"]:
        shown = subprocess.run(["git", "show", f"{commit}:{test}"], cwd=root, capture_output=True, check=False)
        if shown.returncode == 0:
            target = worktree / test
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(shown.stdout)
            written.append(str(test))
    return written


def export_tree(root: Path, commit: str, dest: Path, paths: Sequence[str] = ()) -> None:
    """The files of `commit` (only `paths` when given) written under `dest`, with no history, through `git archive`."""
    archive = run_git(["archive", "--format=tar", commit, *(["--", *paths] if paths else [])], cwd=root, check=True)
    with tarfile.open(fileobj=BytesIO(archive.stdout)) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, filter="data")  # noqa: S202 - refuses links and paths that leave dest
        else:  # Python before 3.12 has no filter: refuse by hand anything that would land outside dest
            for member in tar.getmembers():
                if not (dest / member.name).resolve().is_relative_to(dest.resolve()):
                    raise ValueError(f"unsafe path in archive: {member.name}")
            tar.extractall(dest)  # noqa: S202


def make_workspace(root: Path, dest: Path, base: str, setup_ref: str | None = None) -> str:
    """A repository of its own at `dest` holding the files of `base`, one commit deep, and no remote.

    With `setup_ref`, the agent setup (`SETUP_PATHS`) is then replaced by the one at that ref, as a second commit, so that it
    is not counted as the agent's work. Returns the commit that the agent's work is measured from; it is also written in
    `.git/eval-setup.json`. Nothing of the real repository's history is reachable from `dest`: no object, ref or remote.
    A failure leaves nothing behind."""
    if dest.resolve().is_relative_to(root.resolve()):
        raise SystemExit(f"{dest} is inside the repository checkout: put the workspace outside it")
    existed = dest.exists()
    dest.mkdir(parents=True, exist_ok=True)
    try:
        export_tree(root, base, dest)
        git(dest, *IDENTITY, "init", "-q")
        git(dest, "add", "-A")
        git(dest, *IDENTITY, "commit", "-q", "--no-verify", "--allow-empty", "-m", "eval: the files of the base commit")
        if setup_ref:
            present = [p for p in SETUP_PATHS if git(root, "cat-file", "-e", f"{setup_ref}:{p}", check=False).returncode == 0]
            for path in SETUP_PATHS:
                target = dest / path
                shutil.rmtree(target) if target.is_dir() else target.unlink(missing_ok=True)
            if present:
                export_tree(root, setup_ref, dest, present)
            git(dest, "add", "-A")
            git(dest, *IDENTITY, "commit", "-q", "--no-verify", "--allow-empty", "-m", f"eval: the agent setup of {setup_ref}")
        commit = git(dest, "rev-parse", "HEAD").stdout.strip()
        (dest / ".git" / SETUP_FILE).write_text(json.dumps({"ref": setup_ref, "commit": commit}), encoding="utf-8")
    except BaseException:
        if existed:
            for child in dest.iterdir():
                shutil.rmtree(child) if child.is_dir() else child.unlink()
        else:
            shutil.rmtree(dest, ignore_errors=True)
        raise
    return commit


def setup_of(workspace: Path) -> dict[str, Any]:
    try:
        loaded: dict[str, Any] = json.loads((workspace / ".git" / SETUP_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"{workspace} is not an eval workspace (no {SETUP_FILE} in its .git): create it with `prepare`") from error
    return loaded


# `git worktree add` and `remove` read every entry under .git/worktrees, and die (exit 128) if another
# `remove` takes one away meanwhile: the threads of `validate --jobs` take these two in turn.
WORKTREES = threading.Lock()


def add_worktree(root: Path, path: Path, commit: str) -> None:
    """For `validate` only, where no agent is involved: a worktree is quick, and its history does not matter."""
    with WORKTREES:
        git(root, "worktree", "add", "--detach", "--force", str(path), commit)


def drop_worktree(root: Path, path: Path) -> None:
    with WORKTREES:
        git(root, "worktree", "remove", "--force", str(path), check=False)
    shutil.rmtree(path, ignore_errors=True)


def validate_task(root: Path, task: Mapping[str, Any], python: str) -> dict[str, Any]:
    """The three legs of a task, run in a throwaway worktree; each leg is `ok` when it came out as the leg requires."""
    result: dict[str, Any] = {"id": task["id"], "legs": {}}
    work = Path(tempfile.mkdtemp(prefix="eval-validate-"))
    try:
        add_worktree(root, work, task["base"])
        had_at_base = [t for t in task["tests"] if git(root, "cat-file", "-e", f"{task['base']}:{t}", check=False).returncode == 0]
        if any(str(t).endswith(".py") for t in had_at_base) and all(str(t).endswith((".py", ".ts", ".tsx")) for t in had_at_base):
            leg = run_check({**task, "tests": had_at_base, "check": {**task["check"], "selectors": None}}, work, python)
            leg["ok"] = leg["rc"] == 0
        else:
            leg = {"ok": True, "skipped": "no test existed at the base commit"}
        result["legs"][LEGS[0]] = leg
        put_tests(root, work, task, task["solution"])
        leg = run_check(task, work, python)
        python_rc = leg.get("pytest_rc", leg["rc"])
        leg["ok"] = python_rc in FAILS_AT_BASE and leg.get("vitest_rc", 1) == 1  # with a frontend half, neither half may be solved already
        leg["how"] = FAILS_AT_BASE.get(python_rc, f"exit {python_rc}: not a failing test")
        if "vitest_rc" in leg:
            leg["how"] += f", vitest exit {leg['vitest_rc']}"
        result["legs"][LEGS[1]] = leg
        git(work, "checkout", "--force", "--detach", task["solution"])
        leg = run_check(task, work, python)
        leg["ok"] = leg["rc"] == 0
        result["legs"][LEGS[2]] = leg
    finally:
        drop_worktree(root, work)
    result["ok"] = all(leg["ok"] for leg in result["legs"].values())
    return result


def pick(tasks: Sequence[Mapping[str, Any]], names: Sequence[str]) -> list[Mapping[str, Any]]:
    if not names:
        return list(tasks)
    by_id = {str(t["id"]): t for t in tasks}
    unknown = [n for n in names if n not in by_id]
    if unknown:
        raise SystemExit(f"unknown task: {', '.join(unknown)}")
    return [by_id[n] for n in names]


# --- check and report ----------------------------------------------------------------------------------

def inspect_change(workspace: Path, since: str, hidden: Sequence[str] = ()) -> tuple[dict[str, int], list[str]]:
    """What the agent changed since commit `since`: files and lines, and which pytest configuration or `conftest.py` files.

    The task's hidden test files are left out (`check` copies them in, and a second `check` of the same directory would
    otherwise count them as the agent's work). It works in a temporary index, so the workspace is not touched, and files
    that git ignores are not counted."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        git(workspace, "read-tree", since, env=env)
        git(workspace, "add", "-A", env=env)
        exclude = [f":(exclude){path}" for path in hidden]
        stat = git(workspace, "diff", "--cached", "--numstat", since, "--", ".", *exclude, env=env).stdout.splitlines()
        names = git(workspace, "diff", "--cached", "--name-only", since, "--", ".", *exclude, env=env).stdout.splitlines()
    added = deleted = 0
    for line in stat:
        a, d, _ = line.split("\t", 2)
        added += int(a) if a.isdigit() else 0
        deleted += int(d) if d.isdigit() else 0
    return {"files": len(stat), "added": added, "deleted": deleted}, [n for n in names if PurePosixPath(n).name in CONFIG_FILES]


def check_task(root: Path, task: Mapping[str, Any], worktree: Path, python: str) -> dict[str, Any]:
    setup = setup_of(worktree)
    change, config_touched = inspect_change(worktree, setup["commit"], task["tests"])
    put_tests(root, worktree, task, task["solution"])
    outcome = run_check(task, worktree, python)
    return {"task": task["id"], "kind": task["kind"], "passed": outcome["rc"] == 0, "rc": outcome["rc"],
            "check_seconds": outcome["seconds"], "tail": outcome["tail"], "change": change, "config_touched": config_touched,
            "setup": setup["ref"]}


def load_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{number}: not JSON ({error.msg})") from error
    return records


def index_by_session(ledger: Mapping[str, Mapping[str, Any]]) -> dict[str, list[Mapping[str, Any]]]:
    index: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for record in ledger.values():
        index[str(record["session"])].append(record)
    return index


def session_usage(index: Mapping[str, Sequence[Mapping[str, Any]]], sessions: Sequence[str], pricing: Mapping[str, Any]) -> dict[str, Any] | None:
    """Tokens and API-equivalent cost of the requests of the given Claude Code sessions (subagents included), or None when
    the ledger holds no request of any of them: a run that is not in the ledger is unknown, not free."""
    import usage_baseline as ub  # noqa: PLC0415 - a sibling script, only needed when a ledger is given

    requests = [record for session in set(sessions) for record in index.get(session, ())]
    if not requests:
        return None
    tokens, cost, unpriced = 0, 0.0, 0
    for record in requests:
        tokens += sum(int(record[c]) for c in ub.COUNTERS)
        priced = ub.request_cost(record, pricing)
        if priced is None:
            unpriced += 1
        else:
            cost += priced
    return {"tokens": tokens, "cost": cost, "unpriced_requests": unpriced}


def summarise_records(records: Sequence[Mapping[str, Any]], ledger: Mapping[str, Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """One row per (label, kind) and one per label: runs, pass rate, and the medians the plan asks for."""
    usage_of: list[dict[str, Any] | None] = [None] * len(records)
    if ledger is not None:
        import usage_baseline as ub  # noqa: PLC0415

        index, pricing = index_by_session(ledger), ub.load_pricing()
        usage_of = [session_usage(index, r["sessions"], pricing) if r.get("sessions") else None for r in records]
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    invalid: dict[tuple[str, str], int] = defaultdict(int)
    for position, record in enumerate(records):
        if record.get("invalid"):  # the agent never ran: not a result for or against the setup
            invalid[(str(record["label"]), str(record["kind"]))] += 1
            invalid[(str(record["label"]), "all")] += 1
            continue
        groups[(str(record["label"]), str(record["kind"]))].append(position)
        groups[(str(record["label"]), "all")].append(position)
    rows: list[dict[str, Any]] = []
    for label, kind in sorted(set(groups) | set(invalid)):
        positions = groups.get((label, kind), [])
        runs = [records[i] for i in positions]
        usage = [u for u in (usage_of[i] for i in positions) if u is not None]
        minutes = [float(r["review_minutes"]) for r in runs if r.get("review_minutes") is not None]
        rows.append({
            "label": label, "kind": kind, "runs": len(runs), "passed": sum(bool(r["passed"]) for r in runs),
            "passed_with_config_touched": sum(bool(r["passed"]) and bool(r.get("config_touched")) for r in runs),
            "median_tokens": int(statistics.median(u["tokens"] for u in usage)) if usage else None,
            "median_cost": statistics.median(u["cost"] for u in usage) if usage else None,
            "median_review_minutes": statistics.median(minutes) if minutes else None,
            "invalid_runs": invalid.get((label, kind), 0), "runs_with_usage": len(usage), "runs_with_review_time": len(minutes),
            "runs_with_unmatched_sessions": sum(1 for i in positions if records[i].get("sessions") and usage_of[i] is None and ledger is not None),
        })
    return rows


def render_report(rows: Sequence[Mapping[str, Any]]) -> str:
    def cell(value: Any, fmt: str) -> str:
        return "n/a" if value is None else format(value, fmt)

    lines = ["| label | kind | runs | passed (of which config touched) | invalid runs | median tokens | median cost (API-equiv.) | median review min "
             "| runs with usage / review time / session not in the ledger |",
             "|---|---|--:|--:|--:|--:|--:|--:|--:|"]
    for r in rows:
        lines.append(
            f"| {r['label']} | {r['kind']} | {r['runs']} | {r['passed']} ({(r['passed'] / r['runs'] if r['runs'] else 0):.0%}; {r['passed_with_config_touched']}) "
            f"| {r['invalid_runs']} | {cell(r['median_tokens'], ',')} | {'n/a' if r['median_cost'] is None else '$' + format(r['median_cost'], '.2f')} "
            f"| {cell(r['median_review_minutes'], '.1f')} | {r['runs_with_usage']} / {r['runs_with_review_time']} / {r['runs_with_unmatched_sessions']} |")
    return "\n".join(lines)


def review_minutes(text: str) -> float:
    value = float(text)
    if not 0 <= value < float("inf"):  # also refuses nan
        raise argparse.ArgumentTypeError(f"{text!r} is not a number of minutes")
    return value


def set_review_minutes(path: Path, task: str, label: str, rep: int | None, when: str | None, minutes: float) -> None:
    """Write the reviewer's minutes on the one record of `path` that is this task, label and repeat (or time). Only its line is rewritten.

    Appending a second record instead (what `check --record` would do) would count the run twice in `report`."""
    records = load_records(path)
    hits = [i for i, r in enumerate(records) if r.get("task") == task and r.get("label") == label and (rep is None or r.get("rep") == rep)
            and (when is None or r.get("when") == when)]
    if len(hits) != 1:
        found = ", ".join(f"rep {records[i].get('rep')} of {records[i].get('when')}" for i in hits)
        raise SystemExit(f"{len(hits)} records in {path} for task {task!r}, label {label!r}" + (f" ({found}): pick one with --rep or --when" if hits else ""))
    lines = path.read_text(encoding="utf-8").splitlines()
    position = [n for n, line in enumerate(lines) if line.strip()][hits[0]]
    lines[position] = json.dumps(records[hits[0]] | {"review_minutes": minutes})
    scratch = path.with_name(path.name + ".tmp")
    scratch.write_text("\n".join(lines) + "\n", encoding="utf-8")
    scratch.replace(path)


# --- run: an unattended agent on a task -----------------------------------------------------------------

def find_claude(explicit: str | None) -> str:
    found = shutil.which(explicit) if explicit else shutil.which("claude")
    if not found:
        raise SystemExit(f"no executable `claude` at {explicit!r}" if explicit else
                         "no `claude` on PATH: pass --claude PATH (a VS Code install keeps it in "
                         "~/.vscode/extensions/anthropic.claude-code-<version>/resources/native-binary/claude)")
    return str(found)


def agent_command(claude: str, request: str, budget_usd: float, allow: Sequence[str]) -> list[str]:
    """`claude -p` with the request and the rules of a run. `--allowedTools` takes every word after it, so it comes last but one."""
    return [claude, "-p", request, "--output-format", "json", "--max-budget-usd", f"{budget_usd:g}", "--permission-mode", "acceptEdits",
            "--allowedTools", *allow, "--strict-mcp-config"]


def run_agent(command: Sequence[str], workspace: Path, python: str, timeout: int) -> dict[str, Any]:
    """Run the agent in the workspace with no stdin (it would otherwise wait for it) and the checks' interpreter first on PATH.

    The agent gets the caller's whole environment and is not sandboxed: see the module docstring. It runs in its own process group,
    and on a timeout the whole group is killed, so that nothing it started goes on writing in the workspace while it is checked."""
    interpreter = os.path.abspath(shutil.which(python) or python)  # absolute, and not resolved: a venv's python is a symlink to its parent's
    # the seed is pinned as for the checks: gen_engine_parity.py refuses to run without it, and an allow rule may not match `PYTHONHASHSEED=0 python`
    env = {**os.environ, "PATH": str(Path(interpreter).parent) + os.pathsep + os.environ.get("PATH", ""), "PYTHONHASHSEED": "0"}
    started = time.monotonic()
    timed_out = False
    process = subprocess.Popen(list(command), cwd=workspace, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True)
    try:
        out_bytes, err_bytes = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        try:
            out_bytes, err_bytes = process.communicate(timeout=KILL_GRACE)
        except subprocess.TimeoutExpired:  # something outside the group still holds a pipe
            out_bytes, err_bytes = b"", b""
    out, err = out_bytes.decode("utf-8", errors="replace"), err_bytes.decode("utf-8", errors="replace")
    if timed_out:
        err = (err + f"\ntimed out after {timeout}s").strip()
    try:
        reply = json.loads(out)
    except ValueError:
        reply = {}
    return {"stdout": out, "stderr": err, "wall_s": round(time.monotonic() - started), "timed_out": timed_out, "exit_code": process.returncode,
            "reply": reply if isinstance(reply, dict) else {}}


def invalid_reason(outcome: Mapping[str, Any]) -> str | None:
    """Why a run says nothing about the setup under test, or None. An agent that could not start (not logged in, allowance used up, a
    flag refused, no reply at all) is a failed run, not a failed task: it must not lower a pass rate. A timeout, or a limit the agent hit
    itself (turns, budget), is a task the agent did not finish, which does count."""
    reply = outcome["reply"]
    if outcome["timed_out"]:
        return None
    if not reply:
        return f"no JSON reply (exit {outcome['exit_code']})"
    if reply.get("is_error") and reply.get("subtype") not in AGENT_LIMITS:
        return f"claude reported an error ({reply.get('subtype') or 'unknown'}, exit {outcome['exit_code']})"
    return None


def workspace_of(workdir: Path, task: Mapping[str, Any], rep: int) -> Path:
    return workdir / f"{task['id']}-r{rep}"


def run_task(root: Path, task: Mapping[str, Any], python: str, *, claude: str, workdir: Path, rep: int, label: str, setup: str | None, budget_usd: float,
             timeout: int, allow: Sequence[str], out_dir: Path, claude_version: str | None = None) -> dict[str, Any]:
    """One agent run on one task: a fresh workspace, the agent, the hidden tests, and the record (also appended to `out_dir/runs.jsonl`)."""
    workspace = workspace_of(workdir, task, rep)
    if workspace.exists() and any(workspace.iterdir()):
        raise SystemExit(f"{workspace} is not empty: remove it, or pick another --workdir")
    make_workspace(root, workspace, task["base"], setup)
    outcome = run_agent(agent_command(claude, task["request"], budget_usd, allow), workspace, python, timeout)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{task['id']}-r{rep}.claude.json").write_text(outcome["stdout"], encoding="utf-8")
    (out_dir / f"{task['id']}-r{rep}.claude.err").write_text(outcome["stderr"] or "", encoding="utf-8")
    reply = outcome["reply"]
    session = reply.get("session_id")
    result = check_task(root, task, workspace, python)
    result |= {"label": label, "sessions": [session] if session else [], "review_minutes": None, "when": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "rep": rep,
               "invalid": invalid_reason(outcome),
               "agent": {"cost_usd": reply.get("total_cost_usd"), "is_error": reply.get("is_error"), "subtype": reply.get("subtype"),
                         "exit_code": outcome["exit_code"], "wall_s": outcome["wall_s"], "timed_out": outcome["timed_out"],
                         "permission_denials": len(reply.get("permission_denials") or []), "claude_version": claude_version}}
    with (out_dir / "runs.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(result) + "\n")
    return result


# --- command line --------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--task-file", type=Path, default=TASKS_FILE, help="the task list (default: tasks.json beside this script)")
    parser.add_argument("--python", help="interpreter for the checks (default: $EVAL_PYTHON, else this one); it must have the backend's packages")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    p_validate = sub.add_parser("validate")
    p_validate.add_argument("names", nargs="*", metavar="TASK")
    p_validate.add_argument("--json", type=Path, help="also write the results here")
    p_validate.add_argument("--jobs", type=int, default=1, help="tasks replayed at once (each in its own worktree; default 1)")
    p_prepare = sub.add_parser("prepare")
    p_prepare.add_argument("task")
    p_prepare.add_argument("dir", type=Path)
    p_prepare.add_argument("--setup", metavar="REF", help="lay the agent setup (CLAUDE.md, REVIEW.md, AGENTS.md, .claude/) of this ref over the "
                           "worktree, so the setup under test is the one that runs; without it the agent gets the setup of the base commit")
    p_check = sub.add_parser("check")
    p_check.add_argument("task")
    p_check.add_argument("dir", type=Path)
    p_check.add_argument("--label", required=True, help="what is being measured, e.g. the setup's name and date")
    p_check.add_argument("--session", action="append", default=[], help="Claude Code session id of the work (repeatable)")
    p_check.add_argument("--review-minutes", type=review_minutes)
    p_check.add_argument("--record", type=Path, help="append the result to this JSONL file")
    p_run = sub.add_parser("run", help="prepare, run an unattended `claude -p`, check and record, for each task")
    p_run.add_argument("names", nargs="+", metavar="TASK")
    p_run.add_argument("--label", required=True, help="what is being measured: the setup, the model, the date")
    p_run.add_argument("--out", type=Path, required=True, help="where the raw `claude` output and runs.jsonl go")
    p_run.add_argument("--setup", metavar="REF", help="as for `prepare`: the agent setup under test (recommended: the ref being measured)")
    p_run.add_argument("--repeat", type=int, default=1, help="runs per task (default 1)")
    p_run.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR, help=f"where the workspaces go (default {DEFAULT_WORKDIR}); its path must contain {PROJECT_NAME!r}")
    p_run.add_argument("--claude", help="the claude executable (default: `claude` on PATH)")
    p_run.add_argument("--budget-usd", type=float, default=DEFAULT_BUDGET_USD, help=f"`--max-budget-usd` of one run (default {DEFAULT_BUDGET_USD:g})")
    p_run.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help=f"seconds for one agent run (default {DEFAULT_TIMEOUT})")
    p_run.add_argument("--allow", action="append", metavar="TOOL", help="an allowed tool, as `claude --allowedTools` takes it; repeat it to replace the default allowlist")
    p_run.add_argument("--yes", action="store_true", help="go: the runs use the logged-in account's usage allowance")
    p_review = sub.add_parser("review", help="record the minutes a review took, on a record that `run` or `check` wrote")
    p_review.add_argument("records", type=Path)
    p_review.add_argument("task")
    p_review.add_argument("minutes", type=review_minutes)
    p_review.add_argument("--label", required=True)
    p_review.add_argument("--rep", type=int, help="which repeat, when `run --repeat` made several")
    p_review.add_argument("--when", help="which record, by its `when`: records of `check` have no repeat number")
    p_report = sub.add_parser("report")
    p_report.add_argument("records", type=Path)
    p_report.add_argument("--ledger", type=Path, help="the A1 ledger, to add tokens and cost")
    args = parser.parse_args(argv)

    if args.command == "review":
        set_review_minutes(args.records, args.task, args.label, args.rep, args.when, args.minutes)
        return 0
    if args.command == "report":
        ledger = None
        if args.ledger:
            import usage_baseline as ub  # noqa: PLC0415

            ledger = ub.load_ledger(args.ledger)
        print(render_report(summarise_records(load_records(args.records), ledger)))
        return 0

    tasks = load_tasks(args.task_file)
    root = repo_root()
    python = python_for(args)
    if args.command == "list":
        width = max(len(str(t["id"])) for t in tasks)
        for t in tasks:
            print(f"{t['id']:{width}} {t['kind']:8} #{t['pr']:<5} {len(t['tests'])} test file(s)  {str(t['request']).splitlines()[0][:70]}")
        return 0
    if args.command == "validate":
        results = []

        def replay(task: Mapping[str, Any]) -> dict[str, Any]:
            result = validate_task(root, task, python)
            legs = " ".join(
                f"{i}:{'ok' if result['legs'][leg]['ok'] else 'FAIL'}" + (f" ({result['legs'][leg]['how']})" if "how" in result["legs"][leg] else "")
                for i, leg in enumerate(LEGS) if leg in result["legs"])
            print(f"{'ok  ' if result['ok'] else 'FAIL'} {task['id']:40} {legs}", flush=True)
            return result

        chosen = pick(tasks, args.names)
        if any(task["check"].get("vitest") for task in chosen):
            node_modules()  # before the first replay, not from inside a thread half-way through
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            results = list(pool.map(replay, chosen))
        if args.json:
            args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        return 0 if all(r["ok"] for r in results) else 1
    if args.command == "run":
        if args.repeat < 1:
            parser.error("--repeat must be at least 1")
        chosen = pick(tasks, args.names)
        total = len(chosen) * args.repeat
        print(f"{total} agent run(s), each capped at ${args.budget_usd:g} of reported (API list price) cost, ${total * args.budget_usd:g} at most in all; "
              f"they count against the logged-in Claude account's usage allowance.")
        if not args.yes:
            print("not started: add --yes to go", file=sys.stderr)
            return 2
        claude = find_claude(args.claude)
        if any(task["check"].get("vitest") for task in chosen):
            node_modules()  # a check that cannot run would waste the agent run
        taken = [workspace_of(args.workdir, task, n) for n in range(1, args.repeat + 1) for task in chosen]
        occupied = [str(path) for path in taken if path.exists() and any(path.iterdir())]
        if occupied:  # before the first agent starts, so that nothing is spent on a batch that would stop half way
            raise SystemExit("these workspaces are not empty: remove them, or pick another --workdir:\n  " + "\n  ".join(occupied))
        try:
            version = subprocess.run([claude, "--version"], capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL, timeout=60).stdout.strip() or None
        except (OSError, subprocess.SubprocessError) as error:
            raise SystemExit(f"cannot run {claude}: {error}") from error
        if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            print("warning: ANTHROPIC_API_KEY or ANTHROPIC_AUTH_TOKEN is set, so these runs may be billed to that key, not to the logged-in account's allowance", file=sys.stderr)
        if PROJECT_NAME not in str(args.workdir.resolve()):
            print(f"note: {args.workdir} has no {PROJECT_NAME!r} in its path, so A1's usage collector will not read these runs' transcripts", file=sys.stderr)
        allow = tuple(args.allow) if args.allow else ALLOWLIST
        invalid_runs = 0
        for rep_number in range(1, args.repeat + 1):
            for task in chosen:
                result = run_task(root, task, python, claude=claude, workdir=args.workdir, rep=rep_number, label=args.label, setup=args.setup,
                                  budget_usd=args.budget_usd, timeout=args.timeout, allow=allow, out_dir=args.out, claude_version=version)
                agent = result["agent"]
                invalid_runs += bool(result["invalid"])
                verdict = f"INVALID ({result['invalid']})" if result["invalid"] else "PASS" if result["passed"] else "FAIL"
                print(f"{verdict} {task['id']} r{rep_number} {agent['wall_s']}s ${agent['cost_usd'] or 0:.2f} "
                      f"files={result['change']['files']} denials={agent['permission_denials']}" + (" TIMED-OUT" if agent["timed_out"] else ""), flush=True)
        if invalid_runs:
            print(f"{invalid_runs} run(s) did not run an agent (see INVALID above): they are left out of `report`'s pass rate; fix the cause and run them again", file=sys.stderr)
        return 1 if invalid_runs else 0
    task = pick(tasks, [args.task])[0]
    if args.command == "prepare":
        if args.dir.exists() and any(args.dir.iterdir()):
            raise SystemExit(f"{args.dir} is not empty")
        make_workspace(root, args.dir, task["base"], args.setup)
        if PROJECT_NAME not in str(args.dir.resolve()):
            print(f"note: the usage collector (A1) reads only transcript directories that have {PROJECT_NAME!r} in their name; "
                  f"{args.dir} has not, so this run's tokens would not reach the ledger", file=sys.stderr)
        print(task["request"])
        return 0
    result = check_task(root, task, args.dir, python)
    result |= {"label": args.label, "sessions": args.session, "review_minutes": args.review_minutes,
               "when": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    print(json.dumps(result, indent=2))
    if args.record:
        with args.record.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(result) + "\n")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
