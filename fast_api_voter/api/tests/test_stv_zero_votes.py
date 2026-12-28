"""STV: a candidate still in the race with no votes counts as zero, so goes out first.

The tally used to list only the candidates holding a vote, so those with none were
never the fewest: someone with votes was eliminated ahead of them.
"""
import pytest

from api.engine.utils.simulation_multiwinner_utils import get_stv_result


def _rounds(result):
    return [
        (r["action"], r["candidate"],
         {c: round(v, 4) for c, v in r["tallies"].items()},
         {c: round(v, 4) for c, v in r["transfers"].items()})
        for r in result["rounds"]
    ]


def test_the_candidate_with_no_first_choice_is_eliminated_first():
    ballots = [list("ACB")] * 4 + [list("BCA")] * 3 + [list("DCA")] * 2
    result = get_stv_result(ballots, 1)

    # 9 ballots, quota 5. C (0) goes, then D (2), whose ballots pass C to A: 6.
    # A's surplus is 1 of 6: its 4 ACB ballots carry 4/6 to B, the 2 DCA ones are spent.
    assert result["quota"] == 5
    assert _rounds(result) == [
        ("eliminate", "C", {"A": 4, "B": 3, "D": 2}, {}),
        ("eliminate", "D", {"A": 6, "B": 3}, {}),
        ("elect", "A", {"B": 3.6667}, {"B": 0.6667}),
    ]
    assert result["elected"] == ["A"]


@pytest.mark.parametrize("seed", range(8))
def test_a_candidate_with_votes_beats_those_with_none_to_the_last_seat(seed):
    # 3 ballots, 2 seats, quota 2. B is elected with no surplus; A holds the one
    # vote left. A used to be eliminated, and E elected with none.
    ballots = [list("ABCD"), list("BAED"), list("BCDA")]
    assert get_stv_result(ballots, 2, seed=seed)["elected"] == ["B", "A"]


def test_several_at_zero_go_out_in_an_order_drawn_by_lot():
    ballots = [list("ABCD"), list("BAED"), list("BCDA")]
    firsts = set()
    for seed in range(32):
        rounds = get_stv_result(ballots, 2, seed=seed)["rounds"]
        assert rounds == get_stv_result(ballots[::-1], 2, seed=seed)["rounds"]
        assert [r["action"] for r in rounds] == ["elect"] + ["eliminate"] * 3 + ["auto_elect"]
        assert {r["candidate"] for r in rounds[1:4]} == {"C", "D", "E"}
        firsts.add(rounds[1]["candidate"])
    assert firsts == {"C", "D", "E"}


def test_ballots_that_name_nobody_elect_nobody():
    assert get_stv_result([[]], 1) == {"elected": [], "quota": 1, "rounds": []}


def test_a_surplus_passed_to_an_empty_name_is_recorded():
    ballots = [["A", ""]] * 4 + [["B", ""]]
    elect = get_stv_result(ballots, 1)["rounds"][-1]
    assert (elect["candidate"], elect["transfers"]) == ("A", {"": 1.0})
