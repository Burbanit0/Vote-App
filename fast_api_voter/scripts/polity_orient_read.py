"""The reading of the oriented-issues test, as fixed in docs/plan/polity/orient-issues-test.md before its first run.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_orient_read.py DIR

DIR holds, for each block of seeds, the rows of the two arms: `realism-{off,on}-100-FIRST.json`
(polity_realism.py, 100 citizens only) and `count-{off,on}-SIZE-FIRST.json` (polity_blank_count.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.trajectory import diversity, pairwise_distances  # noqa: E402

ARMS = ("off", "on")
RESAMPLES, BOOTSTRAP_SEED = 10_000, 20261230
BLOCKS = {(100, 1): 30, (100, 2001): 120, (500, 2001): 30}  # (citizens, first seed): seeds; all must be there
Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.intp]
Run = dict[str, Any]
Reading = Callable[[list[Run], Ints], Floats]  # a figure of the runs, for each row of picked run numbers


def verdict(low: float, high: float, margin: float, toward: float | None = None) -> str:
    """The 95% interval of on - off against the margin fixed for the reading. `toward`: how much nearer its range
    the on arm is than the off arm (None for a reading where neither direction is better)."""
    if -margin <= low and high <= margin:
        return "no visible change"
    if low <= 0 <= high:
        return "cannot tell"
    if toward is None or toward == 0:
        return "higher" if low > 0 else "lower"
    return "better" if toward > 0 else "worse"


def mean(key: str) -> Reading:
    return lambda runs, picks: np.array([r[key] for r in runs], dtype=float)[picks].mean(axis=1)


def median(key: str) -> Reading:
    return lambda runs, picks: np.median(np.array([r[key] for r in runs], dtype=float)[picks], axis=1)


def pooled(part: str, whole: str) -> Reading:
    def read(runs: list[Run], picks: Ints) -> Floats:
        parts, wholes = (np.array([r.get(key, 0) for r in runs], dtype=float)[picks].sum(axis=1) for key in (part, whole))
        shares: Floats = parts / wholes
        return shares

    return read


# name, reading, margin, target range (None: neither direction is better), points (shown as percentages)
OUTCOMES: list[tuple[str, Reading, float, tuple[float, float] | None, bool]] = [
    ("turnout, president", mean("turnout"), 0.02, None, True),
    ("turnout, assembly", mean("assembly_turnout"), 0.02, None, True),
    ("R1 bills enacted", pooled("enacted", "bills"), 0.05, (0.60, 0.85), True),
    ("parties (effective, by seats)", mean("parties"), 0.25, None, False),
    ("runs inside the band", mean("inside"), 0.10, (1.0, 1.0), True),
    ("eligible presidents who run", pooled("ran", "eligible"), 0.05, None, True),
    ("R2 re-elected when running", pooled("won", "ran"), 0.05, (0.60, 0.80), True),
    ("R3 turnout change, median", median("r3"), 0.02, (-0.10, 0.0), False),
]


def load(folder: Path, arm: str, size: int, first: int) -> list[Run]:
    """One row per seed: what polity_blank_count.py read of the run, plus polity_realism.py's at 100 citizens."""
    rows = json.loads((folder / f"count-{arm}-{size}-{first}.json").read_text())
    runs: dict[int, Run] = {}
    for row in (r for r in rows if r["office"] == "run"):
        parties = [v for v in row["yearly"]["enp_seats"] if v is not None]
        runs[row["seed"]] = {**row, "parties": float(np.mean(parties))}
    for seed, run in runs.items():
        held = [r for r in rows if r["office"] == "assembly" and r["seed"] == seed]
        run["assembly_turnout"] = 1 - sum(r["abstained"] for r in held) / sum(r["registered"] for r in held)
    if size == 100:
        realism = folder / f"realism-{arm}-{size}-{first}.json"
        extra = {r["seed"]: r for r in json.loads(realism.read_text())}
        assert extra.keys() == runs.keys(), f"{realism.name}: not the seeds of the count"
        for seed, row in extra.items():
            assert abs(row["presidential_turnout"] - runs[seed]["turnout"]) < 1e-12, f"{realism.name}: not the same run"
            runs[seed].update(row, inside=not row["failed"], r1=row.get("enacted", 0) / row["bills"])
    return [runs[seed] for seed in sorted(runs)]


def distance_reading(off: list[Run], on: list[Run], picks: Ints) -> tuple[list[float], Floats]:
    """The mean distance between the runs of each arm, both arms standardised together, and on/off - 1 for each
    resample (a seed drawn twice is not compared with itself)."""
    joint = pairwise_distances({f"{arm}:{r['seed']:06d}": r["yearly"] for arm, runs in zip(ARMS, (off, on)) for r in runs})
    counts = np.stack([np.bincount(row, minlength=len(off)) for row in picks]).astype(float)
    pairs = counts.sum(axis=1) ** 2 - (counts**2).sum(axis=1)
    means, resampled = [], []
    for arm, runs in zip(ARMS, (off, on)):
        keys = [f"{arm}:{r['seed']:06d}" for r in runs]
        matrix = np.array([[joint.get((a, b), joint.get((b, a), 0.0)) for b in keys] for a in keys])
        means.append(float(matrix.sum() / (len(keys) * (len(keys) - 1))))
        resampled.append(np.einsum("bi,ij,bj->b", counts, matrix, counts) / pairs)
    return means, resampled[1] / resampled[0] - 1


