"""What the BACKEND does with a truncated ballot, today, one reading at a time.

This pins the readings, which follow the convention decided for D4 (docs/spec/truncated-ballots.md;
PLAN_GLOBAL_2026-11.md Phase 3, work order P3-6). A rule is handed a ranking that lists only some of the
candidates: nothing in the API forbids it, `project_ballot`'s "rank_truncated" ballot makes them, and
the rules do not crash. What each one makes of the candidates a ballot leaves out is below.

Every ballot here is a literal, so this file reads nothing outside fast_api_voter/ (it is in mutmut's
selection). The measurements over 60 profiles, the equal ranks and the score ballots are in
test_truncated_ballots_fixture.py, against the fixture the client's test reads too.
"""
import pytest

from api.engine.utils.method_registry import RANKED_RULES
from api.engine.utils.profile_engine import project_ballot
from api.engine.utils.simulation_ranked_utils import (
    _borda_points,
    _pairwise_wins,
    _read_from_the_bottom,
    get_baldwin_winner,
    get_condorcet_winner,
    get_nanson_winner,
)

#: The 21 ordinal rules the engines share, by the registry's key.
ORDINAL = tuple(sorted(set(RANKED_RULES) - {"approval"}))

def test_there_are_21_ordinal_rules():
    """A rule added to the registry is a rule the tables must say something about."""
    assert len(ORDINAL) == 21


SHORT = [["A"], ["B", "C"], ["C", "A", "B"], ["B"], ["A", "C"]]


@pytest.mark.parametrize("rule", ORDINAL)
@pytest.mark.parametrize("seed", [0, 7])
def test_every_ordinal_rule_elects_a_ranked_candidate_from_short_ballots(rule, seed):
    """No rule raises, and none elects nobody or someone no ballot names."""
    assert RANKED_RULES[rule]([list(b) for b in SHORT], seed=seed) in {"A", "B", "C"}


def test_in_a_duel_an_unranked_candidate_is_below_every_ranked_one_and_two_unranked_do_not_duel():
    """The one pairwise count every pairwise rule reads, `_pairwise_wins`. Ballot 1 ranks A then B and leaves C out;
    ballot 2 ranks only C."""
    pw = _pairwise_wins([["A", "B"], ["C"]])
    assert pw == {
        "A": {"A": 0, "B": 1, "C": 1},  # A over B (ballot 1) and over the unranked C (ballot 1)
        "B": {"A": 0, "B": 0, "C": 1},  # B over the unranked C; nothing against A from ballot 2
        "C": {"A": 1, "B": 1, "C": 0},  # C over the unranked A and B (ballot 2)
    }
    # A and B in ballot 2 are both unranked: that ballot casts no vote in their duel.
    assert pw["A"]["B"] + pw["B"]["A"] == 1


def test_a_duel_is_won_by_more_ballots_not_by_most_of_all_ballots():
    """Three say A, two B, one C: A is preferred to B and to C, with only three ballots of six.
    Copeland used to ask for more than half of all ballots and elected C here (seed 0)."""
    ballots = [["A"], ["A"], ["A"], ["B"], ["B"], ["C"]]
    for seed in range(12):
        assert RANKED_RULES["copeland"](ballots, seed=seed) == "A"


def test_minimax_weighs_a_defeat_by_its_margin():
    """A's worst defeat has margin 0 (nobody is preferred to A by more ballots than prefer A), B's
    margin 1. By votes against alone B would win: 2 against it, 3 against A."""
    ballots = [["A"], ["D"], ["A", "C", "B"], ["B", "A"], ["D"], ["C", "B", "D"]]
    for seed in range(12):
        assert RANKED_RULES["minimax"]([list(b) for b in ballots], seed=seed) == "A"


def test_a_name_listed_twice_on_a_ballot_counts_at_its_first_place():
    assert _pairwise_wins([["A", "B", "A"]]) == {"A": {"A": 0, "B": 1}, "B": {"A": 0, "B": 0}}


