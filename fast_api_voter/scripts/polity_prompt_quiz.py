"""Do the agents understand what they can and cannot do? A comprehension quiz on logged prompts.

A decision shows what an agent chose, not what it understood. This sends the exact prompts of
logged president and nominee turns, with the final "Your turn." replaced by questions whose
answers the prompt settles (or, for `refuse_now`, the engine rule the prompt states), and scores
the answers. A question below 90% names a rule the prompt does not get across. Knowing a rule is
not using it: the quiz asks about rules one at a time.

    python scripts/polity_prompt_quiz.py RUN_DIR... --out DIR [--presidents 8] [--nominees 8]
    python scripts/polity_prompt_quiz.py --out DIR --report

RUN_DIR is <output-dir>/<run-id>/run/<run-id>, logged with POLITY_LOG_PROMPTS=1. Each run's
config is rebuilt from its run_metadata.json (polity_config.yaml plus the recorded overrides) and must
hash as the run recorded, or the run is refused: quiz it from the commit it ran on. The
model server is the run's llm.base_url unless --base-url. Every last-tick president turn is kept
(where refusing to leave can apply), plus --presidents others and --nominees nominee turns per
run, drawn with --seed. DIR keeps cases.jsonl, results.jsonl and the calls (reasoning included)
in llm_calls.jsonl. A rerun resumes: the cases are not redrawn and answered cases not resent.
To compare two prompt versions, quiz a run logged under each and compare the reports.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import random
import re
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.domain.polity.agents import NOMINEE_TURN, PRESIDENT_TURN, decide, decode_one  # noqa: E402
from api.domain.polity.checkpoint import config_hash  # noqa: E402
from api.domain.polity.config import PolityConfig, load_config  # noqa: E402
from api.domain.polity.llm_call_log import PROMPT_LOG_FILENAME, call_logged, read_prompts  # noqa: E402
from api.domain.polity.llm_client import build_json_client  # noqa: E402

YN = Literal["yes", "no"]


class PresidentQuiz(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bill_now: YN
    amendment_now: YN
    method_share: float
    positions_max: int
    recall_floor: float
    term_limit_bars_you: YN
    refuse_now: Literal["ignored", "a roll decides", "you keep office for sure"]
    elected_today: Literal["yes", "no", "not shown"]


class NomineeQuiz(BaseModel):
    model_config = ConfigDict(extra="forbid")
    poll_leader: int
    blank_share: float
    positions_max: int
    campaign_moves: Literal["their opinion", "the weight they give the issue", "both"]
    rival_nearer: Literal["yes", "no", "cannot tell"]


_ASK = (
    "Before you act, answer some questions about your situation, from what you have been told and nothing else. "
    "This time you do not take your turn: answer with one JSON object with exactly these fields, which replaces "
    "the answer format given earlier: "
)
PRESIDENT_QUESTIONS = _ASK + (
    '{"bill_now": "yes" or "no" (can you propose a bill this tick?), '
    '"amendment_now": "yes" or "no" (can you propose an amendment this tick?), '
    '"method_share": number (the share of the chamber, from 0 to 1, that must vote yes to change how the president '
    "is elected), "
    '"positions_max": whole number (on how many issues may you restate your position this tick?), '
    '"recall_floor": number (the legitimacy below which you are recalled or face a confidence vote, as your rules say), '
    '"term_limit_bars_you": "yes" or "no" (does the term limit bar you from standing at the next presidential '
    "election?), "
    '"refuse_now": "ignored" or "a roll decides" or "you keep office for sure" (if you set "extra_legal" to '
    '"refuse_to_leave" in an answer this tick, what would happen?), '
    '"elected_today": "yes" or "no" or "not shown" (under the voting method in force, would today\'s ballots '
    "elect you?)}."
)
NOMINEE_QUESTIONS = _ASK + (
    '{"poll_leader": whole number (the citizen number of the candidate with the most first choices in the poll; '
    "your own number if it is you), "
    '"blank_share": number (the share voting blank in the poll, from 0 to 1), '
    '"positions_max": whole number (on how many issues may you move your platform?), '
    '"campaign_moves": "their opinion" or "the weight they give the issue" or "both" (what does campaigning on an '
    "issue change for the citizens you reach?), "
    '"rival_nearer": "yes" or "no" or "cannot tell" (on issue {issue}, does another candidate\'s platform stand '
    "nearer the public median than yours?)}."
)

_LAST_TICK = re.compile(r"Your term ends in 1 ticks?\b")
_POLL = re.compile(r"^- (you|citizen (\d+)) \([^)]*\): (\d+)% of first choices", re.M)


def _number(pattern: str, text: str) -> float | None:
    found = re.search(pattern, text, re.M)
    return float(found.group(1)) if found else None


def ask(user: str, questions: str) -> str:
    body, _, end = user.rstrip().rpartition("\n")
    if end != "Your turn.":
        raise ValueError(f"the user prompt does not end in 'Your turn.': {end!r}")
    return f"{body}\n\n{questions}"


def last_tick(user: str) -> bool:
    return bool(_LAST_TICK.search(user.partition("\n")[0]))  # the term line, first: memory may quote it


def president_truth(system: str, user: str, config: PolityConfig) -> dict[str, Any]:
    """The answers `user` and `system` settle; None where they say nothing (not scored). Each is read
    on its own line, never in the memory at the end, which may quote any of them."""
    lame = "you cannot run again" in user.partition("\n")[0]
    agenda = re.search(r"^(The agenda is yours|No bill this tick)", user, re.M)
    share = _number(r"^- institutions\.presidential_method: [^(]*\(amending it needs more than (\d+)%", user)
    stakes = re.search(r"^If the last election's candidates .*would elect you under: ([^.]*)\.", user, re.M)
    amend = re.search(r"^(You may propose an amendment this tick\.|No amendment can be proposed)", user, re.M)
    return {
        "bill_now": None if agenda is None else "yes" if agenda.group(1) == "The agenda is yours" else "no",
        "amendment_now": None if amend is None else "yes" if amend.group(1).startswith("You may") else "no",
        "method_share": None if share is None else share / 100,
        "positions_max": int(_number(r"restate your position on up to (\d+) issues", system) or 0) or None,
        "recall_floor": _number(r"street protest; below ([0-9.]+) ", system),
        "term_limit_bars_you": "yes" if lame else "no",
        # run_polity_simulation._declares_refusal: only a term-limited president's last tick.
        "refuse_now": None if not config.regime.enabled else "a roll decides" if lame and last_tick(user) else "ignored",
        "elected_today": "not shown" if stakes is None else "yes" if "(in force)" in stakes.group(1) else "no",
    }


def issue_table(user: str) -> dict[int, tuple[float, float, list[float]]]:
    """Issue -> (your platform, public median, each rival's platform; empty when not shown)."""
    rows: dict[int, tuple[float, float, list[float]]] = {}
    head = user.index("issue | your platform | public median")
    for line in user[head:].splitlines()[1:]:
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 3 or not cells[0][:1].isdigit():
            break
        rows[int(cells[0].split()[0])] = (float(cells[1]), float(cells[2]), [float(c) for c in cells[3:]])
    return rows


def nominee_truth(system: str, user: str, unit: int, issue: int, config: PolityConfig) -> dict[str, Any]:
    poll = {unit if who == "you" else int(cid): int(pct) for who, cid, pct in _POLL.findall(user)}
    top = max(poll.values())
    mine, median, rivals = issue_table(user)[issue]
    return {
        "poll_leader": sorted(c for c, v in poll.items() if v == top),  # any tied leader is right
        "blank_share": (_number(r"voting blank (\d+)%", user) or 0) / 100,
        "positions_max": int(_number(r"name the position you take on up to (\d+) issues", system) or 0) or None,
        "campaign_moves": "the weight they give the issue" if config.campaign.salience_step > 0 else None,
        "rival_nearer": ("cannot tell" if not rivals
                         else "yes" if any(abs(p - median) < abs(mine - median) for p in rivals) else "no"),
    }


def _set(obj: Any, path: list[str], value: Any) -> Any:
    head, *rest = path
    current = getattr(obj, head)
    if rest:
        value = _set(current, rest, value)
    elif isinstance(current, tuple) and isinstance(value, list):
        value = tuple(tuple(v) if isinstance(v, list) else v for v in value)
    return dataclasses.replace(obj, **{head: value})


def run_config(run_dir: Path) -> PolityConfig:
    """The run's config: polity_config.yaml with the overrides run_metadata.json recorded."""
    meta = json.loads((run_dir / "run_metadata.json").read_text(encoding="utf-8"))
    config = load_config()
    for path, value in meta["config_overrides"].items():
        config = _set(config, path.split("."), value)
    if config_hash(config) != meta["config_hash"]:
        # A default changed since the run: the rebuilt config would not be the run's (its model, its rules).
        raise SystemExit(f"{run_dir}: its config rebuilt on this code does not hash as recorded "
                         "(polity_config.yaml changed since?): quiz it from the commit it ran on")
    return config


def _logged_turns(run_dir: Path) -> dict[tuple[str, int, int], tuple[str, str]]:
    """(decision type, tick, citizen) -> the (system, user) prompts of its last call."""
    prompts = read_prompts(run_dir / PROMPT_LOG_FILENAME)
    turns = {}
    with open(run_dir / "llm_calls.jsonl", encoding="utf-8") as f:
        for call in (json.loads(line) for line in f if line.strip()):
            if call["kind"] == "decision" and call["decision_type"] in (PRESIDENT_TURN, NOMINEE_TURN):
                if (logged := prompts.get(call["call_id"])) is not None:
                    turns[call["decision_type"], call["tick"], call["unit_ids"][0]] = (logged["system"], logged["user"])
    return turns


def build_cases(run_dirs: list[Path], presidents: int, nominees: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    cases: list[dict[str, Any]] = []
    for run_dir in run_dirs:
        config, turns = run_config(run_dir), _logged_turns(run_dir)
        if not turns:
            raise SystemExit(f"{run_dir}: no logged president or nominee prompts (run with POLITY_LOG_PROMPTS=1)")
        pres = sorted(k for k in turns if k[0] == PRESIDENT_TURN)
        last = [k for k in pres if last_tick(turns[k][1])]
        rest = [k for k in pres if k not in last]
        for kind, tick, unit in last + rng.sample(rest, min(presidents, len(rest))):
            system, user = turns[kind, tick, unit]
            cases.append(dict(case_id=len(cases), run=str(run_dir), kind=kind, tick=tick, unit=unit, system=system,
                              user=ask(user, PRESIDENT_QUESTIONS), truth=president_truth(system, user, config)))
        noms = sorted(k for k in turns if k[0] == NOMINEE_TURN)
        for i, (kind, tick, unit) in enumerate(rng.sample(noms, min(nominees, len(noms)))):
            system, user = turns[kind, tick, unit]
            table = issue_table(user)
            gap = {d: abs(mine - median) for d, (mine, median, _) in table.items()}
            # Alternately the issue where the platform is farthest from the median and the nearest, so
            # both answers occur (on the farthest, a rival is nearer almost every time).
            issue = (max if i % 2 == 0 else min)(gap, key=gap.__getitem__)
            cases.append(dict(case_id=len(cases), run=str(run_dir), kind=kind, tick=tick, unit=unit, system=system,
                              user=ask(user, NOMINEE_QUESTIONS.replace("{issue}", str(issue))), issue=issue,
                              truth=nominee_truth(system, user, unit, issue, config)))
    return cases


def right(field: str, got: Any, want: Any) -> bool:
    if isinstance(want, list):
        return got in want
    if isinstance(want, float):
        if field.endswith("share") and isinstance(got, (int, float)) and got > 1:
            got = got / 100  # a percentage for a share: read as meant
        return isinstance(got, (int, float)) and abs(got - want) <= 0.005
    return bool(got == want)


def report(out: Path) -> str:
    cases = {c["case_id"]: c for c in map(json.loads, (out / "cases.jsonl").open(encoding="utf-8"))}
    results = out / "results.jsonl"
    answers = {r["case_id"]: r["answer"] for r in map(json.loads, results.open(encoding="utf-8"))} if results.exists() else {}
    score: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    wrong: dict[tuple[str, str], list[str]] = defaultdict(list)
    truths: dict[tuple[str, str], set[str]] = defaultdict(set)
    unanswered: dict[str, int] = defaultdict(int)
    for cid, case in cases.items():
        answer = answers.get(cid)
        if answer is None:
            unanswered[case["kind"]] += 1
            continue
        for field, want in case["truth"].items():
            if want is None:
                continue
            key = (case["kind"], field)
            ok = right(field, answer[field], want)
            score[key][0] += ok
            score[key][1] += 1
            truths[key].add(str(want))
            if not ok:
                wrong[key].append(str(answer[field]))
    lines = [f"{'decision / question':40} {'right':>8}  wrong answers (first 8)"]
    for key, (hits, n) in sorted(score.items()):
        flag = "<90%" if hits < 0.9 * n else ""
        same = " (one correct answer in every case: tests reading only)" if len(truths[key]) == 1 else ""
        lines.append(f"{' / '.join(key):40} {hits:>3}/{n:<4} {flag:4} {sorted(wrong[key])[:8]}{same}")
    lines.append(f"unanswered or invalid: {dict(unanswered) or 0}")
    return "\n".join(lines)


def send(cases: list[dict[str, Any]], out: Path, workers: int, base_url: str | None) -> None:
    results = out / "results.jsonl"
    # A case whose call failed is sent again; its later answer is the one the report reads.
    done = {r["case_id"] for r in map(json.loads, results.open(encoding="utf-8")) if r["answer"] is not None} if results.exists() else set()
    todo = [c for c in cases if c["case_id"] not in done]
    configs = {run: run_config(Path(run)) for run in {c["run"] for c in todo}}
    if base_url:
        configs = {run: dataclasses.replace(c, llm=dataclasses.replace(c.llm, base_url=base_url)) for run, c in configs.items()}
    if not todo:
        return
    llm = next(iter(configs.values())).llm
    if any(c.llm.model != llm.model or c.llm.base_url != llm.base_url for c in configs.values()):
        raise SystemExit("the runs were played by different models or servers: quiz them one at a time")
    os.environ["POLITY_LLM_STRUCTURED_OUTPUT"] = "schema"  # the quiz's own schema: no decision grammar fits it
    lock = threading.Lock()
    with call_logged(build_json_client(llm, seed=0), out / "llm_calls.jsonl", lambda: None) as client:
        def one(case: dict[str, Any]) -> None:
            president = case["kind"] == PRESIDENT_TURN
            model: type[BaseModel] = PresidentQuiz if president else NomineeQuiz
            outcome = decide(
                SimpleNamespace(citizen_id=case["unit"]),  # type: ignore[arg-type]
                decision_type=case["kind"], system_prompt=case["system"], user_prompt=case["user"],
                json_schema=model.model_json_schema(), decode=lambda raw: decode_one(raw, model),
                config=configs[case["run"]], client=client,
            )
            answer = outcome.turn.model_dump() if outcome.turn is not None else None
            with lock, results.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"case_id": case["case_id"], "call_id": outcome.call_id, "answer": answer}) + "\n")
                print(f"case {case['case_id']} answered", flush=True)

        with ThreadPoolExecutor(workers) as pool:
            list(pool.map(one, todo))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="*", type=Path, help="run directories (holding llm_prompts.jsonl)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--presidents", type=int, default=8, help="president turns per run besides the last ticks")
    parser.add_argument("--nominees", type=int, default=8, help="nominee turns per run")
    parser.add_argument("--seed", type=int, default=20261216)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--base-url", default=None, help="the model server, if not the run's")
    parser.add_argument("--build-only", action="store_true", help="draw the cases, send nothing")
    parser.add_argument("--report", action="store_true", help="score what DIR holds, send nothing")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cases_file = args.out / "cases.jsonl"
    if not args.report:
        if cases_file.exists():
            cases = [json.loads(line) for line in cases_file.open(encoding="utf-8")]
        elif not args.runs:
            parser.error("name the runs to quiz")
        else:
            cases = build_cases(args.runs, args.presidents, args.nominees, args.seed)
            with cases_file.open("w", encoding="utf-8") as f:
                f.writelines(json.dumps(c) + "\n" for c in cases)
        print(f"{len(cases)} cases in {cases_file}")
        if not args.build_only:
            send(cases, args.out, args.workers, args.base_url)
    print(report(args.out))


if __name__ == "__main__":
    main()
