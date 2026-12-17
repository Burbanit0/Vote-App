"""ADR-043 option C: a president's restated position persuades, in proportion to each listener's enthusiasm."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from api.domain.polity.checkpoint import load_checkpoint
from api.domain.polity.citizen import LatentStructure, generate_population, latent_structure
from api.domain.polity.config import PolityConfigError, load_config, validate_config
from api.domain.polity.opinion_dynamics import persuade
from api.domain.polity.run_polity_simulation import run_simulation
from api.tests.test_polity_agents import _AgentFakeClient, _agent_run_config

N = 12
ISSUE = 3


def _logit(p: float) -> float:
    return float(np.log(p / (1.0 - p)))


def _world(stated: float = 0.9) -> tuple[list[Any], Any]:
    config = dataclasses.replace(load_config().citizens, static_population=False)
    citizens = generate_population(config, N, seed=4)
    structure = latent_structure(config, N, seed=4)
    for c, row in zip(citizens, structure.anchors):
        c.latent_factors = tuple(float(x) for x in row)
        c.issue_positions = tuple(float(x) for x in structure.positions(row[None, :], [c.citizen_id])[0])
    citizens[0].revealed_position = tuple(stated for _ in citizens[0].issue_positions)
    return citizens, structure


def _positions(citizens: list[Any]) -> list[tuple[float, ...]]:
    return [c.issue_positions for c in citizens]


# ── config ────────────────────────────────────────────────────────────────

def _with_step(config: Any, **dynamics: Any) -> Any:
    return dataclasses.replace(config, dynamics=dataclasses.replace(config.dynamics, **{"persuasion_step": 0.1, **dynamics}))


def test_the_setting_ships_neutral_and_needs_the_dynamics_and_a_president_agent(tmp_path: Path) -> None:
    assert load_config().dynamics.persuasion_step == 0.0
    agent = _agent_run_config(tmp_path)
    with pytest.raises(PolityConfigError, match="persuasion_step"):
        validate_config(_with_step(agent))  # no dynamics
    with pytest.raises(PolityConfigError, match="persuasion_step"):
        validate_config(_with_step(dataclasses.replace(agent, agents=dataclasses.replace(agent.agents, president=False)), enabled=True))
    validate_config(_with_step(agent, enabled=True))
    validate_config(_with_step(agent, enabled=True, susceptibility=0.9, anchor_follow=0.3))  # persuasion moves the anchor, no forum needed


# ── the step ──────────────────────────────────────────────────────────────

def test_each_listener_closes_step_times_enthusiasm_of_the_logit_gap_and_nobody_else_moves() -> None:
    citizens, structure = _world()
    before = _positions(citizens)
    feeling = [0.0] * N
    feeling[1] = 0.5
    assert persuade(citizens, structure, citizens[0], [ISSUE], 0.2, feeling) == 1
    gap = _logit(0.9) - _logit(before[1][ISSUE])
    assert _logit(citizens[1].issue_positions[ISSUE]) == pytest.approx(_logit(before[1][ISSUE]) + 0.2 * 0.5 * gap)
    assert citizens[1].issue_positions != before[1]  # the issues that load with it move too
    assert [c.issue_positions for c in citizens[2:]] == before[2:] and citizens[0].issue_positions == before[0]


def test_the_speaker_is_never_persuaded_whatever_their_enthusiasm() -> None:
    citizens, structure = _world()
    before = citizens[0].issue_positions
    persuade(citizens, structure, citizens[0], [ISSUE], 0.5, [1.0] * N)
    assert citizens[0].issue_positions == before


def test_at_full_step_and_enthusiasm_a_listener_lands_on_the_stated_position() -> None:
    citizens, structure = _world()
    persuade(citizens, structure, citizens[0], [ISSUE], 1.0, [1.0] * N)
    assert all(c.issue_positions[ISSUE] == pytest.approx(0.9) for c in citizens[1:])


@pytest.mark.parametrize("issues", [[ISSUE, ISSUE + 1], [0, 5, 11]])
def test_several_issues_move_in_one_step_whatever_their_order_and_nobody_goes_past_any(issues: list[int]) -> None:
    citizens, structure = _world()
    before = _positions(citizens)
    persuade(citizens, structure, citizens[0], issues, 1.0, [1.0] * N)
    for c, start in zip(citizens[1:], before[1:]):
        for i in issues:
            assert (c.issue_positions[i] - 0.9) * (start[i] - 0.9) >= -1e-12  # still on the side it started from, or on it
    turned, _ = _world()
    persuade(turned, structure, turned[0], issues[::-1], 1.0, [1.0] * N)
    assert np.allclose(_positions(turned), _positions(citizens))


def test_a_step_that_would_carry_a_listener_past_one_issue_is_scaled_down_to_it() -> None:
    """Issues 0 and 1 load alike and need different moves (logits 1 and 3): their summed steps would take issue 0 to 4,
    past the stated position, so the whole step shrinks until issue 0 lands on it."""
    structure = LatentStructure(loadings=np.array([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0]]), anchors=np.zeros((2, 2)), residuals=np.zeros((2, 3)))
    citizens, _ = _world()
    speaker, listener = citizens[0], citizens[1]
    speaker.citizen_id, listener.citizen_id = 0, 1
    listener.latent_factors = (0.0, 0.0)
    listener.issue_positions = tuple(float(x) for x in structure.positions(np.zeros((1, 2)), [1])[0])  # 0.5 on every issue
    speaker.revealed_position = (1.0 / (1.0 + np.exp(-1.0)), 1.0 / (1.0 + np.exp(-3.0)), 0.5)  # logits 1, 3, 0
    persuade([speaker, listener], structure, speaker, [0, 1, 2], 1.0, [0.0, 1.0])
    assert _logit(listener.issue_positions[0]) == pytest.approx(1.0) and _logit(listener.issue_positions[1]) == pytest.approx(1.0)


def _alone(loadings: list[list[float]], stated_logits: tuple[float, ...], issues: list[int]) -> tuple[Any, Any]:
    """A listener at 0.5 everywhere, persuaded at full step and enthusiasm on `issues` of a hand-made structure."""
    structure = LatentStructure(loadings=np.array(loadings), anchors=np.zeros((2, 2)), residuals=np.zeros((2, len(loadings))))
    citizens, _ = _world()
    speaker, listener = citizens[0], citizens[1]
    speaker.citizen_id, listener.citizen_id = 0, 1
    listener.latent_factors = (0.0, 0.0)
    listener.issue_positions = tuple(float(x) for x in structure.positions(np.zeros((1, 2)), [1])[0])
    speaker.revealed_position = tuple(float(1.0 / (1.0 + np.exp(-x))) for x in stated_logits)
    persuade([speaker, listener], structure, speaker, issues, 1.0, [0.0, 1.0])
    return listener, [_logit(p) for p in listener.issue_positions]


def test_two_nearly_parallel_issues_pulled_apart_cancel_and_move_no_other_issue() -> None:
    """Issues 0 and 1 load almost alike (singular values 1.4 and 1e-4) and are stated on either side of the listener. One
    joint least-squares step met both by a factor move of about 2e4 (|factors| 557 in a run); capping its length still
    left it pointing along the second factor, so issue 2, which nobody restated, moved 2 logits. Summed, they cancel."""
    _, logits = _alone([[1.0, 0.0], [1.0, 1e-4], [0.0, 1.0]], (1.0, -1.0, 0.0), [0, 1])
    assert all(abs(x) < 1e-3 for x in logits)


def test_two_issues_pulled_apart_each_move_toward_their_stated_position_never_past_it() -> None:
    """60 degrees apart, stated at +1 and -1: each moves part of the way, the right way."""
    _, logits = _alone([[1.0, 0.0], [0.5, 0.866], [0.0, 1.0]], (1.0, -1.0, 0.0), [0, 1])
    assert 0.0 < logits[0] <= 1.0 and -1.0 <= logits[1] < 0.0


def test_a_restated_issue_the_stronger_pull_would_drag_back_holds_still() -> None:
    """60 degrees apart, stated at +1 and -3 from 0: summed, the pull on issue 1 drags issue 0 to -0.5, away from its +1.
    Issue 0 holds still instead, and issue 1 still moves toward -3, never past it. Issue 2, which nobody restated, moves
    more than it would have (-2.6 against -2.25 summed): holding an issue still drops what offset it."""
    _, logits = _alone([[1.0, 0.0], [0.5, 0.866], [0.0, 1.0]], (1.0, -3.0, 0.0), [0, 1])
    assert logits[0] == pytest.approx(0.0, abs=1e-12) and -3.0 <= logits[1] < 0.0
    assert logits[2] == pytest.approx(-2.598, abs=1e-3)


def test_a_restated_issue_already_at_or_past_its_stated_position_is_not_dragged_back() -> None:
    """Stated at 1.0 and 0.0 (read as logits 4.6 and 0); the listener already sits at 0.995 on issue 0, past the stated edge,
    so it wants nothing there. The pull on issue 1 alone would drag issue 0 down to about 3; it holds instead."""
    structure = LatentStructure(loadings=np.array([[1.0, 0.0], [0.5, 0.866]]), anchors=np.zeros((2, 2)), residuals=np.zeros((2, 2)))
    citizens, _ = _world()
    speaker, listener = citizens[0], citizens[1]
    speaker.citizen_id, listener.citizen_id = 0, 1
    start = np.array([_logit(0.995), 0.0])
    listener.latent_factors = tuple(float(x) for x in np.linalg.solve(structure.loadings, start))
    listener.issue_positions = tuple(float(x) for x in structure.positions(np.array([listener.latent_factors]), [1])[0])
    speaker.revealed_position = (1.0, 0.0)
    persuade([speaker, listener], structure, speaker, [0, 1], 1.0, [0.0, 1.0])
    assert _logit(listener.issue_positions[0]) == pytest.approx(start[0]) and _logit(listener.issue_positions[1]) < 0.0


def test_an_issue_no_factor_loads_on_is_left_alone_and_breaks_nothing() -> None:
    with np.errstate(all="raise"):
        _, logits = _alone([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]], (1.0, 1.0, 0.0), [0, 1])
    assert logits[1] == pytest.approx(1.0) and logits[2] == pytest.approx(0.0)


def test_a_stated_bound_pulls_as_a_stated_edge_and_moves_nobody_already_beyond_it() -> None:
    at_one, structure = _world(1.0)
    at_edge, _ = _world(0.99)
    persuade(at_one, structure, at_one[0], [ISSUE], 0.2, [0.5] * N)
    persuade(at_edge, structure, at_edge[0], [ISSUE], 0.2, [0.5] * N)
    assert _positions(at_one) == _positions(at_edge)
    beyond, _ = _world(1.0)
    beyond[1].issue_positions = tuple(0.999 if i == ISSUE else p for i, p in enumerate(beyond[1].issue_positions))
    kept = beyond[1].issue_positions
    persuade(beyond, structure, beyond[0], [ISSUE], 0.2, [0.5] * N)
    assert beyond[1].issue_positions == kept


def test_only_a_counted_move_is_counted() -> None:
    citizens, structure = _world()
    assert persuade(citizens, structure, citizens[0], [ISSUE, ISSUE + 1], 0.1, [1e-9] * N) == 0  # a faint enthusiasm moves a little
    there, _ = _world()
    for c in there:
        c.issue_positions = tuple(0.9 for _ in c.issue_positions)
    assert persuade(there, structure, there[0], [ISSUE], 0.1, [1.0] * N) == 0  # everyone already where the president stands


# ── in a run ──────────────────────────────────────────────────────────────

def _run(tmp_path: Path, step: float) -> tuple[dict[int, dict[str, Any]], dict[int, list[Any]], float]:
    """The opinion-dynamics events and the president's moves, by tick, and the mean view on issue 9, which the fake
    president presses toward 1 every tick, and keeps naming once there."""
    config = _agent_run_config(tmp_path)
    config = dataclasses.replace(config, dynamics=dataclasses.replace(config.dynamics, enabled=True, persuasion_step=step))
    journal = run_simulation(config, run_id="persuade", llm_client=_AgentFakeClient())
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    steps = {e["tick"]: e["payload"] for e in events if e["event_type"] == "opinion_dynamics_step"}
    moves = {e["tick"]: e["payload"]["shifts"] for e in events if e["event_type"] == "agent_turn" and e["payload"]["role"] == "president"}
    citizens = load_checkpoint(journal.parent / "checkpoint.json").state.citizens
    return steps, moves, float(np.mean([c.issue_positions[9] for c in citizens]))


def test_a_run_journals_the_persuaded_and_draws_opinion_toward_the_president_only_with_the_step_on(tmp_path: Path) -> None:
    on, moves, pressed = _run(tmp_path / "on", 0.2)
    off, _, left = _run(tmp_path / "off", 0.0)
    assert all(isinstance(s["persuaded"], int) for s in on.values()) and sum(s["persuaded"] for s in on.values()) > 0
    assert not any("persuaded" in s for s in off.values())
    assert pressed > left
    assert any(not moved and on[tick]["persuaded"] > 0 for tick, moved in moves.items())  # restating, not only moving, persuades


def test_listeners_are_weighed_by_the_president_as_they_now_stand_not_by_last_tick_s_emotion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from api.domain.polity import run_polity_simulation as sim
    from api.domain.polity.accountability import self_gap

    stale = []

    def spy(citizens: Any, structure: Any, speaker: Any, issues: Any, step: float, enthusiasm: Any, anchor_follow: float = 0.0) -> int:
        live = [0.0 if c is speaker else max(0.0, min(1.0, 1.0 - self_gap(c, speaker) / c.blank_threshold)) for c in citizens]
        assert list(enthusiasm) == pytest.approx(live)
        stale.append(any(abs(e - (c.enthusiasm or 0.0)) > 1e-6 for c, e in zip(citizens, enthusiasm) if c is not speaker))
        return persuade(citizens, structure, speaker, issues, step, enthusiasm, anchor_follow)

    monkeypatch.setattr(sim, "persuade", spy)
    config = _agent_run_config(tmp_path)
    config = dataclasses.replace(
        config, dynamics=dataclasses.replace(config.dynamics, enabled=True, persuasion_step=0.2), emotions=dataclasses.replace(config.emotions, enabled=True),
    )
    run_simulation(config, run_id="persuade", llm_client=_AgentFakeClient())
    assert stale and any(stale)
