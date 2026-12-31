from collections import defaultdict, Counter
# Dowdall sums 1/(rank+1). In binary floating point that sum is not
# associative, so two candidates who tie exactly can differ by ~1e-16
# depending on the order the ballots were added — an anonymity violation
# that no tie-break can fix, because the values are no longer equal.
# Fraction makes the sum exact, so genuine ties stay ties.
from fractions import Fraction
from itertools import combinations
from typing import Any, Optional, Sequence

from .tie_lot import best, draw, edge_key, finalists, ranking as lot_order


def _is_dict_format(votes: list[Any]) -> bool:
    """Return True when votes are dicts with a 'ranking' key, False for plain lists."""
    return bool(votes) and isinstance(votes[0], dict)


def _get_ranking(vote: Any, is_dict: bool) -> Any:
    """Extract the ranking list from a vote regardless of format."""
    return vote["ranking"] if is_dict else vote


def _borda_points(ballots: list[Any], field: "Sequence[Any] | set[Any]") -> dict[Any, int]:
    """Borda points over `field`: a ranked candidate gets one point per place below it on the
    whole field (len(field) - 1 for the first), one a ballot leaves out gets none -- not the
    points of the ballot's own length (docs/spec/truncated-ballots.md). A name outside the
    field takes no place, which is how Nanson and Baldwin count their survivors."""
    scores = {c: 0 for c in field}
    for ranking in ballots:
        for place, candidate in enumerate(c for c in dict.fromkeys(ranking) if c in scores):
            scores[candidate] += len(scores) - 1 - place
    return scores


def _on_field(votes: list[Any], candidates: Optional[Sequence[str]]) -> list[Any]:
    """The rankings, with the names outside `candidates` struck off when the caller names the field:
    such a name is not on offer, so it wins nothing and takes no place."""
    is_dict = _is_dict_format(votes)
    rankings = [_get_ranking(v, is_dict) for v in votes]
    if candidates is None:
        return rankings
    return [[c for c in ranking if c in candidates] for ranking in rankings]


def _ballots_and_candidates(
    votes: list[Any], candidates: Optional[Sequence[str]] = None
) -> Optional[tuple[list[Any], list[Any]]]:
    """Convert *votes* into per-ballot rankings and the list of every
    candidate that appears anywhere, in first-seen order.

    `candidates`, when the caller names them, are the candidates on offer and
    replace that list.

    Returns None when there is nothing to work with (`votes` is empty, or no
    ballot ranks any candidate) — the two early-return cases every caller of
    this block already needed before doing its own elimination-round logic.

    Extracted from the identical block duplicated between
    `get_benham_winner` and `get_smith_irv_winner` (jscpd-flagged internal
    clone, CODE_AUDIT.md §4/§7). Pure extraction: same computation, same
    early-return semantics.
    """
    if not votes:
        return None
    ballots = _on_field(votes, candidates)
    all_cands: list[Any] = []
    seen: set[Any] = set()
    for ranking in ballots:
        for c in ranking:
            if c not in seen:
                seen.add(c)
                all_cands.append(c)
    if not all_cands:
        return None
    return ballots, list(candidates) if candidates is not None else all_cands


def _read_from_the_bottom(votes: list[Any], rankings: list[Any], field: list[Any]) -> list[list[Any]]:
    """Each ballot as its last place is read: the candidates of `field` it leaves out follow the ones
    it ranks, in the voter's own lot order (`tie_lot.ranking`), so the last place of a short ballot
    goes to one of the unranked (D4, docs/spec/truncated-ballots.md). A voter is their `voter_id`,
    else their place in the list. A ballot that ranks nobody stays empty: it vetoes no one."""
    is_dict = _is_dict_format(votes)
    out: list[list[Any]] = []
    for place, ranked in enumerate(rankings):
        if ranked:
            voter = votes[place].get("voter_id", place) if is_dict else place
            ranked = [*ranked, *lot_order([c for c in field if c not in ranked], lambda _: 0.0, voter)]
        out.append(ranked)
    return out


def get_condorcet_winner(votes: list[Any], blank_candidate_name: str = "") -> Optional[str]:
    """
    Determine the Condorcet winner from a set of rankings.
    :param votes: A list of rankings, where each ranking is either:
                  1. A dictionary with 'ranking' (list of candidate names) and
                  'voter_id', or
                  2. A list of candidate names (ranking)
    :return: The name of the Condorcet winner, or None if there is no
                  Condorcet winner.
    """
    if not votes:
        return None
    pw = _pairwise_wins(votes)
    for candidate in pw:
        if all(_beats(pw, candidate, other) for other in pw if other != candidate):
            return str(candidate)
    return None


def _first_choice_tally(votes: list[Any], is_dict: bool) -> "Counter[Any]":
    """Each candidate's count of first places (blank ballots count for no one)."""
    tally: "Counter[Any]" = Counter()
    for vote in votes:
        ranking = _get_ranking(vote, is_dict)
        if ranking:
            tally[ranking[0]] += 1
    return tally


def _runoff_finalists(first_choice_votes: "Counter[Any]", seed: object) -> list[Any]:
    """First place, then second place, each by lot among those tied for it (neither the
    ballot order nor the names decide). NOT most_common(2): Counter breaks count ties by
    insertion order, so the ballot order decided who reached the runoff."""
    return finalists(first_choice_votes, first_choice_votes.__getitem__, seed)


