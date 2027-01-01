"""An exact quotient/remainder/score tie used to go to whichever party the
caller's dict or ballot listed first: `dhondt`, `get_dhondt_winners` and
`get_sainte_lague_winners` took the first key `max()` saw at a tied quotient,
`get_largest_remainder_winners`' stable sort kept ties in listing order,
`get_spav_result` broke ties with an explicit `-all_cands.index(c)`, and
theory/workers.py's four divisor-method apportionment functions did the same
`max()`. Quotient ties are not exotic: 100/2 equals 50/1, so any two parties in
a 2:1 vote ratio tie on a seat.

The engine allocators and `dhondt` take an optional keyword-only `rng`. Without
one they behave exactly as before (first-listed wins). With one, a tie is drawn
by lot among the tied names sorted, matching `_district_winner`. Polity passes
one per legislative election (see test_polity_ballot_and_aggregation.py). The theory
endpoint has no seed field, so its four divisor methods break a tie by name
instead, and `_hamilton` breaks an exact remainder tie by name too.
"""
import random

import pytest

import api.domain.election.workers as workers_mod
import api.domain.election.workers_mechanisms as mech_mod
import api.domain.election.workers_playground as play_mod
from api.domain.election._helpers import dhondt
from api.domain.election.workers import _coalition_worker, _districts_worker, _greedy_coalition
from api.domain.election.workers_mechanisms import (
    _gerrymander_worker,
    _multiwinner_compare_worker,
    _stv_worker,
)
from api.domain.election.workers_playground import _assembly_worker
from api.domain.theory.workers import (
    _adams_m,
    _apportionment_worker,
    _hamilton,
    _huntington,
    _jefferson,
    _webster,
)
from api.engine.utils.simulation_multiwinner_utils import (
    break_tie,
    get_dhondt_winners,
    get_equal_shares_result,
    get_phragmen_result,
    get_largest_remainder_winners,
    get_sainte_lague_winners,
    get_spav_result,
    top_k,
)


class TestBreakTie:
    def test_default_is_max_and_keeps_the_first_listed_key(self):
        assert break_tie({"A": 1.0, "B": 1.0, "C": 0.5}) == "A"
        assert break_tie({"B": 1.0, "A": 1.0, "C": 0.5}) == "B"

    def test_default_never_raises_on_a_nan_score(self):
        """`max()` shrugs NaN off; an `==` scan for the top would find no key."""
        assert break_tie({"A": float("nan")}) == "A"
        assert dhondt({"A": float("nan")}, 3) == {"A": 3}

    def test_a_nan_score_does_not_crash_while_drawing_either(self):
        """`isclose(nan, nan)` is False, so a tie scan that did not include the
        top key itself would come up empty and `rng.choice([])` would raise --
        and only for some key orders."""
        for scores in ({"A": float("nan"), "B": 1.0}, {"B": 1.0, "A": float("nan")}):
            assert break_tie(scores, random.Random(0)) in scores

    def test_with_rng_draws_from_the_tied_set_only(self):
        for seed in range(30):
            assert break_tie({"A": 1.0, "B": 1.0, "C": 0.5}, random.Random(seed)) in ("A", "B")

    def test_a_small_but_real_margin_is_not_a_tie(self):
        """1e-6 relative is a thousand times the tolerance and nowhere near
        float noise (~1e-16): the lot must never fire, so the tolerance can't
        quietly grow into a coin flip on real, if small, differences."""
        picked = {break_tie({"A": 1.000001, "B": 1.0}, random.Random(s)) for s in range(40)}
        assert picked == {"A"}

    def test_a_lone_winner_ignores_rng(self):
        assert break_tie({"A": 2.0, "B": 1.0}, random.Random(0)) == "A"

    def test_float_noise_is_still_a_tie_when_drawing(self):
        """0.3/3 is 0.09999999999999999, not 0.1: mathematically tied, but an
        `==` scan would never consult the rng and let the noise pick."""
        assert 0.3 / 3 != 0.1
        picked = {break_tie({"A": 0.3 / 3, "B": 0.1}, random.Random(s)) for s in range(30)}
        assert picked == {"A", "B"}


def _order_independent(fn, votes, *args, seeds=range(20)):
    """`fn(votes, *args, rng=...)` must not depend on `votes`' key order, for
    any seed. Returns the distinct outcomes seen, so callers can also assert
    the tie was real (more than one outcome across seeds)."""
    reversed_votes = dict(reversed(list(votes.items())))
    outcomes = set()
    for seed in seeds:
        r1 = fn(votes, *args, rng=random.Random(seed))
        r2 = fn(reversed_votes, *args, rng=random.Random(seed))
        assert r1 == r2, (seed, r1, r2)
        outcomes.add(tuple(sorted(r1.items())))
    return outcomes


class TestDhondt:
    """A=100, B=50 over 2 seats: round 1 goes to A (100 > 50); round 2 ties
    at 50 (A's second quotient, 100/2, equals B's first, 50/1) -- and it's
    the last seat, so the tie decides the whole result."""

    VOTES = {"A": 100.0, "B": 50.0}
    BOTH = {(("A", 1), ("B", 1)), (("A", 2), ("B", 0))}

    def test_default_keeps_the_first_listed_party(self):
        assert dhondt(self.VOTES, 2) == {"A": 2, "B": 0}
        assert get_dhondt_winners(self.VOTES, 2) == {"A": 2, "B": 0}
        assert get_dhondt_winners(dict(reversed(list(self.VOTES.items()))), 2) == {"B": 1, "A": 1}

    def test_rng_draws_among_the_tied_party_and_is_order_independent(self):
        assert _order_independent(dhondt, self.VOTES, 2) == self.BOTH
        assert _order_independent(get_dhondt_winners, self.VOTES, 2) == self.BOTH

    def test_a_real_margin_is_never_a_tie(self):
        """201 vs 100 is a 0.5% edge on the last seat (100.5 against 100): far
        outside float noise, so the lot must never fire."""
        outcomes = _order_independent(get_dhondt_winners, {"A": 201.0, "B": 100.0}, 2)
        assert outcomes == {(("A", 2), ("B", 0))}

    def test_fractional_shares_tie_too(self):
        """3:1 as shares ties on the third seat: A's 0.3/3 against B's 0.1/1.
        0.3/3 != 0.1 in floats, so this was a tie that `==` could not see."""
        outcomes = _order_independent(get_dhondt_winners, {"A": 0.3, "B": 0.1}, 3)
        assert outcomes == {(("A", 2), ("B", 1)), (("A", 3), ("B", 0))}


