"""Every candidate a request's schema accepts takes part: the workers used to keep the first
six listed, so with seven or eight the listing order decided who was left out (#926)."""

import json

import pytest

from api.domain import tech
from api.domain.election import (
    workers,
    workers_advanced,
    workers_behavioral,
    workers_dynamics,
    workers_mechanisms,
)

NAMES = [f"Cand{i}" for i in range(8)]
# The last two stand in the middle and the first six at the edges, so leaving them out shows.
XY = [(-0.9, -0.9), (-0.9, 0.0), (-0.9, 0.9), (0.9, -0.9), (0.9, 0.0), (0.9, 0.9), (0.0, 0.0), (0.1, 0.1)]
CANDS = [{"name": n, "x": x, "y": y} for n, (x, y) in zip(NAMES, XY)]

DISTRICTS = [{"id": d, "name": f"D{d}", "bounds": {"x_min": x0, "x_max": x0 + 1.0, "y_min": -1.0, "y_max": 1.0}}
    for d, x0 in enumerate((-1.0, 0.0))]

WORKERS = [
    tech._polis_with_candidates_worker,
    workers._divergence_worker,
    workers._campaign_sensitivity_worker,
    workers._combined_effects_worker,
    workers._simulate_pipeline_worker,
    workers._coalition_worker,
    workers._districts_worker,
    workers_advanced._demographic_turnout_worker,
    workers_advanced._compulsory_voting_worker,
    workers_advanced._sortition_worker,
    workers_advanced._deliberation_worker,
    workers_behavioral._cascade_worker,
    workers_behavioral._behavioral_biases_worker,
    workers_behavioral._liquid_democracy_worker,
    workers_behavioral._nota_worker,
    workers_behavioral._shy_voter_worker,
    workers_behavioral._electoral_fatigue_worker,
    workers_dynamics._hotelling_worker,
    workers_dynamics._polarization_worker,
    workers_dynamics._affective_polarization_worker,
    workers_mechanisms._adaptive_worker,
    workers_mechanisms._abstention_worker,
    workers_mechanisms._gerrymander_worker,
]


@pytest.mark.parametrize("worker", WORKERS, ids=lambda w: w.__name__)
def test_the_seventh_and_eighth_candidates_take_part(worker):
    # Under a cap of six, the reply for eight candidates was the reply for the first six.
    replies = [
        worker({"candidates": cands, "seed": 3, "num_voters": 100, "districts": DISTRICTS})
        for cands in (CANDS, CANDS[:6])
    ]
    assert [status for _, status in replies] == [200, 200], replies
    assert replies[0][0] != replies[1][0]
