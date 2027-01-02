"""scripts/polity_coalitions_close_wins.py on hand-made counts and journals."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_coalitions_close_wins import check_recorded, contests, deciding_count, governments, lives, partnerships  # noqa: E402

from api.domain.polity.simple_rules import BLANK_LABEL  # noqa: E402

A, B, C = "citizen_1", "citizen_2", "citizen_3"


def test_the_lead_is_read_in_the_deciding_count() -> None:
    assert deciding_count([[A]] * 6 + [[B]] * 3 + [[C]], A) == (B, 100 * 3 / 9)
    # no first-round majority: C's voters decide the runoff between A and B
    assert deciding_count([[A]] * 4 + [[B]] * 4 + [[C, B]] * 2 + [[C, BLANK_LABEL]], B) == (A, 100 * 2 / 10)
    assert deciding_count([[A]] * 4 + [[BLANK_LABEL]] * 3 + [[C, A]], A) is None


def test_a_government_ends_at_the_next_formation_and_the_last_term_is_left_out() -> None:
    events = [{"tick": tick, "event_type": "coalition_formed" if parties else "coalition_failed",
               "payload": {"coalition": parties}}
              for tick, parties in ((0, [2, 1]), (16, [1, 2]), (20, [1, 3]), (32, None), (48, [1, 3]))]
    spells = governments(events, end=56)

    assert lives(spells, elections=[0, 16, 32, 48]) == [(16, False), (4, True), (12, False)]
    assert partnerships(spells, end=56) == [(20, False), (12, False), (8, True)]
    # an election on the last tick: the new set never governs, and the one it replaces is not still standing
    assert partnerships([(8, 24, (1, 2)), (24, 24, (3, 4))], end=24) == [(16, False)]
    assert partnerships([(8, 24, (1, 2)), (24, 24, (1, 2))], end=24) == [(16, True)]


def test_a_replay_that_differs_from_the_recorded_run_stops_the_reading() -> None:
    check_recorded({"seed": 1, "won": 2}, {"seed": 1, "won": 2})
    with pytest.raises(SystemExit, match="seed 1.*won"):
        check_recorded({"seed": 1, "won": 2}, {"seed": 1, "won": 3})


def test_a_contest_follows_both_parties_to_the_next_election() -> None:
    events = [{"tick": tick, "event_type": "elected", "citizen_id": who, "payload": {"office": "president"}}
              for tick, who in ((0, 1), (16, 2), (32, 3))]
    counts: dict[int, tuple[list[list[str]], dict[str, int | None]]] = {
        0: ([[A]] * 6 + [[B]] * 5, {A: 10, B: 20}),
        16: ([[B]] * 9 + [[C]], {B: 20, C: None}),
        32: ([[C]] * 2, {C: 30}),
    }

    assert contests(events, counts) == [
        {"tick": 0, "out": None, "lead": 100 / 11, "winner_holds": False, "loser_holds": True},
        {"tick": 16, "out": "no party"},
        {"tick": 32, "out": "no next election"},
    ]
    counts[0] = (counts[0][0], {A: 10, B: 10})
    assert contests(events, counts)[0] == {"tick": 0, "out": "same party"}
