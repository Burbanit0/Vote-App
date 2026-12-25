"""The three realism readings of docs/plan/polity/realism-targets.md, on the rule-only scenario twin.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_realism.py [--first-seed 1] [--seeds 30]
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import json
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.config import validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_digest import build_digest  # noqa: E402
from api.domain.polity.run_polity_simulation import run_simulation  # noqa: E402


def read_run(seed: int) -> tuple[collections.Counter[str], float, int]:
    """One 30-year run: its counts, the change in presidential turnout, and the band checks it fails."""
    with tempfile.TemporaryDirectory() as out:
        config = flagship_config(
            engine="deterministic", years=30, population=100, seats=14, seed=seed, output_dir=Path(out),
            max_batch_replays=0, provider=None, workers=1, profile="scenario",
        )
        validate_config(config)
        journal = run_simulation(config, run_id="realism")
        events = [json.loads(line) for line in journal.read_text().splitlines()]
        trajectory = build_digest(journal, config, run_id="realism", outcome="completed", resume=False)["trajectory"]

    count: collections.Counter[str] = collections.Counter()
    bills: dict[int, bool] = {}
    holder: int | None = None
    served = 0
    declared: set[int] = set()
    for event in events:
        kind, payload = event["event_type"], event["payload"]
        if kind == "bill_proposed":
            bills[payload["bill_id"]] = False
        elif kind == "bill_enacted":
            bills[payload["bill_id"]] = True
        elif kind == "candidacy_declared":
            declared.add(event["citizen_id"])
        elif kind == "elected" and payload.get("office") == "president":
            winner = event["citizen_id"]
            if holder is not None and served < (config.institutions.president_term_limit or sys.maxsize):
                ran = holder in declared or winner == holder
                count["eligible"] += 1
                count["ran"] += ran
                count["won"] += winner == holder
            served = served + 1 if winner == holder else 1
            holder, declared = winner, set()
    count["bills"] = len(bills)
    count["enacted"] = sum(bills.values())

    turnout = [election["turnout"] for election in trajectory["elections"]]
    change = statistics.mean(turnout[-2:]) - statistics.mean(turnout[:2])
    return count, change, len(trajectory["plausibility_failed"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    args = parser.parse_args()
    total: collections.Counter[str] = collections.Counter()
    changes: list[float] = []
    in_band = 0
    with concurrent.futures.ProcessPoolExecutor() as pool:
        for count, change, failed in pool.map(read_run, range(args.first_seed, args.first_seed + args.seeds)):
            total.update(count)
            changes.append(change)
            in_band += failed == 0
    print(f"R1 executive bills enacted: {total['enacted']}/{total['bills']} = {total['enacted'] / total['bills']:.0%}")
    print(f"R2 eligible presidents re-elected when running: {total['won']}/{total['ran']} = {total['won'] / total['ran']:.0%}")
    print(f"   (reported) eligible presidents who run: {total['ran']}/{total['eligible']} = {total['ran'] / total['eligible']:.0%}")
    print(f"R3 turnout change, last two against first two presidential elections, median: {statistics.median(changes):+.3f}")
    print(f"   runs inside the plausibility band: {in_band}/{args.seeds}")


if __name__ == "__main__":
    main()
