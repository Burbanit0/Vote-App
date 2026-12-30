"""The tie lot (api/engine/utils/tie_lot.py). voter-app/src/lib/tieLot.test.ts pins the
same values: the two engines must draw the same candidate from the same tie."""

import pytest

from api.engine.utils.simulation_score_utils import (
    get_mean_median_hybrid_winner,
    get_median_voting_winner,
    get_simple_score_winner,
    get_star_voting_winner,
    get_variance_based_winner,
)
from api.engine.constants import DEFAULT_ISSUES
from api.engine.utils.demographic_data import _seeded_rng_pair
from api.engine.utils.simulation_voting_utils import create_candidate, create_voter, vote_ranked
from api.engine.utils.tie_lot import _fnv1a, best, draw, edge_key, ranking, tied
from api.engine.utils.method_registry import SCORE_RULES, rule_winner, winner_from_utilities
from api.engine.utils.simulation_metrics import compare_all_methods


def test_the_hash_is_fnv1a_32():
    assert _fnv1a(b"") == 0x811C9DC5
    assert _fnv1a(b"a") == 0xE40C292C  # the published FNV-1a test vector


@pytest.mark.parametrize(
    "names, seed, drawn",
    [
        (["Ann", "Ben"], 0, "Ann"),
        (["Ann", "Ben"], 7, "Ben"),
        (["Alice", "Bob", "Carol"], 0, "Carol"),
        (["Alice", "Bob", "Carol"], 7, "Alice"),
        (["Zoé", "Émile", "Ana"], 0, "Ana"),
        (["Zoé", "Émile", "Ana"], 7, "Ana"),
        (["C0", "C1", "C2", "C3"], 0, "C3"),
        (["C0", "C1", "C2", "C3"], 7, "C3"),
        (["Ann", "Anna"], 0, "Ann"),  # one name a prefix of the other
        (["Ann", "Anna"], 7, "Anna"),
    ],
)
def test_draw_pins_the_values_the_client_pins(names, seed, drawn):
    assert draw(names, seed) == drawn
    assert draw(list(reversed(names)), seed) == drawn  # listing order does not matter


@pytest.mark.parametrize(
    "winner, loser, seed, key",
    [
        ("A", "B", 0, 3805211593),
        ("B", "A", 0, 3868525687),  # the direction of the majority is part of the key
        ("A", "B", 7, 1980306585),
        ("Zoé", "Émile", 0, 279264445),
        ("\ud800", "A", 0, 2871415190),  # a lone surrogate hashes as U+FFFD
        ("Ann", "Cat", 20260628, 4167520836),
    ],
)
def test_edge_key_pins_the_values_the_client_pins(winner, loser, seed, key):
    assert edge_key(seed, winner, loser) == key


def test_a_two_way_draw_does_not_follow_the_parity_of_the_seed():
    """FNV-1a's low bit is only the parity of its input, so a raw modulo by two alternated
    with the seed's last digit: Ann for 1, 3, 5, 7 and Ben for 2, 4, 6, 8. Finalised, the
    draw falls both ways without a pattern (pinned: the client pins the same 16)."""
    draws = ["AB"[draw(["Ann", "Ben"], s) == "Ben"] for s in range(64)]
    assert "".join(draws[:16]) == "ABAABBBBABBBAABB"
    assert 20 <= draws.count("A") <= 44  # nor lopsided


