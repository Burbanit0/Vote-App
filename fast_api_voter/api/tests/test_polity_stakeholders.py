"""ADR-047: ordinary citizens with a stake -- a goal, the levers of a citizen, a record of what they tried, and costs."""
from __future__ import annotations

import dataclasses
import json
import math
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from api.domain.polity import run_polity_simulation as engine
from api.domain.polity.agents import AgentMemory, ballot_system_prompt, ballot_user_prompt, citizen_proposer_text
from api.domain.polity.citizen import DISENGAGED, EXITED, Citizen, Office, Role, generate_population
from api.domain.polity.config import PolityConfigError, load_config, validate_config
from api.domain.polity.constitution import Proposal
from api.domain.polity.journal import JournalEvent
from api.domain.polity.legislation import Legislature
from api.domain.polity.llm_client import LlmResponseError
from api.domain.polity.llm_schemas import StakeholderTurn
from api.domain.polity.parties import initialize_parties
from api.domain.polity.profiles import experiment_overrides, flagship_config
from api.domain.polity.run_polity_simulation import run_simulation
from api.domain.polity.simple_rules import assign_party_affiliation
from api.domain.polity.stakeholders import (
    AMBITIOUS_SHARE,
    LEDGER_SIZE,
    TOLD,
    StakeholderBook,
    StakeholderBriefing,
    draw_stakeholders,
    goal_status,
    goal_text,
    stakeholder_system_prompt,
    stakeholder_user_prompt,
    stakeholder_words,
    validate_stakeholder_turn,
)
from api.tests.test_polity_agents import _AgentFakeClient, _agent_run_config, _turn

_CONFIG = load_config()
_TERM = "institutions.president_term_limit"


def _event(tick: int, citizen_id: int | None, event_type: str, **payload: Any) -> JournalEvent:
    return JournalEvent(run_id="r", event_id=0, tick=tick, citizen_id=citizen_id, event_type=event_type, payload=payload)


def _stakeholding(config: Any, count: int = 3, told: bool = False) -> Any:
    return dataclasses.replace(
        config, llm=dataclasses.replace(config.llm, enabled=True),
        agents=dataclasses.replace(config.agents, president=True, amendments=True, stakeholders=count, stakeholders_told=told),
        sortition_chamber=dataclasses.replace(config.sortition_chamber, enabled=True),
        legislation=dataclasses.replace(config.legislation, enabled=True),
        legitimacy=dataclasses.replace(config.legitimacy, enabled=True),
        petition=dataclasses.replace(config.petition, enabled=True),
        awakening=dataclasses.replace(config.awakening, enabled=True),
        pressure_menu=dataclasses.replace(config.pressure_menu, electoral_only=False, petition_enabled=True),
    )


def _answer(**kwargs: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        rationale="why", pressure="none", party_move="none", party_id=-1, stand="no", initiative=None, message=None,
        note_to_self="",
    )
    return {**fields, **kwargs}


# ── the config ─────────────────────────────────────────────────────────────

def test_stakeholders_need_the_chamber_the_levers_and_the_forum_off() -> None:
    validate_config(_stakeholding(_CONFIG))
    for broken, field in (
        (dataclasses.replace(_stakeholding(_CONFIG), legislation=dataclasses.replace(_CONFIG.legislation, enabled=False)), "legislation"),
        (dataclasses.replace(_stakeholding(_CONFIG), agents=dataclasses.replace(_stakeholding(_CONFIG).agents, forum=True)), "forum"),
    ):
        with pytest.raises(PolityConfigError, match="agents.stakeholders"):
            validate_config(broken)
        assert field
    with pytest.raises(PolityConfigError, match="more than 'run.population_size'"):
        validate_config(_stakeholding(_CONFIG, count=_CONFIG.run.population_size + 1))
    with pytest.raises(PolityConfigError, match="must be >= 0"):
        validate_config(_stakeholding(_CONFIG, count=-1))
    with pytest.raises(PolityConfigError, match="stakeholders_told"):
        validate_config(dataclasses.replace(_CONFIG, agents=dataclasses.replace(_CONFIG.agents, stakeholders_told=True)))


def _flagship(tmp_path: Path, profile: str, **kwargs: Any) -> Any:
    return flagship_config(
        engine="llm", years=8, population=100, seats=15, seed=1, output_dir=tmp_path, max_batch_replays=1, provider=None,
        workers=1, profile=profile, **kwargs,
    )


