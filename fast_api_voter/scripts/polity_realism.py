"""The three realism readings of docs/plan/polity/realism-targets.md, on the rule-only scenario twin.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_realism.py [--first-seed 1] [--seeds 30]
       [--set legislation.coalition_discipline=true ...]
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.config import PolityConfig, validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_digest import build_digest  # noqa: E402
from api.domain.polity.run_polity_simulation import run_simulation  # noqa: E402


def with_settings(config: PolityConfig, settings: Sequence[str]) -> PolityConfig:
    """The config with each "section.field=value" set (value in JSON), for a test of settings no profile turns on."""
    for setting in settings:
        path, value = setting.split("=", 1)
        section, field = path.split(".")
        config = dataclasses.replace(config, **{section: dataclasses.replace(getattr(config, section), **{field: json.loads(value)})})
    return config


def read_run(settings: Sequence[str], seed: int) -> tuple[collections.Counter[str], float, int]:
    """One 30-year run: its counts, the change in legislative turnout, and the band checks it fails."""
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

    count: collections.Counter[str] = collections.Counter()
    bills: dict[int, bool] = {}
    holder: int | None = None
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
                count["eligible"] += 1
                count["ran"] += holder in declared or winner == holder
                count["won"] += winner == holder
            holder, declared = winner, set()
        elif kind == "legislative_result":
            cast = sum(payload["votes"].values()) + payload["blank_count"]
            turnout.append(cast / (cast + payload.get("abstained", 0)))  # omitted when everyone votes
    count["bills"] = len(bills)
    count["enacted"] = sum(bills.values())

    change = statistics.mean(turnout[-2:]) - statistics.mean(turnout[:2])
    return count, change, len(trajectory["plausibility_failed"])


def share(part: int, whole: int) -> str:
    return f"{part}/{whole} = {part / whole:.0%}" if whole else "n/a"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--set", action="append", default=[], metavar="SECTION.FIELD=VALUE")
    args = parser.parse_args()
    total: collections.Counter[str] = collections.Counter()
    changes: list[float] = []
    in_band = 0
    with concurrent.futures.ProcessPoolExecutor() as pool:
        for count, change, failed in pool.map(functools.partial(read_run, args.set), range(args.first_seed, args.first_seed + args.seeds)):
            total.update(count)
            changes.append(change)
            in_band += failed == 0
    print(f"R1 executive bills enacted: {share(total['enacted'], total['bills'])}")
    print(f"R2 eligible presidents re-elected when running: {share(total['won'], total['ran'])}")
    print(f"   (reported) eligible presidents who run: {share(total['ran'], total['eligible'])}")
    print(f"R3 turnout change, last two against first two legislative elections, median: {statistics.median(changes):+.3f}")
    print(f"   runs inside the plausibility band: {in_band}/{args.seeds}")


if __name__ == "__main__":
    main()