class TestSainteLague:
    """A=150, B=50 over 2 seats: round 1 to A; round 2 ties at 50 (A's
    150/3, B's 50/1) for the last seat."""

    VOTES = {"A": 150.0, "B": 50.0}

    def test_default_keeps_the_first_listed_party(self):
        assert get_sainte_lague_winners(self.VOTES, 2) == {"A": 2, "B": 0}

    def test_rng_draws_among_the_tied_party_and_is_order_independent(self):
        outcomes = _order_independent(get_sainte_lague_winners, self.VOTES, 2)
        assert outcomes == {(("A", 1), ("B", 1)), (("A", 2), ("B", 0))}


class TestLargestRemainder:
    """Hare quota 250/2 = 125: nobody gets an automatic seat, so both seats go
    by remainder -- A's is 0.8, B's, C's and D's are an equal 0.4. A is safe;
    the other seat is a three-way tie, more tied parties than seats."""

    VOTES = {"A": 100.0, "B": 50.0, "C": 50.0, "D": 50.0}

    def test_default_keeps_listing_order_at_the_cutoff(self):
        assert get_largest_remainder_winners(self.VOTES, 2) == {"A": 1, "B": 1, "C": 0, "D": 0}

    def test_rng_draws_among_the_cutoff_tied_group(self):
        winners = set()
        for seed in range(30):
            r = get_largest_remainder_winners(self.VOTES, 2, rng=random.Random(seed))
            assert r["A"] == 1  # never tied
            assert r["B"] + r["C"] + r["D"] == 1  # exactly one of the tied trio
            winners |= {p for p in "BCD" if r[p]}
        assert winners == {"B", "C", "D"}

    def test_order_independence(self):
        _order_independent(get_largest_remainder_winners, self.VOTES, 2)

    def test_float_noise_in_a_remainder_is_still_a_tie(self):
        """Hare quota 6/2 = 3: A holds 1 automatic seat and B, C have none, and
        all three have a remainder of exactly 1/3 for the one seat left -- but
        A's is 0.33333333333333326 in floats, so an exact comparison would never
        let A take it. A winning it (2 seats) is the only proof the noise was
        treated as a tie."""
        votes = {"A": 4.0, "B": 1.0, "C": 1.0}
        outcomes = {
            tuple(sorted(get_largest_remainder_winners(votes, 2, rng=random.Random(s)).items()))
            for s in range(80)
        }
        assert outcomes == {
            (("A", 2), ("B", 0), ("C", 0)),
            (("A", 1), ("B", 1), ("C", 0)),
            (("A", 1), ("B", 0), ("C", 1)),
        }

    def test_close_but_different_remainders_are_not_a_tie(self):
        """0.6001, 0.6000 and 0.7999: a real, if small, ordering."""
        votes = {"A": 6001.0, "B": 6000.0, "C": 7999.0}
        assert {
            tuple(sorted(get_largest_remainder_winners(votes, 2, rng=random.Random(s)).items()))
            for s in range(40)
        } == {(("A", 1), ("B", 0), ("C", 1))}

    def test_no_boundary_tie_is_unaffected_by_rng(self):
        assert get_largest_remainder_winners({"A": 100.0, "B": 1.0}, 1) == \
               get_largest_remainder_winners({"A": 100.0, "B": 1.0}, 1, rng=random.Random(0)) == \
               {"A": 1, "B": 0}


class TestTopK:
    """B and C tie for the second of two places behind A."""

    SCORES = {"A": 5.0, "B": 3.0, "C": 3.0, "D": 1.0}

    def test_rng_draws_the_tied_place_whatever_the_listing(self):
        outcomes = _order_independent(
            lambda scores, k, rng: dict.fromkeys(top_k(scores, k, rng), 1), self.SCORES, 2,
        )
        assert outcomes == {(("A", 1), ("B", 1)), (("A", 1), ("C", 1))}

    def test_best_first(self):
        assert top_k(self.SCORES, 4, random.Random(0))[0] == "A"
        assert top_k(self.SCORES, 4, random.Random(0))[-1] == "D"

    def test_without_rng_ties_keep_listing_order(self):
        """The no-rng path: first-listed wins."""
        assert top_k(self.SCORES, 2, None) == ["A", "B"]
        assert top_k({"C": 3.0, "B": 3.0, "A": 5.0}, 2, None) == ["A", "C"]


class TestEqualSharesCompletion:
    """B is bought outright; nobody can afford a second seat, so it is filled by
    approval score, where A and C tie on one vote each. It went to whichever
    the first ballot named, so reversing the ballots swapped A for C."""

    BALLOTS = [["A", "B"], ["B", "C"]]

    def test_a_completion_tie_is_drawn_whatever_the_ballot_order(self):
        reversed_ballots = [list(reversed(b)) for b in reversed(self.BALLOTS)]
        picks = set()
        for seed in range(20):
            a = get_equal_shares_result(self.BALLOTS, 2, rng=random.Random(seed))["elected"]
            b = get_equal_shares_result(reversed_ballots, 2, rng=random.Random(seed))["elected"]
            assert a == b, seed
            picks.add(a[1])
        assert picks == {"A", "C"}

    def test_without_rng_a_completion_tie_goes_by_name(self):
        assert get_equal_shares_result(self.BALLOTS, 2)["elected"] == ["B", "A"]
        assert get_equal_shares_result([["C", "B"], ["B", "A"]], 2)["elected"] == ["B", "A"]

    @pytest.mark.parametrize("rng", [None, random.Random(0)])
    def test_completion_still_follows_approval_score(self, rng):
        """A's three backers buy the first seat; nobody can afford the second, which goes to B
        (2 approvals) over C (1), though C is listed first."""
        ballots = [["C"], ["A"], ["A"], ["A"], ["B"], ["B"]]
        res = get_equal_shares_result(ballots, 2, rng=rng)
        assert res["elected"] == ["A", "B"]
        assert res["rounds"][-1]["rho"] is None


