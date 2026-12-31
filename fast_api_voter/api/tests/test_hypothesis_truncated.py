"""Properties of the ordinal rules on truncated ballots of unequal length, under the convention of
docs/spec/truncated-ballots.md (D4). The Condorcet property on short ballots is in
test_hypothesis_condorcet.py.
"""
from typing import Optional

from hypothesis import given, settings, strategies as st

from api.engine.utils.method_registry import RANKED_RULES
from api.engine.utils.simulation_ranked_utils import _pairwise_wins

_FIELD = ["A", "B", "C", "D"]
#: The 21 ordinal rules, and those of them that are told the candidates on offer.
_ORDINAL = sorted(set(RANKED_RULES) - {"approval"})
_TOLD_THE_FIELD = {"anti_plurality", "baldwin", "black", "borda", "coombs", "nanson", "split_cycle"}

#: Ballots of 0 to 4 places. A `pool` of fewer than four leaves a candidate on offer unranked.
_ballots = st.sets(st.sampled_from(_FIELD), min_size=1).flatmap(
    lambda pool: st.lists(
        st.tuples(st.permutations(sorted(pool)), st.integers(0, len(pool))).map(
            lambda b: b[0][: b[1]]
        ),
        min_size=1,
        max_size=10,
    )
)


def _winner(rule: str, votes: list, seed: int) -> Optional[str]:
    field = {"candidates": _FIELD} if rule in _TOLD_THE_FIELD else {}
    return RANKED_RULES[rule](votes, seed=seed, **field)


@settings(max_examples=200, deadline=None)
@given(_ballots, st.integers(0, 20))
def test_a_winner_is_on_offer_and_only_a_last_place_rule_elects_the_unranked(votes, seed):
    """Nobody ranking anyone elects nobody (two-round and IRV included)."""
    ranked = {c for ballot in votes for c in ballot}
    for rule in _ORDINAL:
        winner = _winner(rule, votes, seed)
        if not ranked:
            assert winner is None, rule
        elif rule in ("anti_plurality", "coombs"):
            assert winner in _FIELD, rule
        else:
            assert winner in ranked, rule


@settings(max_examples=200, deadline=None)
@given(_ballots, st.integers(0, 20), st.randoms())
def test_the_order_the_ballots_arrive_in_decides_nothing(votes, seed, random):
    """Each ballot keeps its voter's id, so its lot goes with it when the list is shuffled."""
    as_cast = [{"voter_id": i, "ranking": ballot} for i, ballot in enumerate(votes)]
    shuffled = random.sample(as_cast, len(as_cast))
    for rule in _ORDINAL:
        assert _winner(rule, shuffled, seed) == _winner(rule, as_cast, seed), rule


@settings(max_examples=200, deadline=None)
@given(_ballots)
def test_a_duel_counts_the_ballots_that_put_one_above_the_other(votes):
    """The one pairwise definition: a ranked candidate is above an unranked one, and a ballot that
    ranks neither says nothing."""
    pw = _pairwise_wins(votes)
    for a in pw:
        for b in pw:
            if a != b:
                assert pw[a][b] == sum(a in v and (b not in v or v.index(a) < v.index(b)) for v in votes)
