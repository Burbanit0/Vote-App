"""ADR-049: three settings on a sitting president's re-election, all off by default -- voters' uncertainty about
newcomers, an outsider president standing again, and a president moving toward the citizens."""
from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path
from typing import cast

import numpy as np
import pytest
import yaml

import api.domain.polity.run_polity_simulation as engine
from api.domain.polity.citizen import Citizen, Office
from api.domain.polity.config import PolityConfig, PolityConfigError, load_config
from api.domain.polity.institutional_clock import InstitutionalClock
from api.domain.polity.journal import Journal
from api.domain.polity.profiles import flagship_config
from api.domain.polity.simple_rules import candidate_utility
from api.domain.polity.run_frames import read_census, replay
from api.domain.polity.run_projection import build_projection
from api.domain.polity.tick_state import TickState

BASE = load_config()


def _citizen(cid: int, positions: tuple[float, ...], *, ambition: float = 0.9, mandates: int = 0) -> Citizen:
    return Citizen(
        citizen_id=cid, issue_positions=positions, issue_priorities=(1 / len(positions),) * len(positions),
        blank_threshold=0.5, ambition_score=ambition, party_affiliation=0, mandates_served=mandates,
        pledged_platform=positions, revealed_position=positions,
    )


def test_voters_judge_a_newcomer_further_off_than_someone_who_held_the_office() -> None:
    voter = _citizen(0, (0.2, 0.2))
    newcomer, former = _citizen(1, (0.5, 0.5)), _citizen(2, (0.5, 0.5), mandates=1)
    unsure = dataclasses.replace(BASE.vote, newcomer_uncertainty=0.4)

    assert candidate_utility(voter, newcomer, BASE.vote) == pytest.approx(-0.3)
    assert candidate_utility(voter, former, unsure) == pytest.approx(-0.3)
    assert candidate_utility(voter, newcomer, unsure) == pytest.approx(-math.hypot(0.3, 0.4))


def _stands(config: PolityConfig, holder: Citizen, tmp_path: Path, *, nominees: tuple[Citizen, ...] = (),
            barred: frozenset[int] = frozenset()) -> list[int]:
    with Journal(tmp_path / "events.jsonl", "r") as journal:
        stood = engine._sitting_outsider([holder], list(nominees), holder.citizen_id, barred, config, journal, 16)
    return [c.citizen_id for c in stood]


def test_an_outsider_president_stands_again_unless_limited_or_barred(tmp_path: Path) -> None:
    def president(mandates: int = 1, outsider: bool = True, ambition: float = 0.9) -> Citizen:
        citizen = _citizen(7, (0.5,), ambition=ambition, mandates=mandates)
        citizen.won_as_outsider = outsider
        return citizen

    assert _stands(BASE, president(), tmp_path) == [7]  # however ambitious
    assert _stands(BASE, president(ambition=0.0, outsider=False), tmp_path) == []  # a party's president is the party's
    assert _stands(BASE, president(mandates=2), tmp_path) == []  # term limit
    assert _stands(BASE, president(), tmp_path, barred=frozenset({7})) == []
    assert _stands(BASE, president(), tmp_path, nominees=(president(),)) == []


def test_a_recalled_outsider_is_not_put_back_on_the_ballot(tmp_path: Path) -> None:
    """ADR-049 is for a sitting president: once recalled, one stands at the snap election only if they declare."""
    config = dataclasses.replace(BASE, institutions=dataclasses.replace(
        BASE.institutions, snap_election_on_recall=True, recalled_barred_from_snap_election=False))
    recalled = _citizen(7, (0.5,), mandates=1)
    recalled.won_as_outsider = True
    state = TickState(citizens=[recalled], parties=[], rupture_rng=np.random.default_rng(0), events_rng=np.random.default_rng(0),
                      sortition_rng=np.random.default_rng(0))
    clock = InstitutionalClock.from_config(config.institutions, config.run, config.sortition_chamber)
    with Journal(tmp_path / "snap.jsonl", "r") as journal:
        context = engine.TickContext(tick=16, config=config, journal=journal, client=None, clock=clock, graph=None,
                                     snapshots_path=tmp_path / "snapshots.jsonl", election=None)
        context.president_before_accountability = [recalled]  # in office before the vote, vacated by it
        engine._phase_snap_election(context, state)
    assert state.pending_rerun is not None and state.pending_rerun.incumbent_id == 7
    assert _stands(config, recalled, tmp_path, barred=state.pending_rerun.barred_candidate_ids) == []


