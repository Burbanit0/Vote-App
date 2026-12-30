"""ADR-053, docs/plan/polity/budget.md: the money behind the policy in force, in years of the run's starting budget.
The yearly budget vote reads the debt (the interest it must cover); no citizen does, though with budget.cut_reaction only
those who care judge a cut (simple_rules.policy_gain). Pure: the legislation phase books
the year once, journals the result and has the assembly vote the next year's lines.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from api.domain.polity.agents import ISSUES
from api.domain.polity.config import BudgetConfig

_ISSUE = {issue.name: d for d, issue in enumerate(ISSUES)}
TAXATION = _ISSUE["taxation"]
"""The one revenue line."""
SPENDING_LINES = tuple(_ISSUE[name] for name in ("public spending", "welfare", "healthcare", "education", "defence"))
LINES = (TAXATION, *SPENDING_LINES)
"""The issues only the yearly budget vote moves, while the budget is on."""
CUT_WEIGHTS = {"weak": 1.0, "strong": 3.0}
"""budget.cut_reaction: how many times a cut of a spending line counts to the citizens who care (simple_rules.policy_gain).
"none" is not here: every citizen judges a cut as any other move."""
_NOTHING = 1e-12
"""Money below this is rounding."""


def interest_on(debt: float, config: BudgetConfig) -> float:
    """One year's interest on `debt`; savings (below 0) earn and cost nothing."""
    owed = max(debt, 0.0)
    # the rate is linear in the debt, so interest compounds quadratically, up to budget.bankruptcy_debt, which ends the run
    return (config.interest_rate + config.interest_per_year_of_debt * owed) * owed


def draft_budget(
    policy: Sequence[float], aim: Sequence[float], weights: Sequence[float], need: float, step: float, config: BudgetConfig,
) -> tuple[tuple[float, ...], float]:
    """(`policy` as the budget would leave it, the money of `need` it could not find). Each line first moves toward the
    drafter's `aim` by at most `step`. Then, on top of that draft, `need` is found by lowering spending lines or raising
    taxation, one line at a time as far as it goes (never more than `step` from `policy`, nor outside 0-1): the line the
    drafter weighs least first, among lines weighed alike the cut or tax rise its aim is closest to wanting, then the
    lower issue."""
    budget = [v + max(-step, min(step, aim[d] - v)) if d in LINES else v for d, v in enumerate(policy)]

    def order(d: int) -> tuple[float, float, int]:
        wanted = aim[d] - policy[d] if d == TAXATION else policy[d] - aim[d]
        return weights[d], -wanted, d

    for d in sorted(LINES, key=order):
        # what a move of 1 is worth in year_budget's money, and which way it saves
        saves, worth = (1, 2 * config.tax_weight) if d == TAXATION else (-1, 2 * (1 - config.committed_share) / len(SPENDING_LINES))
        if need <= _NOTHING or worth <= 0:
            continue
        end = min(1.0, max(0.0, policy[d] + saves * step))
        room = saves * (end - budget[d])
        if room * worth <= need:
            budget[d], need = end, need - room * worth
        else:
            budget[d], need = budget[d] + saves * need / worth, 0.0
    return tuple(budget), need if need > _NOTHING else 0.0


class Books(NamedTuple):
    """One year's money, in years of the run's starting budget: journaled as `budget_status`."""

    spending: float
    revenue: float
    interest: float
    debt: float


def year_budget(policy: Sequence[float], start: Sequence[float], debt: float, config: BudgetConfig) -> Books:
    """One year's books for `policy`, rises counted from the `start` of the run, on the `debt` owed when the year opened
    (below 0: savings, which earn and cost nothing). The year's deficit is spending - revenue + interest; `debt` in the
    result is what is owed after it."""
    rise = sum(policy[d] - start[d] for d in SPENDING_LINES) / len(SPENDING_LINES)
    spending = 1 + 2 * (1 - config.committed_share) * rise
    revenue = 1 + 2 * config.tax_weight * (policy[TAXATION] - start[TAXATION])
    interest = interest_on(debt, config)
    return Books(spending=spending, revenue=revenue, interest=interest, debt=debt + spending - revenue + interest)
