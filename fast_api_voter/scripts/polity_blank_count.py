"""The blank vote on the rule engine (docs/plan/polity/blank-vote.md): how many vote blank, and every quantity the
test plan of ADR-051 reads. It reports; it decides nothing.

Usage (from fast_api_voter/):
    PYTHONHASHSEED=0 python scripts/polity_blank_count.py [--population 100] [--seats 14] [--first-seed 1] [--seeds 30]
        [--years 30] [--workers 6] [--out rows.json] [--profile scenario] [--set SECTION.FIELD=VALUE ...]

`--set SECTION.FIELD=VALUE` sets a field over the profile (value in JSON). From version 19 the scenario profile has
`vote.blank_return_gave_up` and `vote.blank_return_left` at 0.25; set both to 0 for a run without returners.

A rule run journals a presidential election's blank share only when it invalidates the election, so the presidential
ballots are read by wrapping the engine's own ballot builder. The legislative counts come from the journal. For both,
"no acceptable choice" among abstainers is what each would have found had they gone: no candidate, or no party,
within their blank line. Abstainers are split by why they stayed home: gave up (ADR-021, may come back), left for
good, or indifferent (ADR-039). Those who come back to vote blank (ADR-051) are counted apart, not as abstainers.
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from polity_realism import with_settings  # noqa: E402
from api.domain.polity import run_polity_simulation as engine  # noqa: E402
from api.domain.polity.config import validate_config  # noqa: E402
from api.domain.polity.legitimacy import mandate_strength  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_digest import build_digest  # noqa: E402
from api.domain.polity.simple_rules import BLANK_LABEL, candidate_utility, choose_party, utility_ballot  # noqa: E402
from api.domain.polity.trajectory import diversity, pairwise_distances  # noqa: E402
from api.engine.utils.simulation_ranked_utils import (  # noqa: E402
    _first_choice_tally, _runoff_finalists, get_two_round_winner,
)

PROFILES = ("flagship", "scenario")  # flagship is the runner's default --profile
THRESHOLDS = (0.05, 0.10, 0.20, 0.50)
CAUSES = ("disengaged", "exited", "indifferent")
RETURNS = {"gave up": ("disengaged",), "left": ("exited",), "both": ("disengaged", "exited")}


def by_cause(abstainers: list[Any]) -> dict[str, int]:
    """Why each stayed home: their engagement, or indifference for an active citizen."""
    return {cause: sum((v.engagement if not v.engaged else "indifferent") == cause for v in abstainers) for cause in CAUSES}


def two_rounds(ballots: list[list[str]]) -> dict[str, Any]:
    """The engine's two-round count of one election, round by round, checked against its own winner. `round2` is None
    without a runoff. `neither` counts the ballots that rank the Blank above both finalists: round 2 counts them for
    one of the two, unless the Blank is itself a finalist."""
    tally = _first_choice_tally(ballots, False)
    reading: dict[str, Any] = {"voters": len(ballots), "blank": tally[BLANK_LABEL], "round2": None}
    winner = next((label for label, votes in tally.items() if votes > len(ballots) // 2), None)
    if winner is None:
        finalists = _runoff_finalists(tally, 0)
        # a ballot that ranks neither finalist (a returner's lone Blank) counts for none
        counted = [label for ballot in ballots for label in [next((c for c in ballot if c in finalists), None)] if label]
        winner = max(finalists, key=counted.count)
        others = [f for f in finalists if f != BLANK_LABEL]
        neither = sum(next((c for c in ballot if c == BLANK_LABEL or c in others), None) == BLANK_LABEL for ballot in ballots)
        reading["round2"] = {
            "blank": counted.count(BLANK_LABEL), "neither": neither, "blank_finalist": BLANK_LABEL in finalists,
            "tied": len({counted.count(f) for f in finalists}) < len(finalists),
        }
        if reading["round2"]["tied"]:
            winner = get_two_round_winner(ballots)  # a tied runoff is drawn by lot
    assert winner is not None and winner == get_two_round_winner(ballots), "this count and the engine's disagree"
    reading["blank_won"] = winner == BLANK_LABEL
    reading["mandate"] = None if winner == BLANK_LABEL else mandate_strength(ballots, winner)
    return reading


def read_run(profile: str, population: int, seats: int, years: int, settings: Sequence[str], seed: int) -> list[dict[str, Any]]:
    """One run's elections, one row each, and one "run" row."""
    rows: list[dict[str, Any]] = []
    assembly_abstainers: dict[int, tuple[dict[str, int], dict[str, int]]] = {}
    original = engine._presidential_ballots
    original_assembly = engine._hold_legislative_election

    def watched(*args: Any) -> tuple[list[list[str]], int]:
        citizens, nominees, config, _journal, tick, client, incumbent = args
        ballots, abstained = original(*args)
        assert client is None and config.institutions.presidential_method == "two_round"
        cast = {
            v.citizen_id for v in engine._voters(citizens, config, tick)
            if utility_ballot(v, nominees, config.vote, incumbent=incumbent) is not None
        }
        returned = {c.citizen_id for c in engine.blank_returners(citizens, nominees, config, tick, incumbent)}
        assert len(cast) + len(returned) == len(ballots)
        home = [c for c in citizens if c.citizen_id not in cast | returned]
        hidden = [c for c in home if max(candidate_utility(c, n, config.vote, incumbent) for n in nominees) < -c.blank_threshold]
        rows.append({
            "office": "president", "tick": tick, "registered": len(citizens), "abstained": abstained,
            "candidates": len(nominees), "why": by_cause(home), "hidden_why": by_cause(hidden), "returned": len(returned),
            **two_rounds(ballots),
        })
        return ballots, abstained

    def watched_assembly(*args: Any, **kwargs: Any) -> tuple[dict[int, int], dict[int, float]]:
        citizens, parties, config, _journal, tick = args
        voted = {v.citizen_id for v in engine._voters(citizens, config, tick)}
        home = [c for c in citizens if c.citizen_id not in voted]
        hidden = [
            c for c in home
            if choose_party(c, parties, kwargs.get("governing"), config.vote.policy_retrospection, config.vote.economic_voting) is None
        ]
        assembly_abstainers[tick] = (by_cause(home), by_cause(hidden))
        return original_assembly(*args, **kwargs)

    engine._presidential_ballots = watched  # type: ignore[assignment]
    engine._hold_legislative_election = watched_assembly
    try:
        with tempfile.TemporaryDirectory() as out:
            config = flagship_config(
                engine="deterministic", years=years, population=population, seats=seats, seed=seed,
                output_dir=Path(out), max_batch_replays=0, provider=None, workers=1, profile=profile,
            )
            config = with_settings(config, settings)
            validate_config(config)
            journal = engine.run_simulation(config, run_id="blank-count")
            events = [json.loads(line) for line in journal.read_text().splitlines()]
            trajectory = build_digest(journal, config, run_id="blank-count", outcome="completed", resume=False)["trajectory"]
    finally:
        engine._presidential_ballots = original
        engine._hold_legislative_election = original_assembly

    for event in events:
        if event["event_type"] == "legislative_result":
            payload = event["payload"]
            voters = int(sum(payload["votes"].values())) + payload["blank_count"]
            rows.append({
                "office": "assembly", "tick": event["tick"], "registered": voters + payload.get("abstained", 0),
                "abstained": payload.get("abstained", 0), "voters": voters, "blank": payload["blank_count"],
                "why": assembly_abstainers[event["tick"]][0], "hidden_why": assembly_abstainers[event["tick"]][1],
            })
    # What vacated the office before each snap election: a recall, or an election nobody won
    snap = {
        e["payload"]["next_attempt_tick"]: "recall" if e["payload"].get("recalled_citizen_id") is not None else "no winner"
        for e in events if e["event_type"] == "snap_election_triggered"
    }
    cancelled = {e["tick"] for e in events if e["event_type"] == "election_invalidated"}
    # The run itself, read as the digest reads it: the turnout band and the archetype are trajectory.py's
    rows.append({
        "office": "run", "turnout": statistics.mean(p["turnout"] for p in trajectory["elections"]),
        "turnout_in_band": "turnout" not in trajectory["plausibility_failed"],
        "recalls": sum(e["event_type"] == "recalled" for e in events), "cancelled": len(cancelled),
        "archetype": trajectory["archetype"], "yearly": trajectory["yearly"],
    })
    for row in rows:
        if row["office"] == "president":
            row["snap_after"] = snap.get(row["tick"])  # None: a scheduled election
            row["cancelled"] = row["tick"] in cancelled  # by the 50% rule: its count elected nobody
        row.update(profile=profile, population=population, seed=seed, ticks_per_year=config.run.ticks_per_year, years=years)
    return rows


