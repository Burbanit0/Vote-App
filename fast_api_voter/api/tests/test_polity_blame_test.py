"""scripts/polity_blame_test.py: the arms, the office-loss count and the page's pass rule."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_blame_test import ARMS, failures, lost, presidency, same_seeds_alive, target  # noqa: E402

M1 = "R2 re-elected when running"


def test_the_eight_arms_of_the_page() -> None:
    assert ARMS["off"] == ["vote.blame_discount=0.0"] and ARMS["survey"] == ["vote.blame_discount=0.65"]
    assert ARMS["follow-low"] == ["vote.blame_discount=0.33", "candidacy.president_step=0.05"]
    assert len(ARMS) == 8


def test_terms_lost_are_the_ballots_lost_plus_the_recalls() -> None:
    events = [{"event_type": "recalled", "payload": {"office": "president"}},
              {"event_type": "legitimacy_updated", "payload": {"office": "president", "approval": 0.4}},
              {"event_type": "legitimacy_updated", "payload": {"office": "president", "approval": 0.6}}]

    assert presidency(events) == {"recalls": 1, "approval": 0.5}
    assert list(lost([{"ran": 3, "won": 1, "recalls": 2}])) == [4.0]


def test_a_strength_passes_only_on_a_better_m1_with_nothing_worse_and_no_target_lost() -> None:
    fine = {M1: "better", "M2 terms lost per run": "cannot tell", "turnout, president": "lower"}

    assert failures(fine, []) == []
    assert failures({**fine, M1: "cannot tell"}, []) == ["M1 is not better: cannot tell"]
    assert failures({**fine, "M2 terms lost per run": "worse"}, ["R1 bills enacted"]) == [
        "worse: M2 terms lost per run", "a target met with the setting off stops being met: R1 bills enacted"]


def test_targets_are_read_with_their_margin_and_a_bankrupt_seed_leaves_both_arms() -> None:
    rows = [{"enacted": 7, "bills": 10, "cut_short": False}] * 4
    assert target(rows, "R1 bills enacted")[0] == "met"
    assert target([{"enacted": 1, "bills": 10, "cut_short": False}] * 4, "R1 bills enacted")[0] == "not met"

    assert [r["cut_short"] for r in same_seeds_alive([{"cut_short": True}, {"cut_short": False}],
                                                     [{"cut_short": False}, {"cut_short": False}])] == [True, False]
