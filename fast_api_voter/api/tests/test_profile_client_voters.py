"""The endpoints that read the client's voters as the electorate (WORK_ORDERS P3-7, D5)."""
from __future__ import annotations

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


def test_the_scores_are_the_clients(client: Any) -> None:
    """computeScores: -distance + valence, min-max per voter."""
    voters = [{"x": -0.1, "y": 0.0}] * 2
    # Utilities -0.4, -0.6 + 0.3 and -1.1: the valence puts Right ahead of Left.
    result = _simulate(client, voters=voters, candidates=[*CANDS, {"name": "Far", "x": 1.0}]).json()
    assert result["sample_ballot"] == {"Left": 0.875, "Right": 1.0, "Far": 0.0}


def test_sent_voters_keep_the_maps_dimensions_on_single_peaked(client: Any) -> None:
    voters = [{"x": 0.0, "y": 1.0}] * 2
    points = _simulate(client, source="single_peaked", dims=2, voters=voters).json()["display_points"]
    assert points == [[0.0, 1.0]] * 2


def test_the_composed_paradox_rate_counts_the_valence(client: Any) -> None:
    # Three blocs placed to make majority cycles between A, B and C.
    blocs = [{"id": str(i), "x": x, "y": y, "spread": 0.4} for i, (x, y) in
             enumerate([(0.0, 0.8), (-0.7, -0.4), (0.7, -0.4)])]
    cands = [{"name": "A", "x": 0.1, "y": 0.5}, {"name": "B", "x": -0.5, "y": -0.2},
             {"name": "C", "x": 0.4, "y": -0.3}]
    body = {"num_voters": 60, "electorate": {"mode": "composed", "communities": blocs}}
    flat = _simulate(client, candidates=cands, **body).json()["cycle_rate"]
    # A is less than 1 from B and from C: at valence 1 no voter's distance makes up for it.
    cands[0] = {**cands[0], "valence": 1.0}
    assert _simulate(client, candidates=cands, **body).json()["cycle_rate"] == 0.0
    assert flat > 0.0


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


# The three parliament endpoints: every voter sits on the Right, where no sample of the
# backend's (centred cloud) would put them all, and alienation at full intensity would
# empty the electorate if it were applied again.
PARTIES = [{"name": "Left", "x": -0.5}, {"name": "Right", "x": 0.5}]
ON_THE_RIGHT = [{"x": 1.0, "y": 1.0}] * 60


def _parliament(client: Any, endpoint: str, **body: Any) -> Any:
    return client.post(f"/api/v2/election/{endpoint}",
                       json={"parties": PARTIES, "num_voters": 100, **body})


def test_the_assembly_counts_the_sent_voters(client: Any) -> None:
    result = _parliament(client, "assembly", voters=ON_THE_RIGHT,
                         turnout={"model": "alienation", "intensity": 1.0}).json()
    assert [p["votes"] for p in result["parties"]] == [0, 60]
    assert result["congruence"]["electorate_median"] == [1.0, 1.0]


def test_issue_voting_and_structural_fairness_read_the_sent_voters(client: Any) -> None:
    issues = _parliament(client, "issue-voting", voters=ON_THE_RIGHT).json()
    assert [p["votes"] for p in issues["parties"]] == [0, 60]
    assert {i["yes_share"] for i in issues["issues"]} <= {0.0, 1.0}
    fairness = _parliament(client, "structural-fairness", voters=ON_THE_RIGHT).json()
    assert fairness["cumulative"]["largest_party"] == "Right"
    assert fairness["cumulative"]["minority_seats_cumulative"] == 0
    # Fewer voters than districts: the empty bands must not break the analysis.
    assert _parliament(client, "structural-fairness", voters=ON_THE_RIGHT[:2]).status_code == 200


def test_parliament_voters_are_validated(client: Any) -> None:
    for endpoint in ("assembly", "issue-voting", "structural-fairness"):
        for voters in (ON_THE_RIGHT[:1], ON_THE_RIGHT * 2, [{"x": 2.0}] * 2):
            assert _parliament(client, endpoint, voters=voters).status_code == 422, (endpoint, voters[0])
