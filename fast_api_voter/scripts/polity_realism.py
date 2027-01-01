"""The three realism readings of docs/plan/polity/realism-targets.md, on the rule-only scenario twin.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_realism.py [--first-seed 1] [--seeds 30]
       [--set legislation.coalition_discipline=true ...] [--out runs.json]

A run cut short by bankruptcy (ADR-053, only with a budget) counts its bills and elections up to the end, is left out of
R3 and is never inside the band (docs/plan/polity/budget-test.md).
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import dataclasses
import functools
import json
import statistics
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.config import PolityConfig, validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_digest import build_digest  # noqa: E402
from api.domain.polity.run_polity_simulation import run_simulation  # noqa: E402
from api.domain.polity.trajectory import PLAUSIBILITY_BAND  # noqa: E402


def with_settings(config: PolityConfig, settings: Sequence[str]) -> PolityConfig:
    """The config with each "section.field=value" set (value in JSON), for a test of settings no profile turns on."""
    for setting in settings:
        path, value = setting.split("=", 1)
        section, field = path.split(".")
        config = dataclasses.replace(config, **{section: dataclasses.replace(getattr(config, section), **{field: json.loads(value)})})
    return config


def count_events(
    events: Sequence[dict[str, Any]], contests: list[tuple[int, int, bool, bool]] | None = None,
) -> tuple[collections.Counter[str], list[float]]:
    """A journal's bills and re-elections, and the turnout of each legislative election. `contests`, when given, gets
    each election an eligible president faced: (the tick they were elected, the tick of that election, ran, won)."""
    count: collections.Counter[str] = collections.Counter()
    bills: dict[int, bool] = {}
    holder: int | None = None
    since = 0
    lame_duck = False  # the engine's own term-limit verdict on the holder
    declared: set[int] = set()
    turnout: list[float] = []
    for event in events:
        kind, payload = event["event_type"], event["payload"]
        if kind == "bill_proposed":
            bills[payload["bill_id"]] = False
        elif kind == "bill_enacted":
            bills[payload["bill_id"]] = True
        elif kind == "candidacy_declared":
            declared.add(event["citizen_id"])
        elif kind == "recalled" and payload.get("office") == "president":
            holder = None
        elif kind == "mandate_pledge_declared" and payload.get("office") == "president":
            lame_duck = bool(payload["lame_duck"])
        elif kind == "elected" and payload.get("office") == "president":
            winner = event["citizen_id"]
            if holder is not None and not lame_duck:
                ran, won = holder in declared or winner == holder, winner == holder
                count["eligible"] += 1
                count["ran"] += ran
                count["won"] += won
                if contests is not None:
                    contests.append((since, event["tick"], ran, won))
            holder, since, declared = winner, event["tick"], set()
        elif kind == "legislative_result":
            cast = sum(payload["votes"].values()) + payload["blank_count"]
            turnout.append(cast / (cast + payload.get("abstained", 0)))  # omitted when everyone votes
    count["bills"] = len(bills)
    count["enacted"] = sum(bills.values())
    return count, turnout


def turnout_change(turnout: Sequence[float]) -> float:
    """R3: legislative turnout, the last two elections against the first two."""
    return statistics.mean(turnout[-2:]) - statistics.mean(turnout[:2])


def read_run(settings: Sequence[str], seed: int) -> tuple[collections.Counter[str], float | None, list[str], float]:
    """One 30-year run: its counts, the change in legislative turnout (None for a run cut short), the band checks it
    fails, and the mean presidential turnout the band's turnout check reads."""
    with tempfile.TemporaryDirectory() as out:
        config = flagship_config(
            engine="deterministic", years=30, population=100, seats=14, seed=seed, output_dir=Path(out),
            max_batch_replays=0, provider=None, workers=1, profile="scenario",
        )
        config = with_settings(config, settings)
        validate_config(config)
        journal = run_simulation(config, run_id="realism")
        events = [json.loads(line) for line in journal.read_text().splitlines()]
        trajectory = build_digest(journal, config, run_id="realism", outcome="completed", resume=False)["trajectory"]

    count, turnout = count_events(events)

    cut_short = any(e["event_type"] == "society_ended" and e["tick"] < config.run.total_ticks for e in events)
    presidential = statistics.mean(row["turnout"] for row in trajectory["elections"])
    return count, None if cut_short else turnout_change(turnout), trajectory["plausibility_failed"], presidential


def share(part: int, whole: int) -> str:
    return f"{part}/{whole} = {part / whole:.0%}" if whole else "n/a"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--set", action="append", default=[], metavar="SECTION.FIELD=VALUE")
    parser.add_argument("--out", type=Path, help="one row per run, as JSON")
    args = parser.parse_args()
    total: collections.Counter[str] = collections.Counter()
    checks: collections.Counter[str] = collections.Counter()
    rows: list[dict[str, object]] = []
    changes: list[float] = []
    in_band = 0
    seeds = range(args.first_seed, args.first_seed + args.seeds)
    with concurrent.futures.ProcessPoolExecutor() as pool:
        for seed, (count, change, failed, presidential) in zip(seeds, pool.map(functools.partial(read_run, args.set), seeds)):
            total.update(count)
            checks.update(failed)
            if change is not None:
                changes.append(change)
                in_band += not failed
            rows.append({"seed": seed, **count, "r3": change, "failed": failed, "presidential_turnout": presidential})
    print(f"R1 executive bills enacted: {share(total['enacted'], total['bills'])}")
    print(f"R2 eligible presidents re-elected when running: {share(total['won'], total['ran'])}")
    print(f"   (reported) eligible presidents who run: {share(total['ran'], total['eligible'])}")
    print("R3 turnout change, last two against first two legislative elections, median: "
          + (f"{statistics.median(changes):+.3f}" if changes else "n/a"))
    if len(changes) < args.seeds:
        print(f"   runs cut short by bankruptcy: {args.seeds - len(changes)}/{args.seeds} (not in R3, not inside the band)")
    print(f"   runs inside the plausibility band: {in_band}/{args.seeds}")
    print("   runs failing each check: " + ", ".join(f"{name} {checks[name]}" for name in PLAUSIBILITY_BAND))
    if args.out:
        args.out.write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    main()
