"""ADR-046 step 5c (a): scripts/press_journalist_replay.py draws its cases and scores answers without a model."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import dataclasses

import httpx

from api.domain.polity.journal import JournalEvent
from api.domain.polity.llm_client import VllmJsonClient

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


replay = _load("press_journalist_replay")


def _run(gaps: list[float], *, elected_at: int = 0) -> list[JournalEvent]:
    events = [JournalEvent("r", 0, elected_at, "elected", {"office": "president"})]
    events += [JournalEvent("r", i + 1, elected_at + i, "press_story", {"office": "president", "gap": g, "readers": 5}) for i, g in enumerate(gaps)]
    return events


def test_an_offer_needs_three_stories_and_a_clear_largest_gap() -> None:
    offers = replay._offers(_run([0.01, 0.30, 0.02, 0.05, 0.051]))
    assert [o["tick"] for o in offers] == [2, 3, 4]  # ticks 0 and 1 offer fewer than three
    assert offers[0]["top"] == 2 and offers[0]["newest"] is False
    assert all(o["top"] == 2 for o in offers)  # 0.30 stays the largest, always by a clear margin
    assert replay._offers(_run([0.1, 0.1, 0.1])) == []  # a tie is no clear choice
    rising = replay._offers(_run([0.01, 0.05, 0.10]))
    assert rising and rising[0]["newest"] is True


def test_an_offer_is_the_current_terms_stories_only() -> None:
    events = _run([0.5, 0.5, 0.5], elected_at=0) + [JournalEvent("r", 90, 3, "elected", {"office": "president"})]
    events += [JournalEvent("r", 91 + i, 3 + i, "press_story", {"office": "president", "gap": g, "readers": 5}) for i, g in enumerate([0.0, 0.1, 0.4])]
    last = replay._offers(events)[-1]
    assert (last["tick"], last["term_start"], [s.figure for s in last["offer"]]) == (5, 3, [0.0, 0.1, 0.4])


def _case(offer_gaps: list[float]) -> tuple[dict[str, Any], dict[int, JournalEvent]]:
    events = _run(offer_gaps)
    journal = {e.event_id: e for e in events}
    offer = [{"kind": "pledge_gap", "tick": e.tick, "cited_event_ids": [e.event_id], "figure": e.payload["gap"]} for e in events[1:]]
    top = max(range(len(offer_gaps)), key=lambda i: offer_gaps[i]) + 1
    return {"case_id": 0, "tick": len(offer_gaps) - 1, "term_start": 0, "offer": offer, "top": top, "newest": top == len(offer_gaps)}, journal


def _answer(story_id: int, headline: str, framing: str = "drift") -> str:
    return json.dumps({"story_id": story_id, "headline": headline, "framing": framing})


def test_an_answer_is_scored_on_the_largest_gap_invented_numbers_and_the_ledger() -> None:
    case, journal = _case([0.05, 0.30, 0.10])
    good = replay.score(case, _answer(2, "Gap reaches 0.300 at tick 1"), journal)
    assert good["answered"] and good["picked_top"] and good["invented"] == [] and good["ledger_ok"]
    wrong = replay.score(case, _answer(3, "Gap at 0.9", "mixed"), journal)
    assert wrong["answered"] and not wrong["picked_top"] and wrong["invented"] == ["0.9"] and wrong["ledger_ok"]
    assert good["other_gap"] and not wrong["other_gap"]  # story 3 is the newest
    flat, flat_journal = _case([0.0801, 0.0804, 0.0802])
    assert not replay.score(flat, _answer(1, "x"), flat_journal)["other_gap"]  # older, but the same gap at the decimals shown
    fenced = replay.score(case, "```json\n" + _answer(2, "ok") + "\n```", journal)
    assert fenced["answered"]
    for bad in (None, "not json", _answer(4, "no such story"), json.dumps({"story_id": 1})):
        row = replay.score(case, bad, journal)
        assert not row["answered"] and not row["picked_top"] and not row["ledger_ok"]


def test_an_answer_that_cites_a_story_the_journal_does_not_hold_fails_the_ledger() -> None:
    case, journal = _case([0.05, 0.30, 0.10])
    case["offer"][1]["figure"] = 0.31  # a story whose figure is not the cited event's
    assert replay.score(case, _answer(2, "x"), journal)["ledger_ok"] is False


def _write_run(root: Path, script: str, n: int, gaps: list[float]) -> None:
    path = root / f"{script}-seed{n}" / f"{script}-seed{n}" / "events.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps(dataclasses.asdict(e)) + "\n" for e in _run(gaps)), encoding="utf-8")


def test_the_draw_takes_one_case_per_run_and_the_planned_mix(tmp_path: Path) -> None:
    for n in range(6):
        _write_run(tmp_path, "median", n, [0.01, 0.05, 0.10, 0.15, 0.20])  # only ever rising: its largest is always the newest
    for n in range(16):
        _write_run(tmp_path, "conviction", n, [0.0, 0.1, 0.4, 0.2, 0.1, 0.5])  # the largest is newest at some ticks and older at others
    out = tmp_path / "out"
    cases = replay.build([tmp_path], out, seed=1)
    assert len(cases) == 20 and len({c["run"] for c in cases}) == 20
    assert sum(c["newest"] for c in cases) == 10 and {c["script"] for c in cases if c["newest"]} == {"median", "conviction"}
    assert {c["script"] for c in cases if not c["newest"]} == {"conviction"}
    assert [c["case_id"] for c in cases] == list(range(20))
    assert replay.build([tmp_path], out, seed=2) == cases  # a rerun reads the drawn cases, it does not redraw


def test_each_arm_sends_its_own_field_order_to_the_wire(tmp_path: Path, monkeypatch: Any) -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": _answer(1, "h")}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1}})

    def client(llm: Any, *, seed: int) -> VllmJsonClient:
        built = VllmJsonClient("http://x/v1", "m", 0.0, seed, 1.0, transport=httpx.MockTransport(handler))
        built.structured_output = "schema"
        return built

    monkeypatch.setattr(replay, "build_json_client", client)
    monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "grammar")  # send() sets schema; monkeypatch restores it
    case, _ = _case([0.05, 0.30, 0.10])
    out = tmp_path / "out"
    out.mkdir()
    replay.send([case], out, workers=1, base_url="http://x/v1", model="qwen3.8:27b-iq3_s")
    by_arm = {}
    for body in bodies:
        props = body["response_format"]["json_schema"]["schema"]["properties"]
        system = body["messages"][0]["content"]
        declared_prompt = system.index('"story_id":') < system.index('"framing":')  # the prompt shows the order the wire sends
        by_arm[declared_prompt] = list(props)
    assert by_arm[False] == ["framing", "headline", "story_id"]  # alphabetical: what production sends
    assert by_arm[True] == ["story_id", "headline", "framing"]  # declared
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert {r["arm"] for r in rows} == {"alphabetical", "declared"} and all(r["raw"] for r in rows)


def test_the_reversed_arm_lists_the_newest_first_and_reads_the_answer_back_against_that_list(tmp_path: Path, monkeypatch: Any) -> None:
    prompts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        prompts.append(json.loads(request.content)["messages"][1]["content"])
        newest = 1 if "1. tick 2:" in prompts[-1] else 3  # the newest story's position in the list sent
        return httpx.Response(200, json={"choices": [{"message": {"content": _answer(newest, "h")}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1}})

    def client(llm: Any, *, seed: int) -> VllmJsonClient:
        return VllmJsonClient("http://x/v1", "m", 0.0, seed, 1.0, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(replay, "build_json_client", client)
    monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "grammar")  # send() sets schema; monkeypatch restores it
    case, journal = _case([0.30, 0.05, 0.10])  # the largest gap is the oldest: its position moves when the list is reversed
    out = tmp_path / "out"
    out.mkdir()
    replay.send([case], out, workers=1, base_url="http://x/v1", model="qwen3.8:27b-iq3_s", arms=("alphabetical", "reversed"))
    listed, reversed_ = prompts
    assert "1. tick 0: pledge gap 0.300" in listed and "3. tick 2: pledge gap 0.100" in listed
    assert "1. tick 2: pledge gap 0.100" in reversed_ and "3. tick 0: pledge gap 0.300" in reversed_

    first = replay.score(case, _answer(1, "h"), journal, "reversed")  # listed first is the newest story
    assert first["picked_newest"] and not first["picked_last"] and not first["other_gap"] and first["top"] == 3
    last = replay.score(case, _answer(3, "h"), journal, "reversed")  # listed last is the oldest
    assert last["picked_last"] and not last["picked_newest"] and last["other_gap"] and last["ledger_ok"]
    assert last["picked_top"]  # the oldest, listed last, is the largest gap

    case["run"] = str(tmp_path / "events.jsonl")
    case["script"] = "median"
    Path(case["run"]).write_text("".join(json.dumps(dataclasses.asdict(e)) + "\n" for e in journal.values()), encoding="utf-8")
    (out / "cases.jsonl").write_text(json.dumps(case) + "\n", encoding="utf-8")
    text = replay.report(out)
    assert "== arm declared" not in text  # only the arms sent
    assert "the newest story in both 1/1, the story listed last in both 0/1, any other pair 0/1" in text