@pytest.mark.parametrize("rule", [get_phragmen_result, get_equal_shares_result])
def test_an_exact_tie_for_a_seat_is_drawn_by_lot_not_by_name(rule):
    # One ballot approving both: an equal price, and an equal load.
    drawn = [rule([["A", "B"]], 1, seed=seed) for seed in range(16)]
    assert drawn == [rule([["B", "A"]], 1, seed=seed) for seed in range(16)]
    assert {d["elected"][0] for d in drawn} == {"A", "B"}
    # Drawn by the rule itself, not by Equal Shares' completion step.
    assert all(d["rounds"][0].get("rho", 0) is not None for d in drawn)


def _coalition_member(member):
    """`_greedy_coalition`'s `member`-th party, shaped for `_order_independent`."""
    return lambda seats, positions, threshold, rng: {
        "pick": _greedy_coalition(seats, positions, threshold, rng)["parties"][member]
    }


class TestGreedyCoalition:
    def test_the_anchor_is_drawn_among_the_tied_largest_parties(self):
        outcomes = _order_independent(
            _coalition_member(0), {"A": 30, "B": 30, "C": 20}, {"A": -0.5, "B": 0.5, "C": 0.0}, 1,
        )
        assert outcomes == {(("pick", "A"),), (("pick", "B"),)}

    def test_equally_close_parties_of_equal_size_are_drawn(self):
        outcomes = _order_independent(
            _coalition_member(1), {"A": 40, "C": 10, "D": 10}, {"A": 0.0, "C": -0.25, "D": 0.25}, 45,
        )
        assert outcomes == {(("pick", "C"),), (("pick", "D"),)}

    def test_of_equally_close_parties_the_larger_joins(self):
        """B (30 seats) and C (0) are both 0.5 from A. A lot between them put
        the 0-seat C in government about half the time, and then D to reach
        60 -- a coalition of three where A and B were enough."""
        seats = {"A": 50, "B": 30, "C": 0, "D": 20}
        positions = {"A": 0.0, "B": -0.5, "C": 0.5, "D": 0.9}
        assert {
            tuple(_greedy_coalition(seats, positions, 60, random.Random(s))["parties"]) for s in range(40)
        } == {("A", "B")}


class TestSpav:
    """Two ballots approving {A, B} and nothing else: both start round 1
    tied at score 2."""

    BALLOTS = [["A", "B"], ["A", "B"]]

    def test_default_keeps_the_first_listed_candidate(self):
        assert get_spav_result(self.BALLOTS, 1)["elected"] == ["A"]

    def test_rng_draws_among_the_tied_candidates_and_is_order_independent(self):
        reversed_ballots = [list(reversed(b)) for b in self.BALLOTS]
        outcomes = set()
        for seed in range(20):
            r1 = get_spav_result(self.BALLOTS, 1, rng=random.Random(seed))["elected"]
            r2 = get_spav_result(reversed_ballots, 1, rng=random.Random(seed))["elected"]
            assert r1 == r2, seed
            outcomes.add(tuple(r1))
        assert outcomes == {("A",), ("B",)}

    def test_accumulated_weight_noise_is_still_a_tie(self):
        """Round-3 scores of A and B are exactly 11/6, but summed in ballot
        order the floats are 1.833333333333333 and 1.8333333333333333 -- and
        summed in reverse ballot order they are equal. The lot must not depend
        on which."""
        ballots = [["B", "D"], ["A", "B", "C", "E"], ["C", "D"], ["A", "C", "D", "E"],
                   ["B", "D", "E"], ["A", "C", "D"], ["A", "C", "D", "E"], ["C", "D"],
                   ["A", "B", "C", "D"]]
        picks = {}
        for name, bs in (("forward", ballots), ("reversed", ballots[::-1])):
            picks[name] = {
                tuple(get_spav_result(bs, 3, rng=random.Random(s))["elected"]) for s in range(60)
            }
        assert picks["forward"] == picks["reversed"] == {("D", "C", "A"), ("D", "C", "B")}