def spread(values: Sequence[float]) -> str:
    """Minimum, 10th percentile, median, 90th percentile, maximum."""
    ordered = sorted(values)
    at = [ordered[round(q * (len(ordered) - 1))] for q in (0.0, 0.1, 0.5, 0.9, 1.0)]
    return " / ".join(f"{v:.1%}" for v in at)


def report(title: str, rows: list[dict[str, Any]], blank: str = "blank") -> None:
    """`rows` carry `blank` (under that key), `voters`, `registered` and `seed`."""
    if not rows:
        print(f"  {title}: no election")
        return
    inside = [r[blank] / r["voters"] for r in rows]
    outside = [r[blank] / (r["voters"] - r[blank]) if r["voters"] > r[blank] else float("inf") for r in rows]
    total = sum(r[blank] for r in rows)
    by_seed = [
        sum(r[blank] for r in rows if r["seed"] == seed) / sum(r["voters"] for r in rows if r["seed"] == seed)
        for seed in sorted({r["seed"] for r in rows})
    ]
    print(f"  {title}: {len(rows)} elections")
    print(f"    pooled, of voters {total / sum(r['voters'] for r in rows):.1%}; of registered "
          f"{total / sum(r['registered'] for r in rows):.1%}; of candidate votes "
          f"{total / sum(r['voters'] - r[blank] for r in rows):.1%}")
    print(f"    per election, of voters (min/p10/median/p90/max): {spread(inside)}")
    print(f"    per seed, of voters: {spread(by_seed)} (mean {statistics.mean(by_seed):.1%})")
    for label, shares in (("inside (blank / voters)", inside), ("outside (blank / candidate votes)", outside)):
        reached = ", ".join(
            f"{t:.0%}: {sum(s > t if t == 0.50 else s >= t for s in shares)}" for t in THRESHOLDS
        )
        print(f"    reached, {label}: {reached} (of {len(rows)}; 50% is strictly above)")


