"""scripts/polity_failure_sign_control.py: the random draw keeps the real run's numbers, and the page's rule."""
from __future__ import annotations

import random
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import cast

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_failure_sign_control import at_random, interval, verdict  # noqa: E402

from api.domain.polity.citizen import ACTIVE, DISENGAGED, EXITED, Citizen  # noqa: E402
from api.domain.polity.config import EmotionsConfig  # noqa: E402


def test_the_control_holds_the_real_numbers_and_never_brings_a_leaver_back() -> None:
    citizens = cast(list[Citizen], [SimpleNamespace(engagement=None) for _ in range(20)])
    update = at_random([(5, 2, 0), (3, 4, 2)], random.Random(1))
    unused = cast(EmotionsConfig, None)

    assert update(citizens, unused) == {DISENGAGED: 5, EXITED: 2}
    left = [i for i, c in enumerate(citizens) if c.engagement == EXITED]
    assert update(citizens, unused) == {DISENGAGED: 3, EXITED: 4}
    assert all(citizens[i].engagement == EXITED for i in left)
    assert sum(c.engagement == ACTIVE for c in citizens) == 13


def test_who_comes_back_is_not_withdrawn_again_in_the_same_tick() -> None:
    citizens = cast(list[Citizen], [SimpleNamespace(engagement=None) for _ in range(6)])
    update = at_random([(4, 0, 0), (4, 0, 2)], random.Random(3))
    unused = cast(EmotionsConfig, None)

    update(citizens, unused)
    before = [c.engagement for c in citizens]
    update(citizens, unused)

    assert sum(b == DISENGAGED and c.engagement == ACTIVE for b, c in zip(before, citizens)) == 2
    assert sum(c.engagement == DISENGAGED for c in citizens) == 4


def test_the_rule_separates_no_move_a_move_and_too_few_seeds() -> None:
    assert verdict(0.005, -0.001, 0.012).startswith("does not move")
    assert verdict(0.05, 0.03, 0.07).endswith("more often than chance")
    assert verdict(-0.05, -0.07, -0.03).endswith("less often than chance")
    assert verdict(0.015, 0.001, 0.03) == "these seeds cannot tell"
    assert verdict(0.03, -0.01, 0.07) == "these seeds cannot tell"
    assert interval([0.25] * 5) == (0.25, 0.25)
