"""The reading of the first comparison between rule runs and model runs, as fixed in
docs/plan/polity/first-comparison.md before its first run.

Usage (from fast_api_voter/):  python scripts/polity_compare_read.py RULE_DIR [AI_DIR --ai-runs N] [--random RANDOM_DIR]

RULE_DIR holds the runs of seeds 3001 to 3200, AI_DIR the model runs of seeds 3001 upward, all made by
run_polity_flagship.py with --compare. Without AI_DIR: the rule figures, and how far a group of 3, 5 or 10 rule runs
strays from them; the smallest gap that many model runs could show is that or the margin, whichever is larger.
RANDOM_DIR is the third arm, leaders who choose at random (--random-leaders), on the seeds of RULE_DIR: it is set
beside the rule runs with no verdict, and the model runs are read against it as they are against the rule runs.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from polity_initiatives import read_initiatives  # noqa: E402
from polity_realism import count_events  # noqa: E402
from api.domain.polity.trajectory import FEATURES, diversity, pairwise_distances  # noqa: E402

FIRST_SEED, RULE_RUNS, LAST_TICK = 3001, 200, 120
GROUPS, GROUP_SEED = 10_000, 20261230
# name, numerator, denominator (a run's row holds both), margin, shown as a percentage
READINGS = (
    ("bills passed", "enacted", "bills", 0.05, True),
    ("turnout, president", "turnout", "one", 0.02, True),
    ("turnout, assembly", "assembly_turnout", "one", 0.02, True),
    ("parties (effective, by seats)", "parties", "one", 0.25, False),
    ("re-elected when running", "won", "ran", 0.05, True),
    ("eligible presidents who run", "ran", "eligible", 0.05, True),
    ("runs inside the band", "inside", "one", 0.10, True),
)
VARIETY_MARGIN = 0.10
# legitimacy is partly approval, which the two sides' journalists and presidents shape differently by construction
VARIETY_FEATURES = tuple(f for f in FEATURES if f != "legitimacy")
Run = dict[str, Any]
Floats = npt.NDArray[np.float64]


def verdict(gap: float, same_seeds_gap: float, low: float, high: float, margin: float) -> str:
    """`gap`: model figure minus rule figure. `low`, `high`: the 2.5 and 97.5 percentiles of that gap when the "model"
    runs are a group of rule runs. `same_seeds_gap`: the gap against the rule runs of the model runs' own seeds."""
    if (gap < low or gap > high) and abs(gap) > margin and gap * same_seeds_gap > 0:
        return "higher" if gap > 0 else "lower"
    if abs(gap) <= margin and (high - low) / 2 <= margin:
        return "no visible difference"
    return "not told apart"


def read_run(journal: Path) -> Run:
    """One finished run, from its journal, digest, config and metadata."""
    events = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
    digest, config, meta = (
        json.loads(journal.with_name(name).read_text(encoding="utf-8"))
        for name in ("digest.json", "config.json", "run_metadata.json")
    )
    records = [meta, *meta.get("resumes", [])]  # a resumed run records the code of each start
    count, assembly = count_events(events)
    trajectory = digest["trajectory"]
    return {
        "seed": config["run"]["seed"], "journal": journal, "events": events, "one": 1,
        "ai": config["llm"]["enabled"], "label": config["run"]["run_label"],
        "shas": {r["git_sha"] for r in records}, "clean": all(r["git_dirty"] is False for r in records), "done": digest["outcome"] == "completed" and events[-1]["tick"] == LAST_TICK,
        "forum": config["agents"]["forum"], "seats": config["sortition_chamber"]["seats"],
        "fallbacks": digest["llm_fallbacks"], "enacted": count["enacted"], "bills": count["bills"],
        "won": count["won"], "ran": count["ran"], "eligible": count["eligible"],
        "presidential": [(e["tick"], e["turnout"]) for e in trajectory["elections"]],
        "turnout": statistics.mean(e["turnout"] for e in trajectory["elections"]),
        "assembly_turnout": statistics.mean(assembly),
        "parties": statistics.mean(v for v in trajectory["yearly"]["enp_seats"] if v is not None),
        "inside": int(not trajectory["plausibility_failed"]), "failed": trajectory["plausibility_failed"],
        "yearly": trajectory["yearly"], "archetype": trajectory["archetype"],
    }


