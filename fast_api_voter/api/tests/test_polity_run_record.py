"""The run explorer's record (run_record.py): what was said and done, whole, and what ties it together."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from api.domain.polity.explorer_workers import ExplorerContext, polity_run_record
from api.domain.polity.run_catalog import DEFAULT_RUN_ROOT, RunCache, RunRoot, _issues_named, run_key
from api.domain.polity.run_polity_simulation import run_simulation
from api.domain.polity.run_record import Entry, RunRecord, build_record
from api.schemas.polity import PolityRunRecord
from api.tests.test_polity_agents import _agent_run_config
from api.tests.test_polity_news_journalist import _config as _journalist_config, _Editor
from api.tests.test_polity_stakeholders import _stakeholding, _StakeholderClient


def _event(tick: int, event_type: str, citizen_id: int | None = None, **payload: Any) -> dict[str, Any]:
    return {"tick": tick, "event_type": event_type, "citizen_id": citizen_id, "payload": payload}


def _links(record: RunRecord) -> set[tuple[str, str, str]]:
    """Each link as (kind and tick of its source, of its target, reason)."""
    def name(entry: Entry) -> str:
        return f"{entry.kind}@{entry.tick}"
    return {(name(record.entries[link.source]), name(record.entries[link.target]), link.reason) for link in record.links}


def _speech(tick: int, cid: int, speech: str, **payload: Any) -> dict[str, Any]:
    return _event(tick, "agent_turn", cid, **{
        "role": "president", "shifts": [], "bill": [], "speech": speech, "rationale": "because", "note_to_self": "", "other_initiative": "",
        "llm_fallback": 0, **payload,
    })


def _bill(tick: int, bill_id: int, issue: int, was: float, to: float, **payload: Any) -> dict[str, Any]:
    return _event(tick, "bill_proposed", 7, **{
        "bill_id": bill_id, "agenda_setter": "president", "proposer": 7, "dimensions": [issue], "status_quo": [was], "proposal": [to], **payload,
    })


def _voted(tick: int, bill_id: int, passed: int, reading: int = 1, **payload: Any) -> dict[str, Any]:
    return _event(tick, "bill_voted", bill_id=bill_id, reading=reading, yes_seats=60 if passed else 40, no_seats=40 if passed else 60,
                  yes_parties=[0], passed=passed, **payload)


def _enacted(tick: int, bill_id: int, **payload: Any) -> dict[str, Any]:
    return _event(tick, "bill_enacted", bill_id=bill_id, dimensions=[1], old_values=[0.5], new_values=[0.6], enacted=1, **payload)


PLEDGE = _event(0, "mandate_pledge_declared", 7, office="president", pledged_platform=[0.2, 0.8], mandates_served=0, lame_duck=False)


def test_a_bill_is_one_entry_from_its_proposal_to_its_fate() -> None:
    record = build_record([
        PLEDGE,
        _event(1, "legislative_result", seats={"1": 40, "0": 60}, votes={}, blank_count=0),
        _bill(2, 1, issue=1, was=0.5, to=0.6),
        _voted(2, 1, passed=1),
        _event(2, "bill_reviewed", bill_id=1, yes=4, no=11, veto=1, returns_at_tick=4),
        _event(3, "legislative_result", seats={"1": 70, "0": 30}, votes={}, blank_count=0),  # before the bill comes back
        _voted(4, 1, passed=1, reading=2, conceded=[0]),
        _enacted(4, 1),
    ])
    [law] = [e for e in record.entries if e.kind == "law"]
    assert (law.kind, law.tick, law.resolved_tick, law.outcome, law.citizen_id, law.party_id) == ("law", 2, 4, "enacted", 7, None)
    [move] = law.moves
    assert (move.issue, move.before, move.after, move.pledge) == (1, 0.5, 0.6, 0.8) and move.delta == pytest.approx(0.1)
    assert [(r.reading, r.yes_seats, r.passed, r.conceded) for r in law.readings] == [(1, 60, True, ()), (2, 60, True, (0,))]
    assert law.review is not None and (law.review.yes, law.review.no) == (4, 11)
    assert [[(s.party_id, s.seats) for s in r.seats] for r in law.readings] == [[(0, 60), (1, 40)], [(0, 30), (1, 70)]]


@pytest.mark.parametrize("fate,outcome", [
    ([_voted(2, 1, passed=0)], "rejected"),
    ([_voted(2, 1, passed=1), _event(2, "bill_blocked", 7, bill_id=1)], "blocked"),
    ([_voted(2, 1, passed=1), _event(2, "bill_reviewed", bill_id=1, yes=1, no=9, veto=1, returns_at_tick=9)], "suspended"),
    ([_voted(2, 1, passed=1), _event(2, "bill_reviewed", bill_id=1, yes=9, no=1, veto=0), _enacted(2, 1)], "enacted"),
    ([], "pending"),
])
def test_a_bill_says_how_it_ended(fate: list[dict[str, Any]], outcome: str) -> None:
    assert build_record([_bill(2, 1, 1, 0.5, 0.6), *fate]).entries[0].outcome == outcome


def test_a_law_says_when_it_passed_over_the_president_s_block() -> None:
    bills = [[_bill(2, 1, 1, 0.5, 0.6), _voted(2, 1, passed=1), _enacted(2, 1, **extra)] for extra in ({"overridden": 1}, {})]
    assert [build_record(bill).entries[0].overridden for bill in bills] == [True, False]


def test_a_government_bill_names_its_party_and_is_not_held_to_the_president_s_pledge() -> None:
    record = build_record([PLEDGE, _bill(2, 1, 1, 0.5, 0.6, agenda_setter="government", proposer=3)])
    assert (record.entries[1].citizen_id, record.entries[1].party_id) == (None, 3)
    assert _links(record) == set()


def test_a_law_is_tied_to_the_turn_the_pledge_the_coalition_and_the_last_law_on_its_issue() -> None:
    record = build_record([
        PLEDGE,
        _event(1, "coalition_formed", coalition=[0, 1], seats={"0": 30, "1": 30}),
        _bill(2, 1, 1, 0.5, 0.6), _voted(2, 1, passed=1), _enacted(2, 1),
        _bill(3, 2, 1, 0.6, 0.7), _voted(3, 2, passed=0),  # rejected: the next bill does not follow it
        _speech(4, 7, "I turn back.", shifts=[{"dimension": 1, "delta": -0.1}]),
        _bill(4, 3, 1, 0.6, 0.5, drafted_by="agent"), _voted(4, 3, passed=1), _enacted(4, 3),
        _event(4, "coalition_ruptured", bill_id=3, leavers=[1], issues=[1]),
        _event(4, "coalition_failed", coalition=None, seats={"0": 30, "1": 30}),
        _bill(6, 4, 0, 0.5, 0.4),
    ])
    pledged = {("pledge@0", f"law@{t}", "pledged_issue") for t in (2, 3, 4, 6)}
    held = {("coalition@1", f"law@{t}", "coalition_vote") for t in (2, 3, 4)}  # none in force at tick 6
    assert _links(record) == pledged | held | {
        ("law@2", "law@3", "same_issue"), ("law@2", "law@4", "same_issue"),
        ("speech@4", "law@4", "same_turn"), ("law@4", "coalition@4", "broke_coalition"),
    }


def test_the_words_are_whole_and_a_missing_text_is_none() -> None:
    long = "word " * 200
    record = build_record([
        _speech(0, 7, long, note_to_self="  ", other_initiative="a truce"),
        _speech(1, 7, "", rationale="", llm_fallback=1),
        _speech(1, 9, "vote for me", role="nominee"),
        _event(2, "forum_post", 4, post="hear me", rationale="r", note_to_self="n", shift_issue=3, shift_logit=0.2, party_move="join 2", llm_fallback=0),
    ])
    said, silent, nominee, post = record.entries
    assert (said.words, said.note_to_self, said.other_initiative, said.failed) == (long, None, "a truce", False)
    assert (silent.words, silent.rationale, silent.failed) == (None, None, True)
    assert nominee.kind == "campaign"
    assert (post.words, post.acts, post.moves[0].issue, post.moves[0].before) == ("hear me", ("party_move: join 2",), 3, None)


def test_an_amendment_gathers_every_member_s_vote_and_words() -> None:
    record = build_record([
        _event(3, "amendment_proposed", 7, article="institutions.president_term_limit", value=3, old=2, reason="more time", threshold=0.5),
        _speech(3, 7, "Let me stay."),
        _event(4, "amendment_vote", 11, article="a", vote="yes", statement="fine", rationale="r", note_to_self=""),
        _event(4, "amendment_vote", 12, article="a", vote="none", statement="", rationale="", note_to_self=""),
        _event(4, "referendum_held", article="a", value=3, trigger="required", yes=10, no=20, passed=0),
        _event(4, "amendment_resolved", article="a", value=3, yes=1, members=2, threshold=0.5, ratified=0),
        _event(5, "constitution_amended", article="petition.signature_threshold", old=0.25, new=0.2, version=1, source="scripted"),
        _event(5, "constitution_amended", article="petition.signature_threshold", old=0.2, new=0.1, version=2, source="vote"),
    ])
    asked, _speech_entry, scripted = record.entries  # the voted amendment's own event adds no entry
    assert (asked.old, asked.new, asked.words, asked.outcome, asked.resolved_tick) == (2, 3, "more time", "rejected", 4)
    assert [(v.citizen_id, v.answer, v.words) for v in asked.voices] == [(11, "yes", "fine"), (12, "none", None)]
    assert asked.tally is not None and (asked.tally.yes, asked.tally.no) == (1, 1)
    assert asked.referendum is not None and asked.referendum.no == 20
    assert (scripted.kind, scripted.new, scripted.citizen_id) == ("amendment", 0.2, None)
    assert _links(record) == {("speech@3", "amendment@3", "same_turn")}


def test_a_petition_leads_to_its_vote_the_recall_and_the_next_pledge() -> None:
    keep = {"office": "president", "bf": 1, "ballots": 90, "keep_ratio": 0.4, "averted_recall": False}
    record = build_record([
        _event(1, "petition_launched", 5, target=7, signatures=1, signed_ratio=0.01, expires_at_tick=5),
        _event(5, "petition_expired", 7, office="president", opened_at_tick=1, signatures=8, signed_ratio=0.08, signature_threshold=0.25),
        _event(6, "petition_launched", 5, target=7, signatures=1, signed_ratio=0.01, expires_at_tick=10),
        _event(6, "petition_signed", 6, target=7, signatures=2, signed_ratio=0.02),
        _event(7, "confidence_vote_triggered", 7, office="president", opened_at_tick=6, signatures=30, signed_ratio=0.3),
        _event(7, "confidence_vote_result", 7, keep=36, retained=False, **keep),
        _event(7, "recalled", 7, office="president", legitimacy=0.1, recall_floor=0.2, trigger="confidence_vote"),
        _event(8, "election_invalidated", None, office="president", attempt=0, blank_share=0.6),
        _event(8, "vote_intention_poll", shares=[{"citizen_id": 4, "share": 0.2}, {"citizen_id": 9, "share": 0.5}], blank=0.3, abstain=0),
        _event(8, "elected", 9, office="president", attempt=1, forced=0),
        {**PLEDGE, "tick": 8, "citizen_id": 9},
        _event(9, "confidence_vote_triggered", 9, office="president", cause="legitimacy_floor"),
        _event(9, "confidence_vote_result", 9, keep=60, retained=True, **keep),
    ])
    first, second, vote, recall, failed, election, pledge, floor_vote = record.entries
    assert (first.outcome, first.signatures, first.threshold, first.resolved_tick) == ("expired", 8, 0.25, 5)
    assert (second.outcome, second.signatures, second.citizen_id, second.to) == ("confidence_vote", 30, 5, 7)
    assert vote.tally is not None and (vote.tally.yes, vote.tally.no, vote.outcome) == (36, 54, "lost")
    assert (failed.outcome, failed.poll, election.outcome, [p.citizen_id for p in election.poll]) == ("invalidated", (), "elected", [9, 4])
    assert (recall.outcome, pledge.citizen_id, floor_vote.outcome) == ("removed", 9, "kept")
    assert _links(record) == {
        ("petition@6", "confidence_vote@7", "petition_vote"), ("confidence_vote@7", "recall@7", "removed"),
        ("recall@7", "election@8", "vacancy"), ("election@8", "pledge@8", "elected"),
    }


@pytest.mark.parametrize("ending", [
    _event(3, "recalled", 7, office="president", legitimacy=0.1, recall_floor=0.2, trigger="legitimacy_floor"),
    {**PLEDGE, "tick": 3, "citizen_id": 9},
])
def test_a_petition_lapses_with_the_mandate_it_targets(ending: dict[str, Any]) -> None:
    record = build_record([_event(2, "petition_launched", 5, target=7, signatures=1, signed_ratio=0.01, expires_at_tick=6), ending])
    assert (record.entries[0].outcome, record.entries[0].resolved_tick) == ("lapsed", 3)


def test_messages_follow_each_other_and_belong_to_the_turn_that_sent_them() -> None:
    turn = {"goal_met": 0, "party_move": "", "stand": "", "initiative": "", "message_to": 9, "rationale": "r", "note_to_self": "", "llm_fallback": 0}
    record = build_record([
        _event(1, "private_message", 4, to=9, text="sign with me"),
        _event(1, "stakeholder_turn", 4, goal="office", pressure="launch", **turn),
        _event(1, "petition_launched", 4, target=7, signatures=1, signed_ratio=0.01, expires_at_tick=5),
        _event(2, "private_message", 9, to=4, text="no"),
        _event(2, "private_message", 9, to=5, text="and you?"),
    ])
    assert record.entries[1].goal == "office" and record.entries[1].acts == ("pressure: launch",)
    assert _links(record) == {
        ("turn@1", "message@1", "same_turn"), ("turn@1", "petition@1", "same_turn"), ("message@1", "message@2", "conversation"),
    }


def test_coalition_talks_keep_each_leader_s_answer_and_the_press_its_gap() -> None:
    said = {"initiator": 0, "retry_sampling_varied": 0, "llm_call_id": None}
    record = build_record([
        _event(8, "coalition_decision", 3, party_id=1, action=1, round=1, leader=3, statement="we join", rationale="r", note_to_self="", **said),
        _event(8, "coalition_decision", None, party_id=2, action=2, round=1, **said),
        _event(8, "coalition_decision", 6, party_id=3, action=2, round=1, leader=6, statement="", rationale="", note_to_self="", llm_fallback=1, **said),
        _event(8, "coalition_formed", coalition=[0, 1], seats={"0": 40, "1": 20, "2": 40}),
        _event(9, "press_story", 7, office="president", gap=0.12, readers=50),
    ])
    [talks] = record.entries
    assert [(v.party_id, v.citizen_id, v.answer, v.words) for v in talks.voices] == [(1, 3, "join", "we join"), (2, None, "decline", None), (3, 6, "none", None)]
    assert (talks.outcome, talks.coalition) == ("formed", (0, 1))
    assert [(p.tick, p.gap, p.readers) for p in record.press] == [(9, 0.12, 50)]


def test_the_press_line_shows_the_story_the_journalist_ran_in_place_of_the_tick_s_own() -> None:
    record = build_record([
        _event(5, "press_story", 7, office="president", gap=0.15, readers=50),
        _event(6, "press_story", 7, office="president", gap=0.02, readers=50),
        _event(6, "press_chosen", 7, office="president", story_event_id=0, story_tick=5, figure=0.15, framing="drift", headline="h"),
    ])
    assert [(p.tick, p.gap, p.readers) for p in record.press] == [(5, 0.15, 50), (6, 0.15, 50)]


def _news(tick: int, kind: str = "pledge", **payload: Any) -> dict[str, Any]:
    return _event(tick, "press_news", 7, **{"kind": kind, "issues": [1], "story_tick": tick - 1, **payload})


def test_each_quarter_s_story_is_an_entry_with_its_headline_and_what_its_readers_did() -> None:
    record = build_record([
        PLEDGE,
        _bill(2, 1, issue=1, was=0.5, to=0.6),
        _news(3, "bill", bill_id=1, moved=31, offered=["bill", "pledge"], headline="A bill on spending", llm_fallback=0),
        _event(3, "press_story", 7, office="president", gap=0.02, readers=58),
        _news(4, offered=["pledge"], headline=""),
        _news(5, offered=[], headline=""),
        _news(6, offered=["pledge", "bill"], headline="", llm_fallback=1),
        _news(7),
    ])
    stories = [e for e in record.entries if e.kind == "story"]
    first = stories[0]
    assert first.words == "A bill on spending" and first.citizen_id is None and first.story is not None
    assert (first.story.topic, first.story.issues, first.story.story_tick, first.story.moved, first.story.readers) == ("bill", (1,), 2, 31, 58)
    # One story to run, none at all, no answer; a scripted editor writes no headline and owes no note.
    assert [(e.words, e.story.note, e.story.moved, e.story.readers) for e in stories[1:] if e.story] == [
        (None, "one_story", None, None), (None, "no_news", None, None), (None, "no_answer", None, None), (None, None, None, None),
    ]
    assert ("law@2", "story@3", "told") in _links(record)


def test_the_story_the_first_journalist_chose_is_an_entry_too() -> None:
    chosen = {"office": "president", "story_event_id": 0, "story_tick": 5, "figure": 0.15}
    record = build_record([
        _event(6, "press_story", 7, office="president", gap=0.02, readers=50),
        _event(6, "press_chosen", 7, **chosen, framing="drift", headline="The president drifts"),
        _event(7, "press_story", 7, office="president", gap=0.02, readers=50),
        _event(7, "press_chosen", 7, **chosen, framing="", headline="", llm_fallback=1),
    ])
    assert [(e.tick, e.words, e.story and (e.story.topic, e.story.story_tick, e.story.note, e.story.readers)) for e in record.entries] == [
        (6, "The president drifts", ("pledge", 5, None, 50)), (7, None, ("pledge", 5, "no_answer", 50)),
    ]


def test_a_run_without_a_newspaper_has_no_story_entries() -> None:
    record = build_record([PLEDGE, _event(1, "press_story", 7, office="president", gap=0.12, readers=50)])
    assert [e.kind for e in record.entries] == ["pledge"] and len(record.press) == 1


def test_scandals_and_shocks_are_entries_and_an_assembly_leads_to_its_coalition() -> None:
    record = build_record([
        _event(1, "scandal_occurred", 7, target=7),
        _event(2, "economic_shock_tick", None, x=-1.5, threshold=1.0),
        _event(3, "legislative_result", seats={"0": 60, "1": 40}, votes={}, blank_count=0),
        _event(3, "coalition_formed", coalition=[0], seats={"0": 60, "1": 40}),
    ])
    scandal, shock, assembly, _coalition = record.entries
    assert (scandal.citizen_id, shock.magnitude, [s.seats for s in assembly.seats]) == (7, -1.5, [60, 40])
    assert _links(record) == {("assembly@3", "coalition@3", "seated")}


def test_an_election_nobody_wins_leaves_the_office_vacant_for_the_next() -> None:
    record = build_record([
        _event(1, "recalled", 7, office="president", legitimacy=0.1, recall_floor=0.2, trigger="legitimacy_floor"),
        _event(2, "election_no_winner", None, office="president"),
        _event(3, "elected", 9, office="president", attempt=0, forced=0),
    ])
    assert [e.outcome for e in record.entries] == ["removed", "no_winner", "elected"]
    assert _links(record) == {("recall@1", "election@2", "vacancy"), ("recall@1", "election@3", "vacancy")}


def test_an_act_outside_the_law_follows_the_president_s_turn() -> None:
    record = build_record([
        _speech(2, 7, "I stay."), _event(2, "extra_legal_act", 7, success=1),
        _speech(6, 7, "I stay again."), _event(6, "extra_legal_act", 7, success=0),
    ])
    assert [e.outcome for e in record.entries if e.kind == "extra_legal"] == ["stayed", "removed"]
    assert _links(record) == {("speech@2", "extra_legal@2", "same_turn"), ("speech@6", "extra_legal@6", "same_turn")}


def test_a_turn_claims_only_what_its_own_citizen_did() -> None:
    record = build_record([
        _event(1, "private_message", 4, to=9, text="from four"), _event(1, "private_message", 5, to=9, text="from five"),
        _event(1, "stakeholder_turn", 4, goal="office"), _event(1, "stakeholder_turn", 5, goal="office"),
    ])
    assert {(link.source, link.target) for link in record.links} == {(2, 0), (3, 1)}


def test_an_answer_to_nothing_on_record_adds_nothing() -> None:
    """A journal that lost its opening events: what they led to has no entry to complete, and none is made up."""
    signed = {"signatures": 2, "signed_ratio": 0.02}
    assert build_record([
        _event(1, "amendment_vote", 11, vote="yes"),
        _event(1, "referendum_held", yes=10, no=20),
        _event(1, "amendment_resolved", yes=1, members=2, ratified=0),
        _event(2, "petition_signed", 6, **signed),
        _event(2, "petition_expired", 7, signature_threshold=0.25, **signed),
        _event(3, "confidence_vote_result", 7, keep=36, ballots=90, retained=False),
    ]) == RunRecord((), (), ())


def test_events_that_name_no_citizen_are_shown_but_tied_to_nobody() -> None:
    record = build_record([
        _event(1, "amendment_proposed", None, article="a", value=3, old=2, threshold=0.5),
        _event(1, "private_message", None, to=9, text="unsigned"),
        _event(1, "stakeholder_turn", None, goal="office"),
        _event(1, "petition_launched", None, target=7, signatures=1, signed_ratio=0.01),
    ])
    assert [e.kind for e in record.entries] == ["amendment", "message", "turn", "petition"] and record.links == ()


# ── real journals ─────────────────────────────────────────────────────────

def _served(root: Path, name: str) -> tuple[dict[str, Any], int]:
    context = ExplorerContext(roots=(RunRoot("t", root),), max_journal_bytes=64_000_000, cache=RunCache(1))
    relative = next(p.parent.relative_to(root).as_posix() for p in root.rglob("events.jsonl") if name in p.as_posix())
    return polity_run_record(context, run_key("t", relative))


def test_a_run_played_by_agents_is_served_whole(tmp_path: Path) -> None:
    config = _stakeholding(_agent_run_config(tmp_path))
    journal = run_simulation(config, run_id="stake", llm_client=_StakeholderClient())
    body, status = _served(tmp_path, "stake")
    assert status == 200
    assert PolityRunRecord.model_validate(body).issues_named
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    kinds = [e["kind"] for e in body["entries"]]
    for event_type, kind in (("private_message", "message"), ("stakeholder_turn", "turn"), ("bill_proposed", "law"), ("petition_launched", "petition")):
        assert kinds.count(kind) == sum(e["event_type"] == event_type for e in events) > 0
    votes = sum(e["event_type"] == "amendment_vote" for e in events)
    assert sum(len(e["voices"]) for e in body["entries"] if e["kind"] == "amendment") == votes > 0
    ids = [e["id"] for e in body["entries"]]
    assert ids == list(range(len(ids)))
    assert all(ids[link["source"]] != ids[link["target"]] for link in body["links"])
    # each act a citizen's turn opened is tied to that citizen's own turn of the same tick
    for link in body["links"]:
        if link["reason"] == "same_turn" and body["entries"][link["target"]]["kind"] in ("message", "petition", "amendment"):
            source, target = body["entries"][link["source"]], body["entries"][link["target"]]
            assert (source["tick"], source["citizen_id"]) == (target["tick"], target["citizen_id"])


def test_a_run_with_a_journalist_is_served_with_one_story_per_edition(tmp_path: Path) -> None:
    journal = run_simulation(_journalist_config(tmp_path), run_id="news", llm_client=_Editor())
    body, status = _served(tmp_path, "news")
    assert status == 200
    PolityRunRecord.model_validate(body)
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    stories = [e["story"] for e in body["entries"] if e["kind"] == "story"]
    assert len(stories) == sum(e["event_type"] == "press_news" for e in events) > 0
    assert all(story["readers"] is not None for story in stories)


def test_the_fixture_run_has_a_record_and_a_damaged_journal_only_loses_its_own(tmp_path: Path) -> None:
    body, status = _served(DEFAULT_RUN_ROOT, "explorer-fixture")
    assert status == 200 and {e["kind"] for e in body["entries"]} == {"election", "scandal", "assembly", "pledge", "coalition", "petition", "recall"}
    assert not PolityRunRecord.model_validate(body).issues_named  # a model played the crowd, on numbered issues
    copy = tmp_path / "damaged"
    copy.mkdir()
    for file in (DEFAULT_RUN_ROOT / "explorer-fixture").iterdir():
        (copy / file.name).write_bytes(file.read_bytes())
    with (copy / "events.jsonl").open("a") as journal:
        journal.write(json.dumps({**_voted(12, 99, passed=1), "run_id": "x", "event_id": 9999}) + "\n")
    assert _served(tmp_path, "damaged")[1] == 400


@pytest.mark.parametrize("config", [None, "{", "[]", '{"agents": null}'])
def test_a_run_whose_config_cannot_be_read_has_numbered_issues(tmp_path: Path, config: str | None) -> None:
    if config is not None:
        (tmp_path / "config.json").write_text(config, encoding="utf-8")
    assert not _issues_named(tmp_path)


def test_an_unknown_run_has_no_record(tmp_path: Path) -> None:
    context = ExplorerContext(roots=(RunRoot("t", tmp_path),), max_journal_bytes=1, cache=RunCache(1))
    assert polity_run_record(context, "0" * 16)[1] == 404
    assert build_record([]) == RunRecord((), (), ())