class TestTheoryDivisorMethods:
    """The four divisor methods break an exact tie by name -- the first party
    in sorted order -- whatever order the request listed them in. Each fixture
    is a real, decisive tie: whoever wins the tied quotient changes the seats."""

    CASES = (
        (_jefferson,  {"A": 100, "B": 50}, 2, {"A": 2, "B": 0}),   # round 2: 100/2 == 50/1
        (_webster,    {"A": 3, "B": 1},    2, {"A": 2, "B": 0}),   # round 2: 3/3 == 1/1
        (_adams_m,    {"A": 1, "B": 1},    1, {"A": 1, "B": 0}),   # round 1: equal votes
        (_huntington, {"A": 1, "B": 1},    3, {"A": 2, "B": 1}),   # last seat: equal votes
    )

    @pytest.mark.parametrize("fn,votes,n,expected", CASES)
    def test_a_tie_goes_to_the_first_party_by_name_in_either_order(self, fn, votes, n, expected):
        assert fn(votes, n) == fn(dict(reversed(list(votes.items()))), n) == expected

    def test_huntington_hill_sees_an_exact_tie_between_unequal_parties(self):
        """1/sqrt(2) and 6/sqrt(72) are the same number, but as floats they are
        0.7071067811865475 and 0.7071067811865476, so comparing v/sqrt(s(s+1))
        let 1 ulp of noise decide the tenth seat. v^2/(s(s+1)) orders the same
        and stays exact: the tie is seen, and goes to A by name."""
        assert _huntington({"A": 1, "B": 6}, 10) == _huntington({"B": 6, "A": 1}, 10) == \
               {"A": 2, "B": 8}

    def test_the_endpoint_answers_the_same_in_either_party_order(self):
        """Through the worker, including the paradox flags: a tie decided by
        request order used to flip `quota_violation` on 60/30/10 over 5 seats
        (A,B,C gave {A:4,B:1,C:0}, C,B,A gave {A:3,B:2,C:0})."""
        parties = [{"name": "A", "votes": 6000}, {"name": "B", "votes": 3000},
                   {"name": "C", "votes": 1000}]

        def run(ps):
            body, status = _apportionment_worker({"parties": ps, "num_seats": 5})
            assert status == 200
            return {m: (r["seats"], r["quota_violation"], r["alabama_paradox"],
                        r["population_paradox"]) for m, r in body["results"].items()}

        assert run(parties) == run(parties[::-1])


def _spy(monkeypatch, module, name, index=None):
    """Record the state of the `rng` each call to `module.name` receives, as
    `rng=` or as positional argument `index`, taken before the call consumes any
    of it (None where no Random was passed)."""
    states = []
    real = getattr(module, name)

    def wrapper(*args, **kwargs):
        rng = kwargs.get("rng", args[index] if index is not None else None)
        states.append(rng.getstate() if isinstance(rng, random.Random) else None)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, wrapper)
    return states


def _spy_votes(monkeypatch, module, name):
    """Record the votes dict each call to `module.name` receives."""
    seen = []
    real = getattr(module, name)

    def wrapper(votes, *args, **kwargs):
        seen.append(dict(votes))
        return real(votes, *args, **kwargs)

    monkeypatch.setattr(module, name, wrapper)
    return seen


def _fresh(seed):
    return random.Random(seed).getstate()


TWO_DISTRICTS = [
    {"id": 0, "bounds": {"x_min": -1.0, "x_max": 0.0, "y_min": -1.0, "y_max": 1.0}},
    {"id": 1, "bounds": {"x_min": 0.0, "x_max": 1.0, "y_min": -1.0, "y_max": 1.0}},
]


class TestHamilton:
    """Every party's remainder is exactly 2/3 (1*10/6, 1*10/6, 4*10/6), so the
    two leftover seats go to A and B by name. Float remainders put C's 1 ulp
    ahead of B's and gave C the seat."""

    def test_an_exact_remainder_tie_is_decided_by_name(self):
        assert _hamilton({"A": 1, "B": 1, "C": 4}, 10) == {"A": 2, "B": 2, "C": 6}
        assert _hamilton({"A": 1, "B": 1, "C": 7}, 3) == {"A": 1, "B": 0, "C": 2}

    def test_listing_order_does_not_matter(self):
        assert _hamilton({"C": 4, "B": 1, "A": 1}, 10) == {"A": 2, "B": 2, "C": 6}

    def test_largest_remainder_still_wins_when_there_is_no_tie(self):
        # quotas 5.5, 3.3, 1.2: floors 5+3+1, the one leftover seat to A.
        assert _hamilton({"A": 55, "B": 33, "C": 12}, 10) == {"A": 6, "B": 3, "C": 1}


class TestWorkersSeedTheirLot:
    """Every worker that allocates seats passes a generator, and the *right*
    one: the default is the old first-listed behaviour, invisible to mypy and
    to a test that only checks a result, and a wrongly seeded lot is silently
    a different lot. Each assertion compares the generator's state, before the
    allocator touches it, with the one the worker is meant to build. `seed`
    builds the electorate, so a lot drawn from `Random(seed)` would replay the
    first voter's first draw: /stv, /gerrymander, /multiwinner_compare and
    /coalition use seed + 1, as /adaptive does. /districts keeps `seed`
    (district i's electorate is seeded seed + i + 1) and /assembly's electorate
    is a numpy stream, so both use `seed` itself."""

    def test_stv_dhondt_row(self, monkeypatch):
        states = _spy(monkeypatch, mech_mod, "get_dhondt_winners")
        assert _stv_worker({"num_voters": 60, "num_seats": 2, "seed": 5})[1] == 200
        assert states == [_fresh(6)]

    def test_multiwinner_compare_dhondt_and_spav(self, monkeypatch):
        dh = _spy(monkeypatch, mech_mod, "get_dhondt_winners")
        sp = _spy(monkeypatch, mech_mod, "get_spav_result")
        assert _multiwinner_compare_worker({"num_voters": 60, "num_seats": 2, "seed": 7})[1] == 200
        assert dh == [_fresh(8)]
        assert len(sp) == 1 and sp[0] is not None  # the same generator, after D'Hondt's draws

    @pytest.mark.parametrize("worker", [_stv_worker, _multiwinner_compare_worker])
    def test_the_fptp_row_draws_from_its_own_generator(self, monkeypatch, worker):
        """Seed 119: D'Hondt draws a lot first, so a generator shared with it
        would reach FPTP in another state."""
        states = _spy(monkeypatch, mech_mod, "top_k", 2)
        assert worker({"num_voters": 50, "num_seats": 2, "seed": 119})[1] == 200
        assert states == [_fresh(120)]

    def test_multiwinner_compare_equal_shares(self, monkeypatch):
        states = _spy(monkeypatch, mech_mod, "get_equal_shares_result")
        assert _multiwinner_compare_worker({"num_voters": 50, "num_seats": 2, "seed": 119})[1] == 200
        assert states == [_fresh(120)]

    def test_coalition_draws_from_its_own_generator(self, monkeypatch):
        """Not D'Hondt's: its lot would then shift with how many seat ties
        D'Hondt had drawn, i.e. with total_seats."""
        states = _spy(monkeypatch, workers_mod, "_greedy_coalition", 3)
        assert _coalition_worker({"num_voters": 60, "seed": 13})[1] == 200
        assert states and set(states) == {_fresh(14)}

    def test_gerrymander_national_proportional(self, monkeypatch):
        states = _spy(monkeypatch, mech_mod, "_dhondt")
        body, status = _gerrymander_worker(
            {"num_voters": 60, "seed": 9, "districts": TWO_DISTRICTS}
        )
        assert status == 200 and states == [_fresh(10)]

    def test_districts_proportional_parliament(self, monkeypatch):
        states = _spy(monkeypatch, workers_mod, "_dhondt")
        assert _districts_worker({"seed": 11})[1] == 200
        assert states == [_fresh(11)]

    def test_coalition_seat_allocation(self, monkeypatch):
        """One lot per method, each from a fresh generator, so two methods with
        the same tie resolve it the same way."""
        states = _spy(monkeypatch, workers_mod, "_dhondt")
        assert _coalition_worker({"num_voters": 60, "seed": 13})[1] == 200
        assert states and set(states) == {_fresh(14)}

    def test_assembly_proportional_seats(self, monkeypatch):
        states = _spy(monkeypatch, play_mod, "get_dhondt_winners")
        body, status = _assembly_worker({
            "parties": [{"name": "Gauche", "x": -0.6, "y": 0.0},
                        {"name": "Centre", "x": 0.0, "y": 0.1}],
            "num_voters": 100, "seed": 15, "structure": "pr", "apportionment": "dhondt",
            "seats": 10, "threshold": 0.0,
        })
        assert status == 200 and states == [_fresh(15)]