def comparable(run: Run, side: str) -> bool:
    """Finished, made from committed code, on the side's engine and with the comparison setup: 100 citizens, 15 seats,
    the forum wherever a turn is taken ("model" and "random", which share every setting)."""
    turns = side != "rule"
    sound = run["done"] and run["clean"]
    label = "compare-random-30y-p100" if side == "random" else "compare-30y-p100"
    setup = run["label"] == label and run["seats"] == 15 and run["forum"] == turns
    return bool(sound and run["ai"] == turns and setup)


def load(folder: Path, side: str) -> list[Run]:
    """A side's runs, by seed, after the checks that make them comparable."""
    runs = sorted((read_run(p) for p in folder.rglob("events.jsonl")), key=lambda r: int(r["seed"]))
    expected = list(range(FIRST_SEED, FIRST_SEED + (len(runs) if side == "model" else RULE_RUNS)))
    seeds = [r["seed"] for r in runs]
    if not runs or seeds != expected:
        raise SystemExit(f"{folder}: seeds {seeds}, expected {FIRST_SEED} upward, {len(expected)} runs")
    for run in runs:
        if not comparable(run, side):
            raise SystemExit(f"{run['journal']}: unfinished, uncommitted code, or not this side of the comparison setup")
    return runs


def figure(runs: Sequence[Run], picks: npt.NDArray[np.intp], num: str, den: str) -> Floats:
    """sum(num) / sum(den) over each row of picked runs; nan where nothing could happen."""
    top, bottom = (np.array([r[key] for r in runs], dtype=float)[picks].sum(axis=1) for key in (num, den))
    out: Floats = np.divide(top, bottom, out=np.full_like(top, np.nan), where=bottom > 0)
    return out


def groups_of(size: int) -> npt.NDArray[np.intp]:
    rng = np.random.default_rng(GROUP_SEED)
    return np.array([rng.choice(RULE_RUNS, size, replace=False) for _ in range(GROUPS)])


def distances(rule: Sequence[Run], ai: Sequence[Run]) -> Floats:
    """The distance between every two runs of both sides, standardised together (rule runs first)."""
    series = {f"{i:04d}": r["yearly"] for i, r in enumerate((*rule, *ai))}
    pairs = pairwise_distances(series, VARIETY_FEATURES)
    matrix = np.zeros((len(series), len(series)))
    for (a, b), value in pairs.items():
        matrix[int(a), int(b)] = matrix[int(b), int(a)] = value
    return matrix


def mean_distance(matrix: Floats, picks: Sequence[int] | npt.NDArray[np.intp]) -> float:
    n = len(picks)
    return float(matrix[np.ix_(picks, picks)].sum() / (n * (n - 1)))


def line(name: str, percent: bool, values: Sequence[float]) -> str:
    scale, unit = (100, "%") if percent else (1, "")
    return f"  {name:30}" + " ".join(f"{v * scale:+8.2f}{unit}" for v in values)


def rule_only(rule: list[Run], side: str = "rule") -> None:
    print(f"{side} runs: {len(rule)}. Figure, then the smallest gap that 3, 5 and 10 model runs could show")
    everyone = np.arange(len(rule))[None, :]
    matrix = distances(rule, [])
    sizes = [groups_of(n) for n in (3, 5, 10)]
    for name, num, den, margin, percent in READINGS:
        value = figure(rule, everyone, num, den)[0]
        halves = [np.diff(np.nanpercentile(figure(rule, picks, num, den), [2.5, 97.5]))[0] / 2 for picks in sizes]
        print(line(name, percent, [value, *(max(half, margin) for half in halves)]))
    full = mean_distance(matrix, range(len(rule)))
    halves = [
        np.diff(np.percentile([mean_distance(matrix, p) / full for p in picks], [2.5, 97.5]))[0] / 2 for picks in sizes
    ]
    print(line("distance between runs (ratio)", True, [1.0, *(max(half, VARIETY_MARGIN) for half in halves)]))


def spread(runs: Sequence[Run], num: str, den: str) -> float:
    """The standard deviation between runs of a reading's per-run value."""
    return float(np.std([r[num] / r[den] for r in runs if r[den]], ddof=1))


