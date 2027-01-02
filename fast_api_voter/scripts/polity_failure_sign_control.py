"""Sign 1 of docs/plan/polity/failure-signs.md against its control: as many citizens withdraw, drawn at random.

Each seed runs twice: as the scenario profile has it (anger decides who withdraws, ADR-021), then with that one rule
replaced by a random draw that keeps the first run's moves, kind by kind, at every tick. The engine is not changed.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_failure_sign_control.py --first-seed 1 --out rows.json
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import json
import random
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity import run_polity_simulation as simulation  # noqa: E402
from api.domain.polity.citizen import ACTIVE, DISENGAGED, EXITED, Citizen  # noqa: E402
from api.domain.polity.config import EmotionsConfig  # noqa: E402
from api.domain.polity.emotions import update_engagement  # noqa: E402
from api.domain.polity.profiles import PROFILE_VERSIONS  # noqa: E402
from scripts import polity_failure_signs as signs  # noqa: E402

MARGIN = 0.02  # a difference inside this is no move: a fifth of what the sign's damage did to it
DRAWS = 10_000
Update = Callable[[Sequence[Citizen], EmotionsConfig], dict[str, int]]
MOVES = ("new_stops", "returns", "left_active", "left_gave_up")


class Tick(NamedTuple):
    """One tick's engagement update: who moved where, and how many are withdrawn after it."""
    new_stops: int  # active to disengaged
    returns: int  # disengaged to active
    left_active: int  # active to exited
    left_gave_up: int  # disengaged to exited
    withdrawn: int


def recording(ticks: list[Tick], update: Update = update_engagement) -> Update:
    """`update` (the engine's own by default), noting what it did."""
    def recorded(citizens: Sequence[Citizen], config: EmotionsConfig) -> dict[str, int]:
        before = [c.engagement or ACTIVE for c in citizens]
        counts = update(citizens, config)
        moved = collections.Counter(zip(before, (c.engagement for c in citizens)))
        ticks.append(Tick(moved[ACTIVE, DISENGAGED], moved[DISENGAGED, ACTIVE], moved[ACTIVE, EXITED],
                          moved[DISENGAGED, EXITED], counts[DISENGAGED] + counts[EXITED]))
        return counts
    return recorded


def at_random(ticks: Sequence[Tick], rng: random.Random) -> Update:
    """The control: the real run's moves at each tick, each kind in its numbers, made by citizens drawn without looking
    at anyone's anger, no one moving twice. Leaving stays final."""
    queue = iter(ticks)

    def update(citizens: Sequence[Citizen], config: EmotionsConfig) -> dict[str, int]:
        real = next(queue)
        for citizen in citizens:
            citizen.engagement = citizen.engagement or ACTIVE
        active, gave_up = ([c for c in citizens if c.engagement == state] for state in (ACTIVE, DISENGAGED))
        rng.shuffle(active)
        rng.shuffle(gave_up)

        def move(pool: list[Citizen], state: str, count: int) -> None:
            for _ in range(max(0, min(count, len(pool)))):
                pool.pop().engagement = state

        def held(state: str) -> int:
            return sum(c.engagement == state for c in citizens)

        move(gave_up, EXITED, real.left_gave_up)
        move(active, EXITED, real.left_active)
        move(gave_up, ACTIVE, real.returns)
        # a generation change can leave the two runs with other numbers withdrawn: only the new stops make up for it
        move(active, DISENGAGED, real.withdrawn - held(DISENGAGED) - held(EXITED))
        return {state: held(state) for state in (DISENGAGED, EXITED)}

    return update


def read_with_chance(events: Sequence[Mapping[str, Any]], snapshots: Sequence[Mapping[str, Any]],
                     ticks_per_year: int) -> dict[str, float]:
    """The signs, plus what sign 1 would read on these censuses if the withdrawn were drawn at random among their
    citizens (the expected value: withdrawn share times unheard share, year by year), and the withdrawn share."""
    years = sorted({row["year"] for row in snapshots if row["year"] >= signs.FIRST_YEAR})
    each = [READ_SIGNS(events, [row for row in snapshots if row["year"] == year], ticks_per_year) for year in years]
    stopped = [y["resigned"] + y["satisfied_silence"] for y in each]
    return {
        **READ_SIGNS(events, snapshots, ticks_per_year),
        "chance": statistics.mean(share * y["ignored"] for share, y in zip(stopped, each)),
        "stopped_share": statistics.mean(stopped),
    }


READ_SIGNS = signs.read_signs


def run_seed(seed: int) -> dict[str, Any]:
    ticks: list[Tick] = []
    drawn: list[Tick] = []
    with mock.patch.object(signs, "read_signs", read_with_chance):
        with mock.patch.object(simulation, "update_engagement", recording(ticks)):
            real = signs.run_one([], ("", seed))
        control_update = recording(drawn, at_random(ticks, random.Random(f"{seed}:control")))
        with mock.patch.object(simulation, "update_engagement", control_update):
            control = signs.run_one([], ("", seed))
    for arm, moves in ((real, ticks), (control, drawn)):
        arm.update({name: sum(getattr(t, name) for t in moves) for name in MOVES})
    return {"seed": seed, "real": real, "control": control}


def interval(values: Sequence[float]) -> tuple[float, float]:
    """The 95% interval of the mean, from resamples of the seeds."""
    rng = random.Random(0)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(DRAWS))
    return means[int(0.025 * DRAWS)], means[int(0.975 * DRAWS) - 1]


def verdict(mean: float, low: float, high: float) -> str:
    """The rule of the page, in its order."""
    if -MARGIN < low and high < MARGIN:
        return "does not move: the sign does not read the citizens"
    if low > 0 and mean >= MARGIN:
        return "moves: the withdrawn are unheard more often than chance"
    if high < 0 and mean <= -MARGIN:
        return "moves: the withdrawn are unheard less often than chance"
    return "these seeds cannot tell"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    seeds = range(args.first_seed, args.first_seed + args.seeds)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run_seed, seeds))
    args.out.write_text(json.dumps({"profile": "scenario", "version": PROFILE_VERSIONS["scenario"], "rows": rows}, indent=1))
    print(f"scenario profile {PROFILE_VERSIONS['scenario']}, seeds {seeds.start}-{seeds.stop - 1}")
    for row in rows:
        print(f"seed {row['seed']}: sign {row['real']['resigned']:.3f}, control {row['control']['resigned']:.3f}")
    for name in ("resigned", "stopped_share", "ignored"):
        print(f"{name}: real {statistics.fmean(r['real'][name] for r in rows):.3f},"
              f" control {statistics.fmean(r['control'][name] for r in rows):.3f}")
    for name in MOVES:
        gap = max(abs(r["real"][name] - r["control"][name]) for r in rows)
        print(f"{name}, all seeds: real {sum(r['real'][name] for r in rows)}, control {sum(r['control'][name] for r in rows)}"
              f" (largest gap on a seed {gap})")
    print(f"withdrawn share, largest gap on a seed: {max(abs(r['real']['stopped_share'] - r['control']['stopped_share']) for r in rows):.3f}")
    for label, arm, name in (("decides: real less control run", "control", "resigned"),
                             ("described: real less chance in the real run", "real", "chance")):
        gaps = [r["real"]["resigned"] - r[arm][name] for r in rows]
        mean, (low, high) = statistics.fmean(gaps), interval(gaps)
        above = sum(gap > 0 for gap in gaps)
        print(f"{label}: {mean:+.3f} [{low:+.3f}, {high:+.3f}], above 0 in {above}/{len(gaps)} seeds: {verdict(mean, low, high)}")


if __name__ == "__main__":
    main()
