"""ADR-046: the press, a rule-only reader of the pledge gap. Off by default; a reader loses `press_weight` x the gap."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from api.domain.polity import run_polity_simulation as engine
from api.domain.polity.accountability import unified_mandate_deviation
from api.domain.polity.citizen import Citizen, Office, Role
from api.domain.polity.config import PolityConfigError, load_config
from api.domain.polity.legitimacy import approval
from api.domain.polity.simple_rules import IncumbentRecord, PolicyRecord, candidate_utility, declare_candidacy, reads_press
from api.tests.polity_golden import golden_config

SEED, REACH = 7, 0.5


def _c(cid: int, at: float, pledged: float | None = None, **kw: Any) -> Citizen:
    return Citizen(citizen_id=cid, issue_positions=(at,), issue_priorities=(1.0,), blank_threshold=0.5, ambition_score=0.5,
                   pledged_platform=(at if pledged is None else pledged,), revealed_position=(at,), **kw)


def _voters() -> tuple[Citizen, Citizen]:
    """A reader and a non-reader of the press for the seed and reach above."""
    reader = next(i for i in range(100, 200) if reads_press(SEED, i, REACH))
    other = next(i for i in range(100, 200) if not reads_press(SEED, i, REACH))
    return _c(reader, 0.5), _c(other, 0.5)


def _vote(weight: float = 10.0, reach: float = REACH) -> Any:
    return dataclasses.replace(load_config().vote, press_reach=reach, press_weight=weight, approval_party_carryover=0.5)


def test_the_press_ships_off_and_needs_a_utility_vote_and_a_pledge(tmp_path: Path) -> None:
    config = load_config()
    assert (config.vote.press_reach, config.vote.press_weight) == (0.0, 0.0)

    def load(**vote: Any) -> None:
        raw = json.loads(json.dumps(config.raw))
        raw["vote"].update(vote)
        (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
        load_config(tmp_path / "c.yaml")

    with pytest.raises(PolityConfigError, match="press_reach"):
        load(press_reach=1.5)
    with pytest.raises(PolityConfigError, match="press_reach.*vote.mode: utility"):
        load(press_reach=0.5, mode="llm")
    raw = json.loads(json.dumps(config.raw))
    raw["vote"].update(press_reach=0.5, mode="utility")
    raw["mandate"]["enabled"] = False
    (tmp_path / "d.yaml").write_text(yaml.safe_dump(raw))
    with pytest.raises(PolityConfigError, match="press_reach.*mandate.enabled"):
        load_config(tmp_path / "d.yaml")
    raw = json.loads(json.dumps(config.raw))
    raw["vote"].update(press_reach=0.5, mode="utility")
    raw["mandate"]["enabled"] = True
    raw["legitimacy"]["enabled"] = False
    (tmp_path / "e.yaml").write_text(yaml.safe_dump(raw))
    with pytest.raises(PolityConfigError, match="press_reach.*legitimacy.enabled"):
        load_config(tmp_path / "e.yaml")


def test_a_citizen_reads_the_press_for_the_whole_run_and_the_share_is_the_reach() -> None:
    ids = range(2000)
    readers = {i for i in ids if reads_press(SEED, i, 0.3)}
    assert len(readers) / 2000 == pytest.approx(0.3, abs=0.03)
    assert readers == {i for i in ids if reads_press(SEED, i, 0.3)}  # fixed
    assert readers != {i for i in ids if reads_press(SEED + 1, i, 0.3)}  # another run reads another set
    assert not any(reads_press(SEED, i, 0.0) for i in ids)
    assert all(reads_press(SEED, i, 1.0) for i in ids)


def test_a_reader_loses_weight_times_the_gap_of_the_incumbent_and_a_share_of_it_for_their_party() -> None:
    reader, other = _voters()
    incumbent, same_party, rival = _c(1, 0.5, party_affiliation=3), _c(2, 0.5, party_affiliation=3), _c(3, 0.5, party_affiliation=4)
    off = IncumbentRecord(citizen_id=1, party=3, record=0.0)
    told = dataclasses.replace(off, press_gap=0.2, press_seed=SEED)
    vote = _vote()
    for voter, loses in ((reader, True), (other, False)):
        for candidate, share in ((incumbent, 1.0), (same_party, 0.5), (rival, 0.0)):
            base = candidate_utility(voter, candidate, vote, off)
            got = candidate_utility(voter, candidate, vote, told)
            assert got == pytest.approx(base - (10.0 * 0.2 * share if loses else 0.0))


def test_no_gap_no_reach_or_no_weight_leaves_the_utility_exactly_as_it_was() -> None:
    reader, _ = _voters()
    incumbent = _c(1, 0.5, party_affiliation=3)
    off = IncumbentRecord(citizen_id=1, party=3, record=0.0)
    base = candidate_utility(reader, incumbent, _vote(), off)
    assert candidate_utility(reader, incumbent, _vote(), dataclasses.replace(off, press_gap=0.0, press_seed=SEED)) == base  # a leader who never moved
    assert candidate_utility(reader, incumbent, _vote(reach=0.0), dataclasses.replace(off, press_gap=0.2, press_seed=SEED)) == base
    assert candidate_utility(reader, incumbent, _vote(weight=0.0), dataclasses.replace(off, press_gap=0.2, press_seed=SEED)) == base


def test_the_judged_incumbent_carries_the_gap_and_the_seed_only_with_the_press_on() -> None:
    config = load_config()
    president = _c(4, 0.5, pledged=0.2, role=Role.ELECTED, office=Office.PRESIDENT, party_affiliation=1)
    policy = PolicyRecord(then=(0.2,), now=(0.5,))
    assert engine._judged_incumbent([president], 4, config, policy) == IncumbentRecord(citizen_id=4, party=1, record=0.0, policy=policy)
    on = dataclasses.replace(config, vote=dataclasses.replace(config.vote, press_reach=0.5, press_weight=1.0))
    judged = engine._judged_incumbent([president], 4, on, policy)
    assert judged is not None
    assert judged.press_gap == unified_mandate_deviation(president) > 0
    assert judged.press_seed == config.run.seed


def test_a_holder_with_no_pledge_or_no_position_has_no_gap_and_the_press_off_has_none() -> None:
    on = dataclasses.replace(load_config(), vote=dataclasses.replace(load_config().vote, press_reach=0.5, press_weight=1.0))
    president = _c(4, 0.5, pledged=0.2)
    assert engine._press_gap(president, on) > 0
    assert engine._press_gap(president, load_config()) == 0.0
    president.pledged_platform = None
    assert engine._press_gap(president, on) == 0.0  # never ran through declare_candidacy: no pledge to compare
    president.pledged_platform, president.revealed_position = (0.2,), None
    assert engine._press_gap(president, on) == 0.0


def test_a_president_who_runs_again_with_keep_record_has_no_gap_left_at_the_ballot_box() -> None:
    """A finding of the 2026-12-22 review, pinned so it stays visible: `declare_candidacy(keep_record=True)` sets the pledge to
    where the president now stands, so the press has nothing to report about a renominated incumbent at the election. It acts
    through the approval that feeds legitimacy during the term, and on the candidates of a term-limited incumbent's party."""
    on = dataclasses.replace(load_config(), vote=dataclasses.replace(load_config().vote, press_reach=0.5, press_weight=1.0))
    president = _c(4, 0.5, pledged=0.2, role=Role.ELECTED, office=Office.PRESIDENT)
    president.mandates_served = 1
    assert engine._press_gap(president, on) > 0  # in office: the gap is there
    declare_candidacy(president, keep_record=True)
    assert engine._press_gap(president, on) == 0.0  # renominated: pledge := conduct