@pytest.mark.parametrize(
    "names, drawn",
    [
        (["Alice", "Bob", "Carol"], "2121220001120110202000210211122010000211211022220001220011022200"),
        (
            ["C0", "C1", "C2", "C3", "C4"],
            "3113033003401212114022220102223420104132224032243334433124033400",
        ),
    ],
)
def test_an_n_way_draw_pins_64_seeds_the_client_pins_and_spreads_over_every_name(names, drawn):
    """The index drawn (in code-point order) for seeds 0..63. The client pins the same strings:
    a pin over many seeds ties its `Math.imul` arithmetic to Python's masked one for more
    hash values than a handful of cases, and a lopsided spread would show here."""
    got = "".join(str(sorted(names).index(draw(names, s))) for s in range(64))
    assert got == drawn
    assert all(got.count(str(i)) >= 64 // len(names) // 2 for i in range(len(names)))


def test_best_draws_only_among_the_tied_top():
    values = {"Ann": 3.0, "Ben": 3.0, "Cy": 1.0}
    assert best(["Cy", "Ben", "Ann"], values.__getitem__) == draw(["Ann", "Ben"])
    assert best(["Ann", "Cy"], {"Ann": 1.0, "Cy": 2.0}.__getitem__) == "Cy"


def test_float_noise_is_a_tie_and_a_real_gap_is_not():
    # Nash's logs: Python and the client's Math.log can differ in the last bits.
    assert tied(3.178053830347945, 3.1780538303479458)
    assert tied(float("-inf"), float("-inf"))
    assert not tied(1.0, 1.000001)
    assert not tied(float("inf"), 1e308)
    values = {"Bob": 3.1780538303479458, "Zed": 3.178053830347945, "Mo": 1.0}
    assert best(values, values.__getitem__) == draw(["Bob", "Zed"])


@pytest.mark.parametrize(
    "names, seed, drawn",
    [
        (["\ud800", "A"], 0, "\ud800"),
        (["\ud800", "A"], 7, "\ud800"),
        (["\ud800", "\ufffd", "B"], 0, "B"),
        (["\ud800", "\ufffd", "B"], 7, "B"),
    ],
)
def test_a_lone_surrogate_hashes_as_the_replacement_character(names, seed, drawn):
    # JSON allows one; the client's TextEncoder writes it as U+FFFD, and so does the lot.
    assert draw(names, seed) == drawn


def test_best_ignores_nan_and_falls_back_to_the_first_when_none_ranks():
    nan = float("nan")
    assert best(["A", "B"], {"A": nan, "B": 1.0}.__getitem__) == "B"
    assert best(["A", "B"], {"A": nan, "B": nan}.__getitem__) == "A"


@pytest.mark.parametrize(
    "rule",
    [
        get_simple_score_winner,
        get_median_voting_winner,
        get_mean_median_hybrid_winner,
        get_variance_based_winner,
    ],
)
def test_the_details_list_the_drawn_winner_first_among_those_tied(rule):
    # Ann and Cat mirror each other exactly. Ann is listed first and is first by name; the lot
    # draws Cat: neither the listing order nor a name tie-break gives that answer.
    ballots = [{"Ann": 1.0, "Cat": 0.0, "Cy": 0.2}, {"Ann": 0.0, "Cat": 1.0, "Cy": 0.2}]
    result = rule(ballots)
    first = next(iter(result["details"]))
    assert result["winner"] == "Cat"
    assert (first if isinstance(first, str) else first["candidate"]) == "Cat"


def test_star_lists_its_first_finalist_first():
    ballots = [{"Ann": 1.0, "Cat": 0.0, "Cy": 0.2}, {"Ann": 0.0, "Cat": 1.0, "Cy": 0.2}]
    result = get_star_voting_winner(ballots)
    assert next(iter(result["details"]["first_round"])) == result["winner"] == "Cat"


def test_ranking_orders_a_tie_by_the_seeded_lot_not_the_listing_order():
    u = {"Ann": 1.0, "Ben": 1.0, "Cy": 2.0}
    for seed in range(8):
        r = ranking(["Ann", "Ben", "Cy"], u.__getitem__, seed)
        assert r[0] == "Cy"
        assert r == ranking(["Ben", "Cy", "Ann"], u.__getitem__, seed)
    # Seeded per voter, a tie falls both ways across voters.
    assert len({tuple(ranking(u, u.__getitem__, s)) for s in range(8)}) == 2


def test_vote_ranked_orders_twin_candidates_by_the_lot_not_the_listing_order():
    # Two candidates identical but for their name tie exactly for every voter (#662).
    rng, np_rng = _seeded_rng_pair(662)
    alice = create_candidate(DEFAULT_ISSUES, 0, "Alice", "Green", rng=rng)
    carol = create_candidate(DEFAULT_ISSUES, 2, "Carol", "Liberal", rng=rng)
    cands = [alice, {**alice, "name": "Bob"}, carol]
    for i in range(6):
        voter = create_voter(DEFAULT_ISSUES, i, rng=rng, np_rng=np_rng)
        forward = [c["name"] for c in vote_ranked(voter, cands, DEFAULT_ISSUES)]
        backward = [c["name"] for c in vote_ranked(voter, cands[::-1], DEFAULT_ISSUES)]
        assert forward == backward


def test_nearest_draws_an_equidistant_row_by_lot_per_voter():
    import numpy as np

    from api.engine.utils.tie_lot import nearest

    dist = np.array([[1.0, 1.0, 3.0]] * 200 + [[2.0, 0.5, 0.5 + 1e-13]])
    picks = nearest(dist, ["A", "B", "C"], seed=7)
    rev = nearest(dist[:, ::-1], ["C", "B", "A"], seed=7)
    assert [["A", "B", "C"][i] for i in picks] == [["C", "B", "A"][i] for i in rev]
    assert 80 < int((picks[:200] == 0).sum()) < 120  # a fair split, not all to A
    assert picks[200] in (1, 2)  # float noise is a tie too, as tied() reads one
    assert list(nearest(np.array([[3.0, 1.0, 2.0]]), ["A", "B", "C"])) == [1]
    # `rows` names the voters: the same voter draws the same way wherever it sits.
    one = nearest(np.array([[1.0, 1.0]]), ["A", "B"], seed=7, rows=[42])
    assert one[0] == nearest(np.array([[0.0, 0.0]] * 43 + [[1.0, 1.0]]), ["A", "B"], 7)[42]


@pytest.mark.parametrize("vote", [
    "compute_strategic_plurality_vote", "compute_strategic_borda_vote",
    "compute_strategic_irv_vote", "compute_strategic_score_vote",
])
def test_a_strategic_vote_between_twins_does_not_follow_listing_order(vote):
    from api.engine.utils import simulation_voting_utils as svu

    rng, np_rng = _seeded_rng_pair(665)
    alice = create_candidate(DEFAULT_ISSUES, 0, "Alice", "Green", rng=rng)
    carol = create_candidate(DEFAULT_ISSUES, 2, "Carol", "Liberal", rng=rng)
    cands = [alice, {**alice, "name": "Bob"}, carol]
    polls = {"Alice": 0.4, "Bob": 0.35, "Carol": 0.25}
    for i in range(6):
        voter = create_voter(DEFAULT_ISSUES, i, rng=rng, np_rng=np_rng)
        forward = getattr(svu, vote)(voter, cands, DEFAULT_ISSUES, polls)
        assert forward == getattr(svu, vote)(voter, cands[::-1], DEFAULT_ISSUES, polls)


def test_favourite_is_a_fair_per_voter_lot_and_heads_the_voters_ranking():
    from api.engine.utils.tie_lot import favourite

    u = {"A": 1.0, "B": 1.0, "C": 0.0}
    picks = [favourite(u, u.__getitem__, vid) for vid in range(400)]
    assert 160 < picks.count("A") < 240
    # Not the parity of the voter's id, as plain FNV-1a modulo 2 was.
    assert picks[0::2].count("A") != 200 or picks[1::2].count("A") != 0
    assert all(p == ranking(u, u.__getitem__, vid)[0] for vid, p in enumerate(picks))


def test_strategic_approval_between_twins_does_not_follow_listing_order():
    from api.engine.utils.simulation_voting_utils import compute_strategic_approval_vote

    rng, np_rng = _seeded_rng_pair(666)
    alice = create_candidate(DEFAULT_ISSUES, 0, "Alice", "Green", rng=rng)
    cands = [alice, {**alice, "name": "Bob"}, create_candidate(DEFAULT_ISSUES, 2, "Carol", "Liberal", rng=rng)]
    for i in range(6):
        voter = create_voter(DEFAULT_ISSUES, i, rng=rng, np_rng=np_rng)
        forward = compute_strategic_approval_vote(voter, cands, DEFAULT_ISSUES)
        assert forward == compute_strategic_approval_vote(voter, cands[::-1], DEFAULT_ISSUES)



def test_noise_streams_follow_the_name_and_keep_two_models_apart():
    from api.engine.utils.information_model import apply_information_asymmetry
    from api.engine.utils.tie_lot import streams

    ab = [s.random() for s in streams(3, ["Ann", "Ben"], "campaign")]
    ba = [s.random() for s in streams(3, ["Ben", "Ann"], "campaign")]
    assert ab == ba[::-1]
    assert ab[0] != streams(3, ["Ann"], "information")[0].random()
    with pytest.raises(ValueError, match="2 names for 3 candidate columns"):
        apply_information_asymmetry([[0.1, 0.2, 0.3]], {}, {"low_info": 1.0}, seed=1,
                                    names=["Ann", "Ben"])


# ── The request's seed reaches the rule-level lot ────────────────────────────
# Ann and Ben are twins on every ballot, so each score rule ties them at the top. With
# the lot seeded 0 everywhere, the same pair always drew the same one; seeded with the
# request's seed, the draw follows the request (LISTING_ORDER_TIES.md).
TWINS = [{"Ann": 0.8, "Ben": 0.8, "Cy": 0.1}, {"Ann": 0.6, "Ben": 0.6, "Cy": 0.3}]
SEEDS = range(12)


def _winner(result):
    return result["winner"] if isinstance(result, dict) else result


@pytest.mark.parametrize("name", sorted(SCORE_RULES))
def test_each_score_rule_draws_a_tie_with_the_seed_it_is_given(name):
    winners = {s: _winner(SCORE_RULES[name](TWINS, seed=s)) for s in SEEDS}
    assert winners == {s: draw(["Ann", "Ben"], s) for s in SEEDS}
    # The seed decides: across seeds, either twin wins.
    assert set(winners.values()) == {"Ann", "Ben"}
    # Without one, the lot is seeded 0, as before.
    assert _winner(SCORE_RULES[name](TWINS)) == winners[0]


def test_compare_all_methods_seeds_every_score_rule():
    voters = [{"id": 0}, {"id": 1}]
    candidates = [{"name": n} for n in ("Ann", "Ben", "Cy")]
    utilities = {0: TWINS[0], 1: TWINS[1]}
    for s in SEEDS:
        methods = compare_all_methods(voters, candidates, [], override_utilities=utilities, seed=s)["methods"]
        assert {n: methods[n]["winner"] for n in SCORE_RULES} == dict.fromkeys(SCORE_RULES, draw(["Ann", "Ben"], s))


def test_the_registry_passes_the_seed_to_a_score_rule():
    voters = [{"id": 0}, {"id": 1}]
    utilities = {0: TWINS[0], 1: TWINS[1]}
    for s in SEEDS:
        expected = draw(["Ann", "Ben"], s)
        assert rule_winner("simple_score", scores=TWINS, seed=s) == expected
        assert winner_from_utilities("star_voting", utilities, voters, seed=s) == expected
        assert winner_from_utilities("majority_judgment", utilities, voters, seed=s) == expected


# Two candidates at the same place are twins for every voter, so every score rule ties
# them. An endpoint with a request seed must draw that tie with it: /simulate through
# compare_all_methods, /divergence through _electorate.py's helper.
TWIN_CANDIDATES = [{"name": "Ann", "x": 0.2, "y": 0.2}, {"name": "Ben", "x": 0.2, "y": 0.2}]


@pytest.mark.parametrize(
    ("path", "methods_of"),
    [
        ("/api/v2/election/simulate", lambda body: body["methods"]),
        ("/api/v2/election/divergence", lambda body: body["without_blank"]["methods"]),
    ],
)
def test_an_endpoint_draws_a_score_tie_with_its_request_seed(client, path, methods_of):
    for s in range(1, 5):
        response = client.post(path, json={"candidates": TWIN_CANDIDATES, "num_voters": 60, "seed": s})
        assert response.status_code == 200, response.text
        methods = methods_of(response.json())
        assert {n: methods[n]["winner"] for n in SCORE_RULES} == dict.fromkeys(SCORE_RULES, draw(["Ann", "Ben"], s))


@pytest.mark.parametrize("voter, order", [(0, "ACBD"), (1, "BADC"), (2, "BDCA"), (3, "CADB")])
def test_a_voters_lot_order_pins_the_values_the_client_pins(voter, order):
    """Where no name is preferred, `ranking` seeded with the voter is the voter's own lot order: the
    order a short ballot's unranked candidates take (the client's `voterLotOrder`)."""
    assert "".join(ranking("ABCD", lambda _: 0.0, voter)) == order
