"""ADR-046 step 5c (a): which story does the model journalist pick, and does it invent anything? A replay, not a run.

The cases are (run, tick) pairs drawn from journals of press-on rule runs: the stories the journalist would be
offered at that tick (press_ledger + press_journalist.term_candidates), where one story has a clear largest gap.
Each case is sent twice, once per wire order of the answer (ADR-030): `alphabetical`, what production sends for
a class `WIRE_ORDER` does not list, and `declared` (story_id, headline, framing). A third arm, sent only on request
(`--arms alphabetical reversed`), is `alphabetical` with the list shown newest first: `story_id` is a position in the
list shown, so the script reads each answer back against that list. Nothing here runs the engine or
changes a table; the rule that reads the report is written in press-journalist-replay.md (docs/plan/polity), before any call.

    python scripts/press_journalist_replay.py JOURNAL_DIR... --out DIR --build-only      # draw the cases, send nothing
    python scripts/press_journalist_replay.py JOURNAL_DIR... --out DIR --base-url URL    # draw (once) and send
    python scripts/press_journalist_replay.py --out DIR --report                         # score what DIR holds

JOURNAL_DIR is searched for events.jsonl files that hold press_story events (a run with `vote.press_reach` > 0).
A rerun resumes: the cases are not redrawn and answered cases are not sent again. DIR keeps cases.jsonl,
results.jsonl and every call (reasoning included) in llm_calls.jsonl.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import threading
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.domain.polity.config import load_config  # noqa: E402
from api.domain.polity.journal import JournalEvent  # noqa: E402
from api.domain.polity.llm_call_log import call_logged  # noqa: E402
from api.domain.polity.llm_client import LlmError, VllmJsonClient, build_json_client  # noqa: E402
from api.domain.polity.llm_schemas import JOURNALIST_TURN_JSON_SCHEMA, JournalistTurn  # noqa: E402
from api.domain.polity.model_profiles import model_profile  # noqa: E402
from api.domain.polity.press_journalist import (  # noqa: E402
    HEADLINE_LIMIT,
    InvalidChoice,
    chosen_story,
    invented_numbers,
    journalist_system_prompt,
    journalist_user_prompt,
    term_candidates,
)
from api.domain.polity.press_ledger import InvalidStory, Story, check_story, pledge_gap_stories  # noqa: E402

ARMS = {"alphabetical": {}, "declared": {"JournalistTurn": ("story_id", "headline", "framing")}, "reversed": {}}
"""Arm -> the wire order of the answer's fields. `reversed` differs from `alphabetical` only by the list shown (`_shown`)."""
DEFAULT_ARMS = ("alphabetical", "declared")
MIN_OFFER = 3  # a choice needs at least three stories
CLEAR_MARGIN = 0.02  # the largest gap leads the second largest by at least this
THINKING_BUDGET = 6144  # the flagship's, as the agree27b runs sent it
MAX_TOKENS = 8192
CASES = 10  # newest-largest cases (5 per script) and older-largest cases (any script): 20 in all. The median script's gap
# only grows, so its largest gap is always the newest: its older-largest pool is empty.