def test_borda_points_count_the_field_not_the_ballots_own_length():
    """A ranked candidate gets the places below it on the whole field, a left-out one nothing: on
    A, B, C a bullet vote [A] is worth 2 to A, so A: 4, B: 2, C: 0. By the ballot's length it was 0."""
    ballots = [["A"], ["A"], ["B", "C"]]
    for seed in range(12):
        for rule in ("borda", "nanson", "baldwin", "black", "split_cycle", "plurality"):
            assert RANKED_RULES[rule]([list(b) for b in ballots], seed=seed) == "A", rule
    assert RANKED_RULES["dowdall"]([["A"], ["B", "C"], ["A"]]) == "A"  # 1/(k+1): A is first twice


@pytest.mark.parametrize(
    "rule, groups, among_ranked, among_five",
    [
        ("borda", [("BA", 2), ("CA", 1)], "B", "A"),
        ("nanson", [("B", 5), ("ACB", 3), ("CB", 3)], "B", "C"),
        ("black", [("CB", 1), ("AC", 2), ("BAC", 1)], "A", "C"),
        ("split_cycle", [("BCA", 2), ("AC", 1), ("ABC", 1)], "B", "A"),
    ],
)
def test_candidates_nobody_ranks_count_once_the_caller_names_them(rule, groups, among_ranked, among_five):
    """D and E are on offer and nobody ranks them: each ranked place is worth two more points, and a
    bullet vote gains on a full one. (Baldwin eliminates them first, so it cannot tell.)"""
    ballots = [list(ranking) for ranking, count in groups for _ in range(count)]
    assert RANKED_RULES[rule](ballots) == among_ranked
    assert RANKED_RULES[rule](ballots, candidates=list("ABCDE")) == among_five


@pytest.mark.parametrize("rule", ["borda", "nanson", "baldwin", "black", "split_cycle"])
def test_a_name_outside_the_field_wins_nothing_and_takes_no_place(rule):
    """X is not on offer: it is struck off before anything is counted, duels included."""
    assert RANKED_RULES[rule]([["X", "A"], ["X", "A"], ["B"]], candidates=["A", "B"]) == "A"
    assert RANKED_RULES[rule]([["X"], ["A"]], candidates=["A", "B"]) == "A"


def test_a_name_listed_twice_takes_one_place():
    assert _borda_points([["A", "A", "B"]], "ABC") == {"A": 2, "B": 1, "C": 0}


@pytest.mark.parametrize("rule", ["borda", "nanson", "baldwin", "black", "split_cycle"])
def test_ballots_that_rank_nobody_elect_nobody_whatever_the_field(rule):
    assert RANKED_RULES[rule]([[], []], candidates=["A", "B"]) is None


def test_a_full_ballot_vetoes_the_candidate_it_ranks_last():
    """C is ranked last twice, B once and A never."""
    ballots = [["A", "B", "C"], ["B", "A", "C"], ["A", "C", "B"]]
    assert RANKED_RULES["anti_plurality"](ballots) == "A"


def test_a_short_ballot_is_read_from_the_bottom_in_the_voters_own_lot_order():
    """D4. The lot orders A, B, C, D as ACBD for voter 0 and BADC for voter 1 (tie_lot, pinned on both
    engines): what a ballot leaves out follows what it ranks, in that order. An empty ballot stays
    empty. A voter is their `voter_id` when the ballot has one, else their place in the list."""
    ballots = [["C"], ["D", "A"], []]
    assert _read_from_the_bottom(ballots, ballots, list("ABCD")) == [list("CABD"), list("DABC"), []]
    as_dicts = [{"voter_id": 1, "ranking": ["C"]}]
    assert _read_from_the_bottom(as_dicts, [["C"]], list("ABCD")) == [list("CBAD")]


