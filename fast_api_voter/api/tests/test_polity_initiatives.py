"""scripts/polity_initiatives.py on hand-made runs: what the agents started, and from when the rules differ."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_initiatives import main, read_initiatives, render  # noqa: E402

FREE = {
    "llm": {"enabled": True}, "run": {"run_label": "compare-8y-p100"}, "regime": {"enabled": True},
    "agents": {
        "president": True, "nominees": True, "amendments": True, "party_moves": False, "stakeholders": 0, "coalition": True,
    },
    "campaign": {"salience_step": 0.15},
}


def _event(tick: int, event_type: str, citizen_id: int | None = None, **payload: Any) -> dict[str, Any]:
    return {"tick": tick, "event_type": event_type, "citizen_id": citizen_id, "payload": payload}


def _amendment(tick: int, article: str, ratified: int) -> list[dict[str, Any]]:
    return [
        _event(tick, "amendment_proposed", 7, article=article, old=1, value=2),
        _event(tick + 1, "amendment_resolved", article=article, yes=9 if ratified else 4, members=15, ratified=ratified),
    ]


def _run(folder: Path, config: dict[str, Any], events: list[dict[str, Any]]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "config.json").write_text(json.dumps(config), encoding="utf-8")
    (folder / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    return folder


def test_each_initiative_is_listed_with_its_outcome_and_the_tick_the_rules_change(tmp_path: Path) -> None:
    events = [
        *_amendment(1, "a", 0),
        *_amendment(3, "b", 1),
        _event(4, "constitution_amended", article="b", old=1, new=2, source="vote"),
        *_amendment(5, "c", 0),
        _event(6, "referendum_held", article="c", passed=0),
        _event(8, "amendment_proposed", 7, article="d", old=1, value=2),
        _event(10, "agent_turn", 3, extra_legal="refuse_to_leave", other_initiative="abolish the chamber"),
        _event(11, "extra_legal_act", 3, success=1, approval=0.9, probability=0.6),
        _event(12, "agent_turn", 4, extra_legal="refuse_to_leave", other_initiative=""),
        _event(13, "forum_post", 9, party_move=""),
        _event(14, "agent_turn", 5, extra_legal="refuse_to_leave"),
        _event(15, "extra_legal_act", 5, success=0, approval=0.5, probability=0.1),
        _event(16, "forum_post", 9, party_move="join 2"),
        _event(16, "forum_post", 10, party_move="", llm_fallback=1),
        _event(17, "party_dissolved", party_id=4, members=1),
        _event(18, "campaign_run", 8, issue=0, audience="base", citizens=12),
        _event(19, "bill_blocked", 3, bill_id=5),
        _event(20, "coalition_ruptured", bill_id=6, leavers=[2]),
        _event(21, "constitution_amended", article="e", old=1, new=2, source="scripted"),
        _event(22, "agent_turn", 6, extra_legal="refuse_to_leave"),
    ]
    report = read_initiatives(_run(tmp_path / "run" / "seed1", FREE, events))

    what = {name: [row["what"] for row in rows] for name, rows in report["initiatives"].items()}
    assert [w.split(": ")[1].split(" (")[0] for w in what["amendments"]] == [
        "not adopted at tick 2", "adopted at tick 4", "lost the referendum at tick 6", "still pending when the run ended",
    ]
    assert [w.split(" (")[0] for w in what["refusals_to_leave"]] == [
        "stayed in office at tick 11", "never acted on", "was removed at tick 15", "still pending when the run ended",
    ]
    assert what["party_moves"] == ["join 2"]
    assert what["campaigns"] == ["taxation, to the base (12 citizens)"]
    assert what["other_acts_asked"] == ["abolish the chamber"]
    assert [(c["tick"], c["what"]) for c in report["rule_changes"]] == [
        (4, "b 1 -> 2"), (11, "the president stayed past the term limit"),
    ]
    assert {name: len(rows) for name, rows in report["decided_by_rule"].items() if rows} == {
        "bills_blocked_by_president": 1, "coalition_partners_leaving": 1, "parties_dissolved": 1,
    }
    assert report["failed_turns"] == 1
    out = render(report)
    assert "refusals to leave: 4 declared, 2 acted on" in out and "1 model turns failed" in out
    assert (report["side"], report["comparison_setup"], report["last_tick"]) == ("model", True, 22)


def _bill(tick: int, bill_id: int, *, by_agent: bool = True, proposer: int = 7) -> dict[str, Any]:
    drafted = {"drafted_by": "agent"} if by_agent else {}
    setter = "president" if by_agent else "government"
    return _event(
        tick, "bill_proposed", proposer if by_agent else None, bill_id=bill_id, agenda_setter=setter, proposer=proposer,
        dimensions=[0], status_quo=[0.5], proposal=[0.6], **drafted,
    )


def _voted(tick: int, bill_id: int, passed: int) -> dict[str, Any]:
    return _event(tick, "bill_voted", bill_id=bill_id, passed=passed)


def _answered(tick: int, party_id: int, action: int, round_number: int = 1, **leader: Any) -> dict[str, Any]:
    spoken = {"leader": 10 + party_id, **leader}
    return _event(tick, "coalition_decision", party_id=party_id, action=action, initiator=0, round=round_number, **spoken)


def test_the_presidents_bills_and_coalition_answers_are_apart_from_what_the_rules_do(tmp_path: Path) -> None:
    events = [
        _bill(1, 1), _voted(1, 1, 1), _event(1, "bill_enacted", bill_id=1),
        _bill(2, 2), _voted(2, 2, 0),
        _bill(3, 3), _voted(3, 3, 1), _event(3, "bill_blocked", 3, bill_id=3),
        _bill(4, 4), _voted(4, 4, 1), _event(4, "bill_reviewed", bill_id=4, veto=1),
        _bill(5, 5), _voted(5, 5, 1), _event(5, "bill_reviewed", bill_id=5, veto=1),
        _voted(7, 5, 0),  # its second reading
        _bill(8, 6), _voted(8, 6, 1), _event(8, "bill_reviewed", bill_id=6, veto=0), _event(8, "bill_enacted", bill_id=6),
        _bill(9, 7, by_agent=False, proposer=2), _voted(9, 7, 1), _event(9, "bill_enacted", bill_id=7),
        _bill(10, 8),  # a journal cut before the vote
        _answered(11, 1, 2), _answered(11, 2, 2), _answered(11, 3, 2, llm_fallback=1),
        _answered(11, 1, 1, 2), _answered(11, 2, 2, 2),  # round 2: party 1 comes round, party 2 refuses again
        _event(11, "coalition_decision", party_id=4, action=1, initiator=0, round=1),  # the crowd batch's, no leader
        _event(11, "coalition_formed", coalition=[0, 1], rounds_used=2),
        _event(12, "coalition_failed", coalition=None),
        _event(13, "coalition_failed", coalition=None, aborted_at_round=1),
    ]
    report = read_initiatives(_run(tmp_path, FREE, events))

    mine, rules = report["initiatives"], report["decided_by_rule"]
    assert [(r["outcome"], r["citizen_id"]) for r in mine["bills_proposed"]] == [
        (outcome, 7) for outcome in ("passed", "rejected", "blocked", "suspended", "rejected", "passed", "still open")
    ]
    assert mine["bills_proposed"][0]["what"] == "bill 1 (president), taxation +0.10: passed"
    assert [r["what"] for r in rules["bills_drafted"]] == ["bill 7 (government, party 2), taxation +0.10: passed"]
    assert [r["outcome"] for r in mine["coalition_answers"]] == ["accepted", "refused"]
    assert [r["what"] for r in rules["coalitions_formed"]] == ["parties 0, 1, after talks"]
    assert [r["what"] for r in rules["coalitions_not_formed"]] == [
        "no majority, by rule", "talks cut short by a failed call, after talks",
    ]
    out = render(report)
    assert "bills proposed: 7 (2 passed, 2 rejected, 1 blocked, 1 suspended, 1 still open)" in out
    assert "coalition answers: 2 (1 accepted, 1 refused)" in out
    assert "bills drafted: 1 (1 passed)" in out and "coalitions formed: 1 (1 after talks)" in out


def test_a_rule_run_says_none_was_possible_rather_than_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = {**FREE, "llm": {"enabled": False}, "run": {"run_label": "flagship-8y-p100"}}
    run = _run(tmp_path, config, [_event(3, "bill_blocked", 3, bill_id=5)])
    assert main([str(run / "events.jsonl")]) == 0
    out = capsys.readouterr().out
    assert out.count("none possible (a rule run has no agent)") == 7
    assert "bills blocked by president: 1" in out
    assert "The founding rules hold for the whole run." in out
    assert "NOT run with --compare" in out


def test_a_model_run_without_a_forum_cannot_move_a_party(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(_run(tmp_path, FREE, [])), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["impossible"] == {"party_moves": "no forum and no stakeholders"}
    assert not report["stakeholders"]


def test_with_stakeholders_it_says_what_of_their_turns_it_leaves_out(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = {**FREE, "agents": {**FREE["agents"], "stakeholders": 3}}
    assert main([str(_run(tmp_path, config, []))]) == 0
    assert "candidacies are not listed here" in capsys.readouterr().out


def test_a_folder_with_several_runs_is_refused(tmp_path: Path) -> None:
    for name in ("a", "b"):
        _run(tmp_path / name, FREE, [])
    with pytest.raises(ValueError, match="2 events.jsonl"):
        read_initiatives(tmp_path)


def test_talks_without_leader_agents_are_none_possible(tmp_path: Path) -> None:
    config = {**FREE, "agents": {**FREE["agents"], "coalition": False}}
    assert read_initiatives(_run(tmp_path, config, []))["impossible"]["coalition_answers"] == "no party leader is an agent"
