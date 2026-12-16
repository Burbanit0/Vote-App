"""ADR-043 option C: a president's restated position persuades, in proportion to each listener's enthusiasm."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from api.domain.polity.checkpoint import load_checkpoint
from api.domain.polity.citizen import generate_population, latent_structure
from api.domain.polity.config import PolityConfigError, load_config, validate_config
from api.domain.polity.opinion_dynamics import persuade
from api.domain.polity.run_polity_simulation import run_simulation
from api.tests.test_polity_agents import _AgentFakeClient, _agent_run_config

N = 12
ISSUE = 3


def _logit(p: float) -> float:
    return float(np.log(p / (1.0 - p)))


def _world() -> tuple[list[Any], Any]:
    config = dataclasses.replace(load_config().citizens, static_population=False)
    citizens = generate_population(config, N, seed=4)
    structure = latent_structure(config, N, seed=4)
    for c, row in zip(citizens, structure.anchors):
        c.latent_factors = tuple(float(x) for x in row)
        c.issue_positions = tuple(float(x) for x in structure.positions(row[None, :], [c.citizen_id])[0])
    speaker = citizens[0]
    speaker.revealed_position = tuple(0.9 for _ in speaker.issue_positions)
    return citizens, structure


# ── config ────────────────────────────────────────────────────────────────

def test_the_setting_ships_neutral_and_needs_the_dynamics_the_emotions_and_a_president_agent() -> None:
    config = load_config()
    assert config.dynamics.persuasion_step == 0.0
    wants = dataclasses.replace(config, dynamics=dataclasses.replace(config.dynamics, persuasion_step=0.1))
    for missing in (
        dataclasses.replace(wants, emotions=dataclasses.replace(wants.emotions, enabled=True), agents=dataclasses.replace(wants.agents, president=True)),
        dataclasses.replace(wants, dynamics=dataclasses.replace(wants.dynamics, enabled=True), agents=dataclasses.replace(wants.agents, president=True)),
        dataclasses.replace(wants, dynamics=dataclasses.replace(wants.dynamics, enabled=True), emotions=dataclasses.replace(wants.emotions, enabled=True)),
    ):
        with pytest.raises(PolityConfigError, match="persuasion_step"):
            validate_config(missing)


# ── the step ──────────────────────────────────────────────────────────────

def test_each_listener_closes_step_times_enthusiasm_of_the_logit_gap_and_nobody_else_moves() -> None:
    citizens, structure = _world()
    speaker, keen, cold, untracked = citizens[0], citizens[1], citizens[2], citizens[3]
    for c in citizens:
        c.enthusiasm = 0.0
    keen.enthusiasm, untracked.enthusiasm = 0.5, None
    before = {c.citizen_id: c.issue_positions for c in citizens}
    assert persuade(citizens, structure, speaker, [ISSUE], 0.2) == 1
    gap = _logit(0.9) - _logit(before[1][ISSUE])
    assert _logit(keen.issue_positions[ISSUE]) == pytest.approx(_logit(before[1][ISSUE]) + 0.2 * 0.5 * gap)
    assert keen.issue_positions != before[1]  # the issues that load with it move too
    for c in (speaker, cold, untracked):
        assert c.issue_positions == before[c.citizen_id]


def test_at_full_step_and_enthusiasm_a_listener_lands_on_the_stated_position_and_never_past_it() -> None:
    citizens, structure = _world()
    for c in citizens:
        c.enthusiasm = 1.0
    persuade(citizens, structure, citizens[0], [ISSUE], 1.0)
    assert all(c.issue_positions[ISSUE] == pytest.approx(0.9) for c in citizens[1:])


def test_a_faint_enthusiasm_moves_a_little_and_is_not_counted() -> None:
    citizens, structure = _world()
    for c in citizens:
        c.enthusiasm = 1e-9
    start = citizens[1].issue_positions[ISSUE]
    assert persuade(citizens, structure, citizens[0], [ISSUE, ISSUE + 1], 0.1) == 0
    assert citizens[1].issue_positions[ISSUE] != start


# ── in a run ──────────────────────────────────────────────────────────────

def _run_config(tmp_path: Path, step: float) -> Any:
    config = _agent_run_config(tmp_path)
    return dataclasses.replace(
        config, dynamics=dataclasses.replace(config.dynamics, enabled=True, persuasion_step=step),
        emotions=dataclasses.replace(config.emotions, enabled=True),
    )


def _run(tmp_path: Path, step: float) -> tuple[list[dict[str, Any]], float]:
    """The opinion-dynamics events, and the mean view on issue 9, which the fake president presses toward 1."""
    journal = run_simulation(_run_config(tmp_path, step), run_id="persuade", llm_client=_AgentFakeClient())
    steps = [e["payload"] for e in map(json.loads, journal.read_text().splitlines()) if e["event_type"] == "opinion_dynamics_step"]
    citizens = load_checkpoint(journal.parent / "checkpoint.json").state.citizens
    return steps, float(np.mean([c.issue_positions[9] for c in citizens]))


def test_a_run_journals_the_persuaded_and_draws_opinion_toward_the_president_only_with_the_step_on(tmp_path: Path) -> None:
    on, pressed = _run(tmp_path / "on", 0.2)
    off, left = _run(tmp_path / "off", 0.0)
    assert all(isinstance(s["persuaded"], int) for s in on) and sum(s["persuaded"] for s in on) > 0
    assert not any("persuaded" in s for s in off)
    assert pressed > left
