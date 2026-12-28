"""
quadratic_voting.py — Quadratic Voting (QV) implementation.

Quadratic Voting was proposed by Lalley & Weyl (2018) and popularised in
"Radical Markets" (Posner & Weyl, 2018).  The key insight is that the cost
of expressing a preference grows quadratically with the number of votes cast,
which allows voters to signal *intensity* while limiting the dominance of
any single bloc.

Mechanic
--------
Each voter receives a budget of B credits.  Casting v votes for candidate c
costs v² credits.  The optimal allocation for sincere preferences is:

    votes[c] = floor( √B × u[c] / Σu ) + possible greedy bonus

where u[c] ∈ [0, 1] is the voter's utility for candidate c.

After the initial floor allocation, remaining credits are redistributed
greedily: at each step, the voter adds one vote to the candidate that
maximises  u[c] / marginal_cost(c),  where
marginal_cost(c) = 2 * votes[c] + 1  (the additional credit cost of the
next vote for c, since (v+1)² − v² = 2v + 1).

References
----------
Lalley, S. & Weyl, E. G. (2018). Quadratic voting: how mechanism design can
    radicalize democracy. AEA Papers and Proceedings, 108, 33–37.
Posner, E. A. & Weyl, E. G. (2018). Radical Markets: Uprooting Capitalism
    and Democracy for a Just Society. Princeton University Press.
"""
from __future__ import annotations

import math
from typing import Any, Optional, Sequence

from api.engine.utils.tie_lot import best, favourite


def apply_quadratic_voting(
    utilities: list[dict[str, float]],
    budget: int = 100,
    *,
    seed: object = 0,
    voter_ids: Optional[Sequence[Any]] = None,
) -> dict[str, Any]:
    """
    Simulate Quadratic Voting on a population with known sincere utilities.

    Parameters
    ----------
    utilities : list[dict[str, float]]
        One dict per voter.  Keys are candidate names, values are utilities
        in [0, 1] derived from the spatial model.
    budget : int
        Credit budget per voter (default 100).
    voter_ids : sequence, optional
        One id per voter, which draws their own ties; by default their position in the list.

    Returns
    -------
    dict with keys:
        winner               : str | None   — candidate with most QV votes (an exact tie: the seeded lot)
        scores               : dict[str, float]   — total QV votes per candidate
        total_credits_used   : float  — average credits spent per voter
        credit_distribution  : dict[str, float]  — avg credits per candidate per voter
    """
    if not utilities:
        return _empty_result()

    candidates = list(utilities[0].keys())
    n_candidates = len(candidates)
    if n_candidates == 0:
        return _empty_result()
    n_voters = len(utilities)
    total_qv_votes: dict[str, float] = {c: 0.0 for c in candidates}
    total_credits_spent: dict[str, float] = {c: 0.0 for c in candidates}
    total_budget_used = 0.0
    sqrt_b = math.sqrt(budget)

    for voter_index, voter_utils in enumerate(utilities):
        util_sum = sum(voter_utils.get(c, 0.0) for c in candidates)
        if util_sum <= 0:
            # No preference — distribute equally
            util_values = {c: 1.0 / n_candidates for c in candidates}
            util_sum = 1.0
        else:
            util_values = {c: voter_utils.get(c, 0.0) for c in candidates}

        # Initial allocation: floor(√B × u[c] / Σu)
        votes: dict[str, int] = {
            c: int(sqrt_b * util_values[c] / util_sum)
            for c in candidates
        }

        # Credits consumed by initial allocation
        credits_used = sum(v * v for v in votes.values())
        remaining = budget - credits_used

        # Greedy redistribution of leftover credits
        while remaining > 0:
            affordable = [
                c for c in candidates
                if 2 * votes[c] + 1 <= remaining and util_values[c] / (2 * votes[c] + 1) > -1.0
            ]
            if not affordable:
                break
            # One more vote costs 2v + 1 credits. Two options with the same value per credit
            # are the voter's own tie, drawn by a lot seeded with the request and the voter
            # (as `tie_lot.favourite`), so it never falls by name or by listing order.
            best_c = favourite(
                affordable,
                lambda c: util_values[c] / (2 * votes[c] + 1),
                (seed, voter_index if voter_ids is None else voter_ids[voter_index]),
            )
            votes[best_c] += 1
            marginal = 2 * (votes[best_c] - 1) + 1
            credits_used += marginal
            remaining -= marginal

        # Accumulate
        for c in candidates:
            total_qv_votes[c] += votes[c]
            total_credits_spent[c] += votes[c] * votes[c]
        total_budget_used += credits_used

    # Determine winner (most total QV votes; an exact tie is drawn by the seeded lot)
    winner: Optional[str] = best(candidates, total_qv_votes.__getitem__, seed)

    avg_credits: dict[str, float] = {
        c: round(total_credits_spent[c] / n_voters, 3)
        for c in candidates
    }

    return {
        "winner":             winner,
        "scores":             {c: round(total_qv_votes[c], 2) for c in candidates},
        "total_credits_used": round(total_budget_used / n_voters, 2),
        "credit_distribution": avg_credits,
    }


# ── Private helpers ───────────────────────────────────────────────────────────

def _empty_result() -> dict[str, Any]:
    return {
        "winner": None,
        "scores": {},
        "total_credits_used": 0.0,
        "credit_distribution": {},
    }