class TestWorkersAllocateOnExactCounts:
    """A rounded share both destroys exact ties (250 vs 50 over 5 seats) and
    invents them, so the allocators are handed integer counts. The lot only
    sees a tie if the numbers it is handed still hold it."""

    def test_gerrymander_hands_over_national_first_choice_counts(self, monkeypatch):
        seen = _spy_votes(monkeypatch, mech_mod, "_dhondt")
        assert _gerrymander_worker({"num_voters": 60, "districts": TWO_DISTRICTS})[1] == 200
        assert len(seen) == 1
        assert all(type(v) is int for v in seen[0].values())
        assert sum(seen[0].values()) == 60  # every voter, none rounded away

    def test_districts_hands_over_the_national_counts_not_rounded_shares(self, monkeypatch):
        """6 districts of 90 voters at seed 180: the national counts are Alice
        375 / Bob 15 / Carol 150, so the 6th seat is an exact tie (375/5 ==
        150/2). Summing per-district shares rounded to 4 places (as the
        national_vote_share output still does) blurs such a tie and hides it
        from the lot, so the allocator must get the integer counts."""
        seen = _spy_votes(monkeypatch, workers_mod, "_dhondt")
        assert _districts_worker(
            {"seed": 180, "voters_per_district": 90, "num_districts": 6}
        )[1] == 200
        assert seen == [{"Alice": 375, "Bob": 15, "Carol": 150}]


@pytest.mark.parametrize("worker", [_stv_worker, _multiwinner_compare_worker])
def test_the_dhondt_elected_list_orders_equal_seats_by_name(worker):
    """Zed and Amy take one seat each at seed 0. Listed Zed first, they were
    reported in listing order; equal seats now read by name."""
    candidates = [{"name": "Zed", "x": -0.5, "y": -0.2}, {"name": "Max", "x": 0.5, "y": 0.2},
                  {"name": "Amy", "x": 0.0, "y": 0.3}]
    body = worker({"num_voters": 50, "seed": 0, "num_seats": 2, "candidates": candidates})[0]
    dh = body.get("methods", body)["dhondt"]
    assert dh["seats"]["Zed"] == dh["seats"]["Amy"] == 1
    assert dh["elected"] == ["Amy", "Zed"]


def test_coalition_agreement_ignores_a_winnerless_methods_drawn_anchor():
    """Seed 60: evaluative elects nobody, so its fallback parliament is 50-50
    and its coalition anchor is drawn -- B here. Every method with a winner
    names A; counting the drawn anchor made the agreement 0.9706, a lot's
    doing."""
    body = _coalition_worker({"candidates": [{"name": "A", "x": -0.4, "y": 0.0},
                                             {"name": "B", "x": 0.4, "y": 0.0}],
                              "num_voters": 10, "total_seats": 100, "seed": 60})[0]
    assert [m["method"] for m in body["methods"] if not m["winner"]] == ["evaluative"]
    assert body["inter_method_agreement"] == 1.0


def test_stv_and_multiwinner_compare_elect_the_same_fptp_committee():
    """Both Laboratoire panels post the same config. At seed 81, Bob and Eve
    tie at the 3-seat cutoff; drawn from generators in different states, the
    two panels named different committees for the same votes."""
    request = {"num_voters": 50, "seed": 81, "num_seats": 3, "candidates": [
        {"name": "Alice", "x": -0.5, "y": -0.2}, {"name": "Bob", "x": 0.5, "y": 0.2},
        {"name": "Carol", "x": 0.0, "y": 0.3}, {"name": "Dave", "x": -0.2, "y": 0.5},
        {"name": "Eve", "x": 0.6, "y": -0.6}]}
    stv = _stv_worker(request)[0]["fptp"]["elected"]
    mwc = _multiwinner_compare_worker(request)[0]["methods"]["fptp"]["elected"]
    assert stv == mwc


def _by_party(body):
    """The D'Hondt row lists only parties with a vote; the reference lists all."""
    row = body["methods"]["dhondt"]["seats"]
    return {c: row.get(c, 0) for c in body["proportional_reference"]}


