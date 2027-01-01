"""Property-based test — the Condorcet criterion.

Theory: any voting method that satisfies the Condorcet criterion must elect
the Condorcet winner whenever one exists (a candidate who beats every other
candidate in a pairwise majority comparison). Schulze, Copeland, and Minimax
are all Condorcet methods (THEORY.md §2.1) — this checks that guarantee holds
for randomly generated profiles, not just the hand-picked fixtures in
test_schulze_beatpath.py / test_black.py / etc.

Ground truth for "does a Condorcet winner exist, and who is it" comes from
get_condorcet_winner itself (already covered by its own unit tests) rather
than reimplementing pairwise-majority counting here.
"""
from hypothesis import assume, given, settings, strategies as st

from api.engine.utils.simulation_ranked_utils import (
    get_benham_winner,
    get_black_winner,
    get_condorcet_winner,
    get_copeland_winner,
    get_kemeny_young_winner,
    get_minimax_winner,
    get_ranked_pairs_winner,
    get_raynaud_winner,
    get_river_winner,
    get_schulze_winner,
    get_smith_irv_winner,
    get_split_cycle_winner,
)

_CANDIDATES = ["A", "B", "C", "D"]

# Full rankings (permutations of all candidates) from 3 to 12 voters — enough
# to exercise both cycles and clear Condorcet winners without CI time blowing
# up (each example runs 3 winner functions on top of get_condorcet_winner).
_profiles = st.lists(st.permutations(_CANDIDATES), min_size=3, max_size=12)


@settings(max_examples=200, deadline=None)
@given(_profiles)
def test_condorcet_winner_is_elected_by_schulze_copeland_and_minimax(votes: list[list[str]]) -> None:
    condorcet_winner = get_condorcet_winner(votes)
    assume(condorcet_winner is not None)  # only meaningful when one exists
    assert get_schulze_winner(votes) == condorcet_winner
    assert get_copeland_winner(votes) == condorcet_winner
    assert get_minimax_winner(votes) == condorcet_winner


# A ballot may stop early: what it leaves out is below what it ranks, and it has no say
# between two candidates it leaves out (docs/spec/truncated-ballots.md).
_truncated_profiles = st.lists(
    st.tuples(st.permutations(_CANDIDATES), st.integers(1, len(_CANDIDATES))).map(
        lambda ballot: ballot[0][: ballot[1]]
    ),
    min_size=3,
    max_size=12,
)


@settings(max_examples=300, deadline=None)
@given(_truncated_profiles)
def test_every_condorcet_method_elects_the_condorcet_winner_of_short_ballots(
    votes: list[list[str]],
) -> None:
    condorcet_winner = get_condorcet_winner(votes)
    assume(condorcet_winner is not None)
    for rule in (
        get_copeland_winner,
        get_minimax_winner,
        get_schulze_winner,
        get_ranked_pairs_winner,
        get_river_winner,
        get_kemeny_young_winner,
        get_raynaud_winner,
        get_black_winner,
        get_benham_winner,
        get_smith_irv_winner,
        get_split_cycle_winner,
    ):
        assert rule(votes) == condorcet_winner, rule.__name__