def return_estimate(president: list[dict[str, Any]]) -> None:
    """A first-order estimate, not a run: each presidential election gets `share` x its abstainers of a group with no
    acceptable choice as more blank voters. Nothing feeds back."""
    seeds = sorted({r["seed"] for r in president})
    blank = sum(r["blank"] for r in president)
    both = sum(r["hidden_why"][cause] for r in president for cause in RETURNS["both"])
    print(f"  if some came back to vote blank (estimate); share at which they are two thirds of blanks: {2 * blank / both:.2f}")
    for name, causes in RETURNS.items():
        for share in (0.0, 0.25, 0.5, 0.75):
            back = [share * sum(r["hidden_why"][cause] for cause in causes) for r in president]
            rows = [{**r, "blank": r["blank"] + b, "voters": r["voters"] + b} for r, b in zip(president, back)]
            hits = ", ".join(f"{t:.0%}: {sum(r['blank'] / r['voters'] >= t for r in rows)}" for t in (0.05, 0.10, 0.20))
            turnout = [statistics.mean(r["voters"] / r["registered"] for r in rows if r["seed"] == seed) for seed in seeds]
            print(f"    {name}, {share:g}: blank {sum(r['blank'] for r in rows) / sum(r['voters'] for r in rows):.1%}; "
                  f"turnout {sum(r['voters'] for r in rows) / sum(r['registered'] for r in rows):.1%}; reached {hits}; "
                  f"seeds with mean turnout above 0.85: {sum(t > 0.85 for t in turnout)}/{len(seeds)}")


def run_readings(runs: list[dict[str, Any]]) -> None:
    """One row per run: what the plan of ADR-051 reads of a whole run."""
    turnout = [r["turnout"] for r in runs]
    print(f"  runs: {len(runs)}; mean presidential turnout {statistics.mean(turnout):.1%} "
          f"({min(turnout):.1%} to {max(turnout):.1%}); inside the 0.5-0.85 band {sum(r['turnout_in_band'] for r in runs)}/{len(runs)}")
    print(f"  recalls: {sum(r['recalls'] for r in runs)}, per run {min(r['recalls'] for r in runs)} to "
          f"{max(r['recalls'] for r in runs)}; elections cancelled by the 50% rule: {sum(r['cancelled'] for r in runs)}")
    ensemble = diversity(
        {str(r["seed"]): r["archetype"] for r in runs}, pairwise_distances({str(r["seed"]): r["yearly"] for r in runs}),
    )
    print(f"  diversity: {ensemble['archetypes']}; entropy {ensemble['archetype_entropy_bits']:.2f} bits; largest share "
          f"{ensemble['largest_archetype_share']:.0%}; mean pairwise distance {ensemble['mean_pairwise_distance'] or 0.0:.2f}")