@pytest.mark.parametrize("rule", ["anti_plurality", "coombs"])
def test_a_bullet_vote_never_puts_its_own_choice_last(rule):
    """With B on offer, each [A] voter's last place is B, the one they leave out."""
    assert RANKED_RULES[rule]([["A"]] * 5, candidates=["A", "B"]) == "A"


def test_coombs_eliminates_on_the_last_places_of_the_unranked():
    """Read from the bottom, C is last twice and leaves first; then B holds two of the three first
    places. Vetoing each ballot's last ranked name instead eliminated B, and A won."""
    ballots = [["C", "B"], ["A", "B"], ["B", "A"]]
    assert RANKED_RULES["coombs"](ballots) == "B"


@pytest.mark.parametrize("rule", ["anti_plurality", "coombs"])
def test_an_empty_ballot_vetoes_no_one(rule):
    """It names nobody, so it has no last place either: five of them change nothing."""
    ballots = [["C", "B"], ["A", "B"], ["B", "A"]]
    with_empty = ballots + [[] for _ in range(5)]
    assert RANKED_RULES[rule](with_empty) == RANKED_RULES[rule](ballots)


def test_a_rule_not_told_the_field_reads_it_off_the_ballots():
    """Nobody ranks A and no caller names it, so the rule never considers it. A caller with a field
    names it (`candidates=`), as in the test below."""
    ballots = [["D", "B"], ["C", "D"], ["B", "C"]]
    for rule in ("anti_plurality", "coombs"):
        assert {RANKED_RULES[rule]([list(b) for b in ballots], seed=s) for s in range(12)} <= {
            "B", "C", "D",
        }


def test_coombs_can_elect_a_candidate_on_offer_that_no_ballot_ranks():
    """Nobody ranks A, and under every seed the voters' lots leave it standing last."""
    ballots = [["C"], ["B"], ["D"], ["C", "D"], ["B"]]
    for seed in range(12):
        assert RANKED_RULES["coombs"](ballots, seed=seed, candidates=list("ABCD")) == "A"


def test_anti_plurality_can_elect_a_candidate_on_offer_that_no_ballot_ranks():
    ballots = [["D"], ["C"], ["D", "C"], ["C"], ["D", "C"], ["C", "D"], ["C"], ["D"]]
    assert RANKED_RULES["anti_plurality"](ballots, candidates=list("ABCD")) == "A"


def test_project_ballot_rank_truncated_gives_the_ranked_places_their_share_and_the_rest_zero():
    """First place 1.0, second 0.5 (at 2 places), every other candidate 0."""
    utilities = {0: {"A": 0.9, "B": 0.2, "C": 0.6, "D": 0.1}}
    assert project_ballot(utilities, ["A", "B", "C", "D"], "rank_truncated", truncate_at=2) == {
        0: {"A": 1.0, "B": 0.0, "C": 0.5, "D": 0.0}
    }


@pytest.mark.parametrize(
    "rule, groups, condorcet, winner",
    [
        (get_nanson_winner, [("CBEAD", 4), ("EB", 3), ("AD", 3)], "C", "B"),
        (get_baldwin_winner, [("CADB", 4), ("CA", 1), ("B", 8), ("DC", 6)], "D", "C"),
    ],
)
def test_elimination_by_borda_can_miss_the_condorcet_winner_of_short_ballots(rule, groups, condorcet, winner):
    """On full ballots neither can: a Borda score is the sum of the duel margins. A candidate a
    short ballot leaves out gets no points there, while the duels still count it below the ranked."""
    ballots = [list(ranking) for ranking, count in groups for _ in range(count)]
    assert get_condorcet_winner(ballots) == condorcet
    assert rule(ballots) == winner


@pytest.mark.parametrize("rule", ["copeland", "minimax", "schulze"])
def test_ballots_that_rank_nobody_have_no_duel_winner(rule):
    """Ballots cast, none ranking anyone: there is no candidate to compare."""
    assert RANKED_RULES[rule]([[], []]) is None
