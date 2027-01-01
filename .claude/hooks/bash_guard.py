#!/usr/bin/env python3
"""PreToolUse hook on Bash (CI hardening plan, phase 4).

Denies, for an agent session:
  - force pushes, `--no-verify`, `git reset --hard`, and pushes straight to
    polity / develop / main (every change goes through a PR);
  - merging a PR or approving its high-risk hold: `gh pr merge`, posting
    `/reviewed`, adding a `reviewed` label, setting a `human-review` status.
    That approval is the owner's alone (.mergify.yml, human-review.yml).
  - starting a model server: by any agent but `gpu-runner`, or by anyone while
    the card already runs a compute process (one GPU, one run at a time);
Asks the owner before:
  - regenerating a test oracle or ratchet baseline (gen_*.py, snapshot
    updates, `--update` on a ratchet script): a regeneration after a code change
    makes its drift check pass by design;
  - shell writes to a guardrail file (redirects, tee, sed -i, mv, cp, rm, ...).
Runs scripts/fast-gate.sh of the pushed checkout before any other `git push` and
denies the push on findings, quoting the output.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guardlib import (  # noqa: E402
    ROOT, checkout_of, context, decide, is_guardrail, read_payload, rel_path, shell_segments,
)

PROTECTED_BRANCHES = {"polity", "develop", "main"}
FAST_GATE_TIMEOUT_S = 540
APPROVAL = "approving or merging a PR is the repository owner's alone (CLAUDE.md, .mergify.yml)"


_GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}


def git_argv(argv: list[str]) -> tuple[list[str], str | None] | None:
    """For a git command, (["git", <subcommand>, ...], -C dir or None) with the
    global options before the subcommand removed; None for anything else."""
    if not argv or Path(argv[0]).name != "git":
        return None
    i, cwd = 1, None
    while i < len(argv) and argv[i].startswith("-"):
        opt = argv[i]
        if opt in _GIT_OPTS_WITH_VALUE:
            if opt == "-C" and i + 1 < len(argv):
                cwd = argv[i + 1]
            i += 2
        else:
            i += 1  # --no-pager, -P, --bare, --git-dir=x, ...
    return ["git", *argv[i:]], cwd


def current_branch(cwd: str | None) -> str:
    override = os.environ.get("GUARD_CURRENT_BRANCH")
    if override is not None:
        return override
    try:
        return subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT / (cwd or "."),
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def push_problem(argv: list[str], cwd: str | None = None) -> str | None:
    args = argv[2:]
    if any(a in {"-f", "--force", "--force-with-lease", "--force-if-includes", "--mirror", "--delete", "-d"}
           or a.startswith("--force") for a in args):
        return "force/mirror/delete pushes are not allowed from an agent session"
    if "--no-verify" in args:
        return "--no-verify skips the checks this repo relies on"
    positional = [a for a in args if not a.startswith("-")]
    implicit = len(positional) <= 1 or any(r.split(":")[-1].lstrip("+") in {"HEAD", "@"} for r in positional[1:])
    if implicit:
        # `git push`, `git push origin`, `git push origin HEAD`: the destination
        # is the current branch (push.default=simple/current).
        branch = current_branch(cwd)
        if branch in PROTECTED_BRANCHES:
            return f"this pushes the current branch, {branch}: open a PR from a feat/fix/ci/chore branch (CLAUDE.md)"
    for refspec in positional[1:]:  # positional[0] is the remote
        dst = refspec.split(":")[-1].lstrip("+")
        dst = dst.removeprefix("refs/heads/")
        if refspec.startswith("+"):
            return "force pushes (+refspec) are not allowed from an agent session"
        if dst in PROTECTED_BRANCHES:
            return f"never push directly to {dst}: open a PR from a feat/fix/ci/chore branch (CLAUDE.md)"
    return None


# What can start a model server. A guardrail, not a sandbox: a new launcher script hides what it starts.
_LAUNCH_WRAPPERS = {"systemd-run", "setsid", "timeout", "nice", "ionice", "stdbuf", "uv", "xargs"}
_SHELLS = {"bash", "sh", "zsh"}
_LAUNCH_SCRIPTS = {"vllm_bump_protocol.sh", "schema_order_live_ab.sh"}  # this repo's own
_LAUNCHERS = {"llama-server", "vllm", "ollama", "docker", "docker-compose", "podman", "python", "python3",
              *_SHELLS, *_LAUNCH_SCRIPTS}
_LLM_CONTAINER = re.compile(r"docker-compose\.llm|llama\.cpp|llama-?server|llamacpp|ollama|vllm")


def starts_model_server(argv: list[str], compose_file: str = "") -> bool:
    prog, rest = Path(argv[0]).name, argv[1:]
    if prog in _LAUNCH_WRAPPERS:
        at = next((i for i in range(1, len(argv)) if Path(argv[i]).name in _LAUNCHERS), None)
        return at is not None and starts_model_server(argv[at:])
    if prog in _LAUNCH_SCRIPTS:
        return True
    if prog in _SHELLS:
        if rest and Path(rest[0]).name in _LAUNCH_SCRIPTS:
            return True
        inner = next((rest[i + 1] for i, tok in enumerate(rest[:-1]) if re.fullmatch(r"-\w*c", tok)), "")
        return any(starts_model_server(a) for a in shell_segments(inner))
    if prog == "llama-server":
        return not {"-h", "--help", "--version", "--list-devices"} & set(rest)
    if prog == "vllm":
        return rest[:1] == ["serve"]
    if prog == "ollama":
        return rest[:1] in (["serve"], ["run"])
    if prog.startswith("python"):
        return any(a == "-m" and b.startswith("vllm.entrypoints") for a, b in zip(rest, rest[1:]))
    if prog in {"docker", "docker-compose", "podman"}:
        return bool({"up", "run", "start", "restart", "create"} & set(rest)) and bool(_LLM_CONTAINER.search(" ".join([*rest, compose_file])))
    return False


def gpu_busy() -> bool:
    override = os.environ.get("GUARD_GPU_BUSY")  # tests
    if override is not None:
        return override == "1"
    try:
        res = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False  # no NVIDIA card here
    return res.returncode == 0 and bool(res.stdout.strip())


def gpu_problem(agent: str) -> str | None:
    if agent and agent != "gpu-runner":
        return f"only the gpu-runner agent starts a model server, not {agent}: report what you need to the project manager"
    if gpu_busy():
        return ("the GPU already runs a compute process (one card, one run at a time). See `nvidia-smi`; "
                "stop only a server you started, in its own command, before starting another")
    return None


def after_cd(here: Path | None, args: list[str]) -> Path | None:
    """The directory after `cd args`, or None when the guard can't tell (`cd -`, `cd "$X"`)."""
    args = [a for a in args if a not in {"-P", "-L", "--"}]
    target = os.path.expanduser(args[0] if args else "~")
    if target == "-" or "$" in target or "`" in target:
        return None
    if os.path.isabs(target):
        return Path(target)
    return here / target if here else None