def test_a_run_puts_the_outsider_president_back_in_the_field(tmp_path: Path) -> None:
    paths = [cast("dict[str, object]", e["payload"]).get("path")
             for e in _run(tmp_path, seed=5, outsider_president_stands=True) if e["event_type"] == "candidacy_declared"]

    assert "incumbent" in paths


def _run(tmp_path: Path, seed: int = 2, **candidacy: object) -> list[dict[str, object]]:
    config = flagship_config(engine="deterministic", years=12, population=60, seats=9, seed=seed, output_dir=tmp_path,
                             max_batch_replays=0, provider=None, workers=1, profile="scenario")
    config = dataclasses.replace(config, candidacy=dataclasses.replace(config.candidacy, **candidacy))
    journal = engine.run_simulation(config, run_id="r")
    return [json.loads(line) for line in journal.read_text().splitlines()]


def test_the_president_moves_toward_the_citizens_once_a_year(tmp_path: Path) -> None:
    events = _run(tmp_path, president_step=0.1)
    moves = [e for e in events if e["event_type"] == "president_repositioned"]

    assert moves
    assert all(e["tick"] % 4 == 3 for e in moves)
    shifts = [e["payload"]["shift"] for e in moves]
    assert 0 < max(shifts) <= 0.1 + 1e-9


def test_the_replay_shows_the_president_where_they_moved(tmp_path: Path) -> None:
    moves = {e["tick"]: e for e in _run(tmp_path, president_step=0.1) if e["event_type"] == "president_repositioned"}
    [config_path] = tmp_path.rglob("config.json")
    run_dir = config_path.parent
    saved = json.loads(config_path.read_text())
    census = read_census(run_dir / "snapshots.jsonl", saved["run"]["population_size"])
    events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]

    for tick, state, _marks in replay(events, census, build_projection(saved, census), saved["run"]["ticks_per_year"]):
        if tick in moves:
            move = cast("dict[str, list[float]]", moves[tick]["payload"])
            assert state.citizens[cast(int, moves[tick]["citizen_id"])].revealed == tuple(move["platform"])


def test_the_step_shortens_the_distance_to_the_mean_citizen(tmp_path: Path) -> None:
    president = _citizen(1, (0.9, 0.9), mandates=1)
    president.office = Office.PRESIDENT
    citizens = [president, _citizen(2, (0.1, 0.1)), _citizen(3, (0.2, 0.2))]
    config = dataclasses.replace(BASE, candidacy=dataclasses.replace(BASE.candidacy, president_step=0.1,
                                                                    incumbent_keeps_record=True))
    with Journal(tmp_path / "events.jsonl", "r") as journal:
        context = engine.TickContext.__new__(engine.TickContext)
        context.config, context.journal, context.tick = config, journal, 3
        state = engine._fresh_tick_state(config)
        state.citizens = citizens
        engine._court_voters(context, state)

    assert president.revealed_position is not None
    centre = np.array([c.issue_positions for c in citizens]).mean(axis=0)
    before = float(np.linalg.norm(np.array((0.9, 0.9)) - centre))
    assert float(np.linalg.norm(np.array(president.revealed_position) - centre)) == pytest.approx(before - 0.1)


def test_the_shipped_config_leaves_all_three_off() -> None:
    assert BASE.candidacy.president_step == 0.0
    assert not BASE.candidacy.outsider_president_stands
    assert BASE.vote.newcomer_uncertainty == 0.0


@pytest.mark.parametrize("changes, match", [
    ({"candidacy": {"president_step": 0.05}}, "incumbent_keeps_record"),
    ({"candidacy": {"president_step": 0.05, "incumbent_keeps_record": True}, "agents": {"president": True},
      "llm": {"enabled": True}}, "moves the president"),
    ({"candidacy": {"outsider_president_stands": True}, "llm": {"enabled": True}}, "decides who stands"),
    ({"candidacy": {"president_step": 0.05, "incumbent_keeps_record": True}, "llm": {"enabled": True}}, "moves the president"),
    ({"vote": {"newcomer_uncertainty": 0.1, "mode": "llm"}, "llm": {"enabled": True}}, "casts the ballots"),
])
def test_settings_that_would_do_nothing_are_refused(tmp_path: Path, changes: dict[str, dict[str, object]], match: str) -> None:
    raw = json.loads(json.dumps(load_config().raw))
    for section, values in changes.items():
        raw[section].update(values)
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))

    with pytest.raises(PolityConfigError, match=match):
        load_config(tmp_path / "c.yaml")
