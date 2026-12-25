"""A1 of docs/plan/PLAN_AI_TOOLING_2026-12.md: tokens and API-equivalent cost per branch and PR, read from
Claude Code's own local transcripts, so the effect of any later change to the agent setup can be compared
against a baseline.

Three commands, all stdlib only (no network, no third-party code):

    python3 scripts/agent_eval/usage_baseline.py collect           # transcripts -> ledger (idempotent)
    gh pr list --state all --limit 500 --json number,headRefName,state,mergedAt > prs.json
    python3 scripts/agent_eval/usage_baseline.py report --prs prs.json

    python3 scripts/agent_eval/usage_baseline.py stamp             # which model, effort and Claude Code wrote this session

`stamp` is A3's one-line provenance for an artifact (a PR, an experiment note, a journal entry): the model that
answered, the effort level, the advisor model if any, and the Claude Code version, read from the session's own
transcript. A retired or silently re-pointed model is otherwise invisible after the fact. By default it reads the most
recent session started in the current directory; `--branch B` takes every session of that directory and keeps the
lines recorded on branch B (a PR written over several sessions), `--session ID` names one. Subagents are not read, and
the branch is the session's working directory's, so worktree work started elsewhere is stamped under that branch.

`collect` is the part to schedule: Claude Code deletes old transcripts (`cleanupPeriodDays`), and the ledger is
what keeps the history. The ledger holds one line per model request with ids, model, branch, timestamp and token
counts. It holds no prompt, tool input or reply text, and lives outside the repository by default
(`~/.local/share/vote-app/agent-usage.jsonl`).

How a request is counted:
- One request is one `message.id`. A transcript repeats a request on several lines (one per content block), so
  the lines are merged by key, keeping the largest value of each counter.
- Requests of subagents (`<session>/subagents/*.jsonl`) count, and are reported apart.
- Branch is the `gitBranch` recorded on each line, so a session that moved between branches is split correctly.
  It is the branch of the session's working directory: work done in a git worktree by a session started in another
  checkout is counted on that checkout's branch, which makes a per-PR figure wrong. Start the session inside the
  worktree (run `claude` from that directory) when its cost should land on that PR.
- The synthetic placeholder model and all-zero usage are skipped.

Cost is what the same tokens would cost at API list prices (`pricing.json`, with its source and date). A
subscription plan is not billed per token, so read it as a size, not an invoice. A model absent from
`pricing.json` is counted as tokens and reported as unpriced, never priced by guess.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # no flock on this platform: collect then relies on not being run twice at once
    fcntl = None  # type: ignore[assignment]

DEFAULT_PROJECTS_DIR = Path("~/.claude/projects").expanduser()
DEFAULT_LEDGER = Path("~/.local/share/vote-app/agent-usage.jsonl").expanduser()
DEFAULT_PROJECT_GLOB = "*Vote-App*"
PRICING_FILE = Path(__file__).with_name("pricing.json")
COUNTERS = ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read")
UNKNOWN_BRANCH = "(unknown)"
# A PR whose head is one of these is a sync or a release, not a unit of work: it must not claim every session on the branch.
INTEGRATION_BRANCHES = frozenset({"main", "develop", "polity"})


# --- reading transcripts -------------------------------------------------------------------------------

def transcript_files(projects_dir: Path, project_glob: str = DEFAULT_PROJECT_GLOB) -> Iterator[Path]:
    """Every session transcript and every subagent transcript of the matching projects."""
    for project in sorted(projects_dir.glob(project_glob)):
        if project.is_dir():
            yield from sorted(project.glob("*.jsonl"))
            yield from sorted(project.glob("*/subagents/*.jsonl"))


def _counters(usage: Mapping[str, Any]) -> dict[str, int]:
    written = int(usage.get("cache_creation_input_tokens") or 0)
    detail = usage.get("cache_creation")
    if isinstance(detail, Mapping) and detail:
        five, hour = int(detail.get("ephemeral_5m_input_tokens") or 0), int(detail.get("ephemeral_1h_input_tokens") or 0)
        five += max(0, written - five - hour)  # cache writes the detail does not account for are priced as 5-minute ones
    else:
        five, hour = written, 0
    return {
        "input": int(usage.get("input_tokens") or 0),
        "output": int(usage.get("output_tokens") or 0),
        "cache_write_5m": five,
        "cache_write_1h": hour,
        "cache_read": int(usage.get("cache_read_input_tokens") or 0),
    }


def _reply(entry: Any) -> tuple[dict[str, Any], str] | None:
    """The assistant reply behind a transcript line and its model; None for any other line and for the synthetic placeholder."""
    if not isinstance(entry, dict) or entry.get("type") != "assistant":
        return None
    message = entry.get("message")
    if not isinstance(message, dict):
        return None
    model = message.get("model")
    if not isinstance(model, str) or model.startswith("<"):
        return None
    return message, model


def _request_key(entry: Mapping[str, Any], message: Mapping[str, Any], path: Path, lineno: int) -> str:
    """One model request is one message id, however many lines it is written on."""
    return str(message.get("id") or entry.get("requestId") or entry.get("uuid") or f"{path.name}:{lineno}")


def read_requests(path: Path) -> dict[str, dict[str, Any]]:
    """The model requests of one transcript, keyed by message id, repeated lines merged."""
    subagent = path.parent.name == "subagents"
    requests: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for lineno, line in enumerate(handle, 1):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line being written when the file was read
            reply = _reply(entry)
            if reply is None or not isinstance(reply[0].get("usage"), dict):
                continue
            message, model = reply
            counters = _counters(message["usage"])
            if not any(counters.values()):
                continue
            key = _request_key(entry, message, path, lineno)
            record = {
                "key": key,
                "model": model,
                "ts": str(entry.get("timestamp") or ""),
                "session": str(entry.get("sessionId") or (path.parent.parent.name if subagent else path.stem)),
                "branch": str(entry.get("gitBranch") or UNKNOWN_BRANCH),
                "subagent": subagent,
                **counters,
            }
            requests[key] = merge(requests[key], record) if key in requests else record
    return requests


def merge(old: Mapping[str, Any], new: Mapping[str, Any]) -> dict[str, Any]:
    """The same request seen twice: the largest of each counter (a streamed request grows), the earliest timestamp."""
    merged = dict(old)
    for counter in COUNTERS:
        merged[counter] = max(int(old[counter]), int(new[counter]))
    merged["ts"] = min(filter(None, (str(old["ts"]), str(new["ts"]))), default="")
    if old["branch"] == UNKNOWN_BRANCH and new["branch"] != UNKNOWN_BRANCH:
        merged["branch"] = new["branch"]  # first seen without a branch: a better reading repairs it, a known one is never replaced
    return merged


# --- provenance stamp ----------------------------------------------------------------------------------

def claude_project_dir(projects_dir: Path, cwd: Path) -> Path:
    """Where Claude Code keeps the transcripts of sessions started in `cwd`: its path with every non-alphanumeric character a dash."""
    return projects_dir / re.sub(r"[^A-Za-z0-9]", "-", str(cwd))


def main_transcripts(project_dirs: Iterable[Path]) -> list[Path]:
    """The session transcripts (not the subagents') of those project directories."""
    return [path for project in project_dirs if project.is_dir() for path in sorted(project.glob("*.jsonl"))]


def latest_session(project_dirs: Iterable[Path]) -> Path | None:
    """The most recently written session transcript."""
    sessions = main_transcripts(project_dirs)
    return max(sessions, key=lambda path: path.stat().st_mtime) if sessions else None


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def session_stamp(paths: Sequence[Path], branch: str | None = None) -> dict[str, Any]:
    """What answered in those sessions: each (model, effort, advisor, Claude Code version) with its number of requests.
    A request is counted once however many lines it spans; with `branch`, only lines whose `gitBranch` is that branch."""
    first: dict[str, tuple[str, str, str, str]] = {}
    for path in paths:
        with path.open(encoding="utf-8") as handle:
            for lineno, line in enumerate(handle, 1):
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                reply = _reply(entry)
                if reply is None or (branch is not None and entry.get("gitBranch") != branch):
                    continue
                message, model = reply
                first.setdefault(
                    f"{path.stem}:{_request_key(entry, message, path, lineno)}",
                    (model, _text(entry.get("effort")), _text(entry.get("advisorModel")), _text(entry.get("version"))),
                )
    combinations = [
        {"model": model, "effort": effort, "advisor": advisor, "claude_code": version, "requests": count}
        for (model, effort, advisor, version), count in Counter(first.values()).most_common()
    ]
    return {"sessions": [path.stem for path in paths], "branch": branch, "combinations": combinations}


def render_stamp(stamp: Mapping[str, Any]) -> str:
    """One line for a PR template or a note, e.g. `claude-sonnet-5-5, effort high, advisor claude-opus-5-5, Claude Code 2.1.325`."""
    parts = []
    for combo in stamp["combinations"]:
        fields = [combo["model"]]
        if combo["effort"]:
            fields.append(f"effort {combo['effort']}")
        if combo["advisor"]:
            fields.append(f"advisor {combo['advisor']}")
        if combo["claude_code"]:
            fields.append(f"Claude Code {combo['claude_code']}")
        parts.append(", ".join(fields))
    return " + ".join(parts)


# --- the ledger ----------------------------------------------------------------------------------------

def load_ledger(path: Path) -> dict[str, dict[str, Any]]:
    """The ledger. A line that is not a record stops the run with its position: dropping it would lose history that cannot be rebuilt."""
    ledger: dict[str, dict[str, Any]] = {}
    if path.exists():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                ledger[record["key"]] = record
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                raise ValueError(f"{path}:{number}: not a ledger record ({exc!r}); fix or remove that line") from exc
    return ledger


def save_ledger(path: Path, ledger: Mapping[str, Mapping[str, Any]]) -> None:
    """Write the ledger whole to a temporary file, flush it to disk, then swap it in: a crash leaves the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(ledger[key], sort_keys=True) + "\n" for key in sorted(ledger, key=lambda k: (str(ledger[k]["ts"]), k)))
    temporary = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False)  # noqa: SIM115
    try:
        with temporary as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary.name, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary.name)
        raise


@contextlib.contextmanager
def ledger_lock(path: Path) -> Iterator[None]:
    """Two `collect` runs at once would each read the old ledger and the last to write would drop the other's requests."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("w") as handle:
        if fcntl is not None:
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def collect(projects_dir: Path, ledger_path: Path, project_glob: str = DEFAULT_PROJECT_GLOB) -> dict[str, int]:
    """Add the transcripts' requests to the ledger. Safe to run again: a known request is only ever updated upward."""
    with ledger_lock(ledger_path):
        ledger = load_ledger(ledger_path)
        seen = new = updated = 0
        for path in transcript_files(projects_dir, project_glob):
            for key, record in read_requests(path).items():
                seen += 1
                if key not in ledger:
                    ledger[key] = record
                    new += 1
                else:
                    merged = merge(ledger[key], record)
                    if merged != ledger[key]:
                        ledger[key] = merged
                        updated += 1
        save_ledger(ledger_path, ledger)
    return {"seen": seen, "new": new, "updated": updated, "ledger": len(ledger)}


# --- cost ----------------------------------------------------------------------------------------------

def load_pricing(path: Path = PRICING_FILE) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def request_cost(record: Mapping[str, Any], pricing: Mapping[str, Any]) -> float | None:
    """API-equivalent USD of one request, or None when its model has no price."""
    model = pricing["models"].get(record["model"])
    if model is None:
        return None
    rates = model["standard"]
    threshold = model.get("long_prompt_threshold")
    if threshold is not None:
        prompt = record["input"] + record["cache_write_5m"] + record["cache_write_1h"] + record["cache_read"]
        if prompt > threshold:
            rates = model["long_prompt"]
    return float(sum(record[counter] * rates[counter] for counter in COUNTERS)) / 1_000_000


# --- the report ----------------------------------------------------------------------------------------

def load_prs(path: Path | None) -> dict[str, dict[str, Any]]:
    """branch -> its PR (the most recent when a branch name was reused), from `gh pr list --json ...`."""
    if path is None:
        return {}
    prs: dict[str, dict[str, Any]] = {}
    for pr in json.loads(path.read_text(encoding="utf-8")):
        branch = pr["headRefName"]
        if branch in INTEGRATION_BRANCHES:
            continue
        if branch not in prs or pr["number"] > prs[branch]["number"]:
            prs[branch] = pr
    return prs


def summarise(
    records: Iterable[Mapping[str, Any]], prs: Mapping[str, Mapping[str, Any]], pricing: Mapping[str, Any],
    since: str = "", until: str = "9999",
) -> list[dict[str, Any]]:
    """One row per branch, with the tokens, the cost and what is known of its PR."""
    rows: dict[str, dict[str, Any]] = {}
    sessions: dict[str, set[str]] = defaultdict(set)
    for record in records:
        if record["ts"] and not since <= str(record["ts"]) < until:
            continue  # a request with no timestamp cannot be placed, so no date filter removes it
        branch = str(record["branch"])
        row = rows.setdefault(branch, {
            "branch": branch, "requests": 0, "subagent_requests": 0, "cost": 0.0, "unpriced_requests": 0, "unpriced_models": set(),
            "first": str(record["ts"]), "last": str(record["ts"]), **dict.fromkeys(COUNTERS, 0),
        })
        row["requests"] += 1
        row["subagent_requests"] += int(bool(record["subagent"]))
        for counter in COUNTERS:
            row[counter] += int(record[counter])
        cost = request_cost(record, pricing)
        if cost is None:
            row["unpriced_requests"] += 1
            row["unpriced_models"].add(str(record["model"]))
        else:
            row["cost"] += cost
        row["first"], row["last"] = min(row["first"], str(record["ts"])), max(row["last"], str(record["ts"]))
        sessions[branch].add(str(record["session"]))
    for branch, row in rows.items():
        pr = prs.get(branch)
        row["unpriced_models"] = sorted(row["unpriced_models"])
        row["sessions"] = len(sessions[branch])
        row["tokens"] = sum(row[counter] for counter in COUNTERS)
        row["pr"] = pr["number"] if pr else None
        row["state"] = str(pr["state"]).lower() if pr else "no pr"
    return sorted(rows.values(), key=lambda row: (-row["tokens"], row["branch"]))


def merged_summary(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The baseline figure: what a merged PR cost, over the branches whose PR is merged."""
    merged = [row for row in rows if row["state"] == "merged"]
    if not merged:
        return {"merged_prs": 0}
    tokens = [int(row["tokens"]) for row in merged]
    costs = [float(row["cost"]) for row in merged]
    return {
        "merged_prs": len(merged), "median_tokens": int(statistics.median(tokens)), "median_cost": statistics.median(costs),
        "total_tokens": sum(tokens), "total_cost": sum(costs), "unpriced_requests": sum(int(row["unpriced_requests"]) for row in merged),
        "unpriced_models": sorted({model for row in merged for model in row["unpriced_models"]}),
    }


def _fmt(n: float) -> str:
    return f"{n / 1_000_000:.2f}M" if abs(n) >= 1_000_000 else f"{n / 1_000:.1f}k" if abs(n) >= 1_000 else f"{n:.0f}"


def render_markdown(rows: list[dict[str, Any]], summary: Mapping[str, Any], pricing: Mapping[str, Any]) -> str:
    lines = [
        "| branch | PR | state | sessions | requests | subagent | tokens | output | cache read | cost (API-equiv.) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        unpriced = f" (+{row['unpriced_requests']} unpriced)" if row["unpriced_requests"] else ""
        lines.append(
            f"| `{row['branch']}` | {'#' + str(row['pr']) if row['pr'] else ''} | {row['state']} | {row['sessions']} | {row['requests']} | "
            f"{row['subagent_requests']} | {_fmt(row['tokens'])} | {_fmt(row['output'])} | {_fmt(row['cache_read'])} | ${row['cost']:.2f}{unpriced} |"
        )
    lines.append("")
    if summary["merged_prs"]:
        lines.append(
            f"Merged PRs: {summary['merged_prs']}; per PR, median {_fmt(summary['median_tokens'])} tokens and ${summary['median_cost']:.2f}; "
            f"total {_fmt(summary['total_tokens'])} tokens and ${summary['total_cost']:.2f}."
        )
        if summary["unpriced_requests"]:
            lines.append(
                f"Those costs leave out {summary['unpriced_requests']} requests of models with no price ({', '.join(summary['unpriced_models'])}); "
                "their tokens are counted."
            )
    else:
        lines.append("No merged PR matched a branch: pass --prs (see the module docstring).")
    lines.append(f"Prices: {pricing['source']}, as of {pricing['as_of']}. A cost is the API list price of the tokens, not an invoice.")
    unpriced_models = sorted({model for row in rows for model in row["unpriced_models"]})
    if unpriced_models:
        lines.append(f"Models with no price in pricing.json (tokens counted, cost not): {', '.join(unpriced_models)}.")
    lines.append("Branch = the branch of the session's working directory: worktree work started from another checkout is counted on that checkout's branch.")
    return "\n".join(lines) + "\n"


# --- command line --------------------------------------------------------------------------------------

def _stamp_command(args: argparse.Namespace) -> int:
    projects = sorted(args.projects_dir.glob(args.project_glob)) if args.project_glob else [claude_project_dir(args.projects_dir, Path.cwd())]
    if args.session:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", args.session):
            print(f"not a session id: {args.session!r}", file=sys.stderr)
            return 1
        paths = [path for project in projects if (path := project / f"{args.session}.jsonl").is_file()][:1]
    elif args.branch:
        paths = main_transcripts(projects)
    else:
        latest = latest_session(projects)
        paths = [latest] if latest else []
    if not paths:
        print("no session transcript found for this directory (pass --project-glob to read other projects)", file=sys.stderr)
        return 1
    stamp = session_stamp(paths, args.branch)
    if not stamp["combinations"]:
        print("no model reply found" + (f" on branch {args.branch}" if args.branch else ""), file=sys.stderr)
        return 1
    print(json.dumps(stamp, indent=2) if args.json else render_stamp(stamp))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("collect", "report"):
        command = sub.add_parser(name)
        command.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    sub.choices["collect"].add_argument("--projects-dir", type=Path, default=DEFAULT_PROJECTS_DIR)
    sub.choices["collect"].add_argument("--project-glob", default=DEFAULT_PROJECT_GLOB)
    stamp = sub.add_parser("stamp")
    stamp.add_argument("--projects-dir", type=Path, default=DEFAULT_PROJECTS_DIR)
    stamp.add_argument("--project-glob", help="read these projects instead of the one for the current directory")
    stamp.add_argument("--session", help="a session id (the transcript's file name without .jsonl); default: the most recent one")
    stamp.add_argument("--branch", help="every session of the project, keeping the lines recorded on this branch")
    stamp.add_argument("--json", action="store_true")
    report = sub.choices["report"]
    report.add_argument("--prs", type=Path, help="JSON from `gh pr list --state all --json number,headRefName,state,mergedAt`")
    report.add_argument("--since", default="", help="ISO date or timestamp, inclusive")
    report.add_argument("--until", default="9999", help="ISO date or timestamp, exclusive")
    report.add_argument("--pricing", type=Path, default=PRICING_FILE)
    report.add_argument("--json", action="store_true", help="machine-readable rows and summary")
    args = parser.parse_args(argv)

    if args.command == "collect":
        counts = collect(args.projects_dir, args.ledger, args.project_glob)
        print(", ".join(f"{name}={value}" for name, value in counts.items()))
        return 0
    if args.command == "stamp":
        return _stamp_command(args)
    pricing = load_pricing(args.pricing)
    rows = summarise(load_ledger(args.ledger).values(), load_prs(args.prs), pricing, args.since, args.until)
    summary = merged_summary(rows)
    if args.json:
        print(json.dumps({"rows": rows, "summary": summary, "pricing": {k: pricing[k] for k in ("source", "as_of")}}, indent=2, sort_keys=True))
    else:
        sys.stdout.write(render_markdown(rows, summary, pricing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
