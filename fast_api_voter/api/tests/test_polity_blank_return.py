"""ADR-051: some of those who gave up or left politics come back at a presidential election to vote blank."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from api.domain.polity.citizen import Citizen, Office, Role
from api.domain.polity.config import PolityConfig, PolityConfigError, load_config
from api.domain.polity.journal import Journal
from api.domain.polity.parties import Party
from api.domain.polity.profiles import PROFILES, flagship_config
from api.domain.polity.run_polity_simulation import (
    _hold_legislative_election, _hold_presidential_election, _presidential_ballots, _referendum_ballots, _voters, blank_returners, run_simulation,
)
from api.domain.polity.tick_state import TickState
from api.tests.polity_golden import golden_config


def _with(config: Any, gave_up: float, left: float, **vote: Any) -> Any:
    return dataclasses.replace(config, vote=dataclasses.replace(
        config.vote, blank_return_gave_up=gave_up, blank_return_left=left, **vote,
    ))


def _citizen(cid: int, at: float, engagement: str | None = None, **kw: Any) -> Citizen:
    return Citizen(citizen_id=cid, issue_positions=(at,), issue_priorities=(1.0,), blank_threshold=0.1, ambition_score=0.5,
                   pledged_platform=(at,), revealed_position=(at,), engagement=engagement, **kw)


NOMINEES = [_citizen(1, 0.1), _citizen(2, 0.3)]
FAR = 0.9  # nobody on the field is within the 0.1 they tolerate
NEAR = 0.15


def _field() -> list[Citizen]:
    """200 who gave up and 200 who left with nobody acceptable, then one of each who would find someone, and an engaged one."""
    return [
        *(_citizen(100 + i, FAR, "disengaged") for i in range(200)),
        *(_citizen(400 + i, FAR, "exited") for i in range(200)),
        _citizen(10, NEAR, "disengaged"), _citizen(11, NEAR, "exited"), _citizen(12, FAR),
    ]


def _ids(citizens: list[Citizen], config: PolityConfig, tick: int = 0) -> set[int]:
    return {c.citizen_id for c in blank_returners(citizens, NOMINEES, config, tick, None)}


def test_only_the_scenario_rule_runs_have_them_on_and_they_are_shares_and_refuse_the_models_ballots(tmp_path: Path) -> None:
    config = load_config()
    assert (config.vote.blank_return_gave_up, config.vote.blank_return_left) == (0.0, 0.0)
    for name in PROFILES:
        for engine in ("deterministic", "llm"):
            built = flagship_config(engine=engine, years=2, population=50, seats=8, seed=1, output_dir=tmp_path,
                                    max_batch_replays=0, provider=None, workers=1, profile=name)
            share = 0.25 if (name, engine) == ("scenario", "deterministic") else 0.0
            assert (built.vote.blank_return_gave_up, built.vote.blank_return_left) == (share, share), (name, engine)
    for setting, value, mode in (("blank_return_gave_up", 1.5, "utility"), ("blank_return_gave_up", 0.5, "llm"),
                                 ("blank_return_left", 0.5, "llm")):
        raw = json.loads(json.dumps(config.raw))
        raw["vote"].update({setting: value, "mode": mode})
        (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
        with pytest.raises(PolityConfigError, match=setting):
            load_config(tmp_path / "c.yaml")


def test_only_those_of_a_group_with_nobody_acceptable_come_back() -> None:
    config = load_config()
    field = _field()
    gave_up, left = set(range(100, 300)), set(range(400, 600))
    assert _ids(field, config) == set()
    assert _ids(field, _with(config, 1.0, 0.0)) == gave_up
    assert _ids(field, _with(config, 0.0, 1.0)) == left
    assert _ids(field, _with(config, 1.0, 1.0)) == gave_up | left  # never the two who would find someone, nor the engaged one
    assert _ids(field, _with(config, 1.0, 1.0, habitual_abstention=1.0)) == set()  # life keeps them away too
    no_blank = dataclasses.replace(config, institutions=dataclasses.replace(
        config.institutions, blank_vote_enabled=False, blank_vote_competitive=False))
    assert _ids(field, _with(no_blank, 1.0, 1.0)) == set()


def test_the_same_citizens_return_at_every_election_and_a_larger_share_keeps_them() -> None:
    config = load_config()
    field = _field()
    quarter, half = (_ids(field, _with(config, share, share)) for share in (0.25, 0.5))
    assert len(quarter) == pytest.approx(100, abs=25) and len(half) == pytest.approx(200, abs=30)
    assert quarter < half
    assert all(_ids(field, _with(config, 0.25, 0.25), tick) == quarter for tick in (4, 40, 119))


def test_a_returner_casts_the_blank_alone_at_the_presidential_election_and_votes_nowhere_else(tmp_path: Path) -> None:
    off = load_config()
    on = _with(off, 1.0, 1.0)
    citizens = [*NOMINEES, *(_citizen(100 + i, FAR, "disengaged") for i in range(3))]
    journal = Journal(tmp_path / "events.jsonl", "r")
    ballots_off, abstained_off = _presidential_ballots(citizens, NOMINEES, off, journal, 0, None, None)
    ballots_on, abstained_on = _presidential_ballots(citizens, NOMINEES, on, journal, 0, None, None)
    assert ballots_on == ballots_off + [["Blank"]] * 3  # no candidate on it: a runoff counts it for none
    assert abstained_off - abstained_on == 3

    assert _voters(citizens, on, 0) == _voters(citizens, off, 0)  # what the confidence vote polls
    parties = [Party(party_id=0, platform=(0.1,))]
    legislative = [_hold_legislative_election(citizens, parties, config, journal, 0) for config in (off, on)]
    assert legislative[0] == legislative[1]
    state = TickState(citizens=[_citizen(1, 0.1, role=Role.ELECTED, office=Office.PRESIDENT), *citizens[1:]], parties=[],
                      rupture_rng=np.random.default_rng(0), events_rng=np.random.default_rng(0),
                      sortition_rng=np.random.default_rng(0), last_ballots=[["citizen_1", "citizen_2"]] * 5)
    assert _referendum_ballots(state, off, 0) == _referendum_ballots(state, on, 0)


def test_returners_count_against_the_mandate_and_the_50_percent_rule_and_pick_no_finalist(tmp_path: Path) -> None:
    config = _with(load_config(), 1.0, 1.0)
    config = dataclasses.replace(config, legitimacy=dataclasses.replace(config.legitimacy, enabled=True),
                                 institutions=dataclasses.replace(config.institutions, blank_vote_competitive=True))

    def held(returners: int, shares: PolityConfig) -> tuple[dict[str, Any], Citizen]:
        # three voters for the first candidate and two for the second, the candidates included
        nominees = [_citizen(1, 0.1, role=Role.CANDIDATE), _citizen(2, 0.3, role=Role.CANDIDATE)]
        electors = [_citizen(3, 0.1), _citizen(4, 0.1), _citizen(5, 0.3),
                    *(_citizen(100 + i, FAR, "disengaged") for i in range(returners))]
        path = tmp_path / f"{returners}-{shares.vote.blank_return_gave_up}.jsonl"
        with Journal(path, "r") as journal:
            _hold_presidential_election([*nominees, *electors], [], shares, journal, 0, None, staggered=True)
        return json.loads(path.read_text().splitlines()[0]), nominees[0]

    alone, winner = held(1, _with(config, 0.0, 0.0))
    assert (alone["event_type"], winner.mandate_strength) == ("elected", 3 / 5)
    runoff, winner = held(1, config)  # 3 of 6 is no majority: the runoff, where the lone Blank counts for neither
    assert (runoff["event_type"], runoff["citizen_id"], runoff["payload"]["returned_blank"]) == ("elected", 1, 1)
    assert winner.mandate_strength == 3 / 6
    cancelled, _ = held(6, config)  # 6 blanks of 11
    assert (cancelled["event_type"], cancelled["payload"]["returned_blank"]) == ("election_invalidated", 6)


def _events(tmp_path: Path, config: PolityConfig) -> list[dict[str, Any]]:
    return [json.loads(line) for line in run_simulation(config, run_id="blank-return").read_text().splitlines()]


@pytest.mark.behavior("DET-05")
def test_the_settings_on_with_nobody_to_bring_back_change_no_byte_of_the_journal(tmp_path: Path) -> None:
    # the golden run tracks no emotions, so nobody gives up: the mechanism is on and never triggers
    paths = []
    for name, shares in (("off", (0.0, 0.0)), ("on", (1.0, 1.0))):
        config = _with(golden_config(tmp_path / name, llm=False), *shares, mode="utility")
        config = dataclasses.replace(config, run=dataclasses.replace(config.run, duration_years=6))
        paths.append(run_simulation(config, run_id="nobody"))
    assert paths[0].read_bytes() == paths[1].read_bytes()


def test_a_run_journals_who_came_back_and_counts_them_out_of_the_abstentions(tmp_path: Path) -> None:
    runs = {}
    for name, share in (("off", 0.0), ("on", 1.0)):
        config = flagship_config(engine="deterministic", years=12, population=100, seats=14, seed=1, output_dir=tmp_path / name,
                                 max_batch_replays=0, provider=None, workers=1, profile="scenario")
        config = dataclasses.replace(config, emotions=dataclasses.replace(
            config.emotions, disengage_anger=0.1, return_anger=0.05, exit_anger=0.3))
        runs[name] = _events(tmp_path / name, _with(config, share, share))
    first = next(i for i, e in enumerate(runs["on"]) if e["payload"].get("returned_blank"))
    off, on = runs["off"][first], runs["on"][first]
    assert runs["off"][:first] == runs["on"][:first]  # the same society up to the first election anyone comes back to
    assert off["event_type"] in ("elected", "election_no_winner") and "returned_blank" not in off["payload"]
    returned = on["payload"]["returned_blank"]
    assert off["payload"]["abstained"] == on["payload"].get("abstained", 0) + returned
    assert off["payload"]["abstained_by"]["gave_up"] == on["payload"].get("abstained_by", {}).get("gave_up", 0) + returned
    assert off["payload"]["abstained_by"].get("indifferent") == on["payload"]["abstained_by"].get("indifferent")
    for event in runs["on"]:
        payload = event["payload"]
        if "abstained_by" in payload and "abstained" in payload:
            assert sum(payload["abstained_by"].values()) == payload["abstained"]
        if event["event_type"] == "legislative_result":
            assert "returned_blank" not in payload