def get_two_round_winner(
    votes: list[Any], blank_candidate_name: str = "Blank", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the winner of a two-round system from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :param blank_candidate_name: In the runoff, a ballot that ranks this name above
                  both finalists counts for neither (a blank vote). When the Blank
                  is itself a finalist, it is counted like one. The finalist with more
                  votes wins, however many ballots counted as blank.
    :return: The name of the winner.
    """
    if not votes:
        return None
    is_dict = _is_dict_format(votes)

    first_choice_votes = _first_choice_tally(votes, is_dict)

    majority = len(votes) // 2
    for candidate, count in first_choice_votes.items():
        if count > majority:
            return str(candidate)

    if not first_choice_votes:  # every ballot blank: nobody to put in a runoff
        return None
    top_two_candidates = _runoff_finalists(first_choice_votes, seed)

    second_round_votes: "Counter[Any]" = Counter()
    for vote in votes:
        ranking = _get_ranking(vote, is_dict)
        for candidate in ranking:
            if candidate in top_two_candidates:
                second_round_votes[candidate] += 1
                break
            if candidate == blank_candidate_name:
                break

    if not second_round_votes:
        return None
    return str(best(second_round_votes, second_round_votes.__getitem__, seed))


def get_borda_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Determine the Borda count winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :param candidates: The candidates on offer; by default those the ballots name.
    :return: The name of the Borda winner
    """
    parsed = _ballots_and_candidates(votes, candidates)
    if parsed is None:
        return None
    scores = _borda_points(*parsed)
    return str(best(scores, scores.__getitem__, seed))


def get_dowdall_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the Dowdall (Nauru) winner: a positional rule using HARMONIC
    weights — rank k (0-indexed) scores 1/(k+1), so a strong first choice
    counts for much more than Borda's linear n-1, n-2, ... weights.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the Dowdall winner
    """
    if not votes:
        return None
    is_dict = _is_dict_format(votes)
    # defaultdict(Fraction), not defaultdict(float): the module docstring above
    # explains why Fraction is used at all, but seeding each new key with a
    # float 0.0 default defeats that -- `0.0 + Fraction(1, k)` immediately
    # coerces back to float (Fraction.__radd__ on a float operand returns a
    # float), silently reintroducing the exact bug this was meant to avoid.
    # Caught by an exhaustive small-profile parity check against the frontend
    # engine, which uses exact integer (LCM-scaled) arithmetic and doesn't
    # have this bug (Lot 4.3, PLAN_SOLIDITE_TECHNIQUE.md).
    scores: "defaultdict[Any, Fraction]" = defaultdict(Fraction)
    for vote in votes:
        ranking = _get_ranking(vote, is_dict)
        for position, candidate in enumerate(ranking):
            scores[candidate] += Fraction(1, position + 1)
    if not scores:
        return None
    return str(best(scores, lambda c: float(scores[c]), seed))


def get_black_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Determine the winner under Black's method (Duncan Black, 1958): elect the
    Condorcet winner if one exists, otherwise fall back to the Borda winner.

    :param votes: A list of rankings (see get_condorcet_winner for format)
    :param candidates: The field the Borda fallback counts points over (see get_borda_winner)
    :return: The name of the Black winner
    """
    rankings = _on_field(votes, candidates)
    condorcet = get_condorcet_winner(rankings, blank_candidate_name)
    if condorcet is not None:
        return condorcet
    return get_borda_winner(rankings, blank_candidate_name, seed=seed, candidates=candidates)


def get_benham_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Benham's method (Condorcet-IRV): at the start of each round, elect the
    Condorcet winner among the REMAINING candidates if one exists; otherwise
    eliminate every candidate tied for fewest first-preferences (as IRV does)
    and repeat. Condorcet-consistent while keeping IRV's clone-resistance.
    If the elimination ends with candidates it cannot separate, the seeded lot (`tie_lot.draw`)
    picks among them, never the listing order or the names.

    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the Benham winner
    """
    parsed = _ballots_and_candidates(votes)
    if parsed is None:
        return None
    ballots, all_cands = parsed

    active = set(all_cands)
    while len(active) > 1:
        filtered = [[c for c in r if c in active] for r in ballots]
        # Condorcet check restricted to the active candidates: every ballot
        # here only ranks active candidates, so get_condorcet_winner already
        # computes the sub-election's Condorcet winner unmodified.
        condorcet = get_condorcet_winner(filtered)
        if condorcet is not None:
            return condorcet

        first_choice: "Counter[Any]" = Counter(r[0] for r in filtered if r)
        counts = {c: first_choice.get(c, 0) for c in active}
        min_count = min(counts.values())
        doomed = {c for c in active if counts[c] == min_count}
        if len(doomed) >= len(active):
            break
        active -= doomed

    return str(draw(active, seed)) if active else None


def get_plurality_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the plurality winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the plurality winner
    """
    if not votes:
        return None
    is_dict = _is_dict_format(votes)
    first_choice_votes: "Counter[Any]" = Counter()
    for vote in votes:
        ranking = _get_ranking(vote, is_dict)
        if ranking:
            first_choice_votes[ranking[0]] += 1
    if not first_choice_votes:
        return None
    return str(best(first_choice_votes, first_choice_votes.__getitem__, seed))


def get_anti_plurality_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Determine the anti-plurality (veto) winner from a set of rankings: each
    ballot vetoes one candidate, its last place, and the candidate vetoed the
    FEWEST times wins. A short ballot's last place is one of the candidates it
    leaves out (see `_read_from_the_bottom`).
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :param candidates: The candidates on offer; by default those the ballots name.
    :return: The name of the anti-plurality winner
    """
    parsed = _ballots_and_candidates(votes, candidates)
    if parsed is None:
        return None
    rankings, field = parsed
    vetoes = Counter(full[-1] for full in _read_from_the_bottom(votes, rankings, field) if full)
    # A candidate never ranked last has 0 vetoes — Counter gives it that.
    return str(best(field, lambda c: -vetoes[c], seed))


def get_approval_winner(
    votes: list[Any],
    approval_threshold: int = 2,
    utility_scores: Optional[dict[Any, Any]] = None,
    blank_candidate_name: str = "",
    *,
    seed: object = 0,
) -> Optional[str]:
    """
    Determine the approval voting winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :param approval_threshold: Number of top candidates to approve when
        utility_scores is not provided (default: 2)
    :param utility_scores: Optional dict {voter_id: {candidate_name: float}}.
        When provided, each voter approves every candidate whose utility
        exceeds their personal mean utility (sincere threshold model).
        The votes list must then be in dict format with a 'voter_id' key.
    :return: The name of the approval voting winner
    """
    if not votes:
        return None

    approval_votes: "Counter[Any]" = Counter()

    if utility_scores is not None:
        # Sincere approval: approve candidates above the voter's mean utility.
        for vote in votes:
            voter_id = vote["voter_id"] if isinstance(vote, dict) else None
            if voter_id is None or voter_id not in utility_scores:
                continue
            u = utility_scores[voter_id]
            if not u:
                continue
            threshold = sum(u.values()) / len(u)
            for candidate, score in u.items():
                if score > threshold:
                    approval_votes[candidate] += 1
    else:
        # Backward-compatible path: approve the top N from the ranking.
        is_dict = _is_dict_format(votes)
        for vote in votes:
            ranking = _get_ranking(vote, is_dict)
            for candidate in ranking[:approval_threshold]:
                approval_votes[candidate] += 1

    if not approval_votes:
        return None
    return str(best(approval_votes, approval_votes.__getitem__, seed))


def get_approval_winner_sincere(
    utility_scores: dict[Any, Any], *, seed: object = 0
) -> Optional[str]:
    """
    Convenience wrapper that runs approval voting in sincere mode.
    Expects utility_scores as {voter_id: {candidate_name: float}}.
    Builds the votes list internally so callers do not need to maintain
    a parallel rankings list.
    """
    votes = [{"voter_id": voter_id} for voter_id in utility_scores]
    return get_approval_winner(votes, utility_scores=utility_scores, seed=seed)


def get_irv_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the Instant Runoff Voting winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the IRV winner
    """
    if not votes:
        return None
    is_dict = _is_dict_format(votes)
    candidates = set()
    for vote in votes:
        candidates.update(_get_ranking(vote, is_dict))

    while len(candidates) > 1:
        # Seed every surviving candidate at 0 so a candidate with no first-prefs
        # this round is still eliminable (not silently protected).
        votes_count: "Counter[Any]" = Counter({c: 0 for c in candidates})
        for vote in votes:
            ranking = _get_ranking(vote, is_dict)
            for candidate in ranking:
                if candidate in candidates:
                    votes_count[candidate] += 1
                    break

        total_votes = sum(votes_count.values())
        majority = total_votes / 2
        for candidate, count in votes_count.items():
            if count > majority:
                return str(candidate)

        # Eliminate ALL candidates tied for the fewest first-prefs (neutral,
        # candidate-order-independent). If that is everyone, it's a dead tie.
        min_votes = min(votes_count.values())
        eliminated = [c for c, v in votes_count.items() if v == min_votes]
        if len(eliminated) >= len(candidates):
            return str(draw(candidates, seed))  # every survivor tied: the lot, not "no winner"
        for candidate in eliminated:
            candidates.remove(candidate)

    return candidates.pop() if candidates else None


def get_coombs_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Determine the Coombs' method winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :param candidates: The candidates on offer; by default those the ballots name. A short
        ballot's last place is one of those it leaves out (see `_read_from_the_bottom`).
    :return: The name of the Coombs' winner
    """
    parsed = _ballots_and_candidates(votes, candidates)
    if parsed is None:
        return None
    rankings, field = parsed
    read_up = _read_from_the_bottom(votes, rankings, field)
    standing = set(field)

    while len(standing) > 1:
        first_choices: "Counter[Any]" = Counter()
        last_choices: "Counter[Any]" = Counter()
        for ranking, full in zip(rankings, read_up):
            for candidate in ranking:
                if candidate in standing:
                    first_choices[candidate] += 1
                    break
            for candidate in reversed(full):
                if candidate in standing:
                    last_choices[candidate] += 1
                    break

        # Standard Coombs stops as soon as a candidate holds a first-pref majority.
        majority = sum(first_choices.values()) / 2
        for candidate, count in first_choices.items():
            if count > majority:
                return str(candidate)

        if not last_choices:
            break
        # Eliminate ALL candidates tied for the most last-place votes (neutral).
        max_last = max(last_choices.values())
        eliminated = [c for c, v in last_choices.items() if v == max_last]
        if len(eliminated) >= len(standing):
            return str(draw(standing, seed))  # every survivor tied: the lot, not "no winner"
        for candidate in eliminated:
            standing.remove(candidate)

    return str(standing.pop())


def get_positional_score_winner(
    votes: list[Any], *, seed: object = 0, **kwargs: Any
) -> Optional[str]:
    """
    Determine the winner using positional scoring derived from rankings.
    Each candidate receives a score proportional to their rank position
    (1 = best, 0 = worst), normalised across the number of candidates.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the winner
    """
    if not votes:
        return None
    is_dict = _is_dict_format(votes)
    scores: "defaultdict[Any, float]" = defaultdict(float)
    for vote in votes:
        ranking = _get_ranking(vote, is_dict)
        num_candidates = len(ranking)
        for position, candidate in enumerate(ranking):
            scores[candidate] += 1 - (position / (num_candidates - 1)) if num_candidates > 1 else 1
    if not scores:
        return None
    return str(best(scores, scores.__getitem__, seed))


def _kwik_sort(candidates: list[str], pw: dict[str, dict[str, int]]) -> list[str]:
    """
    KwikSort approximation of Kemeny-Young — O(n log n) expected time.
    Partitions candidates by majority pairwise preference around a pivot and
    returns a ranking BEST FIRST, so `ranking[0]` is the approximate KY winner.

    `left` holds the candidates that BEAT the pivot (they rank above it). That
    direction used to be inverted -- the pivot's victims were placed before it --
    so the function returned the ranking upside down and every caller above
    `_KY_EXACT_CAP` got the Kemeny LOSER: unanimous A>B>...>K ballots returned
    "K". (That reproduction needs 11 candidates now. It was written when the
    cap was 6 and said 7; at a cap of 10 a 7-candidate profile takes the exact
    path and returns "A", so the recipe silently stopped exercising this
    function.) A tie against the pivot ranks below it, matching the tie-breaks
    elsewhere in this module.

    The pivot is the middle element rather than a random one: the caller's seed
    must decide the whole result (this runs behind a `seed` request field), and
    a random pivot read from the global `random` module made the winner differ
    between identical calls.
    """
    if len(candidates) <= 1:
        return candidates.copy()
    pivot = candidates[len(candidates) // 2]
    left: list[str] = []
    right: list[str] = []
    for c in candidates:
        if c == pivot:
            continue
        (left if pw[c][pivot] > pw[pivot][c] else right).append(c)
    return _kwik_sort(left, pw) + [pivot] + _kwik_sort(right, pw)


# Above this many candidates Kemeny-Young falls back to the KwikSort
# approximation. The exact answer is found by DP over candidate subsets
# (O(2^m · m²)), not by enumerating the m! orderings, so the affordable cap is
# 10 rather than 6: measured on this engine, exact costs 0.14 ms at 6
# candidates, 0.76 ms at 8 and 4.2 ms at 10, where the old permutation
# enumeration cost 0.86 ms at 6, 75 ms at 8 and 822 ms at 9.
#
# 10 covers every input reachable over HTTP — every request schema caps
# candidates at 8, and the only thing that adds to that is a blank rule
# splicing in one extra name — so the approximation no longer decides any
# winner a client can ask for. It stays for polity, whose
# `max_candidates_hard_cap` is 20: at m=20 the DP would want 2^20 subproblems.
_KY_EXACT_CAP = 10


def _kemeny_leaders(candidates: list[str], w: list[list[int]], score: list[int]) -> list[str]:
    """The candidates that head an optimal ordering, given the subset DP's `score`: `c` does
    when ranking everyone else after it, best-possible, still reaches the full set's score."""
    n = len(candidates)
    full = (1 << n) - 1
    leaders = []
    for i, c in enumerate(candidates):
        rest = full ^ (1 << i)  # everyone else, ranked after `c`: the same gain as the DP's
        gain = sum(w[i][j] for j in range(n) if (rest >> j) & 1)
        if score[rest] + gain == score[full]:
            leaders.append(c)
    return leaders


def _kemeny_exact_winner(
    candidates: list[str], pw: dict[str, dict[str, int]], seed: object = 0
) -> str:
    """Exact Kemeny-Young winner by DP over candidate subsets.

    `f(S)` = the best achievable agreement score when ranking exactly the
    candidates in `S`, choosing which of them ranks FIRST: picking `c` scores
    every ballot that ranks `c` above each remaining candidate, then the
    subproblem `S \\ {c}` is independent. That is O(2^m · m²) against the m!
    of enumerating orderings. `test_exact_kemeny_agrees_with_brute_force_...`
    pins it against `max(permutations(...))` over complete, truncated,
    mirrored-so-every-ordering-ties and unanimous profiles at every width up
    to the cap. That test compares the WINNER, which is all this function
    returns; the score and the full ordering agreed too when the DP was
    developed, but nothing committed re-checks them.

    Equally good rankings: the winner is the head of the optimal ranking, and
    several candidates can head one. Every candidate that can is collected from
    the full set, and the seeded lot (`tie_lot.draw`, over their names) picks
    one: not the name-smallest, which is what `max(permutations(sorted(...)))`
    and a strict `>` used to give. The client mirror draws over the same names,
    whatever the listing order. Only the full set names the winner, so no
    per-subset leader is kept: `score` is all the DP needs.
    """
    n = len(candidates)
    # Duel counts as a dense matrix: the DP reads them 2^m · m² times.
    # Indexed, not `.get(b, 0)`: `_pairwise_wins` returns a row for every
    # candidate against every other, so a missing key means the caller built
    # `candidates` and `pw` from different profiles. A silent 0 there would
    # make that candidate draw every duel it is missing from and possibly win
    # -- the same silent-default shape as the phantom duel win deleted above.
    w = [[pw[a][b] for b in candidates] for a in candidates]
    score = [-1] * (1 << n)
    score[0] = 0
    for mask in range(1, 1 << n):
        best_score = -1
        for i in range(n):
            if not (mask >> i) & 1:
                continue
            rest = mask ^ (1 << i)          # always < mask, so already solved
            gain = sum(w[i][j] for j in range(n) if (rest >> j) & 1)
            best_score = max(best_score, score[rest] + gain)
        score[mask] = best_score
    return str(draw(_kemeny_leaders(candidates, w, score), seed))


def kemeny_used_approximation(votes: list[Any]) -> bool:
    """Whether get_kemeny_young_winner(votes) would take the KwikSort
    approximation path rather than the exact one, based on candidate count
    alone — pure function of the input, safe to call from any thread."""
    if not votes:
        return False
    is_dict: bool = _is_dict_format(votes)
    cand_set: set[str] = set()
    for vote in votes:
        cand_set.update(_get_ranking(vote, is_dict))
    return len(cand_set) > _KY_EXACT_CAP


def get_kemeny_young_winner(
    votes: list[Any], *, seed: object = 0, **kwargs: Any
) -> Optional[str]:
    """
    Determine the Kemeny-Young winner from a set of rankings.

    Exact (DP over candidate subsets) up to `_KY_EXACT_CAP` candidates, which
    covers every input reachable over HTTP. KwikSort approximation above it.
    On the exact path, several candidates can head an optimal ranking: the seeded lot draws
    among them (`seed`, over their names), never the name-smallest. The approximation above
    the cap still does not use `seed` (#926, LISTING_ORDER_TIES.md "Open").

    Callers that need to know which path was taken should call
    kemeny_used_approximation(votes) separately rather than inspecting this
    function's state — see its docstring for why.
    """
    if not votes:
        return None
    # `_pairwise_wins` is the module's shared duel counter, used by copeland,
    # ranked_pairs, river and split_cycle. Kemeny used to carry a private near
    # copy, `_build_pairwise`, which differed on one case and was wrong there:
    # for a pair the ballot ranks NEITHER of, both positions defaulted to
    # `len(ranking)`, the `<` was False and its `else` credited a full duel win
    # to whichever candidate came second in the candidate list. So a ballot
    # mentioning neither A nor B still voted in their duel, and the winner moved
    # with the candidate ordering even on the exact path. Measured on truncated
    # ballots with a unique Kemeny optimum, that elected a non-Kemeny winner in
    # 6.0% of profiles; the shared counter, which leaves an unranked pair
    # contributing nothing, elects the Kemeny winner in 100%.
    pw = _pairwise_wins(votes)
    # sorted(), not set order: set iteration varies with PYTHONHASHSEED, and
    # above the cap this list decides KwikSort's pivot (`candidates[len//2]`) --
    # one 7-candidate profile returned four different winners, C, A, D and G,
    # across orderings of the same ballots. ranked_pairs, river and split_cycle
    # read `sorted(pw.keys())` for the same reason; copeland (`list(pw.keys())`)
    # and raynaud (`set(pw.keys())`) do not, and are safe only because their
    # tie-breaks end on the candidate name -- swept under 5 hash seeds, no
    # winner moves. Don't read them as precedent for leaving order unsorted.
    candidates = sorted(pw)
    if not candidates:
        return None

    if len(candidates) > _KY_EXACT_CAP:
        ranking = _kwik_sort(candidates, pw)
        return ranking[0] if ranking else None

    return _kemeny_exact_winner(candidates, pw, seed)


def get_bucklin_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the Bucklin voting winner from a set of rankings.

    Bucklin is CUMULATIVE: at round k, tally every candidate that appears in a
    voter's top-k choices (counts carry over between rounds). The first round in
    which a candidate exceeds a majority decides it — the highest tally among
    those over the threshold wins.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the Bucklin winner
    """
    if not votes:
        return None
    is_dict = _is_dict_format(votes)
    rankings = [_get_ranking(vote, is_dict) for vote in votes]
    max_rank = max(len(ranking) for ranking in rankings)
    majority = len(votes) / 2
    votes_count: "Counter[Any]" = Counter()

    for rank in range(1, max_rank + 1):
        for ranking in rankings:
            if len(ranking) >= rank:
                votes_count[ranking[rank - 1]] += 1

        over_majority = [(c, v) for c, v in votes_count.items() if v > majority]
        if over_majority:
            return str(best([c for c, _ in over_majority], votes_count.__getitem__, seed))

    return str(best(votes_count, votes_count.__getitem__, seed)) if votes_count else None


def get_minimax_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the Minimax winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the Minimax winner
    """
    if not votes:
        return None
    pw = _pairwise_wins(votes)
    if not pw:
        return None
    # A defeat weighs its margin, as in the client. Votes against alone would not be
    # Condorcet-consistent on short ballots, where a duel does not count every voter.
    worst_margin = {
        candidate: max((pw[other][candidate] - pw[candidate][other]
                        for other in pw if other != candidate), default=0)
        for candidate in pw
    }
    return str(best(worst_margin, lambda c: -worst_margin[c], seed))


def get_schulze_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Determine the Schulze method winner from a set of rankings.
    :param votes: A list of rankings (see get_condorcet_winner for format)
    :return: The name of the Schulze winner
    """
    if not votes:
        return None
    # d[a][b] = # voters ranking a above b.
    d = _pairwise_wins(votes)
    candidates = list(d)
    if not candidates:
        return None

    # Strongest paths: keep only the winning direction, then widest-path
    # Floyd–Warshall with the intermediate node `i` as the OUTERMOST loop.
    p = {a: {b: 0 for b in candidates} for a in candidates}
    for c1, c2 in combinations(candidates, 2):
        if d[c1][c2] > d[c2][c1]:
            p[c1][c2] = d[c1][c2]
        elif d[c2][c1] > d[c1][c2]:
            p[c2][c1] = d[c2][c1]

    for i in candidates:
        for j in candidates:
            if j == i:
                continue
            for k in candidates:
                if k != i and k != j:
                    p[j][k] = max(p[j][k], min(p[j][i], p[i][k]))

    # The Schulze winner's strongest path to every other candidate is at least as
    # strong as the reverse (at least one such candidate always exists).
    # Scan in name order, not first-seen order: several candidates can satisfy the
    # condition at once, and taking the first one encountered made the winner
    # depend on which ballot happened to mention whom first.
    winners = [
        cand
        for cand in sorted(candidates)
        if all(p[cand][other] >= p[other][cand] for other in candidates if other != cand)
    ]
    if winners:
        return str(draw(winners, seed))
    # Unreachable on a finite candidate set: Schulze's beatpath matrix is always
    # transitive and strict, so a maximal (undominated) candidate always exists
    # and the loop above always returns first. Verified empirically against
    # 500k random ballot profiles + 300k synthetic pairwise matrices with zero
    # counterexamples (PLAN_SOLIDITE_TECHNIQUE.md Lot 14.4).
    return str(min(candidates))  # pragma: no cover


# ── New methods ────────────────────────────────────────────────────────────────

def _pairwise_wins(votes: list[Any]) -> dict[str, dict[str, int]]:
    """
    The one duel count every pairwise rule reads: pw[a][b] = number of ballots
    that put a above b. A candidate a ballot leaves out is below every candidate
    it ranks, and a ballot that ranks neither a nor b has no say between them
    (docs/spec/truncated-ballots.md). A name listed twice counts at its first place.
    """
    is_dict = _is_dict_format(votes)
    cand_set: set[str] = set()
    for v in votes:
        cand_set.update(_get_ranking(v, is_dict))

    pw: dict[str, dict[str, int]] = {c: {d: 0 for d in cand_set} for c in cand_set}
    for v in votes:
        ranking = _get_ranking(v, is_dict)
        pos: dict[str, int] = {}
        for i, c in enumerate(ranking):
            pos.setdefault(c, i)
        for a, b in combinations(cand_set, 2):
            pa = pos.get(a, len(ranking))
            pb = pos.get(b, len(ranking))
            if pa < pb:
                pw[a][b] += 1
            elif pb < pa:
                pw[b][a] += 1
    return pw


def _beats(pw: dict[str, dict[str, int]], a: str, b: str) -> bool:
    """a defeats b when more ballots put a above b than b above a, however many
    ballots say nothing about the two."""
    return pw[a][b] > pw[b][a]


def get_copeland_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Copeland's method: score = pairwise wins − pairwise losses.
    Ties in Copeland score are broken by total wins (descending),
    then by the seeded lot (`tie_lot.best`), never by name.
    """
    if not votes:
        return None

    pw = _pairwise_wins(votes)
    candidates = list(pw.keys())
    if not candidates:
        return None

    copeland: dict[str, int] = {}
    total_wins: dict[str, int] = {}
    for c in candidates:
        w = sum(1 for d in candidates if d != c and _beats(pw, c, d))
        l = sum(1 for d in candidates if d != c and _beats(pw, d, c))
        copeland[c]    = w - l
        total_wins[c]  = w

    # Copeland score first, then total wins (both integers: this key is exact), then the lot.
    width = len(candidates) + 1
    return str(best(candidates, lambda c: copeland[c] * width + total_wins[c], seed))


def get_raynaud_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Raynaud's method: each round, compute every active candidate's WORST
    pairwise loss (the biggest margin by which any single opponent beats
    them; undefeated candidates have none), then eliminate every candidate
    whose worst loss ties for the biggest across the whole active set --
    not just the loser of the single largest-margin pair. Repeat until one
    remains. Condorcet-consistent.

    Eliminating only one candidate per round (the loser of whichever pair
    happens to have the single largest margin, breaking ties by scan order)
    was this function's original bug: it can diverge from "eliminate
    everyone whose worst loss is tied for biggest" whenever two DIFFERENT
    candidates are each someone else's worst-loss victim by the same
    margin, via different opponents -- those two are eliminated at
    different alphabetically-tie-broken rounds instead of simultaneously,
    which can change the eventual winner. Caught cross-checking against the
    independent `pref_voting` library (Lot 4.2, PLAN_SOLIDITE_TECHNIQUE.md);
    this codebase's own get_irv_winner/get_nanson_winner/get_smith_irv_winner
    already eliminate all round-ties simultaneously, so this brings Raynaud
    in line with the rest of the elimination-based methods here.
    """
    if not votes:
        return None
    pw = _pairwise_wins(votes)
    active = set(pw.keys())
    if not active:
        return None
    while len(active) > 1:
        worst_loss: dict[str, int] = {}
        for c in active:
            losses = [
                pw[o][c] - pw[c][o]
                for o in active
                if o != c and pw[o][c] > pw[c][o]
            ]
            worst_loss[c] = max(losses) if losses else -1
        max_worst_loss = max(worst_loss.values())
        if max_worst_loss < 0:
            break
        doomed = {c for c in active if worst_loss[c] == max_worst_loss}
        if len(doomed) >= len(active):
            break
        active -= doomed
    return str(draw(active, seed)) if active else None


def get_nanson_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Nanson's method: iteratively eliminate all candidates whose Borda score
    is strictly below the mean Borda score of the remaining candidates.
    On complete ballots, guaranteed to elect the Condorcet winner when one exists (Nanson, 1882).
    Tie-break (if multiple remain with no eliminations possible): the highest final Borda
    score, then the seeded lot.
    """
    # `votes` empty, or every ballot ranking zero candidates (e.g. [[]]), are
    # both handled by this guard, same as get_benham_winner/get_smith_irv_winner
    # just above — `min(all_cands)` a few lines down assumes a non-empty
    # fallback list. Originally its own inline scan here (found fuzzing this
    # function with atheris, Lot 9, PLAN_SOLIDITE_TECHNIQUE.md); folded into
    # the shared `_ballots_and_candidates` helper (CODE_AUDIT.md §4/§7) —
    # same guard, but O(n) seen-set instead of an O(n²) `in all_cands` scan.
    parsed = _ballots_and_candidates(votes, candidates)
    if parsed is None:
        return None
    all_cands: list[str]
    ballots, all_cands = parsed

    active = set(all_cands)

    while len(active) > 1:
        scores = _borda_points(ballots, active)

        mean_score = sum(scores.values()) / len(active)
        to_eliminate = {c for c in active if scores[c] < mean_score}

        if not to_eliminate or to_eliminate == active:
            # No progress possible — break and return best remaining
            break

        active -= to_eliminate

    if not active:
        return min(all_cands)  # fallback
    if len(active) == 1:
        return next(iter(active))

    # Multiple survivors: return the one with highest final Borda score, then the lot
    return str(best(active, _borda_points(ballots, active).__getitem__, seed))


def get_baldwin_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Baldwin's method: iteratively eliminate EVERY candidate tied for the
    lowest Borda score among the remaining candidates (not just one).
    Like Nanson, on complete ballots guaranteed to elect the Condorcet winner when one exists.

    Eliminating only the alphabetically-first candidate among those tied
    for lowest (this function's original behaviour) was a bug, not a
    tie-break: two DIFFERENT candidates tied for lowest should leave
    together, since removing just one changes the Borda scores everyone
    else gets recomputed with in the next round, which can change the
    eventual winner. Caught cross-checking against the independent
    `pref_voting` library (Lot 4.2, PLAN_SOLIDITE_TECHNIQUE.md); this
    codebase's own get_irv_winner/get_nanson_winner/get_smith_irv_winner
    already eliminate all round-ties simultaneously, so this brings Baldwin
    in line with the rest of the elimination-based methods here.
    """
    # Same "votes non-empty but every ballot ranks nobody" guard as
    # get_nanson_winner just above, and for the same reason: `min(all_cands)`
    # a few lines down assumes a non-empty fallback list. Found fuzzing this
    # function with atheris (Lot 9, PLAN_SOLIDITE_TECHNIQUE.md). Now shared
    # via `_ballots_and_candidates` (CODE_AUDIT.md §4/§7) — same guard as
    # get_nanson_winner just above, O(n) seen-set instead of an O(n²) scan.
    parsed = _ballots_and_candidates(votes, candidates)
    if parsed is None:
        return None
    all_cands: list[str]
    ballots, all_cands = parsed

    active = set(all_cands)

    while len(active) > 1:
        scores = _borda_points(ballots, active)

        min_score = min(scores.values())
        doomed = {c for c in active if scores[c] == min_score}
        # All tied → no elimination possible
        if len(doomed) >= len(active):
            break
        active -= doomed

    if not active:
        return min(all_cands)
    return str(draw(active, seed))  # the lot among the survivors, not the first by name


def get_ranked_pairs_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Tideman's Ranked Pairs (1987).

    Lock the strongest pairwise majorities first, skipping any that would create
    a cycle; the source of the resulting acyclic tournament is the winner.
    Elects the Condorcet winner whenever one exists, and is clone-independent.

    Tie-break for equal margins: stronger winner support first, then the seeded lot
    (`tie_lot.edge_key`) on (winner, loser), so the lock order — and therefore the
    winner — is deterministic and never follows the names. A pairwise tie
    contributes no locked edge.
    """
    if not votes:
        return None

    pw = _pairwise_wins(votes)
    candidates = sorted(pw.keys())
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]

    # Majorities: (margin, winner_support, winner, loser), strongest first.
    majorities: list[tuple[int, int, str, str]] = []
    for a, b in combinations(candidates, 2):
        ab, ba = pw[a][b], pw[b][a]
        if ab > ba:
            majorities.append((ab - ba, ab, a, b))
        elif ba > ab:
            majorities.append((ba - ab, ba, b, a))
    # Equal margin and support: the seeded lot orders them. (Two colliding 32-bit keys keep
    # their insertion order, which is the names'; the client's is the indices'.)
    majorities.sort(key=lambda m: (-m[0], -m[1], edge_key(seed, m[2], m[3])))

    locked: dict[str, set[str]] = {c: set() for c in candidates}

    def _reaches(src: str, dst: str) -> bool:
        """DFS: is dst already reachable from src in the locked graph?"""
        stack = [src]
        seen: set[str] = set()
        while stack:
            node = stack.pop()
            if node == dst:
                return True
            if node in seen:
                continue
            seen.add(node)
            stack.extend(locked[node])
        return False

    for _margin, _support, winner, loser in majorities:
        # winner → loser would form a cycle iff loser can already reach winner.
        if not _reaches(loser, winner):
            locked[winner].add(loser)

    # The winner is the source: no locked edge points into it.
    incoming: dict[str, int] = {c: 0 for c in candidates}
    for losers in locked.values():
        for loser in losers:
            incoming[loser] += 1
    sources = sorted(c for c in candidates if incoming[c] == 0)
    return str(draw(sources, seed)) if sources else None


def get_river_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    River (Heitzig): like Ranked Pairs, lock the strongest pairwise majorities
    first, skipping any that would create a cycle -- but each candidate
    accepts at most ONE incoming lock, so the result is a tree (a "river")
    rather than a general acyclic tournament. The tree's root (no incoming
    lock) wins. Elects the Condorcet winner whenever one exists.

    Tie-break for equal margins: stronger winner support first, then the seeded
    lot on (winner, loser) -- same convention as Ranked Pairs. If
    several disjoint roots remain (ties left some pairs unlocked), the seeded lot
    draws among them.
    """
    if not votes:
        return None

    pw = _pairwise_wins(votes)
    candidates = sorted(pw.keys())
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]

    majorities: list[tuple[int, int, str, str]] = []
    for a, b in combinations(candidates, 2):
        ab, ba = pw[a][b], pw[b][a]
        if ab > ba:
            majorities.append((ab - ba, ab, a, b))
        elif ba > ab:
            majorities.append((ba - ab, ba, b, a))
    # Equal margin and support: the seeded lot orders them. (Two colliding 32-bit keys keep
    # their insertion order, which is the names'; the client's is the indices'.)
    majorities.sort(key=lambda m: (-m[0], -m[1], edge_key(seed, m[2], m[3])))

    locked: dict[str, set[str]] = {c: set() for c in candidates}
    has_parent: dict[str, bool] = {c: False for c in candidates}

    def _reaches(src: str, dst: str) -> bool:
        stack = [src]
        seen: set[str] = set()
        while stack:
            node = stack.pop()
            if node == dst:
                return True
            if node in seen:
                continue
            seen.add(node)
            stack.extend(locked[node])
        return False

    for _margin, _support, winner, loser in majorities:
        if has_parent[loser]:
            continue  # one incoming lock per candidate -- a tree, not a DAG
        if _reaches(loser, winner):
            continue  # would close a cycle
        locked[winner].add(loser)
        has_parent[loser] = True

    roots = sorted(c for c in candidates if not has_parent[c])
    return str(draw(roots, seed)) if roots else get_condorcet_winner(votes, blank_candidate_name)


def _smith_set(pw: dict[str, dict[str, int]], members: list[str]) -> list[str]:
    """
    The Smith set (GETCHA) restricted to `members`: the smallest non-empty
    set S such that every member of S strictly beats every member outside
    S, from an already-computed pairwise matrix `pw`. `members` must be
    pre-sorted (alphabetical) so a Copeland-score tie breaks deterministically.

    Requiring a strict beat (not beat-or-tie) matters: a candidate that only
    TIES everyone outside a smaller set (rather than beating them) does not
    make that smaller set dominant on its own -- checking merely "no outsider
    beats this set" (the previous, buggy version of this function) passes
    vacuously on ties and can return a Smith set that's too small. Cross-
    checked against the independent `pref_voting` library's `smith_set`
    (Lot 4.2, PLAN_SOLIDITE_TECHNIQUE.md), which caught this.
    """
    if len(members) <= 1:
        return members.copy()
    copeland: dict[str, int] = {}
    for i in members:
        score = 0
        for j in members:
            if i == j:
                continue
            if pw[i][j] > pw[j][i]:
                score += 1
            elif pw[i][j] < pw[j][i]:
                score -= 1
        copeland[i] = score
    order = sorted(members, key=lambda c: -copeland[c])
    for k in range(1, len(order) + 1):
        top = set(order[:k])
        outside = [m for m in members if m not in top]
        if all(pw[i][j] > pw[j][i] for i in top for j in outside):
            return sorted(top)
    # Unreachable: at k == len(order), `outside` is empty, so `all(...)` over
    # an empty generator is vacuously True and the loop always returns above
    # on its last iteration (PLAN_SOLIDITE_TECHNIQUE.md Lot 14.4).
    return members.copy()  # pragma: no cover


def get_smith_irv_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0
) -> Optional[str]:
    """
    Smith-IRV (Tideman's Alternative): restrict to the Smith set ONCE, then
    run ordinary IRV (eliminate the candidate(s) tied for fewest first-
    preferences among the survivors, and repeat) within that fixed set.
    Condorcet-consistent and clone-independent.

    The Smith set must be computed once from the full field, not
    recomputed after each elimination round -- recomputing it against a
    shrinking candidate set is a different (non-standard) procedure and
    was this function's original bug, caught cross-checking against the
    independent `pref_voting` library (Lot 4.2, PLAN_SOLIDITE_TECHNIQUE.md).
    """
    parsed = _ballots_and_candidates(votes)
    if parsed is None:
        return None
    ballots, all_cands = parsed

    pw = _pairwise_wins(votes)
    smith = _smith_set(pw, sorted(all_cands))
    if len(smith) == 1:
        return smith[0]

    active = set(smith)
    while len(active) > 1:
        filtered = [[c for c in r if c in active] for r in ballots]
        first_choice: "Counter[Any]" = Counter(r[0] for r in filtered if r)
        counts = {c: first_choice.get(c, 0) for c in active}
        min_count = min(counts.values())
        doomed = {c for c in active if counts[c] == min_count}
        if len(doomed) >= len(active):
            break
        active -= doomed

    return str(draw(active, seed)) if active else None


def get_split_cycle_winner(
    votes: list[Any], blank_candidate_name: str = "", *, seed: object = 0,
    candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """
    Split Cycle (Holliday & Pacuit, 2021): a majority defeat is discarded
    when it is the weakest link of a majority cycle -- a candidate wins iff
    no surviving (non-discarded) defeat lands on it. Borda breaks a multi-
    winner Split-Cycle set. Falls back to the Borda winner outright if the
    set is somehow empty -- Split Cycle's own theorem guarantees a non-empty
    winner set, so this is a defensive fallback that should never trigger.
    `candidates` is the field the Borda tie-break counts points over (see get_borda_winner).
    """
    if not votes:
        return None
    votes = _on_field(votes, candidates)
    pw = _pairwise_wins(votes)
    names = sorted(pw.keys())
    if not names:
        return None
    if len(names) == 1:  # pragma: no mutate — equivalent mutant: with one
        # candidate every loop below is a no-op (i == j always), so the
        # general algorithm already returns this same candidate unaided.
        # Verified empirically: mutating this to `== 2` still passes the
        # full existing test suite, including the single-candidate case.
        return names[0]

    def margin(i: str, j: str) -> int:
        return pw[i][j] - pw[j][i]

    # Strongest ("widest") path using only positive-margin edges.
    s: dict[str, dict[str, int]] = {i: {j: 0 for j in names} for i in names}
    for i in names:
        for j in names:
            if i != j and margin(i, j) > 0:
                s[i][j] = margin(i, j)
    for k in names:
        for i in names:
            if i == k:
                continue
            for j in names:
                if j in (i, k):
                    continue
                s[i][j] = max(s[i][j], min(s[i][k], s[k][j]))

    # x loses iff some a>x defeat is STRONGER than the best path back from x
    # to a -- i.e. that defeat is not the weakest link of an a-b-...-x-a cycle.
    winners = [
        x
        for x in names
        if not any(a != x and margin(a, x) > 0 and margin(a, x) > s[x][a] for a in names)
    ]
    if len(winners) == 1:
        return winners[0]
    # `winners` is never empty: a Split Cycle winner always exists (Holliday & Pacuit, 2023).

    borda_scores = _borda_points(votes, candidates if candidates is not None else names)
    return str(best(winners, borda_scores.__getitem__, seed))


def random_ballot_probabilities(votes: list[Any]) -> dict[str, float]:
    """
    Win probabilities under the random-ballot rule (Gibbard, 1977).

    A single ballot is drawn uniformly at random and its top choice elected, so
    P(candidate wins) equals that candidate's first-preference share. Returns a
    {candidate: probability} map that sums to 1 over the ballots cast.
    """
    if not votes:
        return {}
    is_dict = _is_dict_format(votes)
    first_choice: "Counter[str]" = Counter()
    cast = 0
    for vote in votes:
        ranking = _get_ranking(vote, is_dict)
        if ranking:
            first_choice[ranking[0]] += 1
            cast += 1
    if cast == 0:
        return {}
    return {c: n / cast for c, n in first_choice.items()}