def classify(argv: list[str]) -> tuple[str, str] | None:
    """(decision, reason) for one simple command, or None."""
    joined = " ".join(argv)
    prog = Path(argv[0]).name
    git = git_argv(argv)
    if git and len(git[0]) > 1:
        gargv, cwd = git
        if gargv[1] == "push":
            problem = push_problem(gargv, cwd)
            return ("deny", problem) if problem else ("push", "")
        if gargv[1] == "reset" and "--hard" in gargv:
            return "deny", "git reset --hard discards work irrecoverably; an agent session never runs it (the owner can)"
        if gargv[1] in {"commit", "merge", "rebase", "cherry-pick"} and "--no-verify" in gargv:
            return "deny", "--no-verify skips the checks this repo relies on"
    if prog == "gh":
        if argv[1:3] == ["pr", "merge"]:
            return "deny", f"`gh pr merge`: {APPROVAL}. Mergify merges once checks and the review hold pass."
        if argv[1:2] in (["pr"], ["issue"]) and re.search(r"--add-label(?:=|\s)\S*\breviewed\b", joined):
            return "deny", f"adding the `reviewed` label: {APPROVAL}"
        if re.search(r"(^|\s)/reviewed\b", joined):
            return "deny", f"posting `/reviewed`: {APPROVAL}"
        if argv[1:2] == ["api"] and re.search(r"/statuses/|human-review|/merges?\b|labels.*reviewed|reviewed.*labels", joined):
            return "deny", f"setting statuses, review labels or merging through the API: {APPROVAL}"
        # What the command line doesn't show: bodies, fields and queries read from
        # files. Only where it matters: the approval is a comment starting with
        # `/reviewed`, and GraphQL can merge; a PR description may quote the command.
        graphql = argv[1:3] == ["api", "graphql"]
        posts = argv[2:3] == ["comment"] or (
            argv[1:2] == ["api"] and bool(re.search(r"/(?:comments|reviews)\b", joined)))
        if graphql or posts:
            contents = _gh_file_contents(argv)
            if any(c is None for c in contents):
                return "deny", ("this command reads a comment body or query from stdin or a file the guard "
                                f"can't read, so it can't rule out a merge or `/reviewed`: {APPROVAL}")
            texts = [c for c in contents if c is not None]
            if graphql and any(_GRAPHQL_APPROVAL.search(t) for t in [joined, *texts]):
                return "deny", f"merging, labelling or approving through the GraphQL API: {APPROVAL}"
            if any(re.search(r"(?:^|[\s\"'])/reviewed\b", t) for t in texts):
                return "deny", f"posting `/reviewed` from a file: {APPROVAL}"
    if prog in _HTTP_CLIENTS and _RAW_GITHUB_APPROVAL.search(joined):
        return "deny", f"merging, labelling, setting statuses or calling GraphQL on GitHub outside gh: {APPROVAL}"
    if re.search(r"(^|/)gen_(engine_parity|polity_golden|openapi)\.py\b", joined) or re.search(
            r"--snapshot-update\b|--update-snapshots\b|(^|\s)-u(\s|$).*(vitest|playwright)|(vitest|playwright).*\s-u(\s|$)", joined):
        return "ask", ("this regenerates a test oracle. After a behaviour change that makes the oracle's own check pass "
                       "by design; confirm the new output is the intended behaviour, not a bug being signed off.")
    if re.search(r"check_(quality_ratchet|mutation_score)\.sh\b.*--update|type-coverage.*--update", joined):
        return "ask", "this re-records a ratchet baseline. Only legitimate after a real improvement (voter-ci skill)."
    return None


