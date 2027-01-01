"""
api.domain.polity.ballot_and_aggregation — deterministic enclave #1 (Lot 5,
design doc §1 and §3.2).

Adapter, not reimplementation: this module only dispatches already-built
ballots to the existing, golden-fixture-tested engine/utils algorithms and
translates their result into a winner (presidential) or a seat allocation
(legislative, party-list). It has no idea how a ballot got built — that is
simple_rules.py's job (Lot 6) today, and llm_behavior_engine.py's from v2.

v4 Lot 5 adds the binary confidence vote (§7bis.4a) here, per the design
doc's own explicit placement instruction ("le vote de confiance reste dans
ballot_and_aggregation.py -- format binaire, aucune nouvelle méthode
d'agrégation"): still an adapter, it receives already-built ballots
(simple_rules.build_confidence_ballot) and resolves them, it does not
build them.
"""
from __future__ import annotations

import random
from typing import Any, Callable, Optional, Protocol, Sequence

from api.domain.polity.codebook import BallotFormat
from api.engine.utils.simulation_multiwinner_utils import (
    get_dhondt_winners,
    get_largest_remainder_winners,
    get_sainte_lague_winners,
)
from api.engine.utils.simulation_ranked_utils import (
    get_approval_winner,
    get_baldwin_winner,
    get_borda_winner,
    get_bucklin_winner,
    get_coombs_winner,
    get_copeland_winner,
    get_irv_winner,
    get_kemeny_young_winner,
    get_minimax_winner,
    get_nanson_winner,
    get_plurality_winner,
    get_schulze_winner,
    get_two_round_winner,
    _first_choice_tally,
    _runoff_finalists,
)
from api.engine.utils.simulation_score_utils import (
    get_majority_judgment_winner,
    get_median_voting_winner,
    get_simple_score_winner,
    get_star_voting_winner,
)

# Ranked methods take list[list[str]] (a ranking per voter).
RANKED_METHODS: dict[str, Callable[[list[Any]], Optional[str]]] = {
    "plurality": get_plurality_winner,
    "two_round": get_two_round_winner,
    "borda": get_borda_winner,
    "approval": get_approval_winner,
    "irv": get_irv_winner,
    "coombs": get_coombs_winner,
    "bucklin": get_bucklin_winner,
    "minimax": get_minimax_winner,
    "schulze": get_schulze_winner,
    "kemeny_young": get_kemeny_young_winner,
    "copeland": get_copeland_winner,
    "nanson": get_nanson_winner,
    "baldwin": get_baldwin_winner,
}

# Score methods take list[dict[str, int | float]] (a score per candidate per
# voter) and return a result dict with a "winner" key, not a bare string.
SCORE_METHODS: dict[str, Callable[[list[Any]], dict[str, Any]]] = {
    "simple_score": get_simple_score_winner,
    "star": get_star_voting_winner,
    "median": get_median_voting_winner,
    "majority_judgment": get_majority_judgment_winner,
}

class _SeatAllocator(Protocol):
    def __call__(
        self, party_votes: dict[str, float], num_seats: int, *, rng: random.Random | None = ...,
    ) -> dict[str, int]: ...


SEAT_ALLOCATIONS: dict[str, _SeatAllocator] = {
    "dhondt": get_dhondt_winners,
    "sainte_lague": get_sainte_lague_winners,
    "largest_remainder": get_largest_remainder_winners,
}


# The methods that read the candidates a ballot leaves out, so need those on offer named (D4):
# the points of Borda, Nanson and Baldwin, and Coombs' last place.
_FIELD_METHODS: dict[str, Callable[..., Optional[str]]] = {
    "borda": get_borda_winner,
    "nanson": get_nanson_winner,
    "baldwin": get_baldwin_winner,
    "coombs": get_coombs_winner,
}


def get_presidential_winner(
    ballots: list[Any], method: str, *, candidates: Optional[Sequence[str]] = None,
) -> Optional[str]:
    """Dispatch already-built ballots to the configured presidential method.
    `ballots` is list[list[str]] for every method except the four score-based
    ones (simple_score/star/median/majority_judgment), where it is
    list[dict[str, int | float]].

    `candidates` are those on offer. LLM ballots can be short, so without them a candidate
    nobody ranked would drop out of the count."""
    if candidates is not None and method in _FIELD_METHODS:
        return _FIELD_METHODS[method](ballots, candidates=candidates)
    ranked_fn = RANKED_METHODS.get(method)
    if ranked_fn is not None:
        return ranked_fn(ballots)
    score_fn = SCORE_METHODS.get(method)
    if score_fn is not None:
        winner = score_fn(ballots).get("winner")
        return str(winner) if winner is not None else None
    raise ValueError(f"unknown presidential_method: {method!r}")