def print_chance(rule: list[Run], random: list[Run]) -> None:
    """The third arm beside the rule runs: what the model side's settings do to a society when its choices are drawn at
    random (free leaders, forum, journalist; and no budget). No verdict."""
    print("\nrandom leaders against the rule, not read by a verdict: random | rule | gap")
    everyone = np.arange(len(rule))[None, :]
    for name, num, den, _, percent in READINGS:
        chance, base = (float(figure(side, everyone, num, den)[0]) for side in (random, rule))
        print(line(name, percent, [chance, base, chance - base]))
    matrix = distances(rule, random)
    ratio = mean_distance(matrix, range(len(rule), len(matrix))) / mean_distance(matrix, range(len(rule))) - 1
    print(line("distance between runs", True, [ratio, 0.0, ratio]))
    print_acts("random", random)


def print_acts(label: str, runs: Sequence[Run]) -> None:
    """How often a side's leaders acted, per run: the random ones are meant to act about as often as the model."""
    acts = [read_initiatives(r["journal"])["initiatives"] for r in runs]
    means = ", ".join(f"{name.replace('_', ' ')} {statistics.mean(len(a[name]) for a in acts):.1f}" for name in acts[0])
    print(f"  {label}, per run: {means}; {sum(r['fallbacks'] for r in runs)} failed turns in all")


def print_readings(rule: list[Run], ai: list[Run], same: list[Run], base_name: str = "rule") -> None:
    n = len(ai)
    picks, everyone, ours = groups_of(n), np.arange(len(rule))[None, :], np.arange(n)[None, :]
    changed = sum(bool(read_initiatives(r["journal"])["rule_changes"]) for r in ai)
    print(f"{n} model runs against {len(rule)} {base_name} runs; the rules changed in {changed} of the {n} model runs.")
    print(f"model | {base_name} | {base_name}, same seeds | gap | 95% of {base_name} groups")
    for name, num, den, margin, percent in READINGS:
        model, base, paired = (
            float(figure(side, rows, num, den)[0]) for side, rows in ((ai, ours), (rule, everyone), (same, ours))
        )
        low, high = (float(v) for v in np.nanpercentile(figure(rule, picks, num, den) - base, [2.5, 97.5]))
        said = "nothing to read" if np.isnan(model - paired) else verdict(model - base, model - paired, low, high, margin)
        if said in ("higher", "lower") and spread(ai, num, den) > 2 * spread(rule, num, den):
            said += f", a lead only: the model runs spread more than twice as much as the {base_name} runs"
        print(f"{line(name, percent, [model, base, paired, model - base, low, high])} | {said}")


def print_variety(rule: list[Run], ai: list[Run], same: list[Run]) -> None:
    n = len(ai)
    matrix = distances(rule, ai)
    full = mean_distance(matrix, range(len(rule)))
    model = mean_distance(matrix, range(len(rule), len(rule) + n)) / full - 1
    paired = mean_distance(matrix, [r["seed"] - FIRST_SEED for r in same]) / full - 1
    ratios = [mean_distance(matrix, p) / full - 1 for p in groups_of(n)]
    low, high = (float(v) for v in np.percentile(ratios, [2.5, 97.5]))
    said = verdict(model, model - paired, low, high, VARIETY_MARGIN)
    print(f"{line('distance between runs', True, [model, 0.0, paired, model, low, high])} | {said}  (higher: more varied)")


def print_spread(rule: list[Run], ai: list[Run]) -> None:
    print("\nnot read by a verdict: the spread between runs (standard deviation), model | rule")
    for name, num, den, _, percent in READINGS:
        print(line(name, percent, [spread(side, num, den) for side in (ai, rule)]))
    for label, side in (("model", ai), ("rule", rule)):
        labels = diversity({str(r["seed"]): r["archetype"] for r in side}, {})
        failing = Counter(name for r in side for name in r["failed"])
        print(f"  {label}: labels {labels['archetypes']}; band checks failed {dict(failing)}")