def read_block(folder: Path, size: int, first: int, count: int) -> None:
    off, on = (load(folder, arm, size, first) for arm in ARMS)
    seeds = [r["seed"] for r in off]
    assert seeds == [r["seed"] for r in on] == list(range(first, first + count)), "not the seeds of the block, in both arms"
    assert any(a["yearly"] != b["yearly"] for a, b in zip(off, on)), "the setting changed nothing"
    n = len(seeds)
    everyone = np.arange(n)[None, :]
    picks = np.random.default_rng(BOOTSTRAP_SEED).integers(n, size=(RESAMPLES, n))
    ran_less = False
    print(f"== {size} citizens, seeds {seeds[0]}-{seeds[-1]} ({n}): off | on | on - off [95%] | verdict")
    for name, read, margin, target, percent in OUTCOMES:
        if size != 100 and name not in ("turnout, president", "turnout, assembly", "parties (effective, by seats)"):
            continue  # no realism rows at this size
        a, b = (float(read(runs, everyone)[0]) for runs in (off, on))
        low, high = (float(v) for v in np.percentile(read(on, picks) - read(off, picks), [2.5, 97.5]))
        away = [max(target[0] - v, v - target[1], 0.0) for v in (a, b)] if target else None
        scale, unit = (100, "%") if percent else (1, "")
        said = verdict(low, high, margin, away[0] - away[1] if away else None)
        if name.startswith("eligible"):
            ran_less = said == "lower"
        elif name.startswith("R2") and said == "better" and ran_less:
            said = "does not count: fewer eligible presidents run"
        print(f"  {name:32} {a * scale:8.3f}{unit} | {b * scale:8.3f}{unit} | {(b - a) * scale:+.3f} "
              f"[{low * scale:+.3f}, {high * scale:+.3f}] | {said}")

    # The turnout check of the band alone, under ADR-039's two thirds (read off the count, so at both sizes)
    held = [sum(r["turnout_in_band"] for r in runs) for runs in (off, on)]
    meets = [3 * k >= 2 * n for k in held]
    guard = "worse" if meets == [True, False] else "better" if meets == [False, True] else "counts only"
    print(f"  turnout check, runs inside       {held[0]}/{n} | {held[1]}/{n} | two thirds: {guard}")
    if size == 100:
        for arm, runs in zip(ARMS, (off, on)):
            failing = Counter(name for r in runs for name in r["failed"])
            print(f"  runs failing each check, {arm}: {dict(failing)}")

    means, change = distance_reading(off, on, picks)
    low, high = (float(v) for v in np.percentile(change, [2.5, 97.5]))
    print(f"  distance between runs            {means[0]:.3f} | {means[1]:.3f} | {means[1] / means[0] - 1:+.1%} "
          f"[{low:+.1%}, {high:+.1%}] | {verdict(low, high, 0.10, means[1] - means[0])}"
          " (better: more varied; worse: more alike)")
    labels = [diversity({str(r["seed"]): r["archetype"] for r in runs}, {}) for runs in (off, on)]
    for arm, of_arm in zip(ARMS, labels):
        print(f"  labels, {arm}: {of_arm['archetypes']}; {of_arm['archetype_entropy_bits']:.2f} bits; "
              f"largest share {of_arm['largest_archetype_share']:.0%}")
    print(f"  labels no run has with the setting on: {sorted(set(labels[0]['archetypes']) - set(labels[1]['archetypes']))}")
    for name, key in (("turnout, president", "turnout"), ("parties", "parties"), ("R1 per run", "r1")):
        if key not in off[0]:
            continue
        sd_off, sd_on = (np.array([r[key] for r in runs])[picks].std(axis=1, ddof=1) for runs in (off, on))
        low, high = (float(v) for v in np.percentile(sd_on / sd_off - 1, [2.5, 97.5]))
        spread = [float(np.std([r[key] for r in runs], ddof=1)) for runs in (off, on)]
        print(f"  spread between runs, {name:12} {spread[0]:.4f} | {spread[1]:.4f} | {spread[1] / spread[0] - 1:+.0%} "
              f"[{low:+.0%}, {high:+.0%}] (reported only)")


def main() -> None:
    assert [verdict(-1, 1, 2), verdict(-3, 3, 2), verdict(1, 3, 2), verdict(-5, -3, 2, -1), verdict(3, 5, 2, 1)] == [
        "no visible change", "cannot tell", "higher", "worse", "better"]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    for (size, first), count in BLOCKS.items():
        read_block(folder, size, first, count)


if __name__ == "__main__":
    main()
