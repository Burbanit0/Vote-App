"""The failure signs of docs/plan/polity/failure-signs.md, read on rule-only scenario runs, healthy and damaged.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_failure_signs.py [--first-seed 1] [--seeds 30] [--workers 8]
       [--set legislation.coalition_discipline=true ...]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import functools
import json
import statistics
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.config import PolityConfig, validate_config  # noqa: E402
from api.domain.polity.indexer import segment_terms  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_polity_simulation import run_simulation  # noqa: E402
from api.domain.polity.trajectory import camp_changes, office_summary, presidential_winners  # noqa: E402
from scripts.polity_realism import with_settings  # noqa: E402

YEARS = 30
FIRST_YEAR = 22  # signs 1 and 2 are averaged from this year to the last census
SPAN = 8  # years the law has had to move toward a citizen
GAP = 0.15
PROGRESS = 0.02
MIN_CAMP_CHANGES = 2  # sign 3's alarm (Huntington's two turnovers)


def read_signs(events: Sequence[Mapping[str, Any]], snapshots: Sequence[Mapping[str, Any]],
               ticks_per_year: int) -> dict[str, float]:
    """One run's readings, from its journal and yearly census."""
    law = {e["tick"] // ticks_per_year: e["payload"]["policy"] for e in events if e["event_type"] == "policy_status"}
    census: dict[int, list[Mapping[str, Any]]] = {}
    for row in snapshots:
        if row["year"] >= FIRST_YEAR:
            census.setdefault(row["year"], []).append(row)
    ignored, resigned, satisfied = [], [], []
    for year, rows in census.items():
        unheard_count = resigned_count = satisfied_count = 0
        for row in rows:
            priorities = row["issue_priorities"]
            issue = priorities.index(max(priorities))
            view = row["issue_positions"][issue]
            gap, before = abs(view - law[year][issue]), abs(view - law[year - SPAN][issue])
            unheard = gap > GAP and gap > before - PROGRESS
            stopped = row.get("engagement", "active") != "active"
            unheard_count += unheard
            resigned_count += stopped and unheard
            satisfied_count += stopped and not unheard
        ignored.append(unheard_count / len(rows))
        resigned.append(resigned_count / len(rows))
        satisfied.append(satisfied_count / len(rows))
    winners = presidential_winners(events)
    total_ticks = (max(row["year"] for row in snapshots) + 1) * ticks_per_year
    kinds = [e["event_type"] for e in events]
    stopped_at_end = [e["payload"]["disengaged"] + e["payload"]["exited"] for e in events if e["event_type"] == "engagement_updated"]
    return {
        "resigned": statistics.mean(resigned),
        "satisfied_silence": statistics.mean(satisfied),
        "ignored": statistics.mean(ignored),
        "camp_changes": camp_changes(winners, 0, total_ticks)["camp_changes"],
        "longest_hold": office_summary(segment_terms(events, total_ticks))["longest_hold"],
        # did the damage happen: not a sign
        "bills_enacted": kinds.count("bill_enacted"),
        "bills_proposed": kinds.count("bill_proposed"),
        "stopped_at_end": stopped_at_end[-1] if stopped_at_end else 0,
    }


def _radicalised(config: PolityConfig) -> PolityConfig:
    return dataclasses.replace(config, dynamics=dataclasses.replace(config.dynamics, radical_step=1.5))


def _no_law(config: PolityConfig) -> PolityConfig:
    # no override: the config refuses one at or under the majority ratio, and no bill passes to be blocked
    return dataclasses.replace(
        config, legislation=dataclasses.replace(config.legislation, assembly_majority_ratio=1.0, block_override_ratio=0.0))


def _no_term_limit(config: PolityConfig) -> PolityConfig:
    return dataclasses.replace(config, institutions=dataclasses.replace(config.institutions, president_term_limit=None))


def happened(name: str, runs: Sequence[Mapping[str, float]]) -> str:
    """What an arm did, to check that its damage took effect."""
    return (f"happened, {name}: {sum(r['bills_enacted'] for r in runs):.0f}/{sum(r['bills_proposed'] for r in runs):.0f} bills enacted,"
            f" {statistics.median(r['stopped_at_end'] for r in runs):.0f} stopped at the end (median),"
            f" {sum(r['longest_hold'] > 2 for r in runs)}/{len(runs)} runs with a hold over 2 terms")


# sign: the reading that carries its alarm, and the damage that should set it off
SIGNS: dict[str, tuple[str, Callable[[PolityConfig], PolityConfig]]] = {
    "1 withdrawn and unheard": ("resigned", _radicalised),
    "2 main issue ignored": ("ignored", _no_law),
    "3 no turnover": ("camp_changes", _no_term_limit),
}


def run_one(settings: Sequence[str], job: tuple[str, int]) -> dict[str, float]:
    """One 30-year run, healthy ("") or damaged for the named sign."""
    sign, seed = job
    with tempfile.TemporaryDirectory() as out:
        config = flagship_config(
            engine="deterministic", years=YEARS, population=100, seats=14, seed=seed, output_dir=Path(out),
            max_batch_replays=0, provider=None, workers=1, profile="scenario",
        )
        config = with_settings(config, settings)
        if sign:
            config = SIGNS[sign][1](config)
        validate_config(config)
        journal = run_simulation(config, run_id="signs")
        events = [json.loads(line) for line in journal.read_text().splitlines()]
        snapshots = [json.loads(line) for line in journal.with_name("snapshots.jsonl").read_text().splitlines()]
    return read_signs(events, snapshots, config.run.ticks_per_year)


def alarm_rule(reading: str, healthy: Sequence[float]) -> Callable[[float], bool]:
    """Turnover has its own threshold; the others alarm above the 95th percentile of healthy runs."""
    if reading == "camp_changes":
        return lambda value: value < MIN_CAMP_CHANGES
    threshold = statistics.quantiles(healthy, n=20, method="inclusive")[-1]
    return lambda value: value > threshold


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--set", action="append", default=[], metavar="SECTION.FIELD=VALUE")
    args = parser.parse_args()
    middle = args.first_seed + args.seeds
    first, fresh = range(args.first_seed, middle), range(middle, middle + args.seeds)
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        def arm(sign: str, seeds: range) -> list[dict[str, float]]:
            return list(pool.map(functools.partial(run_one, args.set), [(sign, seed) for seed in seeds]))

        healthy, check = arm("", first), arm("", fresh)
        print(happened("healthy", healthy))
        for sign, (reading, _) in SIGNS.items():
            damaged = arm(sign, first)
            print(happened(sign, damaged))
            alarms = alarm_rule(reading, [run[reading] for run in healthy])
            hit = sum(alarms(run[reading]) for run in damaged) / len(damaged)
            false = sum(alarms(run[reading]) for run in check) / len(check)
            medians = [statistics.median(run[reading] for run in runs) for runs in (healthy, check, damaged)]
            print(f"sign {sign}: {reading} median healthy {medians[0]:.3f} (fresh {medians[1]:.3f}), damaged {medians[2]:.3f};"
                  f" alarms in {hit:.0%} of damaged, {false:.0%} of fresh healthy:"
                  f" {'PASS' if hit >= 0.8 and false <= 0.1 else 'FAIL'}")
        for name in ("satisfied_silence", "longest_hold"):
            print(f"reported: {name} median healthy {statistics.median(run[name] for run in healthy):.3f}")


if __name__ == "__main__":
    main()