def test_every_engine_reader_of_the_approval_goes_through_the_press() -> None:
    on = dataclasses.replace(load_config(), vote=dataclasses.replace(load_config().vote, press_reach=1.0, press_weight=10.0))
    president = _c(1, 0.5, pledged=0.2)
    voters = [president, *(_c(10 + i, 0.5) for i in range(4))]
    assert engine._approval(voters, president, on, None) < engine._approval(voters, president, load_config(), None)


def test_the_approval_that_feeds_legitimacy_drops_for_readers_only() -> None:
    reader, other = _voters()
    president = _c(1, 0.5, pledged=0.2)
    everyone = [reader, other]
    vote = _vote(weight=10.0, reach=REACH)
    assert approval(everyone, president, vote, press_gap=0.0, press_seed=SEED) == 1.0
    assert approval(everyone, president, vote, press_gap=0.2, press_seed=SEED) == 0.5  # the reader no longer approves, the other still does
    assert approval(everyone, president, dataclasses.replace(vote, press_reach=0.0), press_gap=0.2, press_seed=SEED) == 1.0


def test_a_rule_run_with_the_press_on_completes(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(
        config, run=dataclasses.replace(config.run, duration_years=2),
        vote=dataclasses.replace(config.vote, press_reach=0.5, press_weight=10.0),
    )
    journal = engine.run_simulation(config, run_id="press")
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    assert any(e["event_type"] == "elected" for e in events)
    stories = [e for e in events if e["event_type"] == "press_story"]
    assert stories  # one per tick with a seated president
    assert len({e["tick"] for e in stories}) == len(stories)
    assert all(0 < e["payload"]["readers"] < config.run.population_size for e in stories)  # about half the citizens read it
    assert all(e["payload"]["gap"] >= 0 and e["payload"]["office"] == "president" for e in stories)


def test_no_press_story_is_journaled_while_the_press_is_off(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(config, run=dataclasses.replace(config.run, duration_years=1))
    events = [json.loads(line) for line in engine.run_simulation(config, run_id="nopress").read_text().splitlines()]
    assert not any(e["event_type"] == "press_story" for e in events)
