"""scripts/polity_budget_test.py on hand-made journals and rows: what it reads as a cut, and what fails a guard."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_budget_test import budget_readings, guards, money  # noqa: E402
from polity_realism import count_events  # noqa: E402
from api.domain.polity.budget import SPENDING_LINES, TAXATION  # noqa: E402

WELFARE = SPENDING_LINES[1]


def _event(tick: int, event_type: str, citizen_id: int | None = None, **payload: Any) -> dict[str, Any]:
    return {"tick": tick, "event_type": event_type, "citizen_id": citizen_id, "payload": payload}


def _budget(tick: int, bill_id: int, dimension: int, old: float, new: float, **voted: int) -> list[dict[str, Any]]:
    return [
        _event(tick, "budget_proposed", bill_id=bill_id, agenda_setter="president", dimensions=[dimension],
               status_quo=[old], proposal=[new]),
        _event(tick, "budget_voted", bill_id=bill_id, **{"passed": 1, **voted}),
    ]


def test_a_cut_is_the_net_fall_of_a_spending_line_over_the_term_by_enacted_budgets_only() -> None:
    events = [
        _event(0, "elected", 7, office="president"),
        _event(0, "policy_status", policy=[0.5] * 20),
        _event(0, "budget_status", debt=0.0),
        *_budget(0, 1, WELFARE, 0.5, 0.4),
        *_budget(4, 2, TAXATION, 0.5, 0.6),
        *_budget(8, 3, WELFARE, 0.4, 0.3, blocked=1),  # changes nothing
        _event(16, "elected", 7, office="president"),
    ]
    contests: list[tuple[int, int, bool, bool]] = []
    count_events(events, contests)
    read = budget_readings(events, contests, ticks_per_year=4)
    assert contests == [(0, 16, True, True)]
    assert read["terms"] == [[pytest.approx(0.1), True, True]]
    assert read["taken"] == pytest.approx(0.2)  # the cut to welfare and the rise of taxation
    assert read["passed"]["budget-president"] == [2, 3]


def test_a_year_30_bankruptcy_is_read_whole_and_a_run_cut_short_ends_in_debt() -> None:
    runs = [
        {"ended": 30, "cut_short": False, "debt": 6.0},
        {"ended": 12, "cut_short": True, "debt": 5.5},
        {"ended": None, "cut_short": False, "debt": 0.5},
        {"ended": None, "cut_short": False, "debt": -0.5},
    ]
    assert money(runs, nothing_covered=True) == (0.5, 0.5)  # bankrupt 2 of 4; believable: the two solvent ones


def test_each_guard_fails_on_its_own_and_cannot_tell_blocks_nothing() -> None:
    assert guards({"R1 bills enacted": "cannot tell"}, 0.10, 2 / 3, set()) == []
    assert len(guards({}, 0.11, 1.0, set())) == 1
    assert len(guards({}, 0.0, 0.66, set())) == 1
    assert guards({"variety": "worse"}, 0.0, 1.0, set()) == ["worse: variety"]
    assert guards({}, 0.0, 1.0, {"R3"}) == ["loses a target: R3"]