def summarise(rows: list[dict[str, Any]], *, estimate: bool) -> None:
    president = [r for r in rows if r["office"] == "president"]
    assembly = [r for r in rows if r["office"] == "assembly"]
    runoffs = [r for r in president if r["round2"] is not None and not r["cancelled"]]  # a cancelled one held none
    report("president, first round", president)
    report("president, first round, scheduled elections", [r for r in president if r["snap_after"] is None])
    report("president, first round, snap elections", [r for r in president if r["snap_after"] is not None])
    report("president, second round, as counted today", [{**r, "blank": r["round2"]["blank"]} for r in runoffs])
    report("president, second round, neither finalist acceptable", [{**r, "blank": r["round2"]["neither"]} for r in runoffs])
    report("assembly", assembly)
    print(f"  runoffs: {len(runoffs)}/{len(president)}; Blank a finalist in "
          f"{sum(r['round2']['blank_finalist'] for r in runoffs)}; Blank won {sum(r['blank_won'] and not r['cancelled'] for r in president)}, "
          f"of them drawn by lot on a tie {sum(r['blank_won'] and r['round2']['tied'] for r in runoffs)}")
    print("  snap elections, by what vacated the office: " + ", ".join(
        f"{cause} {sum(r['snap_after'] == cause for r in president)}" for cause in ("recall", "no winner")))
    print(f"  blank voters who came back (ADR-051): {sum(r['returned'] for r in president)} over {len(president)} elections")
    elected = [r for r in president if r["mandate"] is not None and not r["cancelled"]]
    print(f"  candidates per election, median {statistics.median(r['candidates'] for r in president):g}")
    print(f"  winners: {len(elected)}; mandate (share ranking the winner above the Blank), median "
          f"{statistics.median(r['mandate'] for r in elected):.1%}, mean {statistics.mean(r['mandate'] for r in elected):.1%}; of those not ranking the winner above the Blank, "
          f"voted blank {sum(r['blank'] for r in elected) / sum(r['voters'] * (1 - r['mandate']) for r in elected):.1%}")
    for office, held in (("president", president), ("assembly", assembly)):
        registered = sum(r["registered"] for r in held)
        abstained = sum(r["abstained"] for r in held)
        print(f"  {office}, abstained, of registered: {abstained / registered:.1%}; "
              f"per election {spread([r['abstained'] / r['registered'] for r in held])}")
        if abstained:
            why = {cause: sum(r["why"][cause] for r in held) for cause in CAUSES}
            hidden = {cause: sum(r["hidden_why"][cause] for r in held) for cause in CAUSES}
            assert sum(why.values()) == abstained
            print(f"  {office}, abstainers with no acceptable choice: {sum(hidden.values()) / abstained:.1%} of abstainers, "
                  f"{sum(hidden.values()) / registered:.1%} of registered")
            for cause in CAUSES:
                print(f"    {cause}: {why[cause] / registered:.1%} of registered, of whom with no acceptable choice "
                      f"{hidden[cause] / registered:.1%} of registered")
        decade = {name: [r for r in held if low <= r["tick"] / r["ticks_per_year"] < high]
                  for name, low, high in (("first ten years", 0, 10), ("last ten years", held[0]["years"] - 10, held[0]["years"] + 1))}
        print(f"  {office}, blank of voters: " + "; ".join(
            f"{name} {sum(r['blank'] for r in part) / sum(r['voters'] for r in part):.1%}" for name, part in decade.items() if part))
    run_readings([r for r in rows if r["office"] == "run"])
    if estimate and any(r["abstained"] for r in president):
        return_estimate(president)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--population", type=int, default=100)
    parser.add_argument("--seats", type=int, default=14, help="citizen chamber seats")
    parser.add_argument("--years", type=int, default=30)
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--profile", choices=PROFILES, action="append", help="default: both")
    parser.add_argument("--set", action="append", default=[], metavar="SECTION.FIELD=VALUE")
    parser.add_argument("--out", type=Path, help="write one JSON row per election, and one per run")
    args = parser.parse_args()
    rows: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(args.workers) as pool:
        for profile in args.profile or PROFILES:
            run = functools.partial(read_run, profile, args.population, args.seats, args.years, args.set)
            of_profile = [r for run_rows in pool.map(run, range(args.first_seed, args.first_seed + args.seeds)) for r in run_rows]
            rows += of_profile
            print(f"{profile}, {args.population} citizens, {args.years} years, seeds "
                  f"{args.first_seed}-{args.first_seed + args.seeds - 1}" + "".join(f", {s}" for s in args.set))
            # the estimate starts from a run without returners: not the scenario profile's, from version 19
            summarise(of_profile, estimate=not any(r.get("returned") for r in of_profile))
    if args.out:
        args.out.write_text(json.dumps(rows))


if __name__ == "__main__":
    main()
