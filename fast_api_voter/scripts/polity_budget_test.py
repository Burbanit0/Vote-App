"""The budget test, as fixed in docs/plan/polity/budget-test.md before its first run: it runs the arms and reads them.

Usage (from fast_api_voter/, PYTHONHASHSEED=0):
    python scripts/polity_budget_test.py DIR run                  # off and the six settings, both blocks of seeds
    python scripts/polity_budget_test.py DIR read                 # their readings; writes DIR/base.txt, the setting proposed
    python scripts/polity_budget_test.py DIR run --sensitivity    # the five variations of the setting in DIR/base.txt
    python scripts/polity_budget_test.py DIR read                 # the same readings, then the variations

`--block FIRST SEEDS` replaces the two blocks, for a timing or a format check on seeds the test does not use.
A run is read once, from its journal; DIR/ARM-FIRST.json holds one row per seed.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import functools
import json
import statistics
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from polity_orient_read import BOOTSTRAP_SEED, OUTCOMES, RESAMPLES, Floats, Ints, Run, distance_reading, verdict  # noqa: E402
from polity_realism import count_events, turnout_change, with_settings  # noqa: E402
from api.domain.polity.budget import SPENDING_LINES, TAXATION  # noqa: E402
from api.domain.polity.config import validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_digest import build_digest  # noqa: E402
from api.domain.polity.run_polity_simulation import run_simulation  # noqa: E402

BLOCKS = [(1, 30), (4001, 200)]  # (first seed, seeds): the working block decides nothing, the last one decides
WORKERS = 4
ORDER = ("half-weak", "half-strong", "all-weak", "all-strong", "none-weak", "none-strong")  # the first that passes is proposed
COVERED = {"none": 0.0, "half": 0.5, "all": 1.0}
# every arm says what the scenario profile says for itself since version 23, so the script gives the test's arms there too
ARMS: dict[str, list[str]] = {"off": ["budget.enabled=false"]} | {
    arm: ["budget.enabled=true", f'budget.cut_reaction="{arm.split("-")[1]}"', f"budget.interest_covered={COVERED[arm.split('-')[0]]}",
          "budget.cohabitation_block=false"]
    for arm in ORDER
}
SENSITIVITY = {
    "share50": "budget.committed_share=0.5", "share85": "budget.committed_share=0.85",
    "slope05": "budget.interest_per_year_of_debt=0.005", "slope30": "budget.interest_per_year_of_debt=0.03",
    "block": "budget.cohabitation_block=true",
}
MAX_BANKRUPT = 0.10
DEBT_RANGE = (-1.25, 3.75)  # years of the starting budget: savings of 50% of GDP to a debt of 150%
WHOLE_RUN = ("turnout, president", "turnout, assembly", "parties (effective, by seats)", "R3 turnout change, median")


def settings_of(arm: str) -> list[str]:
    """`half-weak` or, for a variation of it, `half-weak+share50`."""
    base, _, variation = arm.partition("+")
    return ARMS[base] + ([SENSITIVITY[variation]] if variation else [])


def budget_readings(events: Sequence[dict[str, Any]], contests: Sequence[tuple[int, int, bool, bool]], ticks_per_year: int) -> Run:
    """What the budget did in one journal. A cut is read as the engine reads it: a spending line lower than where the
    judged record begins (here a president's election), the net move over the term."""
    # the opening policy, journaled by the legislation phase after the first election of the same tick
    lines = dict(enumerate(next(e for e in events if e["event_type"] == "policy_status")["payload"]["policy"]))
    at_election: dict[int, dict[int, float]] = {}
    proposed: dict[int, dict[str, Any]] = {}
    debt: float | None = None
    ruptures, elections, moves = 0, set(), []  # moves: (tick, what an enacted budget gave away, what it took)
    passed: dict[str, list[int]] = {f"{what}-{setter}": [0, 0] for what in ("budget", "bill") for setter in ("president", "government")}
    bill_setter: dict[int, str] = {}
    for event in events:
        kind, payload, tick = event["event_type"], event["payload"], event["tick"]
        # a self-check with the budget on (off, ordinary laws move these lines): the lines rebuilt from the budgets
        if kind == "policy_status" and debt is not None:
            assert all(abs(lines[d] - payload["policy"][d]) < 1e-9 for d in (TAXATION, *SPENDING_LINES)), tick
        elif kind == "budget_status":
            debt = payload["debt"]
        elif kind == "elected" and payload.get("office") == "president":
            at_election[tick] = dict(lines)
            elections.add(tick)
        elif kind == "coalition_ruptured":
            ruptures += 1
        elif kind == "bill_proposed":
            bill_setter[payload["bill_id"]] = payload["agenda_setter"]
            passed[f"bill-{payload['agenda_setter']}"][1] += 1
        elif kind == "bill_enacted":
            passed[f"bill-{bill_setter[payload['bill_id']]}"][0] += 1
        elif kind == "budget_proposed":
            proposed[payload["bill_id"]] = payload
        elif kind == "budget_voted":
            budget = proposed[payload["bill_id"]]
            enacted = bool(payload["passed"]) and not payload.get("blocked")
            if budget["dimensions"]:  # one that moves nothing has nothing to pass
                count = passed[f"budget-{budget['agenda_setter']}"]
                count[0] += enacted
                count[1] += 1
            steps = {d: new - old for d, old, new in zip(budget["dimensions"], budget["status_quo"], budget["proposal"])} if enacted else {}
            lines.update({d: lines[d] + step for d, step in steps.items()})
            given = sum(steps.get(d, 0.0) for d in SPENDING_LINES) - steps.get(TAXATION, 0.0)
            taken = sum(max(0.0, -steps.get(d, 0.0)) for d in SPENDING_LINES) + max(0.0, steps.get(TAXATION, 0.0))
            moves.append((tick, given, taken))
    terms = [
        [sum(max(0.0, at_election[start][d] - at_election[end][d]) for d in SPENDING_LINES), ran, won]
        for start, end, ran, won in contests
    ]
    before = [given for tick, given, _ in moves if tick + ticks_per_year in elections]
    other = [given for tick, given, _ in moves if tick + ticks_per_year not in elections]
    return {
        "debt": debt, "ruptures": ruptures, "terms": terms, "passed": passed, "taken": sum(taken for _, _, taken in moves),
        "gift": statistics.mean(before) - statistics.mean(other) if before and other else 0.0,
    }


def read_run(settings: Sequence[str], seed: int) -> Run:
    with tempfile.TemporaryDirectory() as out:
        config = flagship_config(
            engine="deterministic", years=30, population=100, seats=14, seed=seed, output_dir=Path(out),
            max_batch_replays=0, provider=None, workers=1, profile="scenario",
        )
        config = with_settings(config, settings)
        validate_config(config)
        journal = run_simulation(config, run_id="budget-test")
        events = [json.loads(line) for line in journal.read_text().splitlines()]
        trajectory = build_digest(journal, config, run_id="budget-test", outcome="completed", resume=False)["trajectory"]
    contests: list[tuple[int, int, bool, bool]] = []
    count, turnout = count_events(events, contests)
    ended = next((e["tick"] for e in events if e["event_type"] == "society_ended"), None)
    cut_short = ended is not None and ended < config.run.total_ticks
    per_year = config.run.ticks_per_year
    return {
        "seed": seed, "ended": None if ended is None else ended // per_year, "cut_short": cut_short,
        "years": (config.run.total_ticks if ended is None else ended) / per_year,
        "eligible": 0, "ran": 0, "won": 0, **count,
        "r3": None if cut_short else turnout_change(turnout),
        "failed": trajectory["plausibility_failed"], "inside": not (trajectory["plausibility_failed"] or cut_short),
        "turnout": statistics.mean(p["turnout"] for p in trajectory["elections"]),
        "assembly_turnout": statistics.mean(turnout),
        "parties": statistics.mean(v for v in trajectory["yearly"]["enp_seats"] if v is not None),
        "yearly": trajectory["yearly"], "archetype": trajectory["archetype"],
        **budget_readings(events, contests, per_year),
    }


def run(folder: Path, arms: Sequence[str], blocks: Sequence[tuple[int, int]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        for arm in arms:
            for first, seeds in blocks:
                rows = list(pool.map(functools.partial(read_run, settings_of(arm)), range(first, first + seeds)))
                (folder / f"{arm}-{first}.json").write_text(json.dumps(rows) + "\n")
                print(arm, f"seeds {first}-{first + seeds - 1} done", flush=True)


# ── the reading ────────────────────────────────────────────────────────────


def picks_of(n: int) -> Ints:
    return np.random.default_rng(BOOTSTRAP_SEED).integers(n, size=(RESAMPLES, n))


def interval(values: Floats) -> tuple[float, float]:
    low, high = np.nanpercentile(values, [2.5, 97.5])
    return float(low), float(high)


def ratio(runs: list[Run], picks: Ints, part: Any, whole: Any) -> tuple[float, Floats]:
    """sum(part) / sum(whole) over the runs, and the same for each resample."""
    parts, wholes = (np.array([f(r) for r in runs], dtype=float) for f in (part, whole))
    with np.errstate(invalid="ignore", divide="ignore"):
        return float(parts.sum() / wholes.sum()), parts[picks].sum(axis=1) / wholes[picks].sum(axis=1)


def against_off(off: list[Run], on: list[Run]) -> dict[str, str]:
    """Every reading of an arm against the budget off, printed; returns the verdicts."""
    said: dict[str, str] = {}
    alive = [i for i, r in enumerate(on) if not r["cut_short"]]
    for name, read, margin, target, percent in OUTCOMES:
        a_runs, b_runs = ([off[i] for i in alive], [on[i] for i in alive]) if name in WHOLE_RUN else (off, on)
        if len(a_runs) < 2:
            continue
        everyone, picks = np.arange(len(a_runs))[None, :], picks_of(len(a_runs))
        a, b = (float(read(runs, everyone)[0]) for runs in (a_runs, b_runs))
        low, high = interval(read(b_runs, picks) - read(a_runs, picks))
        away = [max(target[0] - v, v - target[1], 0.0) for v in (a, b)] if target else None
        said[name] = verdict(low, high, margin, away[0] - away[1] if away else None)
        if name.startswith("R2") and said[name] == "better" and said.get("eligible presidents who run") == "lower":
            said[name] = "does not count: fewer eligible presidents run"
        scale, unit = (100, "%") if percent else (1, "")
        print(f"  {name:32} {a * scale:8.3f}{unit} | {b * scale:8.3f}{unit} | {(b - a) * scale:+.3f} "
              f"[{low * scale:+.3f}, {high * scale:+.3f}] | {said[name]}" + (f" ({len(a_runs)} runs)" if len(a_runs) < len(off) else ""))
    if len(alive) >= 2:
        a_runs, b_runs = [off[i] for i in alive], [on[i] for i in alive]
        held = [sum("turnout" not in r["failed"] for r in runs) for runs in (a_runs, b_runs)]
        meets = [3 * k >= 2 * len(alive) for k in held]
        said["turnout check"] = "worse" if meets == [True, False] else "better" if meets == [False, True] else "counts only"
        print(f"  turnout check, runs inside       {held[0]}/{len(alive)} | {held[1]}/{len(alive)} | {said['turnout check']}")
        means, change = distance_reading(a_runs, b_runs, picks_of(len(alive)))
        low, high = interval(change)
        said["variety"] = verdict(low, high, 0.10, means[1] - means[0])
        print(f"  distance between runs            {means[0]:.3f} | {means[1]:.3f} | {means[1] / means[0] - 1:+.1%} "
              f"[{low:+.1%}, {high:+.1%}] | {said['variety']} (worse: more alike)")
    for label, runs in (("off", off), ("on", on)):
        labels = [r["archetype"] for r in runs]
        print(f"  labels, {label}: " + ", ".join(f"{name} {labels.count(name)}" for name in sorted(set(labels))))
    return said


def targets_met(runs: list[Run]) -> set[str]:
    alive = [r for r in runs if not r["cut_short"]]
    everyone = np.arange(len(runs))[None, :]
    met = set()
    for name, read, _, target, _ in OUTCOMES:
        if target and name.startswith("R"):
            of = alive if name in WHOLE_RUN else runs
            value = float(read(of, everyone if of is runs else np.arange(len(of))[None, :])[0]) if of else float("nan")
            if target[0] <= value <= target[1]:
                met.add(name)
    return met


def met_in_every(blocks_rows: list[list[Run]]) -> set[str]:
    met = [targets_met(runs) for runs in blocks_rows]
    return met[0].intersection(*met[1:])


def money(runs: list[Run], nothing_covered: bool) -> tuple[float, float]:
    """Share bankrupt and share with a believable debt, printed with what else is read off the money."""
    n = len(runs)
    ended = [r["ended"] for r in runs if r["ended"] is not None]
    low, high = interval(np.array([r["ended"] is not None for r in runs], dtype=float)[picks_of(n)].mean(axis=1))
    debts = [r["debt"] for r in runs if not r["cut_short"]]  # a year-30 bankruptcy lived all its years
    inside = sum(DEBT_RANGE[0] <= d <= DEBT_RANGE[1] for d in debts) / n
    print(f"  bankrupt within 30 years         {len(ended)}/{n} = {len(ended) / n:.1%} [{low:.1%}, {high:.1%}]"
          + (f"; year, median {statistics.median(ended):g} ({min(ended)} to {max(ended)})" if ended else ""))
    print(f"  debt believable at year 30       {inside:.1%} of runs ({DEBT_RANGE[0]} to {DEBT_RANGE[1]} years of budget)")
    if len(debts) >= 2:
        p10, p50, p90 = np.percentile(debts, [10, 50, 90])
        print(f"  debt at year 30, p10/median/p90  {p10:+.2f} / {p50:+.2f} / {p90:+.2f} (E9: width {p90 - p10:.2f}, held from 0.25)")
    up = (sum(d > 0 for d in debts) + n - len(debts)) / n  # a run cut short ends in debt
    drift = " (E3, a drift: outside 20% to 80%)" if nothing_covered and not 0.2 <= up <= 0.8 else ""
    print(f"  runs ending in debt              {up:.0%}{drift}")
    return len(ended) / n, inside


def said_of(low: float, high: float) -> str:
    """The verdict of a difference of two shares, margin 10 points; none when one side holds nothing."""
    return verdict(low, high, 0.10) if np.isfinite([low, high]).all() else "n/a"


def budgets(runs: list[Run]) -> None:
    """E2 (who passes what), E6 (are cuts punished) and E8 (gifts before an election)."""
    picks = picks_of(len(runs))
    for key in ("budget-president", "budget-government", "bill-president", "bill-government"):
        share, _ = ratio(runs, picks, lambda r: r["passed"][key][0], lambda r: r["passed"][key][1])
        print(f"  {key.replace('-', 's drafted by the ', 1):40} enacted {share:.1%} (n={sum(r['passed'][key][1] for r in runs)})")
    low, high = interval(
        ratio(runs, picks, lambda r: r["passed"]["budget-president"][0], lambda r: r["passed"]["budget-president"][1])[1]
        - ratio(runs, picks, lambda r: r["passed"]["budget-government"][0], lambda r: r["passed"]["budget-government"][1])[1])
    print(f"  E2 budgets, president less government: [{low * 100:+.1f}, {high * 100:+.1f}] points "
          f"({said_of(low, high)})")
    gap, gaps = cut_gap(runs, picks)
    low, high = interval(gaps)
    print(f"  E6 re-elected, deeper cuts less the others: {gap * 100:+.1f} [{low * 100:+.1f}, {high * 100:+.1f}] points "
          f"({said_of(low, high)})")
    gift = np.array([r["gift"] for r in runs])
    low, high = interval(gift[picks].mean(axis=1))
    print(f"  E8 given away before an election, less other years: {gift.mean():+.3f} [{low:+.3f}, {high:+.3f}] (reported)")


def cut_gap(runs: list[Run], picks: Ints) -> tuple[float, Floats]:
    """Among presidents who ran again, the share re-elected after a term that cut more than the arm's median term,
    less that of the others."""
    cuts = [cut for r in runs for cut, ran, _ in r["terms"] if ran]
    median = statistics.median(cuts) if cuts else 0.0
    shares = []
    for deeper in (True, False):
        def of(r: Run, deeper: bool = deeper) -> list[bool]:
            return [won for cut, ran, won in r["terms"] if ran and (cut > median + 1e-9) == deeper]
        shares.append(ratio(runs, picks, lambda r: sum(of(r)), lambda r: len(of(r))))
    return shares[0][0] - shares[1][0], shares[0][1] - shares[1][1]


def per_year(runs: list[Run], key: str) -> Floats:
    return np.array([r[key] / r["years"] for r in runs], dtype=float)


def more(name: str, a: list[Run], b: list[Run], key: str) -> None:
    """Is `key` per year higher in `b` than in `a`, seed by seed?"""
    change = per_year(b, key) - per_year(a, key)
    low, high = interval(change[picks_of(len(change))].mean(axis=1))
    said = "higher" if low > 0 else "lower" if high < 0 else "cannot tell"
    print(f"  {name:44} {change.mean():+.4f} [{low:+.4f}, {high:+.4f}] | {said}")


def load(folder: Path, arm: str, first: int, seeds: int) -> list[Run]:
    rows: list[Run] = json.loads((folder / f"{arm}-{first}.json").read_text())
    assert [r["seed"] for r in rows] == list(range(first, first + seeds)), f"{arm}: not the seeds of the block"
    return rows


def guards(verdicts: dict[str, str], bankrupt: float, inside: float, lost: set[str]) -> list[str]:
    """The guards of the page that a setting fails on the deciding block."""
    return [
        reason for reason, fails in (
            (f"bankrupt in {bankrupt:.1%} of runs", bankrupt > MAX_BANKRUPT),
            (f"debt believable in {inside:.1%} of runs", 3 * inside < 2),
            ("worse: " + ", ".join(k for k, v in verdicts.items() if v == "worse"), "worse" in verdicts.values()),
            ("loses a target: " + ", ".join(sorted(lost)), bool(lost)),
        ) if fails
    ]


def read(folder: Path, blocks: Sequence[tuple[int, int]]) -> None:
    arms: dict[str, list[list[Run]]] = {arm: [load(folder, arm, *block) for block in blocks] for arm in ARMS}
    off_met = met_in_every(arms["off"])
    passes: list[str] = []
    for arm in ORDER:
        verdicts: dict[str, str] = {}
        bankrupt = inside = 0.0
        for (first, seeds), off, on in zip(blocks, arms["off"], arms[arm]):
            print(f"== {arm}, seeds {first}-{first + seeds - 1}: off | on | on - off [95%] | verdict")
            assert any(a["yearly"] != b["yearly"] for a, b in zip(off, on)), "the budget changed nothing"
            verdicts, (bankrupt, inside) = against_off(off, on), money(on, arm.startswith("none"))  # the last block stays
            budgets(on)
        lost = off_met - met_in_every(arms[arm])
        failed = guards(verdicts, bankrupt, inside, lost)
        print(f"  {arm}: " + ("passes every guard" if not failed else "fails: " + "; ".join(failed)))
        passes += [] if failed else [arm]

    deciding = {arm: runs[-1] for arm, runs in arms.items()}
    print("== expected effects, on the deciding block")
    for reaction in ("weak", "strong"):
        none, half, whole = (deciding[f"{c}-{reaction}"] for c in COVERED)
        more(f"E4 cuts and tax rises, {reaction}: half less none", none, half, "taken")
        more(f"E4 cuts and tax rises, {reaction}: all less half", half, whole, "taken")
        more(f"E7 coalitions broken, {reaction}: all less none", none, whole, "ruptures")
    for covered in COVERED:
        picks = picks_of(len(deciding["off"]))
        weak, strong = (cut_gap(deciding[f"{covered}-{r}"], picks) for r in ("weak", "strong"))
        low, high = interval(strong[1] - weak[1])
        said = "strong punishes cuts more" if high < 0 else "no visible difference" if -0.05 <= low and high <= 0.05 else "cannot tell"
        said = said if np.isfinite([low, high]).all() else "n/a"
        print(f"  E6 {covered}: strong gap less weak gap {(strong[0] - weak[0]) * 100:+.1f} [{low * 100:+.1f}, {high * 100:+.1f}] | {said}")

    base = passes[0] if passes else ORDER[0]
    print("== proposed: " + (base if passes else f"none, leave the budget off (variations run around {base})"))
    (folder / "base.txt").write_text(base + "\n")

    varied = [f"{base}+{v}" for v in SENSITIVITY]
    if not (folder / f"{varied[0]}-{blocks[-1][0]}.json").exists():
        return
    first, seeds = blocks[-1]
    for arm in varied:
        runs = load(folder, arm, first, seeds)
        print(f"== {arm}: off | on | on - off [95%] | verdict (changes nothing about the proposal)")
        verdicts, (bankrupt, inside) = against_off(deciding["off"], runs), money(runs, base.startswith("none"))
        budgets(runs)
        label = "E5 " if "+share" in arm else ""
        more(label + "cuts and tax rises, this less the base", deciding[base], runs, "taken")
        failed = guards(verdicts, bankrupt, inside, targets_met(deciding["off"]) - targets_met(runs))  # this block alone
        print(f"  {arm}: " + ("passes every guard" if not failed else "fails: " + "; ".join(failed)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("step", choices=("run", "read"))
    parser.add_argument("--sensitivity", action="store_true")
    parser.add_argument("--block", type=int, nargs=2, action="append", metavar=("FIRST", "SEEDS"))
    args = parser.parse_args()
    blocks = [(first, seeds) for first, seeds in args.block] if args.block else BLOCKS
    if args.step == "read":
        read(args.folder, blocks)
    elif args.sensitivity:
        base = (args.folder / "base.txt").read_text().strip()
        run(args.folder, [f"{base}+{v}" for v in SENSITIVITY], blocks[-1:])
    else:
        run(args.folder, list(ARMS), blocks)


if __name__ == "__main__":
    main()
