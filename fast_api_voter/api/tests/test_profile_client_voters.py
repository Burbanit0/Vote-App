"""/profile-simulate reads the client's voters as the electorate (WORK_ORDERS P3-7, D5)."""
from __future__ import annotations

import math
from typing import Any

CANDS = [{"name": "Left", "x": -0.5}, {"name": "Right", "x": 0.5, "valence": 0.3}]
# All far from both candidates: the backend's own sampler (centred, sd 0.4) cannot draw this
# electorate, and its alienation turnout at full intensity (radius 0.2) would remove them all.
VOTERS = [{"x": -1.0, "y": 0.1 * i} for i in range(7)] + [{"x": 1.0, "y": 0.0}] * 3


def _simulate(client: Any, **body: Any) -> Any:
    return client.post(
        "/api/v2/election/profile-simulate",
        json={"candidates": CANDS, "num_voters": 20, "valence": True,
              "turnout": {"model": "alienation", "intensity": 1.0}, **body},
    )


def test_the_sent_voters_are_the_electorate(client: Any) -> None:
    response = _simulate(client, voters=VOTERS)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["display_points"] == [[v["x"], v["y"]] for v in VOTERS]
    assert result["num_voters"] == 10
    assert result["turnout_rate"] == 0.5
    assert result["methods"]["plurality"]["winner"] == "Left"
    # The scores are the client's computeScores: -distance + valence, min-max per voter.
    first = VOTERS[0]
    utils = {c["name"]: -math.dist((first["x"], first["y"]), (c["x"], 0.0)) + c.get("valence", 0.0)
             for c in CANDS}
    assert result["sample_ballot"] == {n: float(u == max(utils.values())) for n, u in utils.items()}


def test_the_strategic_cap_keeps_the_turnout_of_all_the_sent_voters(client: Any) -> None:
    result = _simulate(client, num_voters=1000, voters=VOTERS * 60, compute_strategic=True).json()
    assert result["num_voters"] == 500
    assert result["turnout_rate"] == 0.6


def test_a_statistical_culture_ignores_them(client: Any) -> None:
    assert _simulate(client, source="impartial", voters=VOTERS).json()["num_voters"] == 20


def test_voters_are_validated(client: Any) -> None:
    for voters in (
        VOTERS[:1],                          # fewer than two
        VOTERS * 3,                          # more than num_voters
        [{"x": 1.5}, {"x": 0.0}],            # off the map
        [{"x": 0.0, "w": 1}, {"x": 0.0}],    # unknown field
        [{"y": 0.0}, {"x": 0.0}],            # no position
    ):
        assert _simulate(client, voters=voters).status_code == 422, voters
    assert _simulate(client, num_voters=1000, voters=[{"x": 0.0}] * 1001).status_code == 422
