"""The listing-order and name ties found when #926's list was checked against the code: each
endpoint, run with its candidates (or parties) listed the other way round, answers the same,
and an exact tie is drawn by the seeded lot, never by name."""

import json

import pytest

from api.domain.election import (
    workers_advanced,
    workers_behavioral,
    workers_mechanisms,
    workers_playground,
)
from api.domain.theory import workers as theory
from api.engine.utils.simulation_multiwinner_utils import get_stv_result


def _cands(*specs):
    return [{"name": n, "x": x, "y": 0.0} for n, x in specs]


# Two candidates on one point: every voter is indifferent between them.
TWINS = _cands(("Zed", 0.0), ("Amy", 0.0), ("Bob", 0.6))
# Two pairs of twins, so that two can tie for a place as well as for the win.
PAIRS = _cands(("Zed", -0.4), ("Amy", -0.4), ("Bob", 0.4), ("Cat", 0.4))


def _unordered(value):
    """`value` with every list sorted: the replies list candidates as the request did."""
    if isinstance(value, dict):
        return {k: _unordered(v) for k, v in value.items()}
    if isinstance(value, list):
        return sorted(map(_unordered, value), key=lambda v: json.dumps(v, sort_keys=True))
    return value


def _reply(worker, data, *keys):
    body, status = worker(data)
    assert status == 200, body
    return _unordered({k: body[k] for k in keys})


CASES = [
    (workers_mechanisms._adaptive_worker, "candidates", ("rounds", "final_winner")),
    (workers_advanced._compulsory_voting_worker, "candidates", ("voluntary", "compulsory")),
    (workers_advanced._power_indices_worker, "parties", ("pedagogical_note",)),
    (workers_playground._assembly_worker, "parties", ("coalitions", "congruence")),
    (workers_playground._profile_simulate_worker, "candidates", ("methods",)),
    (theory._collective_will_worker, "candidates",
     ("winner_by_method", "winner_by_agenda", "unique_winners")),
    (theory._epistocracy_worker, "candidates", ("results",)),
    (theory._assumption_testing_worker, "candidates", ("relaxed_results",)),
]


@pytest.mark.parametrize("worker,field,keys", CASES, ids=[c[0].__name__ for c in CASES])
@pytest.mark.parametrize("cands", [TWINS, PAIRS], ids=["twins", "pairs"])
@pytest.mark.parametrize("seed", [1, 3])
def test_the_reply_does_not_follow_the_listing(worker, field, keys, cands, seed):
    def run(listed):
        data = {field: listed, "seed": seed, "num_voters": 60, "behavior": "strategic",
                "num_simulations": 3}
        if worker is theory._assumption_testing_worker:
            data = {"base_simulation": data}
        return _reply(worker, data, *keys)

    assert run(cands) == run(cands[::-1])


@pytest.mark.parametrize("seed", [1, 3])
def test_a_shy_voters_second_choice_does_not_follow_the_listing(seed):
    def run(listed):
        data = {"candidates": listed, "seed": seed, "num_voters": 60,
                "shy_candidate_idx": [c["name"] for c in listed].index("Bob")}
        return _reply(workers_behavioral._shy_voter_worker, data, "avg_poll_results")

    assert run(TWINS) == run(TWINS[::-1])


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_tie_between_two_challengers_does_not_follow_the_listing(seed):
    def run(listed):
        body, _ = theory._democratic_backsliding_worker(
            {"candidates": listed, "seed": seed, "num_voters": 60})
        return [e["winner"] for e in body["elections"]]

    # The first listed is the incumbent: a role, so it stays first.
    assert run(PAIRS) == run([PAIRS[0], *PAIRS[:0:-1]])


class TestStvTiesAreDrawnByLot:
    def test_an_elimination_tie(self):
        ballots = [["Aaron", "Zoe"]] * 5 + [["Zoe", "Aaron"]] * 5
        winners = {get_stv_result(ballots, 1, seed=s)["elected"][0] for s in range(32)}
        assert winners == {"Aaron", "Zoe"}

    def test_two_candidates_over_quota_on_the_same_tally(self):
        ballots = [["Aaron", "Zoe", "Yann"]] * 5 + [["Zoe", "Aaron", "Yann"]] * 5
        first = {get_stv_result(ballots, 2, seed=s)["elected"][0]
                 for s in range(32)}
        assert first == {"Aaron", "Zoe"}

    @pytest.mark.parametrize(
        "worker", [workers_mechanisms._stv_worker, workers_mechanisms._multiwinner_compare_worker])
    def test_the_workers_pass_the_requests_seed(self, worker, monkeypatch):
        seeds = []

        def spy(*args, seed=0):
            seeds.append(seed)
            return get_stv_result(*args, seed=seed)

        monkeypatch.setattr(workers_mechanisms, "get_stv_result", spy)
        assert worker({"candidates": PAIRS, "num_seats": 2, "seed": 7})[1] == 200
        assert seeds == [7]


def test_equal_coalitions_are_not_ended_by_name():
    positions = {"A": (0.0, 0.0), "B": (1.0, 0.0), "C": (0.0, 1.0)}  # AB and AC span 1
    seats = {"A": 40, "B": 40, "C": 40}
    first = {tuple(workers_playground._minimal_winning_coalitions(seats, positions, 61, s)[0]["parties"])
             for s in range(32)}
    assert first == {("A", "B"), ("A", "C")}


def test_a_voters_tied_favourite_is_not_the_first_by_name(monkeypatch):
    """Everyone is indifferent between A and B: by name they would all be A's group, and no
    group short of the whole electorate would be left to abstain."""
    left_out = []

    def spy(voters, *args, **kwargs):
        left_out.append(len(voters))
        return {"methods": {}}

    monkeypatch.setattr(workers_playground, "compare_all_methods", spy)
    matrix = {i: {"A": 1.0, "B": 1.0, "C": 0.0} for i in range(20)}
    workers_playground._no_show_report(
        [{"name": n} for n in "ABC"], matrix, {"plurality": "A"})

    assert len(left_out) == 2 and sum(left_out) == 20