# GraphQL mutations that merge, label or approve; `gh api graphql` bypasses the REST
# path checks above. Labels go by node ID there, so any label mutation is refused.
_GRAPHQL_APPROVAL = re.compile(
    r"mergePullRequest|PullRequestAutoMerge|enqueuePullRequest|mergeBranch|createCommitStatus"
    r"|addLabelsToLabelable|updateLabelable|(?:add|submit)PullRequestReview\b[\s\S]*\bAPPROVE\b")
# The same endpoints reached without gh: merges, statuses, labels, GraphQL.
_HTTP_CLIENTS = {"curl", "wget", "http", "https", "httpie", "xh", "xhs"}
_RAW_GITHUB_APPROVAL = re.compile(r"api\.github\.com/(?:\S*/(?:merges?|statuses|labels)\b|graphql\b)")
# gh subcommands where `-F` is the short form of --body-file, not gh api's --field.
_BODY_FILE_SUBCOMMANDS = {"comment", "create", "edit", "review"}

# The command's own working directory (the hook payload's `cwd`); relative paths
# resolve against it, not against the repo root.
CWD = ROOT


def _gh_file_contents(argv: list[str]) -> list[str | None]:
    """Contents of every file a gh command reads its body, fields or query from:
    --body-file / -F (pr|issue comment, create, edit), gh api's `-F k=@f`,
    `--field=k=@f`, `-Fk=@f` and `--input f`. None for one the guard can't read,
    stdin included."""
    sub = argv[2] if len(argv) > 2 else ""
    is_api = argv[1:2] == ["api"]
    paths: list[str] = []
    for k, tok in enumerate(argv):
        nxt = argv[k + 1] if k + 1 < len(argv) else ""
        if tok in {"--body-file", "--input"}:
            paths.append(nxt)
        elif tok.startswith(("--body-file=", "--input=")):
            paths.append(tok.split("=", 1)[1])
        elif tok in {"-F", "--field"}:
            if "=@" in nxt:
                paths.append(nxt.split("=@", 1)[1])
            elif not is_api and sub in _BODY_FILE_SUBCOMMANDS:
                paths.append(nxt)
        elif re.match(r"^(?:-F|--field=)[^=]*=@", tok):
            paths.append(tok.split("=@", 1)[1])
    out: list[str | None] = []
    for path in paths:
        if path == "-":
            out.append(None)  # stdin: unreadable here (callers only ask where it matters)
            continue
        try:
            target = Path(path) if os.path.isabs(path) else Path(CWD, path)
            out.append(target.read_text(errors="ignore"))
        except OSError:
            out.append(None)
    return out


_ALL_ARGS_WRITE = {"tee", "mv", "rm", "truncate", "ln", "chmod", "install", "dd", "unlink", "shred"}


def write_targets(argv: list[str]) -> list[str]:
    """Paths one simple command writes, deletes or moves (best effort)."""
    targets = []
    for k, tok in enumerate(argv):
        # Redirections: `> f`, `>> f`, `>f`, `1>f` (stderr-only `2>` is not a write we care about).
        m = re.match(r"^(?:1|&)?>>?(.*)$", tok)
        if m:
            if m.group(1):
                targets.append(m.group(1))
            elif k + 1 < len(argv):
                targets.append(argv[k + 1])
    prog = Path(argv[0]).name
    args = [a for a in argv[1:] if not a.startswith("-")]
    if prog in _ALL_ARGS_WRITE:
        targets += args
    elif prog == "cp" and args:
        targets.append(args[-1])
    elif prog in {"sed", "perl"} and any(a.startswith("-i") or a.startswith("-pi") for a in argv[1:]):
        targets += args[1:] if prog == "sed" else args
    elif (git := git_argv(argv)) and len(git[0]) > 1 and git[0][1] in {"checkout", "restore", "rm", "mv"}:
        targets += [a for a in git[0][2:] if not a.startswith("-")]
    return targets


