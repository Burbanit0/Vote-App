"""ADR-055: citizens.orient_issues -- the ends the owner grouped go together in every run."""
from __future__ import annotations

import dataclasses
import itertools
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from api.domain.polity import profiles
from api.domain.polity.agents import ISSUES
from api.domain.polity.checkpoint import config_hash, load_checkpoint
from api.domain.polity.citizen import ISSUE_DIRECTIONS, generate_population, latent_structure
from api.domain.polity.config import PolityConfig, PolityConfigError, load_config, validate_config
from api.domain.polity.run_polity_simulation import run_simulation
from api.domain.polity.run_projection import build_projection
from api.tests.test_polity_run_simulation import _SimulatedCrash

SEEDS = range(300)
OFF = load_config().citizens
ON = dataclasses.replace(OFF, orient_issues=True)
FREE = [12, 19]


def _ends(group: int) -> dict[str, str]:
    return {ISSUES[i].name: (ISSUES[i].high if d > 0 else ISSUES[i].low) for i, d in ISSUE_DIRECTIONS[group].items()}


def test_the_table_is_the_owners_two_groups() -> None:
    assert _ends(0) == {
        "taxation": "high taxes", "public spending": "large public services", "welfare": "generous welfare",
        "labour": "strong worker protection", "trade": "protection of local industry", "housing": "public housing",
        "healthcare": "universal public care", "education": "a uniform public school",
        "agriculture": "small subsidised farms", "technology": "strict regulation",
    }
    assert _ends(1) == {
        "immigration": "open", "policing": "civil liberties first", "environment": "climate first",
        "energy": "renewables only", "sovereignty": "international integration", "defence": "low military spending",
        "religion": "strict secularism", "social mores": "progressive values",
    }
    assert sorted([*ISSUE_DIRECTIONS[0], *ISSUE_DIRECTIONS[1], *FREE]) == list(range(20))  # regions, direct democracy


@pytest.mark.parametrize(("profile", "llm", "expected"), [
    ("scenario", False, True), ("scenario", True, False), ("flagship", False, False), ("flagship", True, False),
    ("exploration", False, False), ("exploration", True, False),
])
def test_the_setting_is_on_in_the_scenario_profiles_rule_runs_only(profile: str, llm: bool, expected: bool) -> None:
    config = load_config()
    config = dataclasses.replace(config, llm=dataclasses.replace(config.llm, enabled=llm))
    assert profiles.apply_profile(profile, config).citizens.orient_issues is expected


def test_the_setting_ships_off_and_needs_the_named_latent_issues() -> None:
    config = load_config()
    assert not config.citizens.orient_issues
    for wrong in ({"position_dist": "uniform"}, {"issue_count": 12}):
        with pytest.raises(PolityConfigError, match="orient_issues"):
            validate_config(dataclasses.replace(config, citizens=dataclasses.replace(ON, **wrong)))
    validate_config(dataclasses.replace(config, citizens=ON))
    assert config_hash(dataclasses.replace(config, citizens=ON)) != config_hash(config)


def test_over_many_seeds_the_ends_of_a_group_never_pull_apart_and_nothing_else_is_redrawn() -> None:
    crossed: set[bool] = set()
    for seed in SEEDS:
        off, on = latent_structure(OFF, 5, seed), latent_structure(ON, 5, seed)
        for group in ISSUE_DIRECTIONS:
            for (i, di), (j, dj) in itertools.combinations(group.items(), 2):
                assert di * dj * float(on.loadings[i] @ on.loadings[j]) >= 0, (seed, i, j)
        for axis, group in enumerate(ISSUE_DIRECTIONS):
            for i, d in group.items():
                assert d * on.loadings[i, axis] >= abs(on.loadings[i, 1 - axis])  # the group's end rises with its factor
        np.testing.assert_array_equal(np.sort(np.abs(on.loadings)), np.sort(np.abs(off.loadings)))  # the strengths
        np.testing.assert_array_equal(on.loadings[FREE], off.loadings[FREE])
        np.testing.assert_array_equal(on.anchors, off.anchors)
        np.testing.assert_array_equal(on.residuals, off.residuals)
        crossed.add(bool(on.loadings[0] @ on.loadings[5] > 0))  # taxation and immigration
    assert crossed == {True, False}  # across the groups the direction stays random


