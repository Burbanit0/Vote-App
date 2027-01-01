"""Unit tests for the Two-Round System: outright majority wins round 1,
otherwise the top two by first-choice go to a runoff decided by whichever of
the two is preferred on each ballot. No dedicated test file existed before
(PR #157's mutation-testing baseline found 27 surviving mutants here)."""

from hypothesis import given, strategies as st

from api.engine.utils.simulation_ranked_utils import get_two_round_winner
from api.engine.utils.simulation_metrics import compare_all_methods


def test_two_round_majority_winner_decided_in_round_one():
    ballots = [["A", "B", "C"]] * 6 + [["B", "C", "A"]] * 2 + [["C", "A", "B"]] * 2
    # A has 6/10 first-choice votes -- an outright majority, no runoff needed.
    assert get_two_round_winner(ballots) == "A"


def test_two_round_runoff_between_top_two_first_choice_candidates():
    ballots = [["A", "B", "C"]] * 4 + [["B", "C", "A"]] * 3 + [["C", "A", "B"]] * 3
    # No majority (4/10 for the leader A). Top two by first choice: A(4), B(3)
    # -- C's 3 ballots rank A over B, so in the runoff A picks up all of C's
    # transferred votes: A=4+3=7 vs B=3.
    assert get_two_round_winner(ballots) == "A"


def test_two_round_single_and_empty():
    assert get_two_round_winner([]) is None
    assert get_two_round_winner([["A"]]) == "A"


def test_compare_all_methods_registers_two_round():
    names = ["A", "B", "C"]
    matrix = {
        i: {n: float(u) for n, u in zip(names, utils)}
        for i, utils in enumerate(
            [(1.0, 0.5, 0.0)] * 4 + [(0.0, 1.0, 0.5)] * 3 + [(0.5, 0.0, 1.0)] * 2
        )
    }
    res = compare_all_methods(
        [{"id": vid} for vid in matrix],
        [{"name": n} for n in names],
        [],
        override_utilities=matrix,
    )
    assert "two_round" in res["methods"]
    assert res["methods"]["two_round"]["winner"] in names


def test_two_round_with_a_single_finalist_elects_it():
    # Only one candidate is anyone's first choice, but they fall short of a majority of the
    # ballots because most are blank: there is no second finalist to draw, so A goes through.
    assert get_two_round_winner([["A", "B"], [], [], []]) == "A"


def test_two_round_with_every_ballot_blank_has_no_winner():
    assert get_two_round_winner([[], []]) is None


# A wins round one 4 to 3 to 2 (C): C's two voters rank the Blank above A and B, and prefer B to A.
_BLANK_RUNOFF = [["A", "B", "Blank", "C"]] * 4 + [["B", "A", "Blank", "C"]] * 3 + [["C", "Blank", "B", "A"]] * 2


def test_two_round_a_blank_above_both_finalists_counts_for_neither():
    # Counted for the finalist placed higher, the two C ballots would give B the runoff, 5 to 4.
    assert get_two_round_winner(_BLANK_RUNOFF, blank_candidate_name="none") == "B"
    assert get_two_round_winner(_BLANK_RUNOFF) == "A"


@given(st.lists(st.lists(st.sampled_from("ABCD"), unique=True), max_size=12))
def test_two_round_ballots_without_a_blank_are_counted_as_before(ballots):
    # Before APP-10 the rule knew no blank name: "" (no candidate) still asks for that count.
    assert get_two_round_winner(ballots) == get_two_round_winner(ballots, blank_candidate_name="")


def test_compare_all_methods_passes_its_blank_name_to_the_runoff():
    # The same profile as _BLANK_RUNOFF, under another name for the blank: each voter's
    # threshold puts it right after the candidates above 0.5.
    utilities = [(0.9, 0.8, 0.1)] * 4 + [(0.8, 0.9, 0.1)] * 3 + [(0.1, 0.2, 0.9)] * 2
    matrix = {i: dict(zip("ABC", row)) for i, row in enumerate(utilities)}
    res = compare_all_methods(
        [{"id": i, "blank_threshold": 0.5} for i in matrix], [{"name": n} for n in "ABC"], [],
        blank_vote=True, blank_candidate_name="Blanc", override_utilities=matrix,
    )
    assert res["methods"]["two_round"]["winner"] == "A"


def test_two_round_more_blanks_than_the_leading_finalist_still_elects_them():
    ballots = [["A", "Blank"]] * 3 + [["B", "Blank"]] * 2 + [["C", "Blank", "B", "A"]] * 2 + [["D", "Blank"]] * 2
    ballots += [["E", "Blank"]] * 2  # six blanks in the runoff, three votes for A
    assert get_two_round_winner(ballots) == "A"


def test_two_round_a_blank_that_is_a_finalist_is_counted_like_one():
    ballots = [["Blank", "A", "B"]] * 4 + [["A", "Blank", "B"]] * 3 + [["B", "Blank", "A"]] * 2
    assert get_two_round_winner(ballots) == "Blank"  # 6 to 3: B's voters rank the Blank above A