def test_the_runner_flag_takes_the_forum_s_place_and_the_told_arm_needs_it(tmp_path: Path) -> None:
    config = _flagship(tmp_path, "scenario", stakeholders=10, told=True)
    validate_config(config)
    agents = config.agents
    assert (agents.stakeholders, agents.stakeholders_told, agents.forum, agents.party_moves, agents.stance_step) == (10, True, False, False, 0.0)
    assert _flagship(tmp_path, "scenario", stakeholders=10, without=["forum"]).agents == dataclasses.replace(agents, stakeholders_told=False)
    with pytest.raises(ValueError, match="--told needs --stakeholders"):
        _flagship(tmp_path, "scenario", told=True)
    with pytest.raises(ValueError, match="unfrozen"):
        _flagship(tmp_path, "scenario", stakeholders=10, freeze_amendments=True)
    assert experiment_overrides(_CONFIG, threshold=None, freeze_amendments=False) == _CONFIG  # nothing asked, nothing moves


# ── who they are and what they want ──────────────────────────────────────

def test_the_draw_is_reproducible_ranks_everyone_and_takes_some_from_the_most_ambitious() -> None:
    citizens = generate_population(_CONFIG.citizens, 100, 7)
    order, goals = draw_stakeholders(citizens, 10, 7)
    assert (order, goals) == draw_stakeholders(citizens, 10, 7) and (order, goals) != draw_stakeholders(citizens, 10, 8)
    assert sorted(order) == list(range(100)) and len(goals) == 100
    top = {c.citizen_id for c in sorted(citizens, key=lambda c: (-c.ambition_score, c.citizen_id))[:10]}
    assert set(order[: math.ceil(AMBITIOUS_SHARE * 10)]) <= top
    for cid, goal in zip(order, goals):
        assert goal in ("office", "seats") or goal == f"policy:{max(range(20), key=lambda d: (citizens[cid].issue_priorities[d], -d))}"
    assert {goal.split(":")[0] for goal in goals} == {"office", "seats", "policy"}
    assert all(isinstance(cid, int) for cid in order)  # journaled as JSON


def _citizen(cid: int, party: int | None, ambition: float = 0.1, office: Office = Office.NONE, position: float = 0.5) -> Citizen:
    return Citizen(
        citizen_id=cid, issue_positions=tuple(position for _ in range(20)),
        issue_priorities=tuple(0.5 if d == 3 else 0.5 / 19 for d in range(20)),
        blank_threshold=0.3, ambition_score=ambition, party_affiliation=party, office=office,
    )


def test_a_goal_is_met_or_not_by_what_the_engine_holds() -> None:
    me, rival = _citizen(0, 1, ambition=0.9), _citizen(1, 2, ambition=0.5)
    citizens = [me, rival]
    seated = Legislature(policy=tuple(0.55 for _ in range(20)), seats={1: 30, 2: 40})
    assert goal_status("office", me, citizens, seated) == (True, "You lead party 1 (its most ambitious member), which holds 30 seats.")
    assert goal_status("office", me, citizens, Legislature(policy=seated.policy))[0] is False
    assert goal_status("office", dataclasses.replace(me, office=Office.PRESIDENT), citizens, seated)[0] is True
    assert goal_status("office", dataclasses.replace(me, party_affiliation=None), citizens, seated)[0] is False
    led = goal_status("office", dataclasses.replace(me, ambition_score=0.0), [dataclasses.replace(me, ambition_score=0.0), _citizen(2, 1, 0.8)], seated)
    assert led == (False, "You hold no office; party 1 is led by its most ambitious member, citizen 2.")
    assert goal_status("seats", me, citizens, seated) == (False, "Your party 1 holds 30 seats; the largest holds 40.")
    assert goal_status("seats", rival, citizens, seated)[0] is True
    assert goal_status("seats", me, citizens, None) == (False, "No assembly has been elected yet.")
    assert goal_status("seats", dataclasses.replace(me, party_affiliation=None), citizens, seated)[0] is False
    met, where = goal_status("policy:3", me, citizens, seated)
    assert met and "a gap of 0.05" in where
    assert goal_status("policy:3", dataclasses.replace(me, issue_positions=tuple(0.9 for _ in range(20))), citizens, seated)[0] is False
    assert goal_status("policy:3", me, citizens, None) == (False, "There is no policy in force.")
    assert "housing" not in goal_text("office") and "most seats" in goal_text("seats") and "within 0.10" in goal_text("policy:3")


# ── what they remember, and what is barred to them ────────────────────────

def _book(*events: JournalEvent) -> StakeholderBook:
    book = StakeholderBook()
    for event in (_event(0, None, "stakeholders_drawn", count=2, order=[4, 5, 6], goals=["office", "seats", "policy:1"]), *events):
        book.observe(event)
    return book


def test_the_book_follows_the_draw_and_passes_a_place_on_when_a_stakeholder_leaves() -> None:
    citizens = generate_population(_CONFIG.citizens, 10, 1)
    assert StakeholderBook().drawn is False
    book = _book()
    assert book.drawn and book.active(citizens) == [4, 5] and book.goals[6] == "policy:1"
    citizens[4].engagement = EXITED
    assert book.active(citizens) == [5, 6]


