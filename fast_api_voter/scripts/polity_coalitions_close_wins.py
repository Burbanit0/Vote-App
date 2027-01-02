"""The two readings of docs/plan/polity/coalitions-and-close-wins.md, on the recorded runs of the budget test.

Their journals were not kept, so each run is replayed and its row compared with the stored one.

Usage (from fast_api_voter/):  PYTHONHASHSEED=0 python scripts/polity_coalitions_close_wins.py \\
    /data/polity-runs/budget-test/half-weak+block-4001.json --out readings.json
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import itertools
import json
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import polity_budget_test as budget_test  # noqa: E402
from polity_realism import interval  # noqa: E402

from api.domain.polity import run_polity_simulation as engine  # noqa: E402
from api.domain.polity.simple_rules import BLANK_LABEL, CANDIDATE_LABEL_PREFIX, candidate_label  # noqa: E402
from api.engine.utils.simulation_ranked_utils import _first_choice_tally, _runoff_finalists  # noqa: E402

ARM = "half-weak+block"  # version 23's budget settings
NARROW = 10.0  # points of the two leading candidates' votes
ALSO = 5.0
Spell = tuple[int, int, tuple[int, ...]]  # from, to, parties
Counts = Mapping[int, tuple[list[list[str]], dict[str, int | None]]]  # tick: ballots, each nominee's party


def deciding_count(ballots: list[list[str]], winner: str) -> tuple[str, float] | None:
    """The second candidate and the winner's lead over them, in points of the two's votes, in the deciding count;
    None when no second candidate took part (a runoff against the Blank)."""
    tally = _first_choice_tally(ballots, False)
    if not tally.get(winner, 0) > len(ballots) // 2:
        finalists = _runoff_finalists(tally, 0)
        stops = {*finalists, BLANK_LABEL}
        counted = [next((c for c in ballot if c in stops), None) for ballot in ballots]
        tally = collections.Counter({finalist: counted.count(finalist) for finalist in finalists})
    others = {label: votes for label, votes in tally.items() if label not in (winner, BLANK_LABEL)}
    if not others:
        return None
    second = max(others, key=lambda label: others[label])
    return second, 100 * (tally[winner] - others[second]) / (tally[winner] + others[second])


def governments(events: Sequence[Mapping[str, Any]], end: int) -> list[Spell]:
    """Every government formed or failed to form, each until the next one, the last until the run's end."""
    formed = [(e["tick"], tuple(sorted(e["payload"]["coalition"] or ())))
              for e in events if e["event_type"] in ("coalition_formed", "coalition_failed")]
    return [(tick, nxt[0], parties) for (tick, parties), nxt in zip(formed, [*formed[1:], (end, ())])]


def lives(spells: Sequence[Spell], elections: Sequence[int]) -> list[tuple[int, bool]]:
    """(ticks, ended early) of every coalition formed before the last legislative election. Early: it ended before the
    next one, which is to say a partner left."""
    return [(stop - start, stop < next(t for t in elections if t > start))
            for start, stop, parties in spells if len(parties) > 1 and start < max(elections)]


def partnerships(spells: Sequence[Spell], end: int) -> list[tuple[int, bool]]:
    """(ticks, still in office at the end) of every unbroken time in office of one set of two or more parties. An
    election can fall on the run's last tick: a set first formed there never held office, and one it replaces has ended."""
    found = []
    for parties, group in itertools.groupby(spells, key=lambda s: s[2]):
        unbroken = list(group)
        if len(parties) > 1 and unbroken[0][0] < end:
            found.append((unbroken[-1][1] - unbroken[0][0], unbroken[-1] == spells[-1]))
    return found


def contests(events: Sequence[Mapping[str, Any]], counts: Counts) -> list[dict[str, Any]]:
    """One row per president elected. `out` says why an election answers nothing; otherwise the lead, and whether the
    winner's and the loser's party hold the presidency after the next election."""
    won = [(e["tick"], f"{CANDIDATE_LABEL_PREFIX}{e['citizen_id']}") for e in events
           if e["event_type"] == "elected" and e["payload"].get("office") == "president"]
    rows: list[dict[str, Any]] = []
    for (tick, winner), following in itertools.zip_longest(won, won[1:]):
        ballots, party = counts[tick]
        count = deciding_count(ballots, winner)
        out = ("no next election" if following is None else "no second candidate" if count is None
               else "no party" if party[winner] is None or party[count[0]] is None
               else "same party" if party[winner] == party[count[0]] else None)
        if out is not None:
            rows.append({"tick": tick, "out": out})
            continue
        assert count is not None
        assert following is not None
        next_tick, next_winner = following
        holder = counts[next_tick][1][next_winner]
        rows.append({"tick": tick, "out": None, "lead": count[1], "winner_holds": holder == party[winner],
                     "loser_holds": holder == party[count[0]]})
    return rows


def check_recorded(row: Mapping[str, Any], stored: Mapping[str, Any]) -> None:
    """A replay that is not the recorded run stops the whole reading: no run is dropped."""
    if row != stored:
        differs = [key for key in {*row, *stored} if row.get(key) != stored.get(key)]
        raise SystemExit(f"seed {stored['seed']}: the replayed run is not the recorded one: {sorted(differs)}")


