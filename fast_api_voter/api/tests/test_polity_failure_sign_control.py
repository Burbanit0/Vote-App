"""scripts/polity_failure_sign_control.py: the random draw keeps the real run's moves, and the page's rule."""
from __future__ import annotations

import random
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import cast

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_failure_sign_control import Tick, Update, at_random, interval, recording, verdict  # noqa: E402

from api.domain.polity.citizen import DISENGAGED, EXITED, Citizen  # noqa: E402
from api.domain.polity.config import EmotionsConfig  # noqa: E402


def _control(count: int, ticks: list[Tick], seed: int) -> tuple[list[Citizen], list[Tick], Update]:
    citizens = cast(list[Citizen], [SimpleNamespace(engagement=None) for _ in range(count)])
    made: list[Tick] = []
    return citizens, made, recording(made, at_random(ticks, random.Random(seed)))


def test_the_control_makes_each_kind_of_move_in_the_real_numbers() -> None:
    # stops; two who gave up leave; returns with new stops in the same tick; an active citizen leaves
    real = [Tick(10, 0, 0, 0, 10), Tick(0, 0, 0, 2, 10), Tick(3, 4, 0, 0, 9), Tick(0, 0, 2, 0, 11)]
    citizens, made, update = _control(100, real, 1)
    left: set[int] = set()

    for _ in real:
        update(citizens, cast(EmotionsConfig, None))
        now = {i for i, c in enumerate(citizens) if c.engagement == EXITED}
        assert left <= now  # a leaver never comes back
        left = now

    assert made == real


def test_a_run_with_more_withdrawn_than_the_real_one_brings_no_one_extra_back() -> None:
    citizens, made, update = _control(20, [Tick(5, 0, 0, 0, 2)], 3)
    for citizen in citizens[:4]:
        citizen.engagement = DISENGAGED  # what a generation change could leave over

    update(citizens, cast(EmotionsConfig, None))

    assert made == [Tick(0, 0, 0, 0, 4)]


def test_the_rule_separates_no_move_a_move_and_too_few_seeds() -> None:
    assert verdict(0.005, -0.001, 0.012).startswith("does not move")
    assert verdict(0.05, 0.03, 0.07).endswith("more often than chance")
    assert verdict(-0.05, -0.07, -0.03).endswith("less often than chance")
    assert verdict(0.015, 0.001, 0.03) == "these seeds cannot tell"
    assert verdict(0.03, -0.01, 0.07) == "these seeds cannot tell"
    assert interval([0.25] * 5) == (0.25, 0.25)
