"""The blame-filter test, as fixed in docs/plan/polity/blame-filter-test.md before its first run: it runs the eight
arms and reads them. The readings, margins and verdict rule are the budget and oriented-issues tests' own.

Usage (from fast_api_voter/, PYTHONHASHSEED=0):
    python scripts/polity_blame_test.py DIR run     # the eight arms on seeds 6001-6240
    python scripts/polity_blame_test.py DIR read    # their readings, verdicts and the proposal

`--block FIRST SEEDS` replaces the seeds, for a timing or a format check on seeds the test does not use.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import functools
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import polity_budget_test as budget_test  # noqa: E402
from polity_budget_test import WHOLE_RUN, against_off, interval, load, picks_of  # noqa: E402
from polity_orient_read import OUTCOMES, Floats, Run, verdict  # noqa: E402

from api.domain.polity import run_polity_simulation as engine  # noqa: E402
from api.domain.polity.profiles import PROFILE_VERSIONS  # noqa: E402

BLOCK = (6001, 240)
WORKERS = 4
STRENGTHS = {"low": 0.33, "survey": 0.65, "ceiling": 1.0}
PROPOSABLE = ("low", "survey")  # the ceiling cannot be adopted; the weakest that passes is proposed
FOLLOWER = "candidacy.president_step=0.05"
OFF = "vote.blame_discount=0.0"  # set, not inherited: a later profile may turn the filter on
ARMS: dict[str, list[str]] = {"off": [OFF]} | {name: [f"vote.blame_discount={d}"] for name, d in STRENGTHS.items()}
ARMS |= {"follow-off": [OFF, FOLLOWER]} | {f"follow-{name}": [*ARMS[name], FOLLOWER] for name in STRENGTHS}
M2_MARGIN = 0.15
TARGETS = ("R1 bills enacted", "R2 re-elected when running", "R3 turnout change, median")


def presidency(events: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The president's recalls and the mean of the approval readings: what the budget test's rows do not hold."""
    approvals = [e["payload"]["approval"] for e in events if e["event_type"] == "legitimacy_updated"
                 and e["payload"]["office"] == "president" and "approval" in e["payload"]]
    return {
        "recalls": sum(e["event_type"] == "recalled" and e["payload"]["office"] == "president" for e in events),
        "approval": float(np.mean(approvals)),
    }


def read_run(settings: Sequence[str], seed: int) -> Run:
    """The budget test's row of one run, with the recalls and the mean approval from the same journal."""
    events: list[dict[str, Any]] = []

    def kept(*args: Any, **kwargs: Any) -> Path:
        journal = engine.run_simulation(*args, **kwargs)
        events.extend(json.loads(line) for line in journal.read_text().splitlines())
        return journal

    with mock.patch.object(budget_test, "run_simulation", kept):
        row = budget_test.read_run(settings, seed)
    return {**row, **presidency(events)}