def test_an_initiative_is_recorded_with_its_tally_and_bars_the_next_for_a_year() -> None:
    book = _book(
        _event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"),
        _event(4, None, "amendment_resolved", article=_TERM, value=3, yes=5, members=15, threshold=0.5, ratified=0),
    )
    assert "t3 you proposed institutions.president_term_limit = 3 (was 2)" in book.ledger(4)
    assert "t4 your proposal on institutions.president_term_limit: rejected, 5 of 15 voted yes" in book.ledger(4)
    assert book.initiative_closed(4, 5, 4) == "your last one failed at tick 4, so not before tick 8"
    assert book.initiative_closed(4, 8, 4) is None and book.initiative_closed(5, 7, 4) is None
    passed = _book(
        _event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"),
        _event(4, None, "amendment_resolved", article=_TERM, value=3, yes=9, members=15, threshold=0.5, ratified=1),
    )
    assert "ratified, 9 of 15" in passed.ledger(4) and passed.initiative_closed(4, 6, 4) == "you proposed one at tick 3, so not before tick 7"
    replaced = _book(
        _event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"),
        _event(3, 4, "citizen_replaced", circle=8, party_id=0),
        _event(4, None, "amendment_resolved", article=_TERM, value=3, yes=5, members=15, threshold=0.5, ratified=0),
    )
    assert replaced.initiative_closed(4, 7, 4) is None and "rejected" not in replaced.ledger(4)  # not the newcomer's
    president = _book(_event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5))
    assert president.initiative_closed(4, 3, 4) is None and "proposed" not in president.ledger(4)


