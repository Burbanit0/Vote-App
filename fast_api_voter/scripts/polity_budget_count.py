"""The counts behind docs/plan/polity/budget.md: how laws move the positions a budget would pay for, when a law moves
one down, how many citizens care, and what government there is when a budget would be voted. It reports; it decides
nothing, and it changes no run: it only reads the state around each bill and after each tick.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_budget_count.py [--first-seed 1] [--seeds 30]

Fixed before the first run: the rule-only scenario profile, 30 years, 100 citizens, 14 seats, seeds 1-30. A "cut" is
an enacted bill that lowers an area's policy value. A citizen "cares" about an area at a priority of 0.10 or more
(twice the mean of 20 issues), "cares a lot" at 0.15 or more, and "loses" by a cut when they also wanted more of it
than the policy before the cut, read as the law passes. "Government" is read on the first tick of each year after the
first legislature.

Added after the first run, to read how often a budget might be stopped: the share of bills enacted under each
government, the government being the one in office when the bill was first read, and how many of those not enacted
the president blocked. Then, after a second review: how many of the bills the sortition chamber reviewed it suspended.

These are counts of a society without a budget: the script turns it off, which the profile has on since version 23.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import dataclasses
import json
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity import run_polity_simulation as engine  # noqa: E402
from api.domain.polity.accountability import current_office_holders  # noqa: E402
from api.domain.polity.citizen import Office  # noqa: E402
from api.domain.polity.config import validate_config  # noqa: E402
from api.domain.polity.metrics import is_cohabitation  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402

TAX = 0
AREAS = {"public spending": 1, "welfare": 2, "healthcare": 10, "education": 11, "defence": 14}
CARES = {"care": 0.10, "care a lot": 0.15}


def government(coalition: tuple[int, ...] | None, president_party: int | None, vacant: bool) -> str:
    if vacant:
        return "no president"
    if coalition is None:
        return "no coalition"
    return "cohabitation" if is_cohabitation(president_party, list(coalition)) else "president's coalition"


def read_run(seed: int) -> dict[str, Any]:
    """One 30-year run: the first and last policy, every cut with who it hits, and the government each year."""
    seen: dict[str, Any] = {"start": None, "cuts": [], "raises": collections.Counter(), "government": collections.Counter()}
    seen["bills"], seen["chamber"] = {}, collections.Counter()
    read_bill = engine._read_bill

    def read(context: Any, state: Any, legislature: Any, president: Any, bill: Any, *, reading: int) -> None:
        under = government(legislature.coalition, president.party_affiliation, False)
        entry = seen["bills"].setdefault(bill.bill_id, {"under": under, "enacted": False})
        enacted, old = legislature.bills_enacted, legislature.policy
        read_bill(context, state, legislature, president, bill, reading=reading)
        entry["enacted"] |= legislature.bills_enacted > enacted
        for area, d in {**AREAS, "taxation": TAX}.items():
            before, after = old[d], legislature.policy[d]
            if after > before:
                seen["raises"][area] += 1
            elif after < before:
                hit = {
                    name: sum(c.issue_priorities[d] >= floor and c.issue_positions[d] > before for c in state.citizens) / len(state.citizens)
                    for name, floor in CARES.items()
                }
                seen["cuts"].append({"area": area, "size": before - after, **hit})

    def watch(context: Any, state: Any) -> None:
        legislature = state.legislature
        if seen["start"] is None:
            seen["start"] = legislature.policy
            seen["free lunch"] = sum(
                c.issue_positions[TAX] < legislature.policy[TAX] and c.issue_positions[1] > legislature.policy[1] for c in state.citizens
            ) / len(state.citizens)
            for name, floor in CARES.items():
                cared = [[c.issue_priorities[d] >= floor for d in AREAS.values()] for c in state.citizens]
                seen[f"{name}, one area"] = sum(map(sum, cared)) / (len(cared) * len(AREAS))
                seen[f"{name}, any area"] = sum(map(any, cared)) / len(cared)
        seen["end"] = legislature.policy
        if context.tick % context.config.run.ticks_per_year == 0 and legislature.seats is not None:
            holders = current_office_holders(state.citizens, Office.PRESIDENT)
            party = holders[0].party_affiliation if holders else None
            seen["government"][government(legislature.coalition, party, not holders)] += 1

    phases = engine.TICK_PHASES
    engine.TICK_PHASES, engine._read_bill = (*phases, watch), read
    try:
        with tempfile.TemporaryDirectory() as out:
            config = flagship_config(
                engine="deterministic", years=30, population=100, seats=14, seed=seed, output_dir=Path(out),
                max_batch_replays=0, provider=None, workers=1, profile="scenario",
            )
            config = dataclasses.replace(config, budget=dataclasses.replace(config.budget, enabled=False))
            validate_config(config)
            journal = engine.run_simulation(config, run_id="budget")
            for event in map(json.loads, journal.read_text().splitlines()):
                if event["event_type"] == "bill_blocked":
                    seen["bills"][event["payload"]["bill_id"]]["blocked"] = True
                elif event["event_type"] == "bill_reviewed":
                    seen["chamber"].update(reviewed=1, suspended=event["payload"]["veto"])
    finally:
        engine.TICK_PHASES, engine._read_bill = phases, read_bill
    return seen


def spread(values: list[float]) -> str:
    return f"median {statistics.median(values):+.2f} ({min(values):+.2f} to {max(values):+.2f})"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    args = parser.parse_args()
    with concurrent.futures.ProcessPoolExecutor() as pool:
        runs = list(pool.map(read_run, range(args.first_seed, args.first_seed + args.seeds)))
    n = len(runs)
    cuts = [c for r in runs for c in r["cuts"]]
    print(f"{n} runs")
    for area, d in {"taxation": TAX, **AREAS}.items():
        down = [c for c in cuts if c["area"] == area]
        print(f"{area}: change over 30 years {spread([r['end'][d] - r['start'][d] for r in runs])}; "
              f"raises {sum(r['raises'][area] for r in runs) / n:.1f} and cuts {len(down) / n:.1f} a run")
    spent = [statistics.mean(r["end"][d] - r["start"][d] for d in AREAS.values()) - (r["end"][TAX] - r["start"][TAX]) for r in runs]
    print(f"five areas' mean change minus taxation's: {spread(spent)}; runs above +0.05: {sum(v > 0.05 for v in spent)}, "
          f"below -0.05: {sum(v < -0.05 for v in spent)}")
    for name in CARES:
        print(f"citizens who {name} about a given area: {statistics.mean(r[f'{name}, one area'] for r in runs):.1%}; "
              f"about at least one of the five: {statistics.mean(r[f'{name}, any area'] for r in runs):.0%}")
    area_cuts = [c for c in cuts if c["area"] != "taxation"]
    print(f"cuts to the five areas: {len(area_cuts)}, {len(area_cuts) / n:.1f} a run, median size {statistics.median(c['size'] for c in area_cuts):.2f}")
    for name in CARES:
        print(f"citizens who {name} and lose by a cut: mean {statistics.mean(c[name] for c in area_cuts):.1%}, "
              f"highest {max(c[name] for c in area_cuts):.0%}")
    print(f"citizens wanting lower taxes and more public spending at the start: {statistics.mean(r['free lunch'] for r in runs):.0%}")
    years: collections.Counter[str] = sum((r["government"] for r in runs), collections.Counter())
    for state, count in years.most_common():
        print(f"{state}: {count}/{sum(years.values())} = {count / sum(years.values()):.0%} of years")
    chamber: collections.Counter[str] = sum((r["chamber"] for r in runs), collections.Counter())
    print(f"bills the sortition chamber suspended: {chamber['suspended']} of {chamber['reviewed']} reviewed")
    bills = [b for r in runs for b in r["bills"].values()]
    for under in sorted({b["under"] for b in bills}):
        enacted = [b["enacted"] for b in bills if b["under"] == under]
        blocked = sum(b.get("blocked", False) and not b["enacted"] for b in bills if b["under"] == under)
        print(f"bills enacted under {under}: {sum(enacted)}/{len(enacted)} = {sum(enacted) / len(enacted):.0%}, blocked by the president {blocked}")


if __name__ == "__main__":
    main()