def run(folder: Path, first: int, seeds: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        for arm, settings in ARMS.items():
            rows = list(pool.map(functools.partial(read_run, settings), range(first, first + seeds)))
            (folder / f"{arm}-{first}.json").write_text(json.dumps(rows) + "\n")
            print(f"{arm}, seeds {first}-{first + seeds - 1} done after {(time.monotonic() - started) / 60:.1f} min", flush=True)


def lost(rows: Sequence[Run]) -> Floats:
    """M2, per run: terms the president ran again and lost, plus recalls."""
    return np.array([r["ran"] - r["won"] + r["recalls"] for r in rows], dtype=float)


def change(values: Floats) -> tuple[float, float, float]:
    """The mean of per-seed differences and its interval over resamples of the seeds."""
    low, high = interval(values[picks_of(len(values))].mean(axis=1))
    return float(values.mean()), low, high


def same_seeds_alive(off: list[Run], on: list[Run]) -> list[Run]:
    """The rule for bankrupt runs: a seed cut short with the setting off is left out of the whole-run readings of both
    arms. `against_off` leaves out what is cut short in the arm it is given, so the mark is copied there."""
    return [{**b, "cut_short": a["cut_short"] or b["cut_short"]} for a, b in zip(off, on)]


def target(rows: list[Run], name: str) -> tuple[str, float, float, float]:
    """A realism target on one arm, with its margin: met, not met, or the seeds do not say."""
    read, (floor, ceiling) = next((r, t) for n, r, _, t, _ in OUTCOMES if n == name and t)
    of = [r for r in rows if not r["cut_short"]] if name in WHOLE_RUN else rows
    value = float(read(of, np.arange(len(of))[None, :])[0])
    low, high = interval(read(of, picks_of(len(of))))
    status = "met" if floor <= low and high <= ceiling else "not met" if high < floor or low > ceiling else "seeds do not say"
    return status, value, low, high


def failures(verdicts: dict[str, str], no_longer_met: Sequence[str]) -> list[str]:
    """Why a strength fails the page's rule; empty when it passes. `verdicts` holds M1, M2 and every guard."""
    m1 = verdicts["R2 re-elected when running"]
    worse = [name for name, said in verdicts.items() if said == "worse" and name != "R2 re-elected when running"]
    return [reason for reason, fails in (
        (f"M1 is not better: {m1}", m1 != "better"),
        ("worse: " + ", ".join(worse), bool(worse)),
        ("a target met with the setting off stops being met: " + ", ".join(no_longer_met), bool(no_longer_met)),
    ) if fails]


def read_strength(off: list[Run], on: list[Run]) -> list[str]:
    verdicts = against_off(off, same_seeds_alive(off, on))
    mean, low, high = change(lost(on) - lost(off))
    verdicts["M2 terms lost per run"] = verdict(low, high, M2_MARGIN, float(lost(off).mean() - lost(on).mean()))
    print(f"  {'M2 terms lost per run':32} {lost(off).mean():8.3f} | {lost(on).mean():8.3f} | {mean:+.3f} "
          f"[{low:+.3f}, {high:+.3f}] | {verdicts['M2 terms lost per run']}")
    no_longer = []
    for name in TARGETS:
        (before, a, al, ah), (after, b, bl, bh) = target(off, name), target(on, name)
        print(f"  target {name:28} off {a:.3f} [{al:.3f}, {ah:.3f}] {before} | on {b:.3f} [{bl:.3f}, {bh:.3f}] {after}")
        no_longer += [name] if before == "met" and after != "met" else []
    return failures(verdicts, no_longer)


def effects(arms: dict[str, list[Run]]) -> None:
    """E2-E5, on the faithful arms, read on the figures themselves with each step's interval beside. They decide nothing."""
    names = ("off", *STRENGTHS)
    approval = {name: np.array([r["approval"] for r in arms[name]]) for name in names}
    recalls = {name: np.array([r["recalls"] for r in arms[name]], dtype=float) for name in names}
    won = {name: sum(r["won"] for r in arms[name]) / sum(r["ran"] for r in arms[name]) for name in names}
    for name in names:
        print(f"  {name:8} mean approval {approval[name].mean():.4f} | re-elected {won[name]:.1%} | terms lost "
              f"{lost(arms[name]).mean():.3f} | recalls {recalls[name].mean():.3f} | bankrupt "
              f"{sum(r['ended'] is not None for r in arms[name])}")
    for before, after in zip(names, names[1:]):
        mean, low, high = change(approval[after] - approval[before])
        print(f"  approval, {after} less {before}: {mean:+.4f} [{low:+.4f}, {high:+.4f}]")
    r2 = next(read for name, read, *_ in OUTCOMES if name == "R2 re-elected when running")
    picks = picks_of(len(arms["off"]))
    for before, after in zip(names, names[1:]):
        low, high = interval(r2(arms[after], picks) - r2(arms[before], picks))
        print(f"  re-elected, {after} less {before}: {won[after] - won[before]:+.1%} [{low:+.1%}, {high:+.1%}]")
    for name in STRENGTHS:
        mean, low, high = change(recalls[name] - recalls["off"])
        print(f"  recalls, {name} less off: {mean:+.3f} [{low:+.3f}, {high:+.3f}]")
    held = {
        "E2 approval higher at every strength, rising": all(approval[a].mean() < approval[b].mean() for a, b in zip(names, names[1:])),
        "E3 re-elected higher at 0.65 than at 0.33 than off": won["off"] < won["low"] < won["survey"],
        "E4 terms lost lower at 0.65 than off": lost(arms["survey"]).mean() < lost(arms["off"]).mean(),
        "E5 recalls not higher at any strength": all(recalls[n].mean() <= recalls["off"].mean() for n in STRENGTHS),
    }
    for name, true in held.items():
        print(f"  {name}: {'held' if true else 'failed'}")


def gaps(arms: dict[str, list[Run]]) -> None:
    """Terms lost by the faithful president less by the follower, and how each strength changes that gap."""
    base = lost(arms["off"]) - lost(arms["follow-off"])
    for name in STRENGTHS:
        gap = lost(arms[name]) - lost(arms[f"follow-{name}"])
        mean, low, high = change(gap - base)
        print(f"  gap faithful less follower, off {base.mean():+.3f} | {name} {gap.mean():+.3f} | change {mean:+.3f} "
              f"[{low:+.3f}, {high:+.3f}]")


def read(folder: Path, first: int, seeds: int) -> None:
    arms = {arm: load(folder, arm, first, seeds) for arm in ARMS}
    print(f"scenario profile {PROFILE_VERSIONS['scenario']}, seeds {first}-{first + seeds - 1}")
    why: dict[str, list[str]] = {}
    for name, strength in STRENGTHS.items():
        assert any(a["yearly"] != b["yearly"] for a, b in zip(arms["off"], arms[name])), "the setting changed nothing"
        print(f"== {name} ({strength}), faithful president: off | on | on - off [95%] | verdict")
        why[name] = read_strength(arms["off"], arms[name])
        print(f"  {name}: " + ("passes" if not why[name] else "fails: " + "; ".join(why[name])))
    print("== expected effects and reported figures")
    effects(arms)
    gaps(arms)
    proposed = next((name for name in PROPOSABLE if not why[name]), None)
    print("== proposal: " + (f"{proposed} ({STRENGTHS[proposed]})" if proposed else "leave the setting off"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("step", choices=("run", "read"))
    parser.add_argument("--block", type=int, nargs=2, default=BLOCK, metavar=("FIRST", "SEEDS"))
    args = parser.parse_args()
    (run if args.step == "run" else read)(args.folder, *args.block)


if __name__ == "__main__":
    main()
