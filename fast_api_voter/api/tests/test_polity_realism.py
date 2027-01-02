"""scripts/polity_realism.py's margin: resampled over runs, on made-up rows."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_realism import median_change, share  # noqa: E402


def test_the_run_is_the_unit_of_the_margin() -> None:
    # two runs, one enacting every bill and one none: by run the share can be anything, by bill it would be near 50%
    rows = [{"enacted": 100, "bills": 100}, {"bills": 100}]

    assert share(rows, "enacted", "bills") == "100/200 = 50%, 95% interval 0.0% to 100.0%"


def test_a_figure_no_run_can_give_is_not_read() -> None:
    assert share([{"bills": 3}], "won", "ran") == "n/a"
    assert median_change([]) == "n/a"


def test_the_median_of_runs_that_agree_has_no_width() -> None:
    assert median_change([-0.05] * 5) == "-0.050, 95% interval -0.050 to -0.050"
