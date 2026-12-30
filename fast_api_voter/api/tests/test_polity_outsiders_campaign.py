"""ADR-056 (campaign.outsiders): a candidate without a party's nomination is in the vote-intention poll and takes the
same campaign turn as a nominee, with no party: nothing gives them a label or a base."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from api.domain.polity import run_polity_simulation as engine
from api.domain.polity.citizen import generate_population
from api.domain.polity.config import PolityConfigError, validate_config
from api.domain.polity.journal import Journal
from api.domain.polity.profiles import flagship_config
from api.domain.polity.run_frames import load_run_frames
from api.domain.polity.run_polity_simulation import run_simulation
from api.tests.test_polity_agents import _agent_run_config, _turn
from api.tests.test_polity_campaign import _CampaigningClient

NO_BASE = 'No party stands behind you, so a campaign addressed to "base" reaches nobody.'


class _Client(_CampaigningClient):
    """Every candidate names a position and campaigns, among its own base unless told; the system prompts are kept."""

    def __init__(self, audience: str = "base") -> None:
        super().__init__()
        self.audience = audience
        self.system_prompts: list[str] = []

    def complete_json(self, **kwargs: Any) -> str:
        if kwargs["json_schema"].get("title") != "CampaigningNomineeTurn":
            return str(super().complete_json(**kwargs))
        self.system_prompts.append(kwargs["system_prompt"])
        self.nominee_prompts.append(kwargs["user_prompt"])
        return json.dumps(_turn(positions=[{"dimension": 9, "target": 1.0}], campaign={"issue": 0, "audience": self.audience}))


def _config(output_dir: Path, *, outsiders: bool, rupture: float = 0.05) -> Any:
    config = _agent_run_config(output_dir)
    return dataclasses.replace(
        config,
        candidacy=dataclasses.replace(
            config.candidacy, rupture_path_enabled=rupture > 0, rupture_base_probability=rupture,
        ),
        campaign=dataclasses.replace(config.campaign, salience_step=0.25, max_reached=3, outsiders=outsiders),
    )


def _events(journal: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in journal.read_text().splitlines()]


def _outsiders_by_election(events: list[dict[str, Any]]) -> dict[int, set[int]]:
    """For each poll's tick, who declared on the rupture path since the last presidential election and was not
    then nominated by their party."""
    standing: set[int] = set()
    found: dict[int, set[int]] = {}
    for event in events:
        if event["event_type"] == "candidacy_declared":
            if event["payload"]["path"] == "rupture":
                standing.add(event["citizen_id"])
            else:
                standing.discard(event["citizen_id"])
        elif event["event_type"] == "vote_intention_poll":
            found[event["tick"]] = set(standing)
        elif event["event_type"] in ("elected", "election_no_winner", "election_invalidated"):
            if event["payload"]["office"] == "president":
                standing = set()
    return found


@pytest.mark.parametrize("crowd", [True, False])
def test_an_outsider_is_polled_and_takes_a_campaign_turn_with_no_party(tmp_path: Path, crowd: bool) -> None:
    config = _config(tmp_path, outsiders=True)
    client = _Client()
    journal = run_simulation(
        dataclasses.replace(config, llm=dataclasses.replace(config.llm, crowd=crowd)), run_id="o", llm_client=client,
    )
    load_run_frames(journal.parent)  # the explorer replays an outsider's turn too
    events = _events(journal)
    outsiders = _outsiders_by_election(events)
    assert any(outsiders.values()), "no outsider stood: the test would prove nothing"
    for poll in (e for e in events if e["event_type"] == "vote_intention_poll"):
        payload, tick = poll["payload"], poll["tick"]
        polled = {s["citizen_id"] for s in payload["shares"]}
        assert outsiders[tick] <= polled
        assert sum(s["share"] for s in payload["shares"]) + payload["blank"] + payload["abstain"] == pytest.approx(1.0)
        turns = {
            e["citizen_id"] for e in events
            if e["tick"] == tick and e["event_type"] == "agent_turn" and e["payload"]["role"] == "nominee"
        }
        assert turns == polled
        for run in (e for e in events if e["tick"] == tick and e["event_type"] == "campaign_run"):
            if run["citizen_id"] in outsiders[tick]:
                assert run["payload"]["citizens"] == 0  # "base", and no party to be one
    alone = [s for s in client.system_prompts if NO_BASE in s]
    assert alone and all("in your own name, without a party's nomination" in s for s in alone)
    assert all("party's nominee" not in s for s in alone)
    assert any("- you (no party)" in p for p in client.nominee_prompts)
    assert any("You are your party's nominee" in s for s in client.system_prompts)  # the nominees' prompt stands


def test_every_outsider_s_turn_moves_its_platform_and_runs_its_campaign(tmp_path: Path) -> None:
    events = _events(run_simulation(_config(tmp_path, outsiders=True), run_id="u", llm_client=_Client("undecided")))
    theirs = {(tick, cid) for tick, cids in _outsiders_by_election(events).items() for cid in cids}
    of = {
        kind: [
            e for e in events
            if e["event_type"] == kind and (e["tick"], e["citizen_id"]) in theirs
            and e["payload"].get("role") != "president"  # one who wins takes the president's turn the same tick
        ]
        for kind in ("agent_turn", "campaign_run")
    }
    assert theirs and len(of["agent_turn"]) == len(of["campaign_run"]) == len(theirs)
    assert any(e["payload"]["shifts"] for e in of["agent_turn"])


def test_off_an_outsider_is_in_no_poll(tmp_path: Path) -> None:
    events = _events(run_simulation(_config(tmp_path, outsiders=False), run_id="off", llm_client=_Client()))
    outsiders = _outsiders_by_election(events)
    assert any(outsiders.values())
    for poll in (e for e in events if e["event_type"] == "vote_intention_poll"):
        assert not outsiders[poll["tick"]] & {s["citizen_id"] for s in poll["payload"]["shares"]}


def test_with_no_outsider_nothing_moves(tmp_path: Path) -> None:
    off = run_simulation(_config(tmp_path / "off", outsiders=False, rupture=0), run_id="run", llm_client=_Client())
    on = run_simulation(_config(tmp_path / "on", outsiders=True, rupture=0), run_id="run", llm_client=_Client())
    assert on.read_bytes() == off.read_bytes()


def test_a_sitting_outsider_standing_again_is_polled_and_campaigns(tmp_path: Path) -> None:
    config = _config(tmp_path, outsiders=True, rupture=0)
    config = dataclasses.replace(
        config,
        llm=dataclasses.replace(config.llm, crowd=False),
        candidacy=dataclasses.replace(config.candidacy, outsider_president_stands=True),
    )
    citizens = generate_population(config.citizens, 30, 1)
    holder = citizens[0]
    holder.role, holder.office, holder.won_as_outsider = engine.Role.ELECTED, engine.Office.PRESIDENT, True
    holder.ambition_score = 0.0  # no party would pick them
    for citizen in citizens[1:]:
        citizen.blank_threshold = 0.0  # nobody is close enough: all undecided
    client = _Client("undecided")
    path = tmp_path / "events.jsonl"
    with Journal(path, run_id="sitting") as journal:
        engine._hold_presidential_election(
            citizens, engine.initialize_parties(citizens, config.parties.initial_count, 1), config, journal, 16, None,
            agent_client=client,
        )
    events = _events(path)
    [poll] = [e for e in events if e["event_type"] == "vote_intention_poll"]
    assert holder.citizen_id in {s["citizen_id"] for s in poll["payload"]["shares"]}
    assert any(e["event_type"] == "agent_turn" and e["citizen_id"] == holder.citizen_id for e in events)
    [run] = [e for e in events if e["event_type"] == "campaign_run" and e["citizen_id"] == holder.citizen_id]
    assert run["payload"]["citizens"] == len(citizens) - 1  # no campaign_rng here, so no cap: all the undecided


class _Crash(Exception):
    pass


def test_a_run_with_outsiders_campaigning_resumes_to_the_same_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    uninterrupted = run_simulation(_config(tmp_path / "a", outsiders=True), run_id="run", llm_client=_Client())
    real_phase = engine._run_accountability_phase

    def crash_at_tick_7(citizens: Any, config: Any, journal: Any, tick: int, llm_client: Any = None, **kwargs: Any) -> Any:
        if tick == 7:
            raise _Crash("killed mid-tick")
        return real_phase(citizens, config, journal, tick, llm_client, **kwargs)

    monkeypatch.setattr(engine, "_run_accountability_phase", crash_at_tick_7)
    with pytest.raises(_Crash):
        run_simulation(_config(tmp_path / "b", outsiders=True), run_id="run", llm_client=_Client())
    monkeypatch.undo()
    resumed = run_simulation(_config(tmp_path / "b", outsiders=True), run_id="run", resume=True, llm_client=_Client())
    assert resumed.read_bytes() == uninterrupted.read_bytes()


def test_the_setting_needs_agent_nominees_and_refuses_the_staggered_campaign(tmp_path: Path) -> None:
    config = _config(tmp_path, outsiders=True)
    validate_config(config)
    with pytest.raises(PolityConfigError, match="ADR-056.*only an agent's"):
        validate_config(dataclasses.replace(
            config, agents=dataclasses.replace(config.agents, nominees=False),
            campaign=dataclasses.replace(config.campaign, salience_step=0.0),
        ))
    with pytest.raises(PolityConfigError, match="before the field is closed"):
        validate_config(dataclasses.replace(
            config, institutions=dataclasses.replace(config.institutions, staggered_election=True),
        ))


@pytest.mark.parametrize(("llm_engine", "expected"), [("llm", True), ("deterministic", False)])
def test_the_scenario_profile_turns_it_on_where_nominees_are_agents(tmp_path: Path, llm_engine: str, expected: bool) -> None:
    config = flagship_config(
        engine=llm_engine, years=4, population=30, seats=10, seed=1, output_dir=tmp_path, max_batch_replays=1,
        provider=None, workers=1, profile="scenario",
    )
    assert config.campaign.outsiders is expected
    validate_config(config)