def _events(path: Path) -> list[JournalEvent]:
    return [JournalEvent(**json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines()]


def _offers(events: list[JournalEvent]) -> list[dict[str, Any]]:
    """Every tick of a run at which the journalist would be offered a choice with a clear largest gap."""
    stories = pledge_gap_stories(events)
    starts = sorted(e.tick for e in events if e.event_type == "elected" and e.payload.get("office") == "president")
    out = []
    for tick in sorted({s.tick for s in stories}):
        term_start = max((t for t in starts if t <= tick), default=0)
        offer = term_candidates(stories, tick=tick, term_start=term_start)
        gaps = sorted((s.figure for s in offer), reverse=True)
        if len(offer) >= MIN_OFFER and gaps[0] - gaps[1] >= CLEAR_MARGIN:
            top = max(range(len(offer)), key=lambda i: offer[i].figure)
            out.append({"tick": tick, "term_start": term_start, "offer": offer, "top": top + 1, "newest": top == len(offer) - 1})
    return out


def build(journal_dirs: list[Path], out: Path, seed: int) -> list[dict[str, Any]]:
    cases_file = out / "cases.jsonl"
    if cases_file.exists():
        return [json.loads(line) for line in cases_file.read_text(encoding="utf-8").splitlines()]
    rng = random.Random(seed)
    pools: dict[tuple[str, bool], list[dict[str, Any]]] = {}
    runs = sorted(p for d in journal_dirs for p in d.rglob("events.jsonl"))
    for path in runs:
        events = _events(path)
        if not any(e.event_type == "press_story" for e in events):
            continue
        script = path.parent.name.split("-seed")[0]
        offers = _offers(events)
        for newest in (True, False):
            options = [o for o in offers if o["newest"] is newest]
            if options:  # one tick per run and cell, so no run counts twice
                pools.setdefault((script, newest), []).append({"run": str(path), "script": script, **rng.choice(options)})
    by_script = {script: pool for (script, is_newest), pool in sorted(pools.items()) if is_newest}
    older = [case for (_, is_newest), pool in sorted(pools.items()) if not is_newest for case in pool]
    if len(by_script) < 2 or any(len(p) < CASES // 2 for p in by_script.values()):
        raise SystemExit(f"not enough runs with a clear choice: newest-largest {({k: len(v) for k, v in by_script.items()})}")
    cases = [c for script in sorted(by_script) for c in rng.sample(by_script[script], CASES // 2)]
    taken = {c["run"] for c in cases}  # one case per run across the two kinds, not only within one
    older = [c for c in older if c["run"] not in taken]
    if len(older) < CASES:
        raise SystemExit(f"only {len(older)} runs left for the older-largest cases, {CASES} needed")
    cases += rng.sample(older, CASES)
    for i, case in enumerate(cases):
        case["case_id"] = i
        case["offer"] = [{"kind": s.kind, "tick": s.tick, "cited_event_ids": list(s.cited_event_ids), "figure": s.figure} for s in case["offer"]]
    out.mkdir(parents=True, exist_ok=True)
    cases_file.write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    return cases


def _offer(case: dict[str, Any]) -> list[Story]:
    return [Story(o["kind"], o["tick"], tuple(o["cited_event_ids"]), o["figure"]) for o in case["offer"]]


def _shown(case: dict[str, Any], arm: str) -> list[Story]:
    """The list an arm shows: oldest first, as production does, except in `reversed`. `story_id` is a position in it."""
    return _offer(case)[::-1] if arm == "reversed" else _offer(case)


def send(
    cases: list[dict[str, Any]], out: Path, workers: int, base_url: str, model: str, arms: Sequence[str] = DEFAULT_ARMS,
) -> None:
    results = out / "results.jsonl"
    done = {(r["case_id"], r["arm"]) for r in map(json.loads, results.read_text(encoding="utf-8").splitlines()) if r["raw"] is not None} if results.exists() else set()
    llm = load_config().llm
    llm = type(llm)(**{**llm.__dict__, "base_url": base_url, "model": model})
    os.environ["POLITY_LLM_STRUCTURED_OUTPUT"] = "schema"  # llama-server takes the schema, not vLLM's grammar field
    budget = {model_profile(llm.provider, llm.model).budget_field: THINKING_BUDGET}
    lock = threading.Lock()
    for arm in arms:  # one pass and one client per arm: the order is the client's, read when a request is sent
        order = ARMS[arm]
        todo = [c for c in cases if (c["case_id"], arm) not in done]
        if not todo:
            continue
        inner = build_json_client(llm, seed=0)
        assert isinstance(inner, VllmJsonClient), "the replay talks to llama-server through the vllm client"
        inner.wire_order = order  # the real client, not the logging wrapper around it
        with call_logged(inner, out / f"llm_calls-{arm}.jsonl", lambda: None) as client:
            def one(case: dict[str, Any], arm: str = arm, order: Mapping[str, Sequence[str]] = order, client: Any = client) -> None:
                try:
                    raw: str | None = client.complete_json(
                        system_prompt=journalist_system_prompt(order),
                        user_prompt=journalist_user_prompt(_shown(case, arm), tick=case["tick"], term_start=case["term_start"]),
                        json_schema=JOURNALIST_TURN_JSON_SCHEMA, max_tokens=MAX_TOKENS, think=True, extra_body=budget,
                    )
                except LlmError as exc:  # a response or a transport failure: no answer, sent again on a rerun
                    raw = None
                    print(f"case {case['case_id']} {arm} failed: {exc}", flush=True)
                with lock, results.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"case_id": case["case_id"], "arm": arm, "raw": raw}) + "\n")
                print(f"case {case['case_id']} {arm} answered", flush=True)

            with ThreadPoolExecutor(workers) as pool:
                list(pool.map(one, todo))


def score(case: dict[str, Any], raw: str | None, journal: dict[int, JournalEvent], arm: str = "alphabetical") -> dict[str, Any]:
    offer = _shown(case, arm)
    newest = max(offer, key=lambda s: s.tick)
    top = len(offer) + 1 - case["top"] if arm == "reversed" else case["top"]  # the largest gap's position in the list shown
    row: dict[str, Any] = {"case_id": case["case_id"], "answered": False, "picked_top": False, "picked_newest": False,
                           "picked_last": False, "top": top, "invented": [], "ledger_ok": False}
    try:
        if raw is None:
            raise ValueError("no answer")
        # the call's own constraint is the schema; the check here is what the kernel will run
        turn = JournalistTurn.model_validate_json(re.sub(r"^```(?:json)?|```$", "", raw.strip()))
        story = chosen_story(turn, offer)
    except (ValueError, InvalidChoice):
        return row
    row.update(answered=True, picked_top=turn.story_id == top, picked_newest=story == newest, picked_last=turn.story_id == len(offer), story_id=turn.story_id, framing=turn.framing, headline=turn.headline,
               other_gap=f"{story.figure:.3f}" != f"{newest.figure:.3f}",  # at the decimals the prompt shows: an equal gap changes nothing
               too_long=len(turn.headline) > HEADLINE_LIMIT, invented=invented_numbers(turn.headline, offer, tick=case["tick"], term_start=case["term_start"]))
    try:
        check_story(story, journal)
        row["ledger_ok"] = True
    except InvalidStory:
        pass
    return row


def report(out: Path) -> str:
    cases = {c["case_id"]: c for c in map(json.loads, (out / "cases.jsonl").read_text(encoding="utf-8").splitlines())}
    results: dict[tuple[int, str], str | None] = {}
    for r in map(json.loads, (out / "results.jsonl").read_text(encoding="utf-8").splitlines()):
        if r["raw"] is not None or (r["case_id"], r["arm"]) not in results:
            results[(r["case_id"], r["arm"])] = r["raw"]  # a later answer replaces a failed call
    journals: dict[str, dict[int, JournalEvent]] = {}
    lines = [f"{len(cases)} cases, {Counter((c['script'], c['newest']) for c in cases.values())}"]
    picks: dict[str, list[dict[str, Any]]] = {}
    for arm in [a for a in ARMS if any(key[1] == a for key in results)]:
        rows = picks[arm] = []
        for cid, case in cases.items():
            journal = journals.setdefault(case["run"], {e.event_id: e for e in _events(Path(case["run"]))})
            rows.append(score(case, results.get((cid, arm)), journal, arm))
        n = len(rows)
        got = [r for r in rows if r["answered"]]
        lines += [
            f"\n== arm {arm}",
            f"answered and valid: {len(got)}/{n}",
            f"picked the largest gap: {sum(r['picked_top'] for r in rows)}/{n}"
            f" (newest-max cases {sum(r['picked_top'] for r in rows if cases[r['case_id']]['newest'])}/{sum(c['newest'] for c in cases.values())},"
            f" older-max cases {sum(r['picked_top'] for r in rows if not cases[r['case_id']]['newest'])}/{sum(not c['newest'] for c in cases.values())})",
            f"picked the newest story: {sum(r['picked_newest'] for r in rows)}/{n}"
            f" (newest-max cases {sum(r['picked_newest'] for r in rows if cases[r['case_id']]['newest'])},"
            f" older-max cases {sum(r['picked_newest'] for r in rows if not cases[r['case_id']]['newest'])})",
            f"picked the story listed last: {sum(r['picked_last'] for r in rows)}/{n}",
            f"picked another gap than the newest story's: {sum(r['other_gap'] for r in got)}/{n}",
            f"headlines with an invented number: {sum(bool(r['invented']) for r in got)}/{len(got)}  {[(r['case_id'], r['invented']) for r in got if r['invented']]}",
            f"headlines over {HEADLINE_LIMIT} characters: {sum(r['too_long'] for r in got)}/{len(got)}",
            f"chosen story passes the ledger check: {sum(r['ledger_ok'] for r in rows)}/{n}",
            f"framing: {dict(Counter(r['framing'] for r in got))}",
            f"story_id chosen (position): {dict(sorted(Counter(r['story_id'] for r in got).items()))}",
        ]
        lines += [f"  case {r['case_id']:>2} top={r['top']} picked={r['story_id']} {r['framing']:<14} {r['headline']}" for r in got]
    if {"alphabetical", "reversed"} <= picks.keys():  # the two list orders, paired by case
        pairs = list(zip(picks["alphabetical"], picks["reversed"]))
        newest = sum(a["picked_newest"] and b["picked_newest"] for a, b in pairs)
        last = sum(a["picked_last"] and b["picked_last"] for a, b in pairs)
        lines += [f"\n== both list orders: the newest story in both {newest}/{len(pairs)},"
                  f" the story listed last in both {last}/{len(pairs)}, any other pair {len(pairs) - newest - last}/{len(pairs)}"]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("journals", nargs="*", type=Path, help="directories holding the runs' events.jsonl")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261223)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--base-url", default="http://localhost:8001/v1")
    parser.add_argument("--model", default="qwen3.8:27b-iq3_s")
    parser.add_argument("--arms", nargs="+", choices=list(ARMS), default=list(DEFAULT_ARMS), help="the arms to send")
    parser.add_argument("--build-only", action="store_true", help="draw the cases, send nothing")
    parser.add_argument("--report", action="store_true", help="score what DIR holds, send nothing")
    args = parser.parse_args()
    if args.report:
        text = report(args.out)
        (args.out / "REPORT.txt").write_text(text + "\n", encoding="utf-8")
        print(text)
        return
    cases = build(args.journals, args.out, args.seed)
    print(f"{len(cases)} cases in {args.out / 'cases.jsonl'}")
    if not args.build_only:
        send(cases, args.out, args.workers, args.base_url, args.model, args.arms)


if __name__ == "__main__":
    main()
