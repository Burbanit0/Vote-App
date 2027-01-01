"""Blank-vote contagion spreads blank voting: it raises each voter's blank threshold (the
utility a candidate needs to be preferred to a blank ballot), by 0.4x the share the SIS
model ends on. It used to lower it, and read that share in percent as a fraction, so any
contagion put every voter at the floor and no one voted blank."""

import pytest

from api.domain.election._electorate import (
    DEFAULT_ISSUES,
    _apply_blank_contagion,
    _build_base_electorate,
)
from api.domain.election.workers import _simulate_pipeline_worker


@pytest.mark.parametrize("beta, gamma", [(0.0, 0.1), (0.15, 0.1), (1.0, 0.0)])
def test_contagion_raises_every_threshold_by_the_spread_it_reaches(
    beta: float, gamma: float
) -> None:
    voters = [{"id": i, "blank_threshold": 0.4} for i in range(100)]

    info = _apply_blank_contagion(voters, {"beta": beta, "gamma": gamma}, 100, 42)

    assert 0.0 < info["final_blank_rate"] < 1.0
    expected = 0.4 + 0.4 * info["final_blank_rate"]
    assert all(v["blank_threshold"] == pytest.approx(expected) for v in voters)


def test_a_threshold_never_passes_the_top_of_the_utility_scale() -> None:
    voters = [{"id": 0, "blank_threshold": 0.999}]

    _apply_blank_contagion(voters, {"beta": 1.0, "gamma": 0.0}, 100, 42)

    assert voters[0]["blank_threshold"] == 1.0


def test_the_pipeline_shows_more_blank_ballots_under_contagion() -> None:
    cands = [{"name": "Alice", "x": 1, "y": 1}, {"name": "Bob", "x": 1, "y": 1}]
    _, voters, utilities, _ = _build_base_electorate(cands, 100, "random", 42, DEFAULT_ISSUES)
    without = sum(max(utilities[v["id"]].values()) < v["blank_threshold"] for v in voters)

    body, _ = _simulate_pipeline_worker(
        {
            "candidates": cands,
            "num_voters": 100,
            "seed": 42,
            "blank_vote": {
                "enabled": True,
                "contagion": {"enabled": True, "beta": 1.0, "gamma": 0.0},
            },
        }
    )
    step = next(s for s in body["steps"] if s["id"] == "contagion")

    assert step["metrics"]["blank_rate"] == step["metrics"]["blank_count"] / 100
    assert step["metrics"]["blank_count"] > without > 0