def read_run(stored: Mapping[str, Any]) -> dict[str, Any]:
    seed = stored["seed"]
    counts: dict[int, tuple[list[list[str]], dict[str, int | None]]] = {}
    events: list[dict[str, Any]] = []
    original_ballots = engine._presidential_ballots

    def watched(*args: Any) -> tuple[list[list[str]], int]:
        nominees, tick = args[1], args[4]
        ballots, abstained = original_ballots(*args)
        counts[tick] = (ballots, {candidate_label(n): n.party_affiliation for n in nominees})
        return ballots, abstained

    def kept(*args: Any, **kwargs: Any) -> Path:
        journal = engine.run_simulation(*args, **kwargs)
        events.extend(json.loads(line) for line in journal.read_text().splitlines())
        return journal

    with mock.patch.object(engine, "_presidential_ballots", watched), mock.patch.object(budget_test, "run_simulation", kept):
        row = json.loads(json.dumps(budget_test.read_run(budget_test.settings_of(ARM), seed)))
    check_recorded(row, stored)

    end = round(row["years"] * 4)
    spells = governments(events, end)
    time = {"coalition": 0, "one party": 0, "no majority": 0}
    for start, stop, parties in spells:
        time["coalition" if len(parties) > 1 else "one party" if parties else "no majority"] += stop - start
    return {
        "seed": seed, "lives": lives(spells, [e["tick"] for e in events if e["event_type"] == "legislative_result"]),
        "partnerships": partnerships(spells, end), "spells": spells, "time": time, "contests": contests(events, counts),
    }


def pooled(rows: Sequence[Mapping[str, Any]], values: Callable[[Mapping[str, Any]], Sequence[float]]) -> str:
    """The mean of every run's values together, with its interval over resamples of the runs."""
    def mean(sample: Sequence[Mapping[str, Any]]) -> float:
        found = [v for row in sample for v in values(row)]
        return statistics.fmean(found) if found else 0.0

    n = sum(len(values(row)) for row in rows)
    if not n:
        return "n/a (none)"
    low, high = interval(rows, mean)
    return f"{mean(rows):.3f}, 95% interval {low:.3f} to {high:.3f} (n={n}, in {sum(bool(values(r)) for r in rows)} runs)"


def close(rows: Sequence[Mapping[str, Any]], limit: float, value: Callable[[Mapping[str, Any]], float]) -> str:
    return pooled(rows, lambda r: [value(c) for c in r["contests"] if c["out"] is None and c["lead"] < limit])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stored", type=Path, help="the recorded rows of the arm")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--read-only", action="store_true", help="print the readings of --out again, without a replay")
    args = parser.parse_args()
    if args.read_only:
        report(json.loads(args.out.read_text()))
        return
    stored = json.loads(args.stored.read_text())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(read_run, stored))
    args.out.write_text(json.dumps(rows) + "\n")
    print(f"{len(rows)} runs, each identical to its stored row")
    report(rows)


def report(rows: Sequence[Mapping[str, Any]]) -> None:
    for name in ("coalition", "one party", "no majority"):
        print(f"share of time, {name}: {pooled(rows, lambda r: [r['time'][name] / sum(r['time'].values())])}")
    print(f"coalition government, years: {pooled(rows, lambda r: [t / 4 for t, _ in r['lives']])}")
    print(f"coalition governments a partner left early: {pooled(rows, lambda r: [float(e) for _, e in r['lives']])}")
    print(f"partnership across elections, years (lower bound): {pooled(rows, lambda r: [t / 4 for t, _ in r['partnerships']])}")
    print(f"partnerships still standing at the end: {pooled(rows, lambda r: [float(s) for _, s in r['partnerships']])}")

    # added after the first reading (code review): a coalition can lose a partner in the tick it forms
    for name, key in (("government", "lives"), ("partnership", "partnerships")):
        none = sum(t == 0 for r in rows for t, _ in r[key])
        print(f"{name}s of no length: {none}; without them, years: {pooled(rows, lambda r: [t / 4 for t, _ in r[key] if t])}")
    print(f"governments of some length a partner left early: {pooled(rows, lambda r: [float(e) for t, e in r['lives'] if t])}")

    # one row per president elected, so the next row is the next election; 16 ticks is the scheduled four years
    soon = sum(c["out"] is None and n["tick"] - c["tick"] < 16 for r in rows for c, n in zip(r["contests"], r["contests"][1:]))
    print(f"elections read whose next one came early: {soon}")

    every = [c for r in rows for c in r["contests"]]
    left_out = collections.Counter(c["out"] for c in every if c["out"] is not None)
    leads = [c["lead"] for c in every if c["out"] is None]
    print(f"presidents elected: {len(every)}, left out: {dict(left_out)}")
    print(f"elections read: {len(leads)}, median lead {statistics.median(leads):.1f} points")
    for limit in (NARROW, ALSO):
        print(f"narrow, lead under {limit:g} points:")
        print(f"  winner's party holds: {close(rows, limit, lambda c: float(c['winner_holds']))}")
        print(f"  loser's party holds:  {close(rows, limit, lambda c: float(c['loser_holds']))}")
        print(f"  winner less loser:    {close(rows, limit, lambda c: float(c['winner_holds']) - c['loser_holds'])}")


if __name__ == "__main__":
    main()
