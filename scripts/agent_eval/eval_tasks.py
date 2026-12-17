"""A2 of docs/plan/PLAN_AI_TOOLING_2026-12.md: a small home eval, so a change to the agent setup is judged by
numbers and not by impressions.

A task is a merged PR turned into an exercise: the repository as it was before the PR (`base`), the request that
asked for it, and a check the PR's own tests provide. The check is hidden from the agent: the tests the PR added or
changed (`tests`) are copied in from the merge commit only when the work is checked. Stdlib only, no network, no model call:

    python3 scripts/agent_eval/eval_tasks.py list
    python3 scripts/agent_eval/eval_tasks.py validate [TASK ...]        # is every task replayable? (CPU only)
    python3 scripts/agent_eval/eval_tasks.py prepare TASK DIR --setup origin/polity   # a worktree at the base commit, with the
                                                                                      # agent setup of that ref; the request on stdout
    python3 scripts/agent_eval/eval_tasks.py check TASK DIR --label L [--session ID] [--review-minutes N] [--record FILE]
    python3 scripts/agent_eval/eval_tasks.py report FILE [--ledger LEDGER]

`validate` is the guarantee that a task measures the agent and not the setup. Each task must satisfy three legs:
  0. the tests as they were at the base commit pass at the base commit (the environment works for this era);
  1. the tests of the merge commit **fail** at the base commit (the task is not already solved);
  2. the tests of the merge commit **pass** at the merge commit (the task can be solved, and the check is not flaky once).
A task failing a leg is reported, not repaired: fix the task or drop it.

`check` copies the merge commit's tests over the agent's work and runs them. A pass means "the check the PR shipped
with is green", which is narrower than "the work is right": a reviewer's minutes (`--review-minutes`) are recorded beside it
because the plan counts them as part of the cost. `report` gives the pass rate per label and kind, with tokens and
API-equivalent cost when it is given the A1 ledger and the run recorded the Claude Code session that did the work.

Limits, by construction. The checks are Python tests of the backend and of `scripts/`; the frontend's tests need
node_modules per commit and are left out. The request is the PR's own wording (`request_source` says which part), and a
test that needs a new name the request does not give would be unfair: every task was read for that, and `validate`
cannot see it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TASKS_FILE = HERE / "tasks.json"
KINDS = ("bug", "rule", "feature", "ci", "doc")
SETUP_PATHS = ("CLAUDE.md", "REVIEW.md", "AGENTS.md", ".claude")  # what makes up "the agent setup" of a checkout
SETUP_FILE = "eval-setup.json"  # in the worktree's git directory: which setup was laid over it, and the commit that did
LEGS = ("base_tests_pass_at_base", "merge_tests_fail_at_base", "merge_tests_pass_at_merge")


def repo_root(start: Path = HERE) -> Path:
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start, capture_output=True, text=True, check=True)
    return Path(out.stdout.strip())


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=check)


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
        for key in ("id", "kind", "pr", "base", "solution", "request", "request_source", "tests", "check"):
            if not task.get(key):
                problems.append(f"{name}: no {key}")
        if name in seen:
            problems.append(f"{name}: duplicate id")
        seen.add(name)
        if task.get("kind") not in KINDS:
            problems.append(f"{name}: kind {task.get('kind')!r} not in {KINDS}")
        for test in task.get("tests") or []:
            if not str(test).startswith(str(task.get("check", {}).get("cwd", "")).rstrip(".")):
                problems.append(f"{name}: test {test} is outside the check's directory")
    return problems


def python_for(args: argparse.Namespace | None = None) -> str:
    return str((args and getattr(args, "python", None)) or os.environ.get("EVAL_PYTHON") or sys.executable)


def check_command(task: Mapping[str, Any], python: str) -> tuple[list[str], str]:
    """The command and the directory (relative to the worktree) that run a task's check."""
    check = task["check"]
    cwd = str(check["cwd"])
    prefix = "" if cwd == "." else cwd + "/"
    selectors = check.get("selectors") or [str(test)[len(prefix):] for test in task["tests"] if str(test).endswith(".py")]
    return [python, "-m", "pytest", *selectors, "-q", "-o", "addopts=", "-p", "no:cacheprovider", "-x"], cwd


def run_check(task: Mapping[str, Any], worktree: Path, python: str, timeout: int = 900) -> dict[str, Any]:
    command, cwd = check_command(task, python)
    started = time.monotonic()
    try:
        done = subprocess.run(command, cwd=worktree / cwd, capture_output=True, text=True, timeout=timeout, env={**os.environ, "PYTHONHASHSEED": "0"})
        code, tail = done.returncode, (done.stdout + done.stderr).strip().splitlines()[-3:]
    except subprocess.TimeoutExpired:
        code, tail = 124, [f"timed out after {timeout}s"]
    return {"rc": code, "seconds": round(time.monotonic() - started, 1), "tail": tail}


