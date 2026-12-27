"""ADR-045: some citizens stay home at a vote for reasons outside politics."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from api.domain.polity.citizen import Citizen, Office, Role, generate_population
from api.domain.polity.config import PolityConfigError, load_config
from api.domain.polity.run_polity_simulation import _abstention_causes, _referendum_ballots, audit_sample, ballots_today, run_simulation, stays_home
from api.domain.polity.tick_state import TickState
from api.tests.polity_golden import golden_config


def _with(config: Any, share: float) -> Any:
    return dataclasses.replace(config, vote=dataclasses.replace(config.vote, habitual_abstention=share))


def test_the_setting_ships_off_and_is_a_share(tmp_path: Path) -> None:
    config = load_config()
    assert config.vote.habitual_abstention == 0.0
    raw = json.loads(json.dumps(config.raw))
    raw["vote"]["habitual_abstention"] = 1.5
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
    with pytest.raises(PolityConfigError, match="habitual_abstention"):
        load_config(tmp_path / "c.yaml")


def test_the_share_kept_home_is_the_setting_the_same_at_every_vote_of_a_tick_and_new_each_tick() -> None:
    off = load_config()
    config = _with(off, 0.2)
    citizens = generate_population(config.citizens, 500, seed=1)
    home = {tick: {c.citizen_id for c in citizens if stays_home(c, config, tick)} for tick in range(20)}
    share = sum(map(len, home.values())) / (500 * 20)
    assert share == pytest.approx(0.2, abs=0.01)
    assert home[3] == {c.citizen_id for c in citizens if stays_home(c, config, 3)}  # every vote of the tick, every replay
    assert home[3] != home[4]
    assert not any(stays_home(c, off, t) for c in citizens for t in range(5))  # 0: nobody


def _abstained(tmp_path: Path, share: float) -> list[int]:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(config, run=dataclasses.replace(config.run, duration_years=2))
    journal = run_simulation(_with(config, share), run_id="habit")
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    return [e["payload"].get("abstained", 0) for e in events if e["event_type"] == "elected" and e["payload"].get("office") == "president"]


def test_a_run_keeps_more_citizens_home_at_the_presidential_election_with_the_setting_on(tmp_path: Path) -> None:
    off, on = _abstained(tmp_path / "off", 0.0), _abstained(tmp_path / "on", 0.3)
    assert len(off) == len(on) and on
    assert sum(on) > sum(off)


def test_every_abstention_at_an_election_has_one_cause(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(config, run=dataclasses.replace(config.run, duration_years=2),
                                 vote=dataclasses.replace(config.vote, habitual_abstention=0.3, turnout_cost=0.05))
    events = [json.loads(line) for line in run_simulation(config, run_id="causes").read_text().splitlines()]
    held = [e for e in events if e["event_type"] in ("elected", "election_no_winner", "legislative_result")]

    causes: dict[str, set[str]] = {}
    for event in held:
        payload = event["payload"]
        assert sum(payload.get("abstained_by", {}).values()) == payload.get("abstained", 0)
        causes.setdefault(event["event_type"], set()).update(payload.get("abstained_by", {}))
    assert causes["elected"] == {"away", "indifferent"}
    assert causes["legislative_result"] == {"away"}  # a party vote has no indifference rule


def test_a_citizen_who_gave_up_is_not_counted_as_kept_away_too() -> None:
    config = load_config()
    config = dataclasses.replace(config, vote=dataclasses.replace(config.vote, habitual_abstention=1.0))
    citizens = generate_population(config.citizens, 8, seed=1)
    citizens[0].engagement = citizens[1].engagement = "disengaged"
    assert _abstention_causes(citizens, config, 0) == {"gave_up": 2, "away": 6}


def test_nobody_kept_home_is_sampled_for_the_model_audit() -> None:
    config = load_config()
    citizens = generate_population(config.citizens, 50, seed=1)
    every = dataclasses.replace(config, vote=dataclasses.replace(config.vote, audit_fraction=1.0))
    assert audit_sample(citizens, every, 4) == citizens
    assert audit_sample(citizens, _with(every, 1.0), 4) == []


def test_a_referendum_is_a_vote_held_today_and_a_forecast_counts_everyone() -> None:
    def citizen(cid: int, at: float, **kw: Any) -> Citizen:
        return Citizen(citizen_id=cid, issue_positions=(at,), issue_priorities=(1.0,), blank_threshold=0.5,
                       ambition_score=0.5, pledged_platform=(at,), revealed_position=(at,), **kw)

    president = citizen(1, 0.2, role=Role.ELECTED, office=Office.PRESIDENT)
    state = TickState(citizens=[president, citizen(2, 0.8), *(citizen(10 + i, 0.75) for i in range(4))], parties=[],
                      rupture_rng=np.random.default_rng(0), events_rng=np.random.default_rng(0), sortition_rng=np.random.default_rng(0),
                      last_ballots=[["citizen_1", "citizen_2"]] * 5)
    everyone_home = _with(load_config(), 1.0)
    assert len(ballots_today(state, president, everyone_home) or []) == 6  # the forecast: every engaged citizen
    assert ballots_today(state, president, everyone_home, home_tick=4) is None  # held today: nobody came
    assert _referendum_ballots(state, everyone_home, 4) == []
