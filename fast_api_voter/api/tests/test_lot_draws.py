"""A response says which of its winners, or runoff places, were drawn by lot (`lot_draws`):
the draws the count made, as the client's lotDraws.ts reports its own."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.engine.utils import tie_lot
from api.engine.utils.simulation_ranked_utils import get_two_round_winner
from api.engine.utils.simulation_score_utils import get_star_voting_winner

CANDS = [{"name": "Alice", "x": -0.5, "y": 0.0}, {"name": "Bob", "x": 0.5, "y": 0.0}]


def _ballots(*groups: tuple[int, str]) -> list[list[str]]:
    return [order.split() for count, order in groups for _ in range(count)]


def test_a_draw_is_recorded_only_between_names_and_only_inside_the_block() -> None:
    with tie_lot.recording() as draws:
        tie_lot.draw(["Bob"])
        picked = tie_lot.draw(["Bob", "Alice"])
    tie_lot.draw(["Alice", "Bob"])
    assert draws == [{"tied": ["Alice", "Bob"], "picked": picked, "place": "winner"}]


@pytest.mark.parametrize("ballots, places", [
    # B and C tie for second place: one runoff draw, then a clear second round.
    (_ballots((4, "A B C"), (3, "B A C"), (3, "C A B")), [("runoff", ["B", "C"])]),
    # A and B tie for first: both go through, so only the second round's tie is a draw.
    (_ballots((4, "A B C"), (4, "B A C"), (1, "C A B"), (1, "C B A")), [("winner", ["A", "B"])]),
    # Three tied for first: a draw for each of the two places.
    (
        _ballots((3, "A B C"), (3, "B A C"), (3, "C A B")),
        [("runoff", ["A", "B", "C"]), ("runoff", None)],
    ),
    (_ballots((5, "A B C"), (3, "B A C"), (1, "C A B")), []),
])
def test_two_round_says_which_draws_were_for_a_runoff_place(
    ballots: list[list[str]], places: list[tuple[str, list[str] | None]]
) -> None:
    with tie_lot.recording() as draws:
        get_two_round_winner(ballots)
    assert [d["place"] for d in draws][:len(places)] == [p for p, _ in places]
    for draw, (_, tied) in zip(draws, places):
        assert tied is None or draw["tied"] == tied
    if not places:
        assert draws == []


def test_star_says_a_runoff_place_drawn_by_lot() -> None:
    scores = [{"A": 5, "B": 2, "C": 2}, {"A": 5, "B": 1, "C": 1}]
    with tie_lot.recording() as draws:
        get_star_voting_winner(scores)
    assert [(d["place"], d["tied"]) for d in draws] == [("runoff", ["B", "C"])]


@pytest.mark.parametrize("matrix, tied", [
    ([[1.0, 0.0], [0.0, 1.0]], True),
    ([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0]], False),
])
def test_profile_simulate_reports_the_draw_it_made(
    client: TestClient, matrix: list[list[float]], tied: bool
) -> None:
    body = {"source": "handcrafted", "candidates": CANDS, "handcrafted_matrix": matrix}
    resp = client.post("/api/v2/election/profile-simulate", json=body)
    assert resp.status_code == 200, resp.text
    plurality = resp.json()["methods"]["plurality"]
    expected = [{"tied": ["Alice", "Bob"], "picked": plurality["winner"], "place": "winner"}]
    assert plurality["lot_draws"] == (expected if tied else None)


@pytest.mark.parametrize("num_voters, seed, tied", [(10, 171, True), (101, 171, False)])
def test_simulate_reports_the_draw_it_made(
    client: TestClient, num_voters: int, seed: int, tied: bool
) -> None:
    body = {"candidates": CANDS, "num_voters": num_voters, "seed": seed}
    resp = client.post("/api/v2/election/simulate", json=body)
    assert resp.status_code == 200, resp.text
    methods: dict[str, Any] = resp.json()["methods"]
    plurality = methods["plurality"]
    expected = [{"tied": ["Alice", "Bob"], "picked": plurality["winner"], "place": "winner"}]
    assert plurality["lot_draws"] == (expected if tied else None)