def runoff_finalists(ballots: list[list[str]]) -> list[str] | None:
    """The two get_two_round_winner sends to a second round, None when the first round decides: its own tally and
    finalists (and its default lot seed), for the journal only (ADR-058)."""
    tally = _first_choice_tally(ballots, False)
    if not tally or max(tally.values()) > len(ballots) // 2:
        return None
    return [str(label) for label in _runoff_finalists(tally, 0)]


def runoff_choice(ballot: list[str], finalists: Sequence[str], blank_label: str = "Blank") -> str | None:
    """Whom `ballot` counts for in the second round, as get_two_round_winner's own loop reads it: the first finalist
    or the Blank it ranks, None when it ranks neither. test_polity_choice_reasons holds the two together."""
    return next((label for label in ballot if label in finalists or label == blank_label), None)


def seat_lot(seed: int, tick: int) -> random.Random:
    """The lot a legislative election draws its seat ties from, seeded per election from (seed, tick) as a
    string: no checkpointed state, and no other stream's draws shift. ADR-026's re-seating draws from it too."""
    return random.Random(f"legislative-seats:{seed}:{tick}")


def allocate_seats(
    vote_shares: dict[str, float], total_seats: int, method: str, electoral_threshold: float,
    *, rng: random.Random | None = None,
) -> dict[str, int]:
    """Party-list seat allocation (design doc §6, resolves audit blocker A4).
    Parties below `electoral_threshold` (as a share of the total vote) get
    zero seats; the configured method allocates all `total_seats` among the
    parties that clear it. Every party in `vote_shares` is present in the
    result, defaulting to 0 seats. `rng` draws an exact quotient/remainder
    tie by lot (the engine's `break_tie`); without it the tie goes to the
    first-listed party."""
    allocate = SEAT_ALLOCATIONS.get(method)
    if allocate is None:
        raise ValueError(f"unknown seat_allocation method: {method!r}")

    total_votes = sum(v for v in vote_shares.values() if v > 0)
    if total_votes <= 0:
        return {party: 0 for party in vote_shares}

    qualifying = {
        party: votes
        for party, votes in vote_shares.items()
        if votes > 0 and votes / total_votes >= electoral_threshold
    }
    if not qualifying:
        return {party: 0 for party in vote_shares}

    awarded = allocate(qualifying, total_seats, rng=rng)
    return {party: awarded.get(party, 0) for party in vote_shares}


# Named _CONFIDENCE_VOTE_BALLOT_FORMATS, not _CONFIDENCE_VOTE_FORMATS, to
# avoid shadowing config.py's identically-purposed but differently-shaped
# module constant of that name -- different modules, no runtime collision,
# but a repo-wide grep for the name should find two unrelated things as
# rarely as possible.
_CONFIDENCE_VOTE_BALLOT_FORMATS = {"binary": BallotFormat.BINARY}


def confidence_keep_ratio(ballots: list[bool]) -> float:
    """§7bis.4a: the fraction of cast confidence-vote ballots voting to
    keep (True). Raises on an empty list, same style as
    legitimacy.mandate_strength -- there is no meaningful ratio over zero
    ballots, and a silent 0.0 would be indistinguishable from unanimous
    removal."""
    if not ballots:
        raise ValueError("confidence_keep_ratio: no ballots cast")
    return sum(ballots) / len(ballots)


def resolve_confidence_vote(ballots: list[bool], ballot_format: str = "binary", retain_ratio: float = 0.5) -> bool:
    """§7bis.4a's binary référendum sur le maintien: True = retained.
    Re-checks ballot_format at the call site rather than trusting the
    loader transitively -- same guard style as
    generate_population's position_dist check and
    accountability.mandate_deviation's deviation_metric check.

    Retained iff confidence_keep_ratio(ballots) > retain_ratio, STRICTLY -- a
    tie removes. The question put to the population is the maintien, so the
    maintien is what must command a majority: "more than half of us want
    you gone" is the externally legible sentence §7.2's fixed floor exists
    to protect. `retain_ratio` (`petition.confidence_retain_ratio`, 0.5 by
    default) raises that bar (ADR-031 option C): above 0.5, a president a
    majority keeps can still lose."""
    if ballot_format not in _CONFIDENCE_VOTE_BALLOT_FORMATS:
        raise NotImplementedError(f"petition.confidence_vote_format {ballot_format!r} not supported")
    return confidence_keep_ratio(ballots) > retain_ratio
