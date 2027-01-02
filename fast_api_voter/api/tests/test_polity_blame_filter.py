"""ADR-059: a citizen who approved of the president at the last approval reading discounts that president's bad
results. Off by default."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from api.domain.polity.checkpoint import _citizen_from_dict, _citizen_to_dict, config_hash
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import PolityConfig, broken_rule, load_config, validate_config
from api.domain.polity.legitimacy import approvers
from api.domain.polity.profiles import flagship_config
from api.domain.polity.run_polity_simulation import _record_approvers, run_simulation
from api.domain.polity.simple_rules import IncumbentRecord, PolicyRecord, candidate_utility

BASE = load_config()
PRESIDENT, OTHER = 99, 98


def _citizen(cid: int, position: float = 0.5, *, approved: int | None = None) -> Citizen:
    return Citizen(
        citizen_id=cid, issue_positions=(position,), issue_priorities=(1.0,), blank_threshold=0.2, ambition_score=0.0,
        party_affiliation=0, pledged_platform=(position,), revealed_position=(position,), approved_president=approved,
    )


def _vote(discount: float) -> PolityConfig:
    return dataclasses.replace(BASE, vote=dataclasses.replace(BASE.vote, economic_voting=1.0, blame_discount=discount))


def _utility(voter: Citizen, economy: float, discount: float) -> float:
    record = IncumbentRecord(PRESIDENT, party=0, record=0.0, policy=PolicyRecord(then=(), now=(), economy=economy))
    return candidate_utility(voter, _citizen(PRESIDENT), _vote(discount).vote, record)


def test_only_an_approver_of_this_president_discounts_and_only_what_is_bad() -> None:
    approver, stranger = _citizen(1, approved=PRESIDENT), _citizen(2, approved=OTHER)

    assert _utility(approver, -0.4, 0.5) == pytest.approx(-0.2)
    assert _utility(stranger, -0.4, 0.5) == pytest.approx(-0.4)
    assert _utility(_citizen(3), -0.4, 0.5) == pytest.approx(-0.4)
    assert _utility(approver, 0.4, 0.5) == pytest.approx(0.4)  # good times count in full
    assert _utility(approver, -0.4, 0.0) == _utility(_citizen(3), -0.4, 0.0)


def test_policy_moved_away_is_discounted_too_and_so_is_the_party_heirs_share() -> None:
    vote = dataclasses.replace(_vote(0.5).vote, policy_retrospection=1.0, approval_party_carryover=0.5)
    record = IncumbentRecord(PRESIDENT, party=0, record=0.0, policy=PolicyRecord(then=(0.5,), now=(0.9,)))
    approver, other = _citizen(1, approved=PRESIDENT), _citizen(2)
    president, heir = _citizen(PRESIDENT), _citizen(OTHER)  # both stand where the two voters do

    assert candidate_utility(other, president, vote, record) == pytest.approx(-0.4)
    assert candidate_utility(approver, president, vote, record) == pytest.approx(-0.2)
    assert candidate_utility(other, heir, vote, record) == pytest.approx(-0.2)  # half is carried to the party's candidate
    assert candidate_utility(approver, heir, vote, record) == pytest.approx(-0.1)


def test_the_readings_keep_an_approver_longer_and_never_make_one() -> None:
    """The loop (approval sets the discount, the discount sets approval) stays bounded: a reading never counts fewer
    approvers than full blame or more than no bad results at all, and who has stopped approving stays stopped."""
    config = _vote(0.5)
    holder = _citizen(PRESIDENT)
    citizens = [_citizen(i, 0.5 + i / 100) for i in range(30)]  # distances 0 to 0.29, tolerance 0.2

    def read(economy: float) -> tuple[int, int, int]:
        policy = PolicyRecord(then=(), now=(), economy=economy)
        full = sum(approvers([dataclasses.replace(c, approved_president=None) for c in citizens], holder, config.vote, policy))
        spared = sum(approvers(citizens, holder, config.vote, PolicyRecord(then=(), now=())))
        share = _record_approvers(citizens, holder, config, policy)
        count = sum(c.approved_president == PRESIDENT for c in citizens)
        assert share == count / len(citizens)
        return full, count, spared

    assert read(0.0) == (21, 21, 21)
    for _ in range(3):  # the same bad times, read again: the discount settles, it does not feed itself
        full, count, spared = read(-0.1)
        assert (full, count, spared) == (11, 16, 21)
    assert read(-0.4)[1] == 1  # bad enough, even an approver stops
    assert read(-0.1) == (11, 11, 21)  # and who stopped is judged with full blame again


def test_off_it_leaves_the_hash_and_the_checkpoint_as_they_were() -> None:
    assert BASE.vote.blame_discount == 0.0
    assert config_hash(_vote(0.5)) != config_hash(_vote(0.0))
    assert "approved_president" not in _citizen_to_dict(_citizen(1))
    assert _citizen_from_dict(_citizen_to_dict(_citizen(1, approved=PRESIDENT))).approved_president == PRESIDENT


def _scenario(out: Path, discount: float, engine: str = "deterministic", **sections: dict[str, object]) -> PolityConfig:
    config = flagship_config(
        engine=engine, years=8, population=40, seats=8, seed=3, output_dir=out,
        max_batch_replays=0, provider=None, workers=1, profile="scenario",
    )
    for section, values in {"vote": {"blame_discount": discount}, **sections}.items():
        changed = dataclasses.replace(getattr(config, section), **values)
        config = dataclasses.replace(config, **{section: changed})
    return config


def _run(tmp_path: Path, discount: float) -> list[dict[str, object]]:
    config = _scenario(tmp_path, discount)
    validate_config(config)
    journal = run_simulation(config, run_id=f"blame-{discount}")
    return [json.loads(line) for line in journal.read_text().splitlines()]


def test_a_rule_run_with_the_discount_reads_more_approval(tmp_path: Path) -> None:
    off, on = (
        [e["payload"]["approval"] for e in _run(tmp_path, d) if e["event_type"] == "legitimacy_updated"]
        for d in (0.0, 1.0)
    )
    assert off and on and sum(on) / len(on) > sum(off) / len(off)


@pytest.mark.parametrize("engine, sections, match", [
    ("llm", {}, "rule engine only"),
    ("deterministic", {"legitimacy": {"approval_weight": 0.0}}, "an approval reading"),
    ("deterministic", {"vote": {"blame_discount": 0.5, "economic_voting": 0.0, "policy_retrospection": 0.0}}, "a result to discount"),
    # policy gains are judged only while legislation runs
    ("deterministic", {"vote": {"blame_discount": 0.5, "economic_voting": 0.0}, "legislation": {"enabled": False}},
     "a result to discount"),
])
def test_it_is_refused_where_it_would_do_nothing_or_a_model_plays(
    tmp_path: Path, engine: str, sections: dict[str, dict[str, object]], match: str,
) -> None:
    assert broken_rule(_scenario(tmp_path, 0.0, engine)) is None  # valid but for the setting
    broken = broken_rule(_scenario(tmp_path, 0.5, engine, **sections))
    assert broken is not None and "blame_discount" in broken and match in broken