class TestMultiwinnerCompare:
    """The proportional reference used to be a second D'Hondt run. Any run of
    its own that drew a lot could disagree with the row printed beside it for
    the very same votes -- a first-listed reference at seeds 128 and 233, a
    second draw from the shared generator at 128, 137 and 244. (50 voters and
    2 seats: these six are the only seeds in range(400) whose D'Hondt tie
    changes the seats, and none is in range(40), which is why an earlier
    version of this test could not fail.)"""

    @pytest.mark.parametrize("seed", [119, 128, 137, 202, 233, 244])
    def test_the_proportional_reference_is_the_dhondt_row(self, seed):
        body, status = _multiwinner_compare_worker(
            {"num_voters": 50, "seed": seed, "num_seats": 2}
        )
        assert status == 200
        assert _by_party(body) == body["proportional_reference"]

    def test_the_same_request_gets_the_same_lot_every_time(self):
        """An unseeded generator would answer identical requests differently."""
        runs = {
            str(_multiwinner_compare_worker({"num_voters": 50, "seed": 128, "num_seats": 2})[0])
            for _ in range(12)
        }
        assert len(runs) == 1


# ── Playground (/assembly, /assembly-scorecard, /structural-fairness, /profile-simulate) ──

_FOUR_PARTIES = [
    {"name": "Gauche", "x": -0.6, "y": 0.0}, {"name": "Centre", "x": 0.0, "y": 0.1},
    {"name": "Droite", "x": 0.6, "y": 0.0}, {"name": "Verts", "x": -0.3, "y": 0.6},
]


def _by_name(rows, *keys):
    return sorted((tuple(r[k] for k in ("name", *keys)) for r in rows))


class TestPlaygroundListingOrder:
    """Each seed below gave a different answer with the parties listed in
    reverse before this change (a district's tied second place under strategic
    desertion; a tied national ranking for the efficiency-gap pair, the at-large
    sweep and the cumulative cutoff; a tied district in the efficiency gap)."""

    @pytest.mark.parametrize("seed", [2, 3, 4])
    def test_assembly_with_strategic_desertion(self, seed):
        req = {"num_voters": 60, "structure": "fptp", "seats": 10, "threshold": 0.0,
               "strategic_desertion": True, "seed": seed}
        a = play_mod._assembly_worker({**req, "parties": _FOUR_PARTIES})[0]
        b = play_mod._assembly_worker({**req, "parties": _FOUR_PARTIES[::-1]})[0]
        assert _by_name(a["parties"], "votes", "seats") == _by_name(b["parties"], "votes", "seats")
        assert a["coalitions"] == b["coalitions"] and a["congruence"] == b["congruence"]

    @pytest.mark.parametrize("seed", [0, 15, 22])
    def test_structural_fairness(self, seed):
        req = {"num_voters": 50, "districts": 5, "at_large_seats": 5, "seed": seed}
        a = play_mod._structural_fairness_worker({**req, "parties": _FOUR_PARTIES})[0]
        b = play_mod._structural_fairness_worker({**req, "parties": _FOUR_PARTIES[::-1]})[0]
        assert a["efficiency_gap"] == b["efficiency_gap"]
        assert a["cumulative"] == b["cumulative"]


def test_voters_equidistant_from_two_parties_do_not_follow_listing_order():
    """Community a sits exactly on y = x, so its voters are equidistant from P and Q,
    for their sincere vote and as deserters. Their choice used to be argmin's, the
    first-listed P: that alone gave P 7 seats. Each is drawn by lot now (#665), so
    community b, nearer Q, carries the districts, whichever way the parties are listed."""
    def seats(parties):
        body = play_mod._assembly_worker({
            "parties": parties,
            "electorate": {"mode": "composed", "correlation": 1.0, "communities": [
                {"id": "a", "x": 0.3, "y": 0.3, "spread": 0.3, "weight": 2},
                {"id": "b", "x": 0.48, "y": -0.3, "spread": 0.3, "weight": 1}]},
            "structure": "fptp", "seats": 10, "threshold": 0.0, "strategic_desertion": True,
            "num_voters": 400, "seed": 0,
        })[0]
        return {p["name"]: p["seats"] for p in body["parties"]}

    parties = [{"name": "P", "x": 0.2, "y": 0.6}, {"name": "Q", "x": 0.6, "y": 0.2},
               {"name": "R", "x": 0.7, "y": 0.7}]
    assert seats(parties) == seats(parties[::-1]) == {"P": 0, "Q": 10, "R": 0}