def test_in_a_drawn_population_the_grouped_ends_go_together_and_the_two_groups_do_not() -> None:
    sign = np.ones(20)
    for group in ISSUE_DIRECTIONS:
        sign[[i for i, d in group.items() if d < 0]] = -1
    within: list[float] = []
    between: list[float] = []
    for seed in SEEDS:
        positions = np.array([c.issue_positions for c in generate_population(ON, 100, seed)])
        corr = np.corrcoef((positions * sign).T)
        within += [corr[i, j] for group in ISSUE_DIRECTIONS for i, j in itertools.combinations(group, 2)]
        averages = [np.mean([positions[:, i] if d > 0 else 1 - positions[:, i] for i, d in g.items()], axis=0) for g in ISSUE_DIRECTIONS]
        between.append(np.corrcoef(averages)[0, 1])
    # a tie near zero can still read slightly negative among 100 people
    assert np.median(within) > 0.6 and np.mean(np.array(within) < 0) < 0.01 and min(within) > -0.3
    assert abs(np.median(between)) < 0.05 and np.median(np.abs(between)) < 0.25


def test_a_population_is_reproducible_and_keeps_the_free_issues_and_every_other_trait() -> None:
    off, on = generate_population(OFF, 50, seed=3), generate_population(ON, 50, seed=3)
    assert on == generate_population(ON, 50, seed=3) != off
    for a, b in zip(off, on):
        assert [a.issue_positions[i] for i in FREE] == [b.issue_positions[i] for i in FREE]
        assert dataclasses.replace(a, issue_positions=b.issue_positions) == b
    structure = latent_structure(ON, 50, seed=3)
    assert [c.issue_positions for c in on] == [tuple(float(x) for x in row) for row in structure.positions(structure.anchors)]


def _twin(output_dir: Path) -> PolityConfig:
    """The scenario twin (moving opinions, generations turning over) with the issues oriented."""
    config = profiles.flagship_config(
        engine="deterministic", years=3, population=60, seats=9, seed=2, output_dir=output_dir,
        max_batch_replays=0, provider=None, workers=1, profile="scenario",
    )
    return dataclasses.replace(
        config, citizens=dataclasses.replace(config.citizens, orient_issues=True, replacement_per_year=0.3),
    )


def test_newcomers_a_resume_and_the_map_read_the_oriented_structure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import api.domain.polity.run_polity_simulation as engine

    uninterrupted = run_simulation(_twin(tmp_path / "a"), run_id="run")
    real_phase = engine._run_accountability_phase

    def crash_at_tick_6(citizens: Any, config: Any, journal: Any, tick: int, llm_client: Any = None, **kwargs: Any) -> Any:
        if tick == 6:
            raise _SimulatedCrash("killed mid-tick")
        return real_phase(citizens, config, journal, tick, llm_client, **kwargs)

    monkeypatch.setattr(engine, "_run_accountability_phase", crash_at_tick_6)
    with pytest.raises(_SimulatedCrash):
        run_simulation(_twin(tmp_path / "b"), run_id="run")
    monkeypatch.undo()
    resumed = run_simulation(_twin(tmp_path / "b"), run_id="run", resume=True)
    assert resumed.read_bytes() == uninterrupted.read_bytes()
    assert (resumed.parent / "snapshots.jsonl").read_bytes() == (uninterrupted.parent / "snapshots.jsonl").read_bytes()

    config = _twin(tmp_path / "a")
    citizens = load_checkpoint(uninterrupted.parent / "checkpoint.json").state.citizens
    newcomers = [c for c in citizens if c.anchor_factors is not None]
    assert newcomers
    ids = [c.citizen_id for c in newcomers]
    factors = np.array([c.latent_factors for c in newcomers])
    positions = np.array([c.issue_positions for c in newcomers])
    for citizens_config, matches in ((config.citizens, True), (dataclasses.replace(config.citizens, orient_issues=False), False)):
        structure = latent_structure(citizens_config, 60, seed=2)
        assert np.allclose(structure.positions(factors, ids), positions) is matches

    census: dict[int, list[dict[str, Any]]] = {}
    for line in (uninterrupted.parent / "snapshots.jsonl").read_text().splitlines():
        row = json.loads(line)
        census.setdefault(row["year"], []).append(row)
    assert build_projection(json.loads((uninterrupted.parent / "config.json").read_text()), census).method == "latent"