def put_tests(root: Path, worktree: Path, task: Mapping[str, Any], commit: str) -> list[str]:
    """Write the tests as they are at `commit` into the worktree. A test the commit does not have is left as it is."""
    written: list[str] = []
    for test in task["tests"]:
        shown = git(root, "show", f"{commit}:{test}", check=False)
        if shown.returncode == 0:
            target = worktree / test
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(shown.stdout, encoding="utf-8")
            written.append(str(test))
    return written


def add_worktree(root: Path, path: Path, commit: str) -> None:
    git(root, "worktree", "add", "--detach", "--force", str(path), commit)


def lay_setup_over(root: Path, worktree: Path, ref: str) -> str:
    """Replace the worktree's agent setup (`SETUP_PATHS`) by the one at `ref`, as a commit; returns that commit.

    A worktree at the base commit carries the setup of its day, so a change made to the setup since (a new CLAUDE.md, a
    hook, a skill) would never be measured. The overlay is a commit so that it is not counted as the agent's work, and
    it is remembered in the worktree's git directory so that `check` measures the agent's change from it."""
    present = [p for p in SETUP_PATHS if git(root, "cat-file", "-e", f"{ref}:{p}", check=False).returncode == 0]
    git(worktree, "rm", "-rq", "--ignore-unmatch", "--", *SETUP_PATHS)
    if present:
        git(worktree, "checkout", ref, "--", *present)
    git(worktree, "-c", "user.name=eval", "-c", "user.email=eval@example.invalid", "commit", "-q", "--allow-empty", "-m", f"eval: agent setup from {ref}")
    commit = git(worktree, "rev-parse", "HEAD").stdout.strip()
    gitdir = Path(git(worktree, "rev-parse", "--absolute-git-dir").stdout.strip())
    (gitdir / SETUP_FILE).write_text(json.dumps({"ref": ref, "commit": commit}), encoding="utf-8")
    return commit