def guardrail_write(segments: list[list[str]]) -> str | None:
    for argv in segments:
        for target in write_targets(argv):
            rel = rel_path(target)
            if rel and is_guardrail(rel):
                return rel
    return None


def fast_gate_path(checkout: Path) -> Path:
    # Tests point this at a stub. The hook runs in Claude Code's own process
    # environment, which a Bash tool command cannot change.
    return Path(os.environ.get("GUARD_FAST_GATE") or checkout / "scripts" / "fast-gate.sh")


def run_fast_gate(checkout: Path) -> tuple[int, str]:
    try:
        res = subprocess.run(["bash", str(fast_gate_path(checkout))], cwd=checkout,
                             capture_output=True, text=True, timeout=FAST_GATE_TIMEOUT_S)
        return res.returncode, (res.stdout + res.stderr)
    except subprocess.TimeoutExpired:
        return 0, f"SKIPPED: fast-gate timed out after {FAST_GATE_TIMEOUT_S}s; CI will run the full checks."
    except OSError as e:
        return 0, f"SKIPPED: fast-gate could not run ({e}); CI will run the full checks."


def main() -> None:
    payload = read_payload()
    global CWD
    CWD = Path(str(payload.get("cwd") or ROOT))
    command = str((payload.get("tool_input") or {}).get("command") or "")
    if not command:
        return
    # Whole-command check: a `/reviewed` body can reach gh through a heredoc,
    # a file, or `$'...'` quoting that the per-command split doesn't see.
    segments = shell_segments(command)
    if re.search(r"/reviewed\b", command) and any(
            Path(a[0]).name in {"gh", *_HTTP_CLIENTS} for a in segments):
        decide("deny", f"posting `/reviewed`: {APPROVAL}")
        return
    pushed: list[Path] = []  # checkouts a `git push` in this command leaves from
    here: Path | None = CWD  # follows the command's own `cd`s
    starts = 0
    compose_file = " ".join(re.findall(r"\bCOMPOSE_FILE=(\S+)", command))
    asks = []
    for argv in segments:
        if argv[0] in {"cd", "pushd"}:
            here = after_cd(here, argv[1:])
        if starts_model_server(argv, compose_file):
            starts += 1
            problem = gpu_problem(str(payload.get("agent_type") or ""))
            if starts > 1:
                problem = problem or "one model server at a time: this command starts two"
            if problem:
                decide("deny", problem)
                return
        git = git_argv(argv)
        if git and git[0][1:2] == ["push"]:
            # Resolve the directory first: `current_branch` reads it for an implicit push.
            where = after_cd(here, [git[1] or "."])
            if where is None or not where.is_dir():
                decide("deny", "the guard can't tell which directory this push leaves from, so it can't check the "
                               "branch or run the gate: use `git -C <path> push origin <branch>` with a literal path")
                return
            argv = ["git", "-C", str(where), *git[0][1:]]
            if tree := checkout_of(where):
                pushed.append(tree)
        verdict = classify(argv)
        if not verdict:
            continue
        decision, reason = verdict
        if decision == "deny":
            decide("deny", reason)
            return
        if decision == "ask":
            asks.append(reason)
    target = guardrail_write(segments)
    if target:
        asks.append(f"this shell command writes to `{target}`, part of the CI/guardrail safety net.")
    if asks:
        decide("ask", " ".join(asks))
        return
    skipped = []
    for checkout in dict.fromkeys(pushed):
        if not fast_gate_path(checkout).exists():
            continue
        code, out = run_fast_gate(checkout)
        lines = out.strip().splitlines()
        cut = [f"({len(lines) - 60} earlier lines not shown)"] if len(lines) > 60 else []
        tail = "\n".join(cut + lines[-60:])
        if code != 0:
            decide("deny", "scripts/fast-gate.sh found problems in this branch's changes; fix them, then push again.\n" + tail)
            return
        if "SKIPPED" in out:
            skipped.append(tail)
    if skipped:
        context("fast-gate did not check everything (SKIPPED); CI is the only check for the rest:\n"
                + "\n".join(skipped))


if __name__ == "__main__":
    main()
