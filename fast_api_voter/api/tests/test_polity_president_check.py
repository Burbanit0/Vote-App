"""OBS-049, 056 and 057's numbers come from scripts/check_observations.py president: its reading of a journal, on a small one."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_observations.py"


def _event(event_id: int, tick: int, kind: str, payload: dict, citizen: int | None = None) -> str:
    return json.dumps({"event_id": event_id, "tick": tick, "event_type": kind, "citizen_id": citizen, "payload": payload}) + "\n"


def _president(run: Path) -> list[str]:
    return subprocess.run([sys.executable, str(SCRIPT), "president", str(run)], capture_output=True, text=True,
                          check=True).stdout.splitlines()


def test_president_joins_bills_by_id_skips_government_bills_and_pairs_each_amendment_with_its_tally(tmp_path: Path) -> None:
    lines = [
        _event(1, 0, "elected", {"office": "president", "attempt": 0}, 7),
        _event(2, 0, "vote_intention_poll", {"shares": [{"citizen_id": 1, "share": 0.4}, {"citizen_id": 2, "share": 0.3}]}),
        # bill 1: the president's, voted at tick 2 and again at tick 3 (second reading: no bill_proposed that tick)
        _event(3, 2, "bill_proposed", {"agenda_setter": "president", "bill_id": 1, "proposer": 7}, 7),
        _event(4, 2, "bill_voted", {"bill_id": 1, "passed": 0, "yes_parties": [1], "yes_seats": 20, "reading": 1}),
        _event(5, 3, "bill_voted", {"bill_id": 1, "passed": 1, "yes_parties": [0], "yes_seats": 60, "reading": 2}),
        _event(13, 2, "agent_turn", {"bill": [{"delta": 0.1, "dimension": 0}], "rationale": "low-risk coalition bill"}, 7),
        # bill 2: the government's, proposed by a party id: not the president's, so not counted
        _event(6, 3, "bill_proposed", {"agenda_setter": "government", "bill_id": 2, "proposer": 0}),
        _event(7, 3, "bill_voted", {"bill_id": 2, "passed": 1, "yes_parties": [0], "yes_seats": 60, "reading": 1}),
        # one amendment proposed twice on one article, answered twice; a third proposal still pending
        _event(8, 1, "amendment_proposed", {"article": "a", "value": 1, "reason": "approval remains high"}, 7),
        _event(9, 2, "amendment_resolved", {"article": "a", "value": 1, "yes": 2, "members": 15, "ratified": 0}),
        _event(10, 4, "amendment_proposed", {"article": "a", "value": 1}, 7),
        _event(11, 5, "amendment_resolved", {"article": "a", "value": 1, "yes": 9, "members": 15, "ratified": 0}),
        _event(12, 6, "amendment_proposed", {"article": "a", "value": 2}, 7),  # a new value: not a repeat
    ]
    run = tmp_path / "run"
    run.mkdir()
    (run / "events.jsonl").write_text("".join(lines), encoding="utf-8")
    census = [{"tick": 0, "citizen_id": 7, "party_affiliation": 0}]  # a census exists: the president is in party 0
    (run / "snapshots.jsonl").write_text("".join(json.dumps(row) + "\n" for row in census), encoding="utf-8")
    # the repeat's prompt (tick 4) printed the rejection
    shown = '- t2 amendment_resolved: {"article": "a", "value": 1, "ratified": 0}'
    prompts = [{"blob": "u", "text": f"Recent public events:\n{shown}"}, {"call_id": "c", "user": "u"}]
    (run / "llm_prompts.jsonl").write_text("".join(json.dumps(row) + "\n" for row in prompts), encoding="utf-8")
    call = {"call_id": "c", "kind": "decision", "decision_type": "president_turn", "tick": 4, "unit_ids": [7]}
    (run / "llm_calls.jsonl").write_text(json.dumps(call) + "\n", encoding="utf-8")
    out = _president(run)
    assert "      e10 repeats a rejected value; rejection in the prompt: yes" in out
    assert "  1 of 3 proposals repeat a rejected value; rejection in the prompt: yes 1, no 0, n/a 0" in out
    prompts[0]["text"] = shown.replace('"value": 1', '"value": 2')  # another value's rejection is not this one's
    (run / "llm_prompts.jsonl").write_text("".join(json.dumps(row) + "\n" for row in prompts), encoding="utf-8")
    assert "      e10 repeats a rejected value; rejection in the prompt: no" in _president(run)
    assert "    0   7 1 False" in out  # the poll's leader was citizen 1; the winner was not in the poll
    assert "    1   2 7 0 0 [1] False" in out  # first reading: party 0 did not vote yes
    assert out.count("      reason: low-risk coalition bill") == 2  # the drafting turn's reason, under both readings
    assert "    1   3 7 0 1 [0] True" in out  # second reading: matched by bill id, not lost for want of a proposal that tick
    assert not any(line.split()[:1] == ["2"] for line in out)  # the government's bill is not the president's
    assert "  the proposer's party voted yes on 1 of 2 votes with a known party" in out
    assert "      e8 reason: approval remains high" in out  # the stated reason is printed under its proposal
    assert "      e10 reason: n/a" in out  # a proposal with no reason says so
    assert ("  a: (e8 t1 c7) 1 -> 2/15 ratified=0, (e10 t4 c7) 1 -> 9/15 ratified=0, (e12 t6 c7) 2 -> pending") in out


def test_president_reads_a_run_without_a_poll_or_a_census(tmp_path: Path) -> None:
    run = tmp_path / "run"
    run.mkdir()
    lines = [_event(1, 0, "elected", {"office": "president", "attempt": 0}, 7),
             _event(2, 1, "bill_proposed", {"agenda_setter": "president", "bill_id": 1, "proposer": 7}, 7),
             _event(3, 1, "bill_voted", {"bill_id": 1, "passed": 0, "yes_parties": [1], "yes_seats": 10, "reading": 1})]
    (run / "events.jsonl").write_text("".join(lines), encoding="utf-8")
    out = _president(run)
    assert "    0   7 n/a n/a" in out  # no poll: not "the winner was missing from it"
    assert "    1   1 7 None 0 [1] n/a" in out  # no census: the party is unknown, not a "no"
    assert "  the proposer's party voted yes on 0 of 0 votes with a known party" in out