def setup_of(worktree: Path) -> dict[str, str] | None:
    gitdir = Path(git(worktree, "rev-parse", "--absolute-git-dir").stdout.strip())
    try:
        loaded: dict[str, str] = json.loads((gitdir / SETUP_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return loaded


def drop_worktree(root: Path, path: Path) -> None:
    git(root, "worktree", "remove", "--force", str(path), check=False)
    shutil.rmtree(path, ignore_errors=True)


def validate_task(root: Path, task: Mapping[str, Any], python: str) -> dict[str, Any]:
    """The three legs of a task, run in a throwaway worktree; each leg is `ok` when it came out as the leg requires."""
    result: dict[str, Any] = {"id": task["id"], "legs": {}}
    work = Path(tempfile.mkdtemp(prefix="eval-validate-"))
    try:
        add_worktree(root, work, task["base"])
        had_at_base = [t for t in task["tests"] if git(root, "cat-file", "-e", f"{task['base']}:{t}", check=False).returncode == 0]
        if had_at_base and all(str(t).endswith(".py") for t in had_at_base):
            leg = run_check({**task, "tests": had_at_base, "check": {**task["check"], "selectors": None}}, work, python)
            leg["ok"] = leg["rc"] == 0
        else:
            leg = {"ok": True, "skipped": "no test existed at the base commit"}
        result["legs"][LEGS[0]] = leg
        put_tests(root, work, task, task["solution"])
        leg = run_check(task, work, python)
        leg["ok"] = leg["rc"] != 0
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

def agent_change(worktree: Path, base: str, hidden: Sequence[str] = ()) -> dict[str, int]:
    """How much the agent changed: files and lines against the base commit, without the task's hidden test files (which
    `check` copies in, and which a second `check` of the same directory would otherwise count as the agent's work)."""
    git(worktree, "add", "-A", "--intent-to-add")
    stat = git(worktree, "diff", "--numstat", base, "--", ".", *(f":(exclude){path}" for path in hidden)).stdout.splitlines()
    added = deleted = 0
    for line in stat:
        a, d, _ = line.split("\t", 2)
        added += int(a) if a.isdigit() else 0
        deleted += int(d) if d.isdigit() else 0
    return {"files": len(stat), "added": added, "deleted": deleted}


def check_task(root: Path, task: Mapping[str, Any], worktree: Path, python: str) -> dict[str, Any]:
    setup = setup_of(worktree)
    change = agent_change(worktree, setup["commit"] if setup else task["base"], task["tests"])
    put_tests(root, worktree, task, task["solution"])
    outcome = run_check(task, worktree, python)
    return {"task": task["id"], "kind": task["kind"], "passed": outcome["rc"] == 0, "rc": outcome["rc"],
            "check_seconds": outcome["seconds"], "tail": outcome["tail"], "change": change, "setup": setup["ref"] if setup else None}


def load_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{number}: not JSON ({error.msg})") from error
    return records


def session_usage(ledger: Mapping[str, Mapping[str, Any]], sessions: Sequence[str]) -> dict[str, Any]:
    """Tokens and API-equivalent cost of the requests of the given Claude Code sessions (subagents included)."""
    import usage_baseline as ub  # noqa: PLC0415 - a sibling script, only needed when a ledger is given

    pricing = ub.load_pricing()
    wanted = set(sessions)
    tokens, cost, unpriced = 0, 0.0, 0
    for record in ledger.values():
        if str(record["session"]) in wanted:
            tokens += sum(int(record[c]) for c in ub.COUNTERS)
            priced = ub.request_cost(record, pricing)
            if priced is None:
                unpriced += 1
            else:
                cost += priced
    return {"tokens": tokens, "cost": cost, "unpriced_requests": unpriced}


def summarise_records(records: Sequence[Mapping[str, Any]], ledger: Mapping[str, Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """One row per (label, kind) and one per label: runs, pass rate, and the medians the plan asks for."""
    groups: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        groups[(str(record["label"]), str(record["kind"]))].append(record)
        groups[(str(record["label"]), "all")].append(record)
    rows: list[dict[str, Any]] = []
    for (label, kind), runs in sorted(groups.items()):
        usage = [session_usage(ledger, r["sessions"]) for r in runs if ledger is not None and r.get("sessions")]
        minutes = [float(r["review_minutes"]) for r in runs if r.get("review_minutes") is not None]
        rows.append({
            "label": label, "kind": kind, "runs": len(runs), "passed": sum(bool(r["passed"]) for r in runs),
            "median_tokens": int(statistics.median(u["tokens"] for u in usage)) if usage else None,
            "median_cost": statistics.median(u["cost"] for u in usage) if usage else None,
            "median_review_minutes": statistics.median(minutes) if minutes else None,
            "runs_with_usage": len(usage), "runs_with_review_time": len(minutes),
        })
    return rows


def render_report(rows: Sequence[Mapping[str, Any]]) -> str:
    def cell(value: Any, fmt: str) -> str:
        return "n/a" if value is None else format(value, fmt)

    lines = ["| label | kind | runs | passed | median tokens | median cost (API-equiv.) | median review min | runs with usage / review time |",
             "|---|---|--:|--:|--:|--:|--:|--:|"]
    for r in rows:
        lines.append(
            f"| {r['label']} | {r['kind']} | {r['runs']} | {r['passed']} ({r['passed'] / r['runs']:.0%}) | {cell(r['median_tokens'], ',')} "
            f"| {'n/a' if r['median_cost'] is None else '$' + format(r['median_cost'], '.2f')} | {cell(r['median_review_minutes'], '.1f')} "
            f"| {r['runs_with_usage']} / {r['runs_with_review_time']} |")
    return "\n".join(lines)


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
    p_check.add_argument("--review-minutes", type=float)
    p_check.add_argument("--record", type=Path, help="append the result to this JSONL file")
    p_report = sub.add_parser("report")
    p_report.add_argument("records", type=Path)
    p_report.add_argument("--ledger", type=Path, help="the A1 ledger, to add tokens and cost")
    args = parser.parse_args(argv)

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
        for task in pick(tasks, args.names):
            result = validate_task(root, task, python)
            results.append(result)
            legs = " ".join(f"{i}:{'ok' if result['legs'][leg]['ok'] else 'FAIL'}" for i, leg in enumerate(LEGS) if leg in result["legs"])
            print(f"{'ok  ' if result['ok'] else 'FAIL'} {task['id']:40} {legs}", flush=True)
        if args.json:
            args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        return 0 if all(r["ok"] for r in results) else 1
    task = pick(tasks, [args.task])[0]
    if args.command == "prepare":
        if args.dir.exists() and any(args.dir.iterdir()):
            raise SystemExit(f"{args.dir} is not empty")
        add_worktree(root, args.dir, task["base"])
        if args.setup:
            lay_setup_over(root, args.dir, args.setup)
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
