"""Tests for api.engine.utils.gibbard_satterthwaite — manipulability estimation."""
import random
from itertools import permutations

import pytest

from api.domain.simulations.compare import _MANIPULABILITY_METHODS
from api.engine.utils.gibbard_satterthwaite import (
    _alternative_ballots,
    _get_ranked_method,
    compute_manipulability_index,
)


def test_manipulability_index_falls_back_and_logs_on_method_failure(monkeypatch, caplog):
    def _boom(*a, **kw):
        raise RuntimeError("ranked method exploded")

    monkeypatch.setattr(
        "api.engine.utils.simulation_ranked_utils.get_plurality_winner", _boom,
    )

    ballots = [
        ["Alice", "Bob", "Carol"],
        ["Bob", "Alice", "Carol"],
        ["Carol", "Bob", "Alice"],
    ]
    with caplog.at_level("WARNING"):
        result = compute_manipulability_index(
            "plurality", ballots, num_trials=3, rng=random.Random(0),
        )

    # Every method_fn(...) call raises, so no manipulation is ever detected —
    # the function still returns a well-formed (if degenerate) result rather
    # than propagating the exception.
    assert result["method"] == "plurality"
    assert result["num_manipulators"] == 0
    assert "gibbard_satterthwaite.sincere_winner_failed" in caplog.text
    assert "gibbard_satterthwaite.manipulated_winner_failed" in caplog.text


@pytest.mark.parametrize("method,ballots,gainers", [
    # Borda: only sending a rival to the bottom pays, which no neighbour swap does.
    ("borda", ["CABD", "BACD", "ACDB"], 1),
    # IRV: only lifting a candidate to the top pays, from further down than a swap reaches.
    ("irv", ["ABC", "BCA", "CBA", "BCA", "CBA", "CBA"], 3),
])
def test_a_candidate_moved_to_an_end_is_tried(method, ballots, gainers):
    result = compute_manipulability_index(method, [list(b) for b in ballots], rng=random.Random(0))
    assert result["num_manipulators"] == gainers


def test_neighbours_are_still_swapped():
    """A swap in the middle is no move to an end, so only the swaps try it."""
    assert list("ACBD") in _alternative_ballots(list("ABCD"))


@pytest.mark.parametrize("method", _MANIPULABILITY_METHODS)
def test_searching_each_distinct_ballot_once_counts_every_voter(method):
    """The shortcut rests on no rule reading who cast a ballot."""
    rule = _get_ranked_method(method)
    draw = random.Random(3)
    orders = [list(o) for o in permutations("ABC")]
    for _ in range(40):
        ballots = [draw.choice(orders) for _ in range(9)]
        winner = rule(ballots)
        expected = sum(
            any(
                mine.index(rule(ballots[:i] + [alt] + ballots[i + 1:])) < mine.index(winner)
                for alt in _alternative_ballots(mine)
            )
            for i, mine in enumerate(ballots)
        )
        result = compute_manipulability_index(method, ballots, rng=random.Random(0))
        assert result["num_manipulators"] == expected
