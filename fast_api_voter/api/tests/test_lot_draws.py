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
    # Three tied for first: a draw for each of the two places (the second among the two the
    # first draw left).
    (
        _ballots((3, "A B C"), (3, "B A C"), (3, "C A B")),
        [("runoff", ["A", "B", "C"]), ("runoff", ["A", "B"])],
    ),
    (_ballots((5, "A B C"), (3, "B A C"), (1, "C A B")), []),
])
def test_two_round_says_which_draws_were_for_a_runoff_place(
    ballots: list[list[str]], places: list[tuple[str, list[str]]]
) -> None:
    with tie_lot.recording() as draws:
        get_two_round_winner(ballots)
    assert [(d["place"], d["tied"]) for d in draws] == places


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


# Six candidates on one spot: each voter's favourite falls to their own lot, so the count can tie.
SAME_SPOT = [{"name": n, "x": 0.0, "y": 0.0} for n in ("Alice", "Bob", "Carol", "Dave", "Erin", "Frank")]


def _plurality_group(step: dict[str, Any]) -> str:
    return next(str(g["winner"]) for g in step["winner_groups"] if "plurality" in g["methods"])


#: A Lab route, its own body fields, and the (winner shown, draws reported) of a plurality count.
LAB_COUNTS: dict[str, tuple[dict[str, Any], Any]] = {
    "divergence": ({}, lambda r: [
        (r[run]["methods"]["plurality"]["winner"], r[run]["methods"]["plurality"]["lot_draws"])
        for run in ("without_blank", "with_blank")]),
    "campaign-sensitivity": ({"snapshot_days": [0]}, lambda r: [
        (r["snapshots"][0]["methods"]["plurality"]["winner"],
         r["snapshots"][0]["methods"]["plurality"]["lot_draws"])]),
    "combined-effects": ({}, lambda r: [
        (r["combinations"][0]["plurality_winner"], r["combinations"][0]["lot_draws"])]),
    "simulate-pipeline": ({}, lambda r: [
        (_plurality_group(r["steps"][-1]), r["steps"][-1]["lot_draws"].get("plurality"))]),
    "affective-polarization": ({"num_simulations": 5}, lambda r: [
        (r[f"{kind}_results"]["plurality"], r[f"{kind}_lot_draws"].get("plurality"))
        for kind in ("sincere", "affective")]),
    "abstention": ({"num_rounds": 1}, lambda r: [
        (r["rounds"][0]["winner_fptp"], r["rounds"][0]["lot_draws"])]),
    "compulsory-voting": ({}, lambda r: [
        (r[kind]["winner"], r[kind]["lot_draws"]) for kind in ("voluntary", "compulsory")]),
    "demographic-turnout": ({}, lambda r: [
        (r[f"{kind}_result"]["winner"], r[f"{kind}_result"]["lot_draws"])
        for kind in ("biased", "corrected")]),
}


#: `drawn` says, count by count, which of the route's counts the lot decided: where a route
#: compares two (without and with blank, biased and corrected), one can be drawn and not the other.
@pytest.mark.parametrize("route, candidates, num_voters, seed, drawn", [
    ("divergence", CANDS, 10, 171, (True, False)),
    ("divergence", CANDS, 10, 0, (False, False)),
    ("campaign-sensitivity", CANDS, 10, 41, (True,)),
    ("campaign-sensitivity", CANDS, 10, 0, (False,)),
    ("combined-effects", CANDS, 10, 171, (True,)),
    ("combined-effects", CANDS, 10, 0, (False,)),
    ("simulate-pipeline", CANDS, 10, 171, (True,)),
    ("simulate-pipeline", CANDS, 10, 0, (False,)),
    ("affective-polarization", SAME_SPOT, 50, 0, (True, True)),
    ("affective-polarization", CANDS, 50, 0, (False, False)),
    ("abstention", SAME_SPOT, 50, 0, (True,)),
    ("abstention", CANDS, 50, 0, (False,)),
    ("compulsory-voting", SAME_SPOT, 50, 4, (True, True)),
    ("compulsory-voting", CANDS, 50, 0, (False, False)),
    ("demographic-turnout", SAME_SPOT, 50, 0, (False, True)),
    ("demographic-turnout", CANDS, 50, 0, (False, False)),
])
def test_a_lab_route_reports_the_draw_behind_the_winner_it_names(
    client: TestClient, route: str, candidates: list[dict[str, Any]], num_voters: int,
    seed: int, drawn: tuple[bool, ...],
) -> None:
    extra, counts = LAB_COUNTS[route]
    body = {"candidates": candidates, "num_voters": num_voters, "seed": seed, **extra}
    resp = client.post(f"/api/v2/election/{route}", json=body)
    assert resp.status_code == 200, resp.text
    for (winner, draws), by_lot in zip(counts(resp.json()), drawn, strict=True):
        if not by_lot:
            assert not draws
            continue
        (only,) = draws
        assert (only["picked"], only["place"]) == (winner, "winner")
        assert winner in only["tied"] and len(only["tied"]) > 1


def test_an_uncorrected_turnout_run_says_the_biased_draw_for_both(client: TestClient) -> None:
    body = {"candidates": SAME_SPOT, "num_voters": 50, "seed": 4, "correct_for_turnout": False}
    resp = client.post("/api/v2/election/demographic-turnout", json=body)
    assert resp.status_code == 200, resp.text
    biased, corrected = resp.json()["biased_result"], resp.json()["corrected_result"]
    assert biased["lot_draws"] and corrected["lot_draws"] == biased["lot_draws"]
