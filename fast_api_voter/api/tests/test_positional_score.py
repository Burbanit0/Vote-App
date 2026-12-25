"""Unit tests for `get_positional_score_winner`:
a positional rule that, unlike Borda, normalises each ballot's weights to a
fixed [0, 1] range over the ballot's own length (1 - position / (length - 1)),
where Borda counts places over the whole field. The two can then disagree when
a profile has short ballots.

No dedicated test file existed before -- CODE_AUDIT.md §7 item 6. This
function is live production code (used by
`api/engine/utils/gibbard_satterthwaite.py`), not dead code, and is currently absent
from `test_voting_criteria_matrix.py`'s METHODS registry -- unlike the other
21 "locked" ordinal methods, it (like `approval` and `random_ballot`) was
never axiomatically classified there. See CODE_AUDIT.md's 2026-09-12 "(bis)"
update for the full re-derivation of this file's test-coverage gap."""

from api.engine.utils.simulation_ranked_utils import (
    get_borda_winner,
    get_positional_score_winner,
)


def test_positional_score_elects_the_unanimous_first_choice():
    ballots = [["A", "B", "C"], ["A", "C", "B"], ["A", "B", "C"]]
    assert get_positional_score_winner(ballots) == "A"


def test_positional_score_diverges_from_borda_on_mixed_ballot_lengths():
    """Borda counts places over the field, so a short ballot's top choice is worth as much as a full
    one's and its second choice still scores. Positional score normalises each ballot by its own
    length instead, so a two-name ballot's last name gets nothing, which flips the outcome here.

    4 ballots A>B>C: Borda gives A +2, B +1 each.
    3 ballots B>A: Borda gives B +2, A +1 each.
    Borda totals: A = 11, B = 10 -> Borda winner A.

    Positional-score totals (top choice always +1.0, middle of a 3-way ballot
    +0.5, last of any ballot 0): A = 4*1.0 = 4.0, B = 4*0.5 + 3*1.0 = 5.0 ->
    positional-score winner B.
    """
    ballots = [["A", "B", "C"]] * 4 + [["B", "A"]] * 3
    assert get_borda_winner(ballots) == "A"
    assert get_positional_score_winner(ballots) == "B"


def test_positional_score_exact_tie_breaks_alphabetically():
    ballots = [["A", "B"], ["B", "A"]]
    assert get_positional_score_winner(ballots) == "A"


def test_positional_score_single_and_empty():
    assert get_positional_score_winner([]) is None
    assert get_positional_score_winner([["A"]]) == "A"


def test_positional_score_ballots_with_no_ranked_candidates():
    # Non-empty ballot list, but every ranking is itself empty -> no scores
    # ever get recorded, distinct from the get_positional_score_winner([])
    # case above.
    assert get_positional_score_winner([[], []]) is None