def window_line(label: str, run: Run, window: range) -> str:
    """The bills proposed in `window`, whenever they passed, and the turnout of its elections."""
    proposed, enacted = (
        {e["payload"]["bill_id"] for e in run["events"] if e["event_type"] == kind and e["tick"] in ticks}
        for kind, ticks in (("bill_proposed", window), ("bill_enacted", range(LAST_TICK + 1)))
    )
    _, assembly = count_events([e for e in run["events"] if e["tick"] in window])
    president = [t for at, t in run["presidential"] if at in window]
    turnouts = (f"{statistics.mean(t):.1%}" if t else "no election" for t in (president, assembly))
    return (f"{label:5} bills passed {len(proposed & enacted)}/{len(proposed)}; turnout, president {next(turnouts)}, "
            f"assembly {next(turnouts)}")


def campaigns_won(run: Run, campaigns: Sequence[Run]) -> int:
    """How many campaigns were run by the winner of that election (the journal gives a campaign no outcome)."""
    winners = {
        (e["tick"], e["citizen_id"])
        for e in run["events"] if e["event_type"] == "elected" and e["payload"].get("office") == "president"
    }
    return sum((row["tick"], row["citizen_id"]) in winners for row in campaigns)


def print_each_run(rule: list[Run], ai: list[Run]) -> None:
    print("\nmodel runs one by one: fallbacks; campaigns; the first change of the rules; before and from that tick")
    for run in ai:
        report = read_initiatives(run["journal"])
        changes, campaigns = report["rule_changes"], report["initiatives"]["campaigns"]
        said = f"rules change at tick {changes[0]['tick']}: {changes[0]['what']}" if changes else "rules unchanged"
        won = campaigns_won(run, campaigns)
        print(f"  seed {run['seed']}: {run['fallbacks']} fallbacks; campaigns {len(campaigns)}, {won} by the winner; {said}")
        if not changes:
            continue
        tick, twin = changes[0]["tick"], rule[run["seed"] - FIRST_SEED]
        for when, window in (("before", range(tick)), ("from then", range(tick, LAST_TICK + 1))):
            for label, of_run in (("model", run), ("rule", twin)):
                print(f"    {when:9} {window_line(label, of_run, window)}")


def on_their_seeds(base: list[Run], ai: list[Run]) -> list[Run]:
    seeds = {r["seed"] for r in ai}
    return [r for r in base if r["seed"] in seeds]


def compare(rule: list[Run], ai: list[Run]) -> None:
    same = on_their_seeds(rule, ai)
    print_readings(rule, ai, same)
    print_variety(rule, ai, same)
    print_spread(rule, ai)
    print_each_run(rule, ai)


def compare_with_chance(random: list[Run], ai: list[Run]) -> None:
    """The model runs against the random leaders: the same readings, margins and verdict rules."""
    print("\nthe model against leaders who choose at random")
    same = on_their_seeds(random, ai)
    print_readings(random, ai, same, "random")
    print_variety(random, ai, same)
    print_acts("model", ai)


def main() -> None:
    assert [verdict(5, 1, -3, 3, 2), verdict(5, -1, -3, 3, 2), verdict(1, 1, -1.5, 1.5, 2), verdict(1, 1, -3, 3, 2)] == [
        "higher", "not told apart", "no visible difference", "not told apart"]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rule_dir", type=Path)
    parser.add_argument("ai_dir", type=Path, nargs="?")
    parser.add_argument("--ai-runs", type=int, choices=(3, 5, 10), help="the size fixed at the go")
    parser.add_argument("--random", type=Path, help="the third arm's runs, made with --random-leaders")
    args = parser.parse_args()
    rule = load(args.rule_dir, "rule")
    random = load(args.random, "random") if args.random else []
    ai = load(args.ai_dir, "model") if args.ai_dir else []
    if ai and len(ai) != args.ai_runs:
        raise SystemExit(f"{args.ai_dir}: {len(ai)} model runs, --ai-runs {args.ai_runs}: no verdict before all are in")
    if len(set().union(*(r["shas"] for r in (*rule, *ai, *random)))) != 1:
        raise SystemExit("the runs were not all made on one commit")
    if not ai:
        rule_only(rule)
        if random:
            rule_only(random, "random")
            print_chance(rule, random)
        return
    compare(rule, ai)
    if random:
        print_chance(rule, random)
        compare_with_chance(random, ai)


if __name__ == "__main__":
    main()