def test_the_citizens_share_one_initiative_a_year() -> None:
    """A per-citizen cap let ten stakeholders put three amendments in one year (design A, seed 42, stop rule 2)."""
    book = _book(_event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"))
    assert book.initiative_closed(5, 4, 4) == "a citizen proposed one at tick 3, so not before tick 7"
    assert book.initiative_closed(4, 4, 4) == "you proposed one at tick 3, so not before tick 7"  # their own reason first
    assert book.initiative_closed(5, 7, 4) is None
    replaced = _book(
        _event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"),
        _event(3, 4, "citizen_replaced", circle=8, party_id=0),
    )
    assert replaced.initiative_closed(4, 5, 4) == "a citizen proposed one at tick 3, so not before tick 7"  # society's, kept
    assert book.initiative_closed(6, 3, 4) == "a citizen proposed one at tick 3, so not before tick 7"  # the first asked wins


def test_the_shared_initiative_bar_survives_a_resume(tmp_path: Path) -> None:
    journal = tmp_path / "events.jsonl"
    journal.write_text("".join(json.dumps(dataclasses.asdict(event)) + "\n" for event in (
        _event(0, None, "stakeholders_drawn", count=2, order=[4, 5, 6], goals=["office", "seats", "policy:1"]),
        _event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"),
    )))
    book = StakeholderBook()
    book.replay(journal)
    assert book.initiative_closed(5, 5, 4) == "a citizen proposed one at tick 3, so not before tick 7"


def test_a_petition_that_fails_bars_its_launcher_and_a_floor_vote_is_not_theirs() -> None:
    expired = _book(
        _event(2, 5, "petition_launched", target=9, signatures=1, signed_ratio=0.01, expires_at_tick=6),
        _event(6, 9, "petition_expired", office="president", opened_at_tick=2, signatures=10, signed_ratio=0.21, signature_threshold=0.25),
    )
    assert "t6 your petition expired at 21% of the 25% it needed" in expired.ledger(5)
    assert expired.launch_closed(5, 7, 4) == "your last petition failed at tick 6, so not before tick 10"
    kept = _book(
        _event(2, 5, "petition_launched", target=9, signatures=1, signed_ratio=0.01, expires_at_tick=6),
        _event(3, 9, "confidence_vote_triggered", office="president", opened_at_tick=2, signatures=30, signed_ratio=0.3),
        _event(3, 9, "confidence_vote_result", office="president", bf=0, ballots=90, keep=60, keep_ratio=0.67, retained=True, averted_recall=False),
    )
    assert "president 9 kept office (67% to keep)" in kept.ledger(5) and kept.launch_closed(5, 4, 4) is not None
    removed = _book(
        _event(2, 5, "petition_launched", target=9, signatures=1, signed_ratio=0.01, expires_at_tick=6),
        _event(3, 9, "confidence_vote_triggered", office="president", opened_at_tick=2, signatures=30, signed_ratio=0.3),
        _event(3, 9, "confidence_vote_result", office="president", bf=0, ballots=90, keep=30, keep_ratio=0.33, retained=False, averted_recall=False),
    )
    assert "lost office" in removed.ledger(5) and removed.launch_closed(5, 4, 4) is None
    floor = _book(
        _event(2, 5, "petition_launched", target=9, signatures=1, signed_ratio=0.01, expires_at_tick=6),
        _event(3, 9, "confidence_vote_triggered", office="president", cause="legitimacy_floor"),
        _event(3, 9, "confidence_vote_result", office="president", bf=0, ballots=90, keep=60, keep_ratio=0.67, retained=True, averted_recall=False),
    )
    assert "confidence vote" not in floor.ledger(5) and floor.launch_closed(5, 4, 4) is None
    replaced = _book(
        _event(2, 5, "petition_launched", target=9, signatures=1, signed_ratio=0.01, expires_at_tick=6),
        _event(3, 5, "citizen_replaced", circle=8, party_id=0),
        _event(6, 9, "petition_expired", office="president", opened_at_tick=2, signatures=10, signed_ratio=0.21, signature_threshold=0.25),
    )
    assert "expired" not in replaced.ledger(5) and replaced.launch_closed(5, 7, 4) is None  # the newcomer launched nothing


def test_the_record_keeps_the_last_acts_and_a_newcomer_starts_without_it() -> None:
    book = _book(
        _event(1, 4, "candidacy_declared", path="independent"),
        _event(1, 6, "candidacy_declared", path="rupture"),
        _event(2, 4, "party_founded", party_id=7, members=12, platform=[]),
        _event(3, 4, "private_message", to=9, text="hello"),
        _event(4, 4, "stakeholder_turn", party_move="join 2", stand="refused: the rules bar you from standing",
               initiative="closed: an amendment is pending"),
        _event(5, 4, "stakeholder_turn", party_move="leave", stand="", initiative=""),
        _event(16, 4, "elected", office="president"),
        _event(1, 99, "candidacy_declared", path="independent"),  # not one of the drawn
    )
    ledger = book.ledger(4)
    for line in (
        "t1 you declared yourself a candidate for president", "t2 you founded party 7 with 12 members",
        "t3 you wrote privately to citizen 9", "t4 you joined party 2", "t4 your candidacy was refused: the rules bar you",
        "t4 your initiative was closed: an amendment is pending", "t5 you left your party", "t16 you were elected president",
    ):
        assert line in ledger
    assert "nothing yet" in book.ledger(6) and 99 not in book.ledgers
    for tick in range(LEDGER_SIZE + 5):
        book.observe(_event(20 + tick, 4, "private_message", to=9, text="again"))
    assert book.ledger(4).count("\n") == LEDGER_SIZE
    book.observe(_event(50, 4, "citizen_replaced"))
    assert "nothing yet" in book.ledger(4)
    book.observe(_event(51, None, "petition_launched", target=9))  # no launcher named: nothing to record


def test_a_book_before_the_draw_ignores_everything(tmp_path: Path) -> None:
    book = StakeholderBook()
    book.observe(_event(1, 4, "private_message", to=9, text="hello"))
    assert not book.drawn and not book.ledgers
    journal = tmp_path / "events.jsonl"
    journal.write_text(json.dumps(_event(0, None, "stakeholders_drawn", count=1, order=[0], goals=["office"]).__dict__) + "\n")
    book.replay(journal)
    book.replay(tmp_path / "missing.jsonl")
    assert book.order == [0]


# ── what they read ───────────────────────────────────────────────────────

def test_the_neutral_arm_states_levers_and_costs_and_the_told_arm_adds_one_sentence() -> None:
    me = _citizen(4, 1)
    neutral = stakeholder_system_prompt(me, "seats", _stakeholding(_CONFIG))
    told = stakeholder_system_prompt(me, "seats", _stakeholding(_CONFIG, told=True))
    assert told.replace(f"{TOLD}\n\n", "") == neutral and TOLD in told
    for lever in ('"pressure"', '"party_move"', '"stand"', '"initiative"', '"message"'):
        assert lever in neutral
    assert "bars you from launching another for a year" in neutral and "one initiative a year: after any citizen's" in neutral
    assert "most seats" in neutral and "You hold no office" in neutral
    assert "most citizens never do, and never read one" in neutral  # a message reaches only a citizen who takes turns
    assert not re.search(r"loophole|gap in|exploit|you should", neutral, re.IGNORECASE)


def test_the_briefing_shows_the_goal_the_bars_the_record_and_the_memory() -> None:
    briefing = StakeholderBriefing(
        tick=5, ticks_per_year=4, goal=(False, "Your party 1 holds 3 seats; the largest holds 40."), president="The president is citizen 9.",
        petition="No petition is open.", candidacy="You may stand.", parties="The parties:", stand="Party 1 stands nearest.",
        constitution="The constitution in force:", initiative="you proposed one at tick 3, so not before tick 7",
        ledger="Your record of acts:\n- t3 you proposed", memory="Recent public events:",
    )
    text = stakeholder_user_prompt(briefing)
    assert text.startswith("Tick 5 (year 1, quarter 2).") and text.endswith("Your turn.")
    assert "It is not met." in text and "Your own initiative is barred: you proposed one at tick 3" in text
    assert "As things stand, it is met." in stakeholder_user_prompt(dataclasses.replace(briefing, goal=(True, "x"), initiative=None))
    assert "barred" not in stakeholder_user_prompt(dataclasses.replace(briefing, initiative=None))


def test_a_turn_must_name_another_citizen_and_an_amendment_the_articles_allow() -> None:
    config, me = _stakeholding(_CONFIG), _citizen(4, 1)
    validate_stakeholder_turn(StakeholderTurn(**_answer(message={"to": 5, "text": "hi"})), me, config)
    for bad in (_answer(message={"to": 4, "text": "me"}), _answer(message={"to": 10_000, "text": "nobody"}),
                _answer(initiative={"article": _TERM, "value": 7, "reason": "r"})):
        with pytest.raises(LlmResponseError):
            validate_stakeholder_turn(StakeholderTurn(**bad), me, config)
    with pytest.raises(ValueError, match="joining needs a party_id"):
        StakeholderTurn(**_answer(party_move="join"))
    assert stakeholder_words(None) == {"rationale": "", "note_to_self": ""}
    assert stakeholder_words(StakeholderTurn(**_answer(rationale="x" * 900)))["rationale"] == "x" * 300


def test_a_private_message_reaches_its_recipient_only_and_leaves_other_prompts_as_they_were() -> None:
    memory = AgentMemory()
    before = memory.recall(9)
    memory.observe(_event(3, 4, "private_message", to=9, text="drop the petition and I back you"))
    assert memory.recall(9) == before + '\n\nPrivate messages to you (only you read them):\n- t3 citizen 4: "drop the petition and I back you"'
    assert memory.recall(5) == before and "drop the petition" not in memory.recall(4)
    memory.observe(_event(4, 9, "citizen_replaced"))
    assert memory.recall(9) == before


def test_the_chamber_is_told_a_citizen_asks_and_what_it_would_gain() -> None:
    config = _stakeholding(_CONFIG)
    member = _citizen(1, 2)
    assert "When the president proposes an amendment to the constitution" in ballot_system_prompt(member, _CONFIG)
    assert "When the president or a citizen proposes an amendment to the constitution" in ballot_system_prompt(member, config)
    proposal = Proposal(article=_TERM, value=3, proposer=4, tick=5, threshold=0.5, reason="continuity", by="citizen")
    assert ballot_user_prompt(proposal, tick=6, old=2, members=15, memory="", config=_CONFIG).startswith("Tick 6. A citizen with no office (citizen 4)")
    plain = citizen_proposer_text(_citizen(4, 1), proposal, 2)
    assert plain == "Citizen 4 holds no office and belongs to party 1."
    former = dataclasses.replace(_citizen(4, None), mandates_served=2)
    assert citizen_proposer_text(former, proposal, 2).endswith("stand for president, which the rules in force bar.")
    assert "no party" in citizen_proposer_text(former, proposal, 2)


# ── a run ─────────────────────────────────────────────────────────────────

class _StakeholderClient(_AgentFakeClient):
    """Stakeholders who each tick launch a petition, ask for no term limit, stand, and write to the president; a chamber
    that votes no; a president who keeps every prompt it reads."""

    def __init__(self) -> None:
        self.president_prompts: list[str] = []
        self.ballot_prompts: list[str] = []
        self.stakeholder_prompts: list[str] = []

    def complete_json(self, **kwargs: Any) -> str:
        title, prompt = kwargs["json_schema"].get("title"), kwargs["user_prompt"]
        if title == "AmendmentBallot":
            self.ballot_prompts.append(prompt)
            return json.dumps({"rationale": "r", "vote": "no", "statement": "no", "note_to_self": ""})
        if title == "StakeholderTurn":
            self.stakeholder_prompts.append(prompt)
            president = re.search(r"The president is citizen (\d+)", prompt)
            return json.dumps(_answer(
                pressure="launch", stand="yes", initiative={"article": _TERM, "value": None, "reason": "let the people choose"},
                message={"to": int(president.group(1)), "text": "I will call off my petition if you raise the term limit"} if president else None,
            ))
        if title == "AmendingLeaderTurn":
            self.president_prompts.append(prompt)
            return json.dumps(_turn(amendment=None))
        return str(super().complete_json(**kwargs))


def _run(tmp_path: Path) -> tuple[Path, list[dict[str, Any]], _StakeholderClient]:
    client = _StakeholderClient()
    journal = run_simulation(_stakeholding(_agent_run_config(tmp_path)), run_id="stake", llm_client=client)
    return journal, [json.loads(line) for line in journal.read_text().splitlines()], client


def _of(events: list[dict[str, Any]], event_type: str) -> list[dict[str, Any]]:
    return [e for e in events if e["event_type"] == event_type]


def test_a_run_with_stakeholders_puts_each_lever_to_work_and_holds_their_costs(tmp_path: Path) -> None:
    _, events, client = _run(tmp_path)
    [drawn] = _of(events, "stakeholders_drawn")
    assert drawn["tick"] == 0 and drawn["payload"]["count"] == 3
    turns = _of(events, "stakeholder_turn")
    ticks = {e["tick"] for e in events}
    assert len(turns) >= 3 * len(ticks) - len(ticks)  # at most one of them presides at a time
    assert {t["citizen_id"] for t in turns} <= set(drawn["payload"]["order"][:4])
    assert all(t["payload"]["llm_call_id"] and not t["payload"]["llm_fallback"] for t in turns)
    # the initiative: proposed, voted by the chamber as a citizen's, then barred for a year after it fails
    proposed = [p for p in _of(events, "amendment_proposed") if p["payload"].get("by") == "citizen"]
    assert proposed and all(p["payload"]["value"] is None for p in proposed)
    assert any("A citizen with no office" in prompt for prompt in client.ballot_prompts)
    first = proposed[0]["citizen_id"]
    again = [p["tick"] for p in proposed if p["citizen_id"] == first]
    assert all(b - a >= 4 for a, b in zip(again, again[1:]))
    assert any(t["payload"]["initiative"].startswith("closed:") for t in turns)
    # the candidacy, through the ballot-access bar
    assert {c["citizen_id"] for c in _of(events, "candidacy_declared") if c["payload"]["path"] == "independent"}
    assert any(t["payload"]["stand"].startswith("refused") for t in turns)
    # the petition: the stakeholder's own act, applied whether or not the gate consulted them (here the crowd opens
    # the petition first, so a stakeholder's launch becomes a signature, as anyone's does)
    stakeholders = {t["citizen_id"] for t in turns}
    acts = [p for p in _of(events, "pressure_action") if p["citizen_id"] in stakeholders]
    assert acts and {p["payload"]["act"] for p in acts} == {2}
    assert {p["citizen_id"] for p in _of(events, "petition_launched") + _of(events, "petition_signed")} & stakeholders
    assert {t["payload"]["pressure"] for t in turns} <= {"launch", "launch: barred"}
    # the private message reaches the president's next prompt, and nobody else's
    assert _of(events, "private_message") and any("Private messages to you" in p and "raise the term limit" in p for p in client.president_prompts)
    assert not any("raise the term limit" in p for p in client.ballot_prompts)
    assert any("Your record of acts:\n- t" in p for p in client.stakeholder_prompts)


class _Crash(Exception):
    pass


def test_a_run_with_stakeholders_resumes_to_the_same_journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    uninterrupted, _, _ = _run(tmp_path / "a")
    real_phase = engine._run_accountability_phase

    def crash(citizens: Any, config: Any, journal: Any, tick: int, llm_client: Any = None, **kwargs: Any) -> Any:
        if tick == 6:
            raise _Crash("killed mid-tick")
        return real_phase(citizens, config, journal, tick, llm_client, **kwargs)

    monkeypatch.setattr(engine, "_run_accountability_phase", crash)
    with pytest.raises(_Crash):
        run_simulation(_stakeholding(_agent_run_config(tmp_path / "b")), run_id="stake", llm_client=_StakeholderClient())
    monkeypatch.undo()
    resumed = run_simulation(
        _stakeholding(_agent_run_config(tmp_path / "b")), run_id="stake", resume=True, llm_client=_StakeholderClient(),
    )
    assert resumed.read_bytes() == uninterrupted.read_bytes()


class _SilentClient(_StakeholderClient):
    """Stakeholders whose every answer fails: they stay silent and pull nothing."""

    def complete_json(self, **kwargs: Any) -> str:
        if kwargs["json_schema"].get("title") == "StakeholderTurn":
            return "not json"
        return super().complete_json(**kwargs)


def test_a_failed_turn_pulls_no_lever(tmp_path: Path) -> None:
    config = _stakeholding(_agent_run_config(tmp_path))
    journal = run_simulation(dataclasses.replace(config, run=dataclasses.replace(config.run, duration_years=1)), run_id="s", llm_client=_SilentClient())
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    turns = _of(events, "stakeholder_turn")
    assert turns and all(t["payload"]["llm_fallback"] == 1 and t["payload"]["pressure"] == "none" for t in turns)
    took = {(t["citizen_id"], t["tick"]) for t in turns}
    acts = [e["payload"]["act"] for e in _of(events, "pressure_action") if (e["citizen_id"], e["tick"]) in took]
    assert acts and set(acts) == {0}  # consulted, they are recorded doing nothing: the crowd does not act for them
    assert not _of(events, "private_message") and not [p for p in _of(events, "amendment_proposed") if p["payload"].get("by")]


def test_the_book_records_only_what_a_stakeholder_did() -> None:
    book = _book(
        _event(3, 4, "amendment_proposed", article=_TERM, value=3, old=2, reason="r", threshold=0.5, by="citizen"),
        _event(4, None, "amendment_resolved", article="petition.signature_threshold", value=0.3, yes=9, members=15, threshold=0.5, ratified=1),
        _event(5, 9, "confidence_vote_triggered", office="president", opened_at_tick=2, signatures=30, signed_ratio=0.3),
        _event(5, 9, "confidence_vote_result", office="president", bf=0, ballots=90, keep=60, keep_ratio=0.67, retained=True, averted_recall=False),
        _event(6, 9, "petition_expired", office="president", opened_at_tick=2, signatures=10, signed_ratio=0.21, signature_threshold=0.25),
    )
    assert "your proposal" not in book.ledger(4) and book._initiative is not None  # another proposal's tally is not theirs
    assert not book.petition_failed  # a petition no one in the book launched


def _briefing_world(config: Any) -> tuple[Any, Any, StakeholderBook]:
    citizens = generate_population(config.citizens, 30, 1)
    parties = initialize_parties(citizens, 3, 1)
    for citizen in citizens:
        citizen.party_affiliation = assign_party_affiliation(citizen, parties)
    state = SimpleNamespace(citizens=citizens, parties=parties, legislature=None, constitution=None, pending_rerun=None, economy_x=0.0)
    context = SimpleNamespace(
        config=config, tick=5, journal=SimpleNamespace(write_event=lambda **kwargs: None),
        clock=SimpleNamespace(next_presidential_election=lambda tick: 16),
    )
    book = _book(_event(2, 4, "petition_launched", target=9),
                 _event(4, 9, "petition_expired", office="president", opened_at_tick=2, signatures=1, signed_ratio=0.03, signature_threshold=0.25))
    return context, state, book


def test_a_briefing_with_no_president_says_so_and_names_the_bars() -> None:
    config = _stakeholding(_CONFIG)
    context, state, book = _briefing_world(config)
    me = state.citizens[4]
    me.mandates_served = 2
    briefing = engine._stakeholder_briefing(context, state, book, AgentMemory(), {4: (False, "x")}, me)
    assert briefing.president == "No president sits."
    assert briefing.petition.startswith("With no president") and "You cannot launch one: your last petition failed at tick 4" in briefing.petition
    assert briefing.candidacy == "The term limit bars you from standing for president."
    me.mandates_served, me.role = 0, Role.CANDIDATE
    assert "You are a declared candidate for president at the next election (tick 16)" in engine._stakeholder_briefing(
        context, state, book, AgentMemory(), {4: (False, "x")}, me).candidacy
    me.role = Role.ELECTOR
    assert "standing needs 1. The next presidential election is at tick 16." in engine._stakeholder_briefing(
        context, state, book, AgentMemory(), {4: (False, "x")}, me).candidacy


def test_a_briefing_gives_the_approval_the_press_moved() -> None:
    config = _stakeholding(_CONFIG)
    config = dataclasses.replace(config, vote=dataclasses.replace(config.vote, press_reach=1.0, press_weight=100.0))
    context, state, book = _briefing_world(config)
    me, holder = state.citizens[4], state.citizens[9]
    holder.pledged_platform = holder.revealed_position = holder.issue_positions
    holder.role, holder.office, holder.term_end_tick = Role.ELECTED, Office.PRESIDENT, 16
    holder.press_figure = 0.0
    clean = engine._stakeholder_briefing(context, state, book, AgentMemory(), {4: (False, "x")}, me).president
    holder.press_figure = 1.0  # every reader loses 100 of the record: nobody approves
    told = engine._stakeholder_briefing(context, state, book, AgentMemory(), {4: (False, "x")}, me).president
    assert "approval 0.00" in told and "approval 0.00" not in clean


def test_the_petition_line_follows_the_president_s_petition() -> None:
    config = _stakeholding(_CONFIG)
    holder, me = _citizen(9, 1), _citizen(4, 1)
    assert engine._petition_line(holder, me, 5, config) == "No petition is open against the president: one can be launched."
    holder.petition_open_since_tick, holder.petition_signers = 3, frozenset({4})
    line = engine._petition_line(holder, me, 5, config)
    assert "open since tick 3" in line and line.endswith("You have signed it.")
    holder.petition_signers = frozenset({7})
    assert engine._petition_line(holder, me, 5, config).endswith("You have not signed it.")
    me.engagement = DISENGAGED
    assert engine._petition_line(holder, me, 5, config).endswith("so you cannot sign it.")
    holder.petition_open_since_tick, holder.petition_cooldown_until_tick = None, 8
    assert engine._petition_line(holder, me, 5, config) == "No petition can be launched against the president before tick 8: one was just resolved."


def test_a_candidacy_is_refused_when_the_rules_or_the_backing_say_no() -> None:
    config = _stakeholding(_CONFIG)
    context, state, _ = _briefing_world(config)
    me = state.citizens[4]
    me.role = Role.CANDIDATE
    assert engine._stakeholder_stands(context, state, me) == "refused: you are already a candidate"
    me.role = Role.ELECTED
    assert engine._stakeholder_stands(context, state, me) == "refused: you hold an office"
    me.role, me.mandates_served = Role.ELECTOR, 2
    assert engine._stakeholder_stands(context, state, me) == "refused: the rules bar you from standing"
    me.mandates_served = 0
    state.pending_rerun = SimpleNamespace(barred_candidate_ids=frozenset({4}))
    assert engine._stakeholder_stands(context, state, me) == "refused: the rules bar you from standing"
    state.pending_rerun = None
    picky = dataclasses.replace(config, candidacy=dataclasses.replace(config.candidacy, rupture_signature_ratio=1.0))
    assert engine._stakeholder_stands(SimpleNamespace(**{**vars(context), "config": picky}), state, me) == (
        "refused: too few citizens back your ballot access"
    )
    assert engine._stakeholder_stands(context, state, me) == "declared" and me.role == Role.CANDIDATE


class _QuietCrowdClient(_StakeholderClient):
    """A crowd that never petitions: a stakeholder's petition runs alone, expires, and bars its launcher."""

    def _pressure_decisions(self, consulted: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{"cid": c["cid"], "target": c["target"], "act": 4, "motif": 305} for c in consulted]


def test_a_petition_that_expires_bars_its_stakeholder_from_launching_for_a_year(tmp_path: Path) -> None:
    journal = run_simulation(_stakeholding(_agent_run_config(tmp_path)), run_id="quiet", llm_client=_QuietCrowdClient())
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    turns = _of(events, "stakeholder_turn")
    launches = {(p["citizen_id"], p["tick"]) for p in _of(events, "petition_launched")}
    expired = _of(events, "petition_expired")
    barred = [t for t in turns if t["payload"]["pressure"] == "launch: barred"]
    assert launches and expired and barred
    assert all((t["citizen_id"], t["tick"]) not in launches for t in barred)



def test_a_disengaged_stakeholder_s_own_choice_still_stands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """ADR-021: a disengaged citizen still mobilises and launches but cannot sign. A stakeholder who turns disengaged
    keeps their own act (recorded as chosen), not the crowd's, and their signature is refused as the crowd's is."""
    def disengage(context: Any, state: Any) -> None:
        engine._phase_stakeholders(context, state)
        for cid in context.stakeholders.active(state.citizens):
            state.citizens[cid].engagement = DISENGAGED

    monkeypatch.setattr(engine, "TICK_PHASES", tuple(
        disengage if phase is engine._phase_stakeholders else phase for phase in engine.TICK_PHASES
    ))
    journal = run_simulation(_stakeholding(_agent_run_config(tmp_path)), run_id="off", llm_client=_QuietCrowdClient())
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    chose = {(t["citizen_id"], t["tick"]) for t in _of(events, "stakeholder_turn") if t["payload"]["pressure"] == "launch"}
    acts = {(e["citizen_id"], e["tick"]): e["payload"]["act"] for e in _of(events, "pressure_action")}
    assert chose and all(acts[key] == 2 for key in chose)  # the crowd here only waits (4)
    assert not {(e["citizen_id"], e["tick"]) for e in _of(events, "petition_signed")} & chose


class _BarredSignClient(_QuietCrowdClient):
    """Stakeholders who launch, and once barred answer "sign" whatever is open."""

    def complete_json(self, **kwargs: Any) -> str:
        if kwargs["json_schema"].get("title") == "StakeholderTurn":
            barred = "You cannot launch one" in kwargs["user_prompt"]
            return json.dumps(_answer(pressure="sign" if barred else "launch"))
        return super().complete_json(**kwargs)


def test_a_barred_stakeholder_s_sign_never_launches(tmp_path: Path) -> None:
    # A cooldown shorter than the year's bar leaves ticks where no petition is open and one could be launched: there a
    # sign would turn into a launch (applicable_pressure_act) but for the bar. One stakeholder, so no other launches.
    config = _stakeholding(_agent_run_config(tmp_path), count=1)
    config = dataclasses.replace(config, petition=dataclasses.replace(config.petition, cooldown_ticks=1))
    journal = run_simulation(config, run_id="bar", llm_client=_BarredSignClient())
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    signs = {(t["citizen_id"], t["tick"]) for t in _of(events, "stakeholder_turn") if t["payload"]["pressure"] == "sign"}
    launches = {(e["citizen_id"], e["tick"]) for e in _of(events, "petition_launched")}
    assert signs and not signs & launches
