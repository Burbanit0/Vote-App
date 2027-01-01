"""ADR-042 option D: a coalition agreement that binds the partners, and breaks when a law goes against it."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
import yaml

from api.domain.polity.agents import (
    PresidentBriefing,
    _prospective_agreement,
    agreement_rule,
    coalition_system_prompt,
    coalition_user_prompt,
    president_system_prompt,
    president_user_prompt,
)
from api.domain.polity.checkpoint import _legislature_from_dict, _legislature_to_dict
from api.domain.polity.citizen import Citizen
from api.domain.polity.codebook import CoalitionAction, CoalitionMotif
from api.domain.polity.config import PolityConfigError, load_config
from api.domain.polity.llm_behavior_engine import ResponseContext
from api.domain.polity.legislation import Bill, Legislature, assembly_vote, broken_by, draw_agreement
from api.domain.polity.llm_schemas import CoalitionDecision
from api.domain.polity.parties import Party
from api.domain.polity.profiles import flagship_config
from api.domain.polity.run_polity_simulation import _draft_bill, _rupture, run_simulation
from api.domain.polity.simple_rules import form_coalition

SEATS = {0: 40, 1: 35, 2: 25}


def _bill(dimensions: tuple[int, ...], proposal: tuple[float, ...]) -> Bill:
    return Bill(bill_id=1, agenda_setter="president", proposer=9, dimensions=dimensions, proposal=proposal)


def test_the_setting_ships_off_and_needs_legislation(tmp_path: Path) -> None:
    config = load_config()
    assert config.parties.agreement_issues == 0
    raw = json.loads(json.dumps(config.raw))
    raw["parties"]["agreement_issues"], raw["legislation"]["enabled"] = 2, False
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
    with pytest.raises(PolityConfigError, match="agreement_issues"):
        load_config(tmp_path / "c.yaml")


def test_partners_take_turns_most_seats_first_at_their_farthest_free_issue() -> None:
    policy = (0.5, 0.5, 0.5, 0.5)
    platforms = {0: (0.9, 0.8, 0.5, 0.5), 1: (0.0, 0.5, 0.6, 0.5), 2: (0.5, 0.5, 0.5, 0.5)}
    # party 0 (40 seats) takes issue 0 (0.4 away); party 1 would want issue 0 too (0.5) but it is taken: issue 2 (0.1);
    # then party 0 takes issue 1 (0.3), and party 1 the one issue left (3).
    assert draw_agreement([1, 0], SEATS, platforms, policy, 2) == {0: 0, 2: 1, 1: 0, 3: 1}
    assert draw_agreement([1, 0], SEATS, platforms, policy, 3) == {0: 0, 2: 1, 1: 0, 3: 1}  # four issues: nothing left


def test_a_partner_concedes_an_issue_another_owns_and_judges_the_rest_as_before() -> None:
    policy = (0.5, 0.5)
    parties = [Party(0, (0.9, 0.5)), Party(1, (0.1, 0.5)), Party(2, (0.1, 0.1))]
    toward_0 = _bill((0,), (0.7,))  # moves issue 0 toward party 0's platform, away from party 1's
    plain = assembly_vote(parties, SEATS, policy, toward_0, 0.5)
    assert plain.yes_parties == (0,) and not plain.passed
    bound = assembly_vote(parties, SEATS, policy, toward_0, 0.5, {0: 0, 1: 1}, (0, 1))
    assert bound.yes_parties == (0, 1) and bound.conceded == (1,) and bound.passed  # party 2 is no partner: still no
    # a bill that also moves party 1's own judged issue away from it: the rest decides, and it says no
    also_away = _bill((0, 1), (0.7, 0.8))
    assert assembly_vote(parties, SEATS, policy, also_away, 0.5, {0: 0}, (0, 1)).conceded == ()
    # a dissolved owner owns nothing: no concession
    assert assembly_vote(parties[1:], SEATS, policy, toward_0, 0.5, {0: 0}, (0, 1)).conceded == ()


def test_the_agreement_only_ever_concedes() -> None:
    """Read literally, setting aside an owned issue could turn a yes into a no; the agreement never does."""
    policy = (0.5, 0.5)
    parties = [Party(0, (0.9, 0.5)), Party(1, (0.9, 0.4))]
    bill = _bill((0, 1), (0.7, 0.6))  # party 1 likes the move on issue 0 (owned by 0) more than it dislikes issue 1
    assert 1 in assembly_vote(parties, SEATS, policy, bill, 0.5).yes_parties
    assert 1 in assembly_vote(parties, SEATS, policy, bill, 0.5, {0: 0}, (0, 1)).yes_parties


def test_a_law_breaks_the_agreement_only_by_moving_an_owned_issue_away_from_its_owner() -> None:
    platforms = {0: (0.9, 0.5), 1: (0.1, 0.5)}
    owned = {0: 0, 1: 1}
    assert broken_by(owned, platforms, (0.5, 0.5), (0.4, 0.5)) == {0: 0}  # issue 0 left party 0's platform
    assert broken_by(owned, platforms, (0.5, 0.5), (0.6, 0.5)) == {}  # toward it
    assert broken_by(owned, {1: (0.1, 0.5)}, (0.5, 0.5), (0.4, 0.5)) == {}  # party 0 dissolved
    assert broken_by(owned, platforms, (0.5, 0.5), (0.4, 0.5), accepted=(0,)) == {}  # party 0 voted for the law


def test_a_coalition_formed_again_leaves_the_leavers_out_but_counts_their_seats() -> None:
    platforms = {0: (0.5,), 1: (0.6,), 2: (0.9,)}
    votes = {0: 40.0, 1: 35.0, 2: 25.0}
    assert form_coalition(platforms, SEATS, votes, ("seats", "votes", "party_id"), 0.5) == [0, 1]
    assert form_coalition(platforms, SEATS, votes, ("seats", "votes", "party_id"), 0.5, {1}) == [0, 2]  # 65 of 100
    assert form_coalition(platforms, SEATS, votes, ("seats", "votes", "party_id"), 0.5, {0, 1}) is None  # 25 is no majority


def test_the_checkpoint_keeps_the_agreement_and_the_leavers() -> None:
    legislature = Legislature(policy=(0.5, 0.5), seats=dict(SEATS), coalition=(0, 2), agreement={0: 0, 1: 2}, excluded=(1,))
    assert _legislature_from_dict(json.loads(json.dumps(_legislature_to_dict(legislature)))) == legislature
    old = _legislature_to_dict(Legislature(policy=(0.5,)))
    del old["agreement"], old["excluded"]  # a checkpoint written before ADR-042
    assert _legislature_from_dict(old) == Legislature(policy=(0.5,))


def test_the_leaders_and_the_president_are_told_the_agreement_only_when_there_is_one() -> None:
    off = load_config()
    on = dataclasses.replace(off, parties=dataclasses.replace(off.parties, agreement_issues=2))
    leader = Citizen(citizen_id=3, issue_positions=(0.5,) * 20, issue_priorities=(1.0,) * 20, blank_threshold=0.5, ambition_score=0.5)
    assert agreement_rule(on) in coalition_system_prompt(leader, 1, on)
    assert "agreement" not in coalition_system_prompt(leader, 1, off)
    prompt: dict[str, Any] = dict(tick=4, party_id=1, initiator=0, platforms={0: (0.5,) * 20, 1: (0.4,) * 20}, seats={0: 40, 1: 35},
                                  threshold=37.5, round_number=1, provisional=None, others="", memory="")
    assert coalition_user_prompt(**prompt) == coalition_user_prompt(**prompt, agreement=None)
    assert "the agreement would be" in coalition_user_prompt(**prompt, agreement="If the coalition formed of parties 0, 1, the agreement would be: x.")
    # from round 2, the joiners' seats and which of them the coalition would take: only those it needs, nearest first
    seats_line = coalition_user_prompt(**{**prompt, "round_number": 2, "provisional": 75})
    assert "The parties that answered join, the formateur's included, hold 75 seats." in seats_line
    assert "nearest the formateur's platform first, only the parties it needs to hold more than 37.5" in seats_line
    assert "no more than that, there would be no government" in seats_line and "now stands at" not in seats_line
    assert agreement_rule(on) in president_system_prompt(leader, dataclasses.replace(on, legislation=dataclasses.replace(on.legislation, enabled=True)))
    assert "agreement" not in president_system_prompt(leader, off)
    briefing: dict[str, Any] = dict(
        tick=9, ticks_per_year=4, context=ResponseContext(cid=3, legitimacy=0.4, mandate_dev=0.1, street=0.2, lame_duck=False, ticks_left=7),
        approval=0.55, agenda_closed=None, policy=(0.5,) * 20, public_median=(0.4,) * 20, assembly_median=None, pledge=(0.2,) * 20, stated=(0.3,) * 20,
    )
    bound = "The governing coalition (parties 0, 2) is bound by its agreement: party 0 owns 1 x."
    assert bound in president_user_prompt(PresidentBriefing(**briefing, agreement=bound), "")
    assert president_user_prompt(PresidentBriefing(**briefing), "") == president_user_prompt(PresidentBriefing(**briefing, agreement=None), "")


def test_a_leader_sees_the_agreement_of_the_formateur_last_rounds_joiners_and_their_own_party() -> None:
    off = load_config()
    on = dataclasses.replace(off, parties=dataclasses.replace(off.parties, agreement_issues=1))
    platforms = {0: (0.9, 0.5, 0.5), 1: (0.5, 0.1, 0.5), 2: (0.5, 0.5, 0.0)}
    policy = (0.5, 0.5, 0.5)
    assert _prospective_agreement(2, 0, None, platforms, SEATS, policy, off) is None
    assert _prospective_agreement(2, 0, None, platforms, SEATS, None, on) is None
    alone = _prospective_agreement(2, 0, None, platforms, SEATS, policy, on)
    assert alone is not None and alone.startswith("If your party answers join and the talks end now, the coalition would be of parties 0, 2,") and "party 1" not in alone
    joined = {
        1: CoalitionDecision(party_id=1, action=CoalitionAction.JOIN.value, motif=CoalitionMotif.IDEOLOGICAL_PROXIMITY.value),
        2: CoalitionDecision(party_id=2, action=CoalitionAction.LEAVE.value, motif=CoalitionMotif.IDEOLOGICAL_DISTANCE_TOO_HIGH.value),
    }
    # party 1 joined, and the formateur's 40 seats with its 35 already make a majority: party 2 would not be in it
    text = _prospective_agreement(2, 0, joined, platforms, SEATS, policy, on)
    assert text is not None and "of parties 0, 1, and the agreement" in text and "party 1 owns 1 " in text and "party 2" not in text
    few = {0: 30, 1: 15, 2: 25, 3: 30}  # 30 + 15 is short of 50 of 100: the coalition needs party 2 as well
    text = _prospective_agreement(2, 0, joined, platforms, few, policy, on)
    assert text is not None and "of parties 0, 1, 2, and the agreement" in text and "party 2 owns 2 " in text
    nobody = {0: 10, 1: 10, 2: 10, 3: 70}  # no majority at all: no government, so no agreement to describe
    assert "no government, so no agreement" in (_prospective_agreement(2, 0, joined, platforms, nobody, policy, on) or "")


def _run(tmp_path: Path, seed: int) -> list[dict[str, Any]]:
    config = flagship_config(engine="deterministic", provider=None, years=8, population=100, seats=15, seed=seed, output_dir=tmp_path,
                             max_batch_replays=0, workers=1, profile="scenario")
    assert config.parties.agreement_issues == 2
    return [json.loads(line) for line in run_simulation(config, run_id=f"agree{seed}").read_text().splitlines()]


def test_a_scenario_run_draws_agreements_binds_votes_and_forms_again_after_a_rupture(tmp_path: Path) -> None:
    events = _run(tmp_path, 5)  # a society whose coalition breaks over a law within the 8 years
    formed = [e for e in events if e["event_type"] == "coalition_formed"]
    assert formed and all(len(e["payload"]["agreement"]) == 2 * len(e["payload"]["coalition"]) for e in formed if len(e["payload"]["coalition"]) > 1)
    assert any("conceded" in e["payload"] for e in events if e["event_type"] == "bill_voted")
    rupture = next(i for i, e in enumerate(events) if e["event_type"] == "coalition_ruptured")
    after = events[rupture + 1]
    assert after["event_type"] == "coalition_formed" and after["tick"] == events[rupture]["tick"]
    leavers = events[rupture]["payload"]["leavers"]
    assert not set(leavers) & set(after["payload"]["coalition"])
    enacted = events[rupture - 1]
    assert enacted["event_type"] == "bill_enacted" and enacted["payload"]["bill_id"] == events[rupture]["payload"]["bill_id"]
    voted = [e for e in events[:rupture] if e["event_type"] == "bill_voted" and e["payload"]["bill_id"] == enacted["payload"]["bill_id"]][-1]
    assert not set(leavers) & set(voted["payload"]["yes_parties"])  # its allies carried it against them


class _Journal:
    def __init__(self) -> None:
        self.events: list[Any] = []

    def write_event(self, *, tick: int, event: Any, citizen_id: int | None = None) -> None:
        self.events.append(event)


def _ruptured(seats: dict[int, int]) -> tuple[Legislature, list[Any]]:
    """Coalition (0, 1), party 0 owning issue 0 and party 1 issue 1; a law moves issue 0 away from party 0, which voted no."""
    config = dataclasses.replace(load_config(), parties=dataclasses.replace(load_config().parties, agreement_issues=1))
    parties = [Party(0, (0.9, 0.5)), Party(1, (0.5, 0.1)), Party(2, (0.2, 0.9))]
    legislature = Legislature(policy=(0.4, 0.5), seats=seats, votes={k: float(v) for k, v in seats.items()}, coalition=(0, 1), agreement={0: 0, 1: 1})
    journal = _Journal()
    context = cast(Any, SimpleNamespace(config=config, journal=journal, tick=7))
    state = cast(Any, SimpleNamespace(parties=parties))
    _rupture(context, state, legislature, _bill((0,), (0.4,)), (0.5, 0.5), voted_for=(1, 2))
    return legislature, journal.events


def test_after_a_rupture_the_others_form_again_and_draw_a_new_agreement_among_themselves() -> None:
    legislature, events = _ruptured({0: 40, 1: 35, 2: 25})
    assert [type(e).__name__ for e in events] == ["CoalitionRuptured", "CoalitionFormed"]
    assert events[0].leavers == [0] and events[0].issues == [0]
    assert legislature.coalition == (1, 2) and legislature.excluded == (0,)
    assert set(legislature.agreement or {}) == {0, 1} and set((legislature.agreement or {}).values()) == {1, 2}  # redrawn, party 0 out
    assert events[1].agreement == legislature.agreement


def test_a_rupture_that_leaves_no_majority_leaves_no_government_and_the_agenda_to_the_president() -> None:
    legislature, events = _ruptured({0: 60, 1: 25, 2: 15})
    assert [type(e).__name__ for e in events] == ["CoalitionRuptured", "CoalitionFailed"]
    assert legislature.coalition is None and legislature.agreement is None
    president = Citizen(citizen_id=9, issue_positions=(0.5, 0.5), issue_priorities=(1.0, 1.0), blank_threshold=0.5, ambition_score=0.5,
                        party_affiliation=2, revealed_position=(0.0, 0.0))
    bill = _draft_bill([Party(0, (0.9, 0.5))], legislature, president, load_config())
    assert bill is not None and bill.agenda_setter == "president"


def test_discipline_has_every_partner_back_the_bill_unless_it_moves_an_issue_it_owns_away() -> None:
    """ADR-048."""
    policy = (0.5, 0.5)
    parties = [Party(0, (0.9, 0.5)), Party(1, (0.1, 0.5)), Party(2, (0.1, 0.1))]
    toward_0 = _bill((0,), (0.7,))  # away from party 1's platform on issue 0
    backed = assembly_vote(parties, SEATS, policy, toward_0, 0.5, {0: 0}, (0, 1), discipline=True)
    assert backed.yes_parties == (0, 1) and backed.conceded == (1,) and backed.passed  # party 2 is no partner
    assert assembly_vote(parties, SEATS, policy, toward_0, 0.5, {0: 1}, (0, 1), discipline=True).yes_parties == (0,)  # its own issue
    alone = assembly_vote(parties, SEATS, policy, toward_0, 0.5, None, (0, 1), discipline=True)
    assert alone.yes_parties == (0, 1) and alone.conceded == ()  # `conceded` stays ADR-042's
    assert assembly_vote(parties, SEATS, policy, toward_0, 0.5, None, (0, 1)).yes_parties == (0,)


def test_the_override_ratio_is_zero_or_between_a_majority_and_all_seats(tmp_path: Path) -> None:
    """ADR-048."""
    for ratio, accepted in ((0.0, True), (0.51, True), (0.666, True), (0.5, False), (1.0, False)):
        raw = json.loads(json.dumps(load_config().raw))
        raw["legislation"].update(block_override_ratio=ratio, enabled=True)
        (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
        if accepted:
            assert load_config(tmp_path / "c.yaml").legislation.block_override_ratio == ratio
        else:
            with pytest.raises(PolityConfigError, match="block_override_ratio"):
                load_config(tmp_path / "c.yaml")


def test_the_new_rules_are_refused_where_they_would_do_nothing_or_mislead_a_model_president(tmp_path: Path) -> None:
    """ADR-048."""
    for legislation, agents, match in (
        ({"coalition_discipline": True, "enabled": False}, {}, "coalition_discipline"),
        ({"block_override_ratio": 0.66, "enabled": True, "cohabitation_block": False}, {}, "block_override_ratio"),
        ({"coalition_discipline": True, "enabled": True}, {"president": True}, "agents.president"),
    ):
        raw = json.loads(json.dumps(load_config().raw))
        raw["legislation"].update(legislation)
        raw["agents"].update(agents)
        raw["llm"]["enabled"] = bool(agents)
        (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
        with pytest.raises(PolityConfigError, match=match):
            load_config(tmp_path / "c.yaml")
