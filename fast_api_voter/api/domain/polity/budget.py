"""ADR-053, docs/plan/polity/budget.md: the money behind the policy in force, in years of the run's starting budget.
The debt is read by nothing yet. Pure; the legislation phase books it once a year, journals the result and has the
assembly vote the next year's lines.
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
    owed = max(debt, 0.0)
    # ponytail: no ceiling on debt (the owner's choice); the rate is linear in it, so interest compounds quadratically
    interest = (config.interest_rate + config.interest_per_year_of_debt * owed) * owed
    return Books(spending=spending, revenue=revenue, interest=interest, debt=debt + spending - revenue + interest)