def test_a_tied_district_is_nobodys_win_in_the_efficiency_gap(monkeypatch):
    """Every district split exactly 10-10 between A and B. A tie used to count
    as B's win, wasting -1 of B's votes per district and reporting a 0.55 gap
    for a perfectly even map; now nobody wins a tied district."""
    import numpy as np

    def pairs(n, seed, ideology, electorate):  # an A voter and a B voter at each x
        return np.column_stack([np.repeat(np.linspace(-0.9, 0.9, n // 2), 2), np.tile([-0.5, 0.5], n // 2)])

    monkeypatch.setattr(play_mod, "_assembly_voters", pairs)
    gap = play_mod._structural_fairness_worker({
        "num_voters": 100, "districts": 5, "malapportionment": 0.0, "seed": 1,
        "parties": [{"name": "A", "x": 0.0, "y": -0.5}, {"name": "B", "x": 0.0, "y": 0.5}],
    })[0]["efficiency_gap"]
    assert (gap["gap"], gap["wasted_a"], gap["wasted_b"]) == (0.0, 50, 50)


def test_cumulative_strengths_are_compared_exactly(monkeypatch):
    """6 at-large seats; A 7 votes on 1 candidate, B 21 on 3, C 22 on 3. A's
    and each of B's candidates are worth exactly 7 votes, but as floats
    0.14/1 sat above 0.42/3 (0.13999999999999999), so A took the seat the
    tie-break (national ranking: B has more votes) gives B."""
    import numpy as np

    def blocs(n, seed, ideology, electorate):
        return np.array([[-0.6, 0.0]] * 7 + [[0.0, 0.0]] * 21 + [[0.6, 0.0]] * 22)

    monkeypatch.setattr(play_mod, "_assembly_voters", blocs)
    cum = play_mod._structural_fairness_worker({
        "num_voters": 50, "districts": 5, "at_large_seats": 6, "seed": 1,
        "parties": [{"name": "A", "x": -0.6, "y": 0.0}, {"name": "B", "x": 0.0, "y": 0.0},
                    {"name": "C", "x": 0.6, "y": 0.0}],
    })[0]["cumulative"]
    assert cum["seats_cumulative"] == {"A": 0, "B": 3, "C": 3}


class TestMinimalWinningCoalitions:
    SEATS = {"A": 40, "B": 40, "C": 40}

    def test_equal_spans_end_the_same_way_whatever_the_listing(self):
        positions = {"A": (0.0, 0.0), "B": (1.0, 0.0), "C": (0.0, 1.0)}  # AB = AC = 1
        for seats in (self.SEATS, dict(reversed(list(self.SEATS.items())))):
            got = [c["parties"] for c in play_mod._minimal_winning_coalitions(seats, positions, 61)]
            assert got == [["A", "B"], ["A", "C"], ["B", "C"]]

    def test_spans_apart_by_less_than_the_output_rounding_still_rank_by_span(self):
        """1.00001 and 1.0 both print as 1.0, but A-C is the narrower: it comes
        first, where rounding first made it a tie with A-B."""
        positions = {"A": (0.0, 0.0), "B": (1.00001, 0.0), "C": (0.0, 1.0)}
        for seats in ({"C": 40, "B": 40, "A": 40}, self.SEATS):
            got = play_mod._minimal_winning_coalitions(seats, positions, 61)
            assert [c["parties"] for c in got][:2] == [["A", "C"], ["A", "B"]]
            assert got[0]["span"] == got[1]["span"] == 1.0

    def test_equal_spans_that_differ_by_float_noise_still_go_to_the_larger(self):
        """0.3-0.1 is 0.19999999999999998 and 0.5-0.3 is 0.2: the same span,
        so B+C's 64 seats beat A+B's 56 -- as they do shifted by +0.2."""
        seats = {"A": 26, "B": 30, "C": 34}
        for shift in (0.0, 0.2):
            positions = {"A": (0.1 + shift, 0.0), "B": (0.3 + shift, 0.0), "C": (0.5 + shift, 0.0)}
            assert play_mod._minimal_winning_coalitions(seats, positions, 51)[0]["parties"] == ["B", "C"]


def test_no_show_groups_a_tied_favourite_whatever_the_listing():
    from api.engine.utils.simulation_metrics import compare_all_methods

    names = ["A", "B", "C", "D"]
    rows = [[1.0, 0.0, 1.0, 0.5], [0.5, 1.0, 0.5, 0.0], [1.0, 0.0, 0.0, 1.0],
            [0.5, 1.0, 1.0, 1.0], [0.0, 1.0, 0.5, 0.5], [0.0, 1.0, 0.5, 1.0],
            [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 1.0, 0.5], [0.0, 0.0, 0.5, 1.0]]
    matrix = {i: dict(zip(names, r)) for i, r in enumerate(rows)}

    def report(order):
        cands = [{"name": n} for n in order]
        base = compare_all_methods([{"id": i} for i in matrix], cands, [], override_utilities=matrix)
        winners = {m: md.get("winner") for m, md in base["methods"].items()}
        return play_mod._no_show_report(cands, matrix, winners)

    assert report(names) == report(names[::-1])


def test_issue_voting_ties_do_not_follow_listing_order():
    """Sign-collapsed platforms tie often: five voters agree with A and B on one issue
    each. Their vote, and a tie for the winner, are drawn by lot (#663)."""
    stances = [[1, -1]] * 5 + [[1, 1]] * 2 + [[-1, -1]] * 2

    def result(names, platforms):
        body = play_mod._issue_voting_worker({
            "mode": "handcrafted", "voter_stances": stances,
            "party_platforms": platforms, "party_names": names,
        })[0]
        return {p["name"]: p["votes"] for p in body["parties"]}, body["bundled_winner"]

    forward = result(["A", "B"], [[1, 1], [-1, -1]])
    assert forward == result(["B", "A"], [[-1, -1], [1, 1]])
    assert forward[0] != {"A": 7, "B": 2}  # argmax gave all five to the first-listed A


def test_party_dynamics_twins_do_not_follow_listing_order():
    """Two parties at the same position: every voter nearest to them is a tie, which
    went to the first-listed (#663)."""
    import api.domain.election.workers_advanced as adv

    parties = [{"name": "L", "x": -0.4}, {"name": "M", "x": 0.3}, {"name": "N", "x": 0.3}]

    def first_election(order, seed=3):
        body = adv._party_dynamics_worker({"initial_parties": order, "num_elections": 1, "seed": seed})[0]
        first = body["elections"][0]
        return {p["name"]: p["vote_pct"] for p in first["parties"]}, first["winner"]

    forward = first_election(parties)
    assert forward == first_election(parties[::-1])
    assert forward[0]["M"] > 0 and forward[0]["N"] > 0
    # The request's seed reaches the lot: some seed splits the twins differently.
    assert any(first_election(parties, s)[0]["M"] != forward[0]["M"] for s in range(4, 12))


def test_identical_candidates_approval_fallback_does_not_follow_listing_order():
    """Identical candidates leave no one above a voter's mean utility, so each voter
    approves their favourite alone: a tie of all four, drawn by lot (#665)."""
    spec = {"x": -0.5, "y": -0.2}
    cands = [{**spec, "name": n} for n in ("Ann", "Ben", "Cy", "Dee")]
    req = {"num_seats": 2, "num_voters": 60, "seed": 7}
    a = _multiwinner_compare_worker({**req, "candidates": cands})[0]
    b = _multiwinner_compare_worker({**req, "candidates": cands[::-1]})[0]
    assert {k: v for k, v in a.items() if k != "candidates"} == {
        k: v for k, v in b.items() if k != "candidates"}


def test_issue_voting_names_the_winning_platform_even_with_duplicate_names():
    """The winner is the platform with the most votes, found by position: two parties
    may share a name."""
    body = play_mod._issue_voting_worker({
        "mode": "handcrafted", "voter_stances": [[1, 1]] * 2 + [[-1, -1]] * 7,
        "party_platforms": [[1, 1], [-1, -1]], "party_names": ["X", "X"],
    })[0]
    assert [i["winner_plank"] for i in body["issues"]] == [-1, -1]



_TWINS = [{"name": "A", "x": 0.3, "y": 0.1}, {"name": "B", "x": 0.3, "y": 0.1},
          {"name": "C", "x": -0.5, "y": -0.2}]


def _same_both_ways(worker, request, echo=("candidates", "proposals")):
    """The worker's result with the candidates listed forward and reversed, minus the
    fields that only echo the request's order."""
    key = "proposals" if "proposals" in request else "candidates"
    a = worker(request)[0]
    b = worker({**request, key: request[key][::-1]})[0]
    return ({k: v for k, v in a.items() if k not in echo},
            {k: v for k, v in b.items() if k not in echo})


def test_polis_twins_do_not_follow_listing_order():
    """tech.py: each participant's nearest candidate, and the Polis winner, draw a tie
    by lot (#665)."""
    from api.domain import tech

    forward, backward = _same_both_ways(tech._polis_with_candidates_worker,
                                        {"candidates": _TWINS, "seed": 4})
    assert forward == backward


def test_conviction_voting_twins_do_not_follow_listing_order():
    from api.domain.election import workers_behavioral as beh

    props = [{"name": "P", "x": 0.2}, {"name": "Q", "x": 0.2}, {"name": "R", "x": -0.6}]
    forward, backward = _same_both_ways(beh._conviction_voting_worker,
                                        {"proposals": props, "seed": 4})
    assert forward == backward


def test_backsliding_and_identity_voters_do_not_follow_listing_order():
    """The theory workers' nearest candidate (#665): base vote shares, and each identity
    voter's ideological vote."""
    from api.domain.theory import workers as th

    assert th._backsliding_base_vote_shares(_TWINS, "random", 300, 5) == \
        th._backsliding_base_vote_shares(_TWINS[::-1], "random", 300, 5)
    groups = [{"name": "G", "ideology_center": 0.3, "pct": 1.0, "loyalty": 0.5,
               "candidate_affiliation": "C"}]

    def ideo(cands):
        voters = th._identity_generate_voters(groups, cands, 200, random.Random(9), False, 0.5)
        return [v["ideo_vote"] for v in voters]

    assert ideo(_TWINS) == ideo(_TWINS[::-1])


def test_hotelling_plurality_splits_converged_candidates_by_lot():
    """Converged candidates tie for every voter: the first-listed took them all (#665)."""
    import numpy as np

    from api.domain.election.workers_dynamics import _hotelling_score

    utilities = np.tile([[1.0, 1.0, 0.2]], (300, 1))
    shares = [_hotelling_score(utilities, "plurality", j, ["A", "B", "C"], 5) for j in range(3)]
    rev = [_hotelling_score(utilities[:, ::-1], "plurality", j, ["C", "B", "A"], 5) for j in range(3)]
    assert shares == rev[::-1]
    assert 0.35 < shares[0] < 0.65 and shares[2] == 0.0


@pytest.mark.parametrize("worker", [
    "workers._campaign_sensitivity_worker", "workers._combined_effects_worker",
    "workers._simulate_pipeline_worker", "election_service.simulate",
])
def test_campaign_and_information_noise_follow_the_candidate_not_its_slot(worker):
    """The campaign and information models drew noise per candidate slot, so a reorder
    handed a candidate someone else's trajectory and perceived utilities (#664). Each
    candidate has its own stream now, seeded with its name."""
    import json

    import api.domain.election.election_service as election_service
    import api.domain.election.workers as workers

    module, name = worker.split(".")
    fn = getattr({"workers": workers, "election_service": election_service}[module], name)
    cands = [{"name": "Ann", "party": "Green"}, {"name": "Ben", "party": "Liberal"},
             {"name": "Cy", "party": "Conservative"}]
    req = {"seed": 3, "num_voters": 120, "campaign": {"enabled": True},
           "information_model": {"enabled": True, "media_bias": {"Ann": 0.5, "Cy": -0.3}}}

    def result(order):
        body = fn({**req, "candidates": order})[0]
        body = {k: v for k, v in body.items() if k not in ("candidates", "config")}
        if body.get("campaign_trajectory"):
            body["campaign_trajectory"] = {
                k: v for k, v in body["campaign_trajectory"].items() if k != "candidates"}
        return json.dumps(body, sort_keys=True, default=str)

    assert result(cands) == result(cands[::-1])


def test_phragmen_shares_a_seats_load_among_all_its_backers():
    # After A, its four backers carry 1/4 each. B's three backers then share that and the
    # new seat: (1 + 1/4) / 3 = 5/12 each, under C's 1/2. Adding 1/3 on top of each backer's
    # own load instead gave B 7/12, and the seat to C.
    ballots = [["A"], ["A"], ["A"], ["A", "B"], ["B", "C"], ["B", "C"]]
    res = get_phragmen_result(ballots, 2)
    assert res["elected"] == ["A", "B"]
    assert res["rounds"][1]["max_load"] == 0.4167
    assert res["rounds"][1]["loads"] == [0.25, 0.25, 0.25, 0.4167, 0.4167, 0.4167]
