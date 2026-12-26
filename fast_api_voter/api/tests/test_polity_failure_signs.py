"""scripts/polity_failure_signs.py on a hand-made run: who counts as unheard, resigned or satisfied."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_failure_signs import alarm_rule, read_signs  # noqa: E402


def _row(citizen: int, position: float, **extra: str) -> dict[str, object]:
    # the second issue is the citizen's main one: the first is there to be ignored
    return {"year": 22, "citizen_id": citizen, "issue_priorities": [0.2, 0.8], "issue_positions": [0.0, position], **extra}


def test_a_citizen_is_unheard_only_when_far_from_the_law_and_it_has_not_moved_toward_them() -> None:
    events = [{"tick": year * 4, "event_type": "policy_status", "citizen_id": None, "payload": {"policy": [0.9, law]}}
              for year, law in ((14, 0.3), (22, 0.5))]
    rows = [
        _row(0, 1.0),  # far, but the law came 0.2 closer: heard
        _row(1, 0.0, engagement="disengaged"),  # far and the law moved away: resigned
        _row(2, 0.55, engagement="exited"),  # close: satisfied silence
        _row(3, 0.0),  # unheard and still taking part
    ]

    signs = read_signs(events, rows, ticks_per_year=4)

    assert (signs["ignored"], signs["resigned"], signs["satisfied_silence"]) == (0.5, 0.25, 0.25)
    assert (signs["camp_changes"], signs["longest_hold"]) == (0, 0)


def test_turnover_alarms_on_its_own_threshold_and_the_others_on_the_healthy_tail() -> None:
    assert alarm_rule("camp_changes", [5.0, 6.0])(1) and not alarm_rule("camp_changes", [5.0, 6.0])(2)
    above = alarm_rule("ignored", [i / 100 for i in range(101)])
    assert above(0.96) and not above(0.95)
