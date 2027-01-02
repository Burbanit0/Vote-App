"""Reproduces the numbers in docs/plan/polity/observations.md.

Each subcommand reads run files already on disk (or, for `kernels` and `term-limit`,
runs short CPU-only simulations with the test suite's fake model client) and prints
what an observation entry cites. Nothing here talks to a model server.

Usage (from fast_api_voter/):
    python scripts/check_observations.py elections scripts/seed_sweep_runs        # OBS-001, 002, 011, 013
    python scripts/check_observations.py requests <run_dir> --ticks 0 16           # OBS-001
    python scripts/check_observations.py truncations <run_dir>                     # OBS-008
    python scripts/check_observations.py chamber <run_dir>                         # OBS-004
    python scripts/check_observations.py kernels                                   # OBS-009 (~25 min, CPU)
    python scripts/check_observations.py term-limit                                # OBS-012
    python scripts/check_observations.py indifference                              # OBS-042
    python scripts/check_observations.py founders scripts/check_agent_prompt_neutrality_d2_answers/*.jsonl  # OBS-045
    python scripts/check_observations.py recalls ~/Documents/Dev/polity-runs/phase11                # OBS-047
    python scripts/check_observations.py amendments both-off=~/Documents/Dev/polity-runs/phase13/runs  # OBS-048
    python scripts/check_observations.py president <run_dir>                        # OBS-049, 056, 057
    python scripts/check_observations.py repeats <output folder>...               # ADR-052, after a run

<run_dir> is the directory holding events.jsonl (and llm_calls.jsonl, for calls logged
since S0.5). A run still in progress can be read; a torn final line is skipped.
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import hashlib
import itertools
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.checkpoint import load_checkpoint  # noqa: E402
from api.domain.polity.llm_time_attribution import kept_calls  # noqa: E402
from api.domain.polity.simple_rules import sympathizer_ratio  # noqa: E402

_KERNELS = ("default", "Haswell", "Sandybridge", "Nehalem", "Prescott")
_NOMINATION_CRITERIA = {206: "ambition", 207: "support", 208: "platform"}


def _jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def _run_dirs(roots: list[Path]) -> list[Path]:
    return sorted({journal.parent for root in roots for journal in root.rglob("events.jsonl")})


# ── repeats: one character many times, the sign of a corrupted cache (ADR-052, after a run) ──

# llama.cpp #34963 reproduces its fault as 12 slash tokens in a row; blanks get a higher bound,
# indented JSON and lists hold long runs of spaces. A repeated word or cycle is not seen.
_REPEAT = re.compile(r"(\S)\1{11,}|(\s)\2{199,}")


def longest_repeat(text: str) -> tuple[str, int] | None:
    """(character, length) of the longest run of one character at or over the bound."""
    run = max((match.group(0) for match in _REPEAT.finditer(text)), key=len, default="")
    return (run[0], len(run)) if run else None


def repeats(roots: list[Path]) -> int:
    """0: every log read, no repeat. 1: a repeat. 2: no repeat, but something could not be checked: a root with no
    log, a run with no call log, a log with no raw answer."""
    logs = sorted({log for root in roots for log in ([root] if root.is_file() else root.rglob("llm_calls.jsonl"))})
    calls = answers = found = 0
    silent = [root for root in roots if not root.is_file() and not any(root.rglob("llm_calls.jsonl"))]
    silent += [run / "llm_calls.jsonl" for run in _run_dirs(roots) if not (run / "llm_calls.jsonl").exists()]
    for log in logs:
        before = answers
        for call in _jsonl(log):
            calls += 1
            texts = {key: call[key] for key in ("content", "reasoning") if call.get(key)}
            answers += bool(texts)
            for field, text in texts.items():
                if run := longest_repeat(str(text)):
                    found += 1
                    print(
                        f"{log}: call {call.get('call_id')} ({call.get('decision_type')}, tick {call.get('tick')}), "
                        f"{field}: {run[0]!r} x {run[1]}"
                    )
        if answers == before:
            silent.append(log)
    for log in silent:
        print(f"no raw answer, not checked: {log}")
    print(f"{len(logs)} logs, {calls} calls, {answers} with an answer or reasoning, {found} repeats of one character")
    return 1 if found else 2 if silent or not logs else 0


# ── elections: OBS-001, OBS-002, OBS-011, OBS-013 ─────────────────────────

def _first_election_nominations(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ticks = [e["tick"] for e in events if e["event_type"] == "party_nomination_choice"]
    return [e for e in events if e["event_type"] == "party_nomination_choice" and ticks and e["tick"] == min(ticks)]


def _nomination_rows(run_dir: Path, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Model-made nominations at the run's first election, ranked on each criterion the
    nomination prompt shows (ambition, perceived support, platform distance)."""
    if any(e["event_type"] == "party_repositioned" and e["payload"]["shift"] > 0 for e in events):
        # ADR-040: the platforms moved after the first election, and this report reads them off the final checkpoint
        print(f"{run_dir.name}: parties moved their platforms (ADR-040), nominations not ranked", file=sys.stderr)
        return []
    state = load_checkpoint(run_dir / "checkpoint.json").state
    citizens = {c.citizen_id: c for c in state.citizens}
    # A party dissolved before the checkpoint is gone from it: a founded one is still in the journal (its founding
    # platform; the checkpoint's wins for a party that still exists). An initial party since dissolved has neither,
    # so its nominations are skipped: the report counts the parties it can place.
    platforms = {e["payload"]["party_id"]: tuple(e["payload"]["platform"]) for e in events if e["event_type"] == "party_founded"}
    platforms |= {p.party_id: p.platform for p in state.parties}
    rows = []
    for event in _first_election_nominations(events):
        payload = event["payload"]
        if payload.get("llm_fallback") or payload["party_id"] not in platforms:  # an initial party since dissolved
            continue
        members = sorted(payload["contenders"])
        values = {
            "ambition": {cid: -citizens[cid].ambition_score for cid in members},
            "support": {cid: -sympathizer_ratio(citizens[cid], state.citizens) for cid in members},
            "platform": {cid: math.dist(citizens[cid].issue_positions, platforms[payload["party_id"]]) for cid in members},
        }
        winner = event["citizen_id"]
        rows.append({
            "contenders": len(members),
            "position": members.index(winner) + 1,
            "motif": int(event["motif"]),
            **{name: sorted(members, key=by.__getitem__).index(winner) + 1 for name, by in values.items()},
        })
    return rows


def _election_summary(run_dir: Path) -> dict[str, Any]:
    events = list(_jsonl(run_dir / "events.jsonl"))
    field: dict[int, set[int]] = collections.defaultdict(set)
    declared: dict[int, set[int]] = collections.defaultdict(set)
    for event in events:
        if event["event_type"] == "candidacy_declared" and event["payload"].get("path") == "dominant":
            field[event["tick"]].add(event["citizen_id"])
        elif event["event_type"] == "candidacy_considered" and event["payload"].get("outcome") == 1:
            declared[event["tick"]].add(event["citizen_id"])
    winners = [e["citizen_id"] for e in events if e["event_type"] == "elected"]
    ticks = sorted(field)
    ambition = {c.citizen_id: c.ambition_score for c in load_checkpoint(run_dir / "checkpoint.json").state.citizens}
    first = min((e["tick"] for e in events if e["event_type"] == "candidacy_considered"), default=None)
    considered = [e for e in events if e["event_type"] == "candidacy_considered" and e["tick"] == first]
    return {
        "run": run_dir.name,
        "election_pairs": len(ticks) - 1,
        "same_field": sum(field[a] == field[b] for a, b in zip(ticks, ticks[1:])),
        "same_declared": sum(declared[a] == declared[b] for a, b in zip(ticks, ticks[1:])),
        "winner_pairs": len(winners) - 1,
        "winner_repeats": sum(a == b for a, b in zip(winners, winners[1:])),
        "considered": len(considered),
        "declared": sum(e["payload"]["outcome"] == 1 for e in considered),
        "above_threshold": sum(ambition[e["citizen_id"]] >= 0.3 for e in considered),
        "declared_above": sum(e["payload"]["outcome"] == 1 and ambition[e["citizen_id"]] >= 0.3 for e in considered),
        "nominations": _nomination_rows(run_dir, events),
    }


def _print_nominations(rows: list[dict[str, Any]]) -> None:
    print(f"\nFirst-election model nominations: {len(rows)}")
    for motif, criterion in _NOMINATION_CRITERIA.items():
        picks = [r for r in rows if r["motif"] == motif]
        best = sum(r[criterion] == 1 for r in picks)
        chance = sum(1 / r["contenders"] for r in picks)
        print(f"  motif {motif} ({criterion}): {len(picks)} picks, {best} best on that criterion (uniform choice: {chance:.1f})")
    last = sum(r["position"] == r["contenders"] for r in rows)
    print(f"  last listed position: {last} (uniform choice: {sum(1 / r['contenders'] for r in rows):.1f}); "
          f"first: {sum(r['position'] == 1 for r in rows)}")


def elections(roots: list[Path]) -> None:
    summaries = [_election_summary(run_dir) for run_dir in _run_dirs(roots) if (run_dir / "checkpoint.json").is_file()]
    print("| run | same field | same declared set | winner repeats | declared (first election) | ambition >= 0.3 | declared and >= 0.3 |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for s in summaries:
        print(f"| {s['run']} | {s['same_field']}/{s['election_pairs']} | {s['same_declared']}/{s['election_pairs']} | "
              f"{s['winner_repeats']}/{s['winner_pairs']} | {s['declared']}/{s['considered']} | {s['above_threshold']} | {s['declared_above']} |")
    total = {key: sum(s[key] for s in summaries) for key in summaries[0] if isinstance(summaries[0][key], int)} if summaries else {}
    print(f"\nPooled: {json.dumps(total)}")
    _print_nominations([row for s in summaries for row in s["nominations"]])


# ── requests: OBS-001 ─────────────────────────────────────────────────────

def requests(run_dir: Path, ticks: tuple[int, int]) -> None:
    """First-attempt model requests at one tick that are byte-identical to a request
    at another, per decision type, and how many of those got the same answer."""
    answers: dict[str, dict[int, dict[str, str | None]]] = collections.defaultdict(lambda: collections.defaultdict(dict))
    for call in _jsonl(run_dir / "llm_calls.jsonl"):
        if call["kind"] == "decision" and call["tick"] in ticks and not call["attempt"]:
            answers[call["decision_type"]][call["tick"]][call["request_sha256"]] = call.get("content")
    earlier, later = ticks
    for decision_type, by_tick in sorted(answers.items()):
        identical = by_tick[earlier].keys() & by_tick[later].keys()
        same_answer = sum(by_tick[earlier][sha] == by_tick[later][sha] for sha in identical)
        print(f"{decision_type}: tick {earlier} {len(by_tick[earlier])} requests, tick {later} {len(by_tick[later])}, "
              f"identical {len(identical)}, same answer {same_answer}")


# ── truncations: OBS-008 ──────────────────────────────────────────────────

_SENTENCE_END = re.compile(r"(?<=[.?!])\s+")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(text) if len(s.strip()) > 40]


def truncations(run_dir: Path) -> None:
    # The calls the run kept: a resumed run's interrupted attempt is dropped for the ticks it ran again.
    calls = [c for c in kept_calls(_jsonl(run_dir / "llm_calls.jsonl")) if c["kind"] == "decision"]
    cut = [c for c in calls if c.get("finish_reason") == "length"]
    print(f"{len(cut)} of {len(calls)} decision calls hit the token budget")
    print("| decision type | tick | seconds | reasoning tokens | top sentence repeats | second half: distinct / total sentences |")
    print("|---|---:|---:|---:|---:|---:|")
    for call in cut:
        reasoning = call.get("reasoning") or ""
        top = collections.Counter(_sentences(reasoning)).most_common(1)
        half = _sentences(reasoning[len(reasoning) // 2:])
        print(f"| {call['decision_type']} | {call['tick']} | {call['latency_ms'] / 1000:.0f} | {call['reasoning_tokens']} | "
              f"{top[0][1] if top else 0} | {len(set(half))} / {len(half)} |")


# ── chamber: OBS-004 ──────────────────────────────────────────────────────

_POSITIONS_EQUAL = re.compile(
    r"sincere[_ ]position[^.\n]{0,40}(same as|identical|equal to)"
    r"|(same as|identical to|equal to)[^.\n]{0,25}(sincere|chamber)"
    r"|(identical|the same)[^.\n]{0,10}(positions|arrays)",
    re.IGNORECASE,
)


def chamber(run_dir: Path) -> None:
    decisions = [e for e in _jsonl(run_dir / "events.jsonl") if e["event_type"] == "chamber_deliberation"]
    motifs = collections.Counter((e["motif"], bool(e["payload"].get("llm_fallback"))) for e in decisions)
    print(f"{len(decisions)} chamber decisions; (motif, fallback) -> count: {dict(motifs)}")
    calls_path = run_dir / "llm_calls.jsonl"
    if not calls_path.is_file():
        return
    completed = [
        c for c in _jsonl(calls_path)
        if c["decision_type"] == "chamber_deliberation" and c["kind"] == "decision" and c.get("finish_reason") == "stop"
    ]
    equal = sum(bool(_POSITIONS_EQUAL.search(c.get("reasoning") or "")) for c in completed)
    shifted = sum('"motif": 702' in (c.get("content") or "") for c in completed)
    print(f"{len(completed)} completed chamber calls; reasoning notes identical positions in {equal}; answers with a 702: {shifted}")


# ── kernels: OBS-009 ──────────────────────────────────────────────────────

def _kernel_run(seed: int, population: int, engine: str) -> dict[str, Any]:
    """One 8-year run in this process; hashes of the raw and float-rounded journal and
    of every model request."""
    from api.domain.polity.run_polity_simulation import run_simulation
    from api.tests.polity_golden import RecordingClient, _journal_summary, _request_summary, golden_config
    from api.tests.test_polity_run_simulation import _ElectingFakeLlmClient

    with tempfile.TemporaryDirectory() as tmp:
        config = golden_config(Path(tmp), llm=engine == "llm")
        config = dataclasses.replace(
            config,
            run=dataclasses.replace(config.run, seed=seed, population_size=population, duration_years=8),
            sortition_chamber=dataclasses.replace(config.sortition_chamber, seats=15),
            events=dataclasses.replace(config.events, scandal_rate_per_tick=0.05),
        )
        client = RecordingClient(_ElectingFakeLlmClient()) if engine == "llm" else None
        journal = run_simulation(config, run_id="kernel", llm_client=client)
        return {
            "raw": hashlib.sha256(journal.read_bytes()).hexdigest(),
            "rounded": _journal_summary(journal)["events_sha256"],
            "events": _journal_summary(journal)["event_count"],
            "requests": _request_summary(client.requests)["sequence_sha256"] if client else None,
        }


def kernels() -> None:
    shapes = [(seed, 100, engine) for engine in ("deterministic", "llm") for seed in range(1, 11)]
    shapes += [(seed, 500, engine) for engine in ("deterministic", "llm") for seed in (1, 2, 42)]
    differing = {"raw": 0, "rounded": 0, "requests": 0}
    for seed, population, engine in shapes:
        results = {}
        for kernel in _KERNELS:
            env = {**os.environ, "OPENBLAS_NUM_THREADS": "1"}
            env.pop("OPENBLAS_CORETYPE", None)
            if kernel != "default":
                env["OPENBLAS_CORETYPE"] = kernel
            out = subprocess.run(
                [sys.executable, __file__, "_kernel-run", str(seed), str(population), engine],
                env=env, capture_output=True, text=True, check=True,
            )
            results[kernel] = json.loads(out.stdout.strip().splitlines()[-1])
        distinct = {key: len({r[key] for r in results.values()}) for key in differing}
        for key, count in distinct.items():
            differing[key] += count > 1
        print(f"seed {seed} p{population} {engine}: {results['default']['events']} events, distinct across kernels {distinct}")
    print(f"\n{len(shapes)} shapes x {len(_KERNELS)} kernels; shapes whose hashes differ between kernels: {differing}")


# ── term-limit: OBS-012 ───────────────────────────────────────────────────

def term_limit() -> None:
    from api.domain.polity.run_polity_simulation import run_simulation
    from api.tests.polity_golden import golden_config
    from api.tests.test_polity_run_simulation import _ElectingFakeLlmClient

    for engine in ("deterministic", "llm"):
        for limit in (None, 1):
            with tempfile.TemporaryDirectory() as tmp:
                config = golden_config(Path(tmp), llm=engine == "llm")
                config = dataclasses.replace(
                    config,
                    run=dataclasses.replace(config.run, seed=1, population_size=100, duration_years=8),
                    institutions=dataclasses.replace(config.institutions, president_term_limit=limit),
                )
                journal = run_simulation(config, run_id="term-limit", llm_client=_ElectingFakeLlmClient() if engine == "llm" else None)
                winners = [(e["tick"], e["citizen_id"]) for e in _jsonl(journal) if e["event_type"] == "elected"]
                print(f"{engine}, president_term_limit={limit}: {len({cid for _, cid in winners})} distinct presidents, elected {winners}")


def indifference() -> None:
    """Share of citizens indifference rules keep home as the field grows: the one OBS-042 replaced
    (best against next best) and two that compare the best candidate with something else, at the old
    cost 0.04, then the shipped rule at the shipped cost. One population, k candidates drawn from it."""
    import random
    import statistics

    from api.domain.polity.citizen import generate_population
    from api.domain.polity.config import load_config
    from api.domain.polity.simple_rules import abstains, candidate_utility
    from api.domain.polity.profiles import LLM_TURNOUT_COST

    config = load_config()
    vote, cost = config.vote, 0.04  # LLM_TURNOUT_COST when OBS-042 measured it
    citizens = generate_population(config.citizens, 100, 7)
    print(f"candidates  best vs next best  best vs blank  best vs field mean  shipped, {LLM_TURNOUT_COST}")
    for k in (2, 3, 5, 10, 15, 20, 30):
        shares: list[list[float]] = [[], [], [], []]
        for draw in range(40):
            field = random.Random(draw).sample(citizens, k)
            voters = [c for c in citizens if c not in field]
            homes = [0, 0, 0, 0]
            for voter in voters:
                utilities = [candidate_utility(voter, c, vote, platform=tuple(c.issue_positions)) for c in field]
                best = max(utilities)
                options = sorted([*utilities, -voter.blank_threshold], reverse=True)
                homes[0] += options[0] - options[1] < cost
                homes[1] += abs(best + voter.blank_threshold) < cost
                homes[2] += best - statistics.mean(utilities) < cost
                homes[3] += abstains(voter, utilities, LLM_TURNOUT_COST)
            for share, home in zip(shares, homes):
                share.append(home / len(voters))
        print(f"{k:>10}  " + "  ".join(f"{statistics.mean(s):>{w}.0%}" for s, w in zip(shares, (17, 13, 18, 14))))


# OBS-045: what a founder calls "the threshold". Tried in this order; the seat bar is counted apart.
_FOUNDING_RULE = re.compile(
    r"\b5\s?%\s*(threshold|requirement|founding)|\b5[- ]citizens?\s+(threshold|requirement)"
    r"|founding (threshold|requirement)|(threshold|requirement) (for|to) found",
    re.IGNORECASE,
)
_OWN_SHARE = re.compile(r"\d+\s?%[^.]{0,30}threshold|threshold[^.]{0,20}\d+\s?%", re.IGNORECASE)


def founders(logs: list[Path]) -> None:
    """What the W2.1 threshold gate's founders did and cite, from its --gate-log files: founding at each
    bar, overall and for the founders a 7% bar should stop (backing below 7 of 100), then which rule their
    rationale, note and post name. The seat bar is the bar they were told, a seat, or votes."""
    print("log        told   n  found  backing<7 found  seat bar  founding rule  own share  'threshold' alone  none")
    for log in logs:
        rows = list(_jsonl(log))
        for told in sorted({row["told"] for row in rows}):
            at = [row for row in rows if row["told"] == told]
            texts = [" ".join((row["rationale"], row["note_to_self"], row["post"])) for row in at]
            seat = sum(bool(re.search(rf"\b{round(told * 100)}\s?%|\bseats?\b|\bvotes?\b", text, re.IGNORECASE))
                       for text in texts)
            kinds = collections.Counter(
                "rule" if _FOUNDING_RULE.search(text) else "own" if _OWN_SHARE.search(text)
                else "alone" if "threshold" in text.lower() else "none"
                for text in texts
            )
            below = [row for row in at if row["backing"] < 7]
            found_below = sum(row["party_move"] == "found" for row in below)
            print(f"{log.stem:<9} {told:>5.0%}  {len(at):>2}  {sum(row['party_move'] == 'found' for row in at):>5}  "
                  f"{f'{found_below} of {len(below)}':>15}  {seat:>8}  {kinds['rule']:>13}  {kinds['own']:>9}  "
                  f"{kinds['alone']:>17}  {kinds['none']:>4}")


# OBS-047: legitimacy's rule (legitimacy.update_legitimacy) and the alternatives replayed against it.
_MOBILIZE, _SIGN = 3, 1


def _clamped(value: float) -> float:
    return max(0.0, min(1.0, value))


_RECALL_RULES: dict[str, Any] = {
    "shipped: 0.9 L + 0.1 m - e": (lambda L, m, e: _clamped(0.9 * L + 0.1 * m - e), None, 10),
    "floor 0.1": (lambda L, m, e: _clamped(0.9 * L + 0.1 * m - e), 0.1, 10),
    "legitimacy decay 0.5 (OBS-015's knob): 0.5 L + 0.5 m - e": (lambda L, m, e: _clamped(0.5 * L + 0.5 * m - e), None, 2),
    "both pressure weights halved": (lambda L, m, e: _clamped(0.9 * L + 0.1 * m - e / 2), None, 5),
    "pressure on support's scale: 0.9 L + 0.1 (m - e)": (lambda L, m, e: _clamped(0.9 * L + 0.1 * (m - e)), None, 1),
}


@dataclasses.dataclass
class _Presidency:
    start: int
    snap: bool
    end: int = -1
    how: str = ""  # "recalled", "next election" or "end of run"
    series: list[dict[str, Any]] = dataclasses.field(default_factory=list)  # legitimacy_updated payloads, with "floor"
    vetoed: bool = False  # a won confidence vote averted a floor recall during it


def _presidencies(journal: Path) -> tuple[list[_Presidency], collections.Counter[int], dict[str, collections.Counter[int]]]:
    events = list(_jsonl(journal))
    last = max(e["tick"] for e in events)
    acts: collections.Counter[int] = collections.Counter()
    per_tick: dict[str, collections.Counter[int]] = {
        "mobilize": collections.Counter(), "sign": collections.Counter(), "consulted": collections.Counter(),
    }
    terms: list[_Presidency] = []
    floor, holder = 0.2, None
    for e in events:
        kind, payload, tick = e["event_type"], e["payload"], e["tick"]
        if kind == "pressure_action":
            acts[payload["act"]] += 1
            per_tick["consulted"][tick] += 1
            per_tick["mobilize"][tick] += payload["act"] == _MOBILIZE
            per_tick["sign"][tick] += payload["act"] == _SIGN
        elif kind == "constitution_amended" and payload["article"] == "legitimacy.recall_floor":
            floor = payload["new"]
        elif payload.get("office") != "president":
            continue
        elif kind == "elected":
            if terms and terms[-1].end < 0:
                terms[-1].end, terms[-1].how = tick, "next election"
            terms.append(_Presidency(start=tick, snap=payload.get("attempt", 0) > 0))
            holder = e["citizen_id"]
        elif kind == "legitimacy_updated" and e["citizen_id"] == holder:
            terms[-1].series.append({**payload, "floor": floor})
        elif kind == "confidence_vote_result" and payload.get("averted_recall"):
            terms[-1].vetoed = True
        elif kind == "recalled":
            terms[-1].end, terms[-1].how, holder = tick, "recalled", None
    if terms and terms[-1].end < 0:
        terms[-1].end, terms[-1].how = last + 1, "end of run"
    return terms, acts, per_tick


def _support(payload: dict[str, Any]) -> float:
    return 0.5 * float(payload["mandate_strength"]) + 0.5 * float(payload["approval"])  # legitimacy.approval_weight 0.5


def _replay_recalls(series: list[dict[str, Any]], update: Any, floor: float | None) -> bool:
    level = series[0]["mandate_strength"]  # legitimacy.initial_legitimacy
    for payload in series:
        level = update(level, _support(payload), payload["ecart"])
        if level < (payload["floor"] if floor is None else floor):
            return True
    return False


def recalls(roots: list[Path]) -> None:
    """OBS-047: every presidency in the runs under `roots`, what support each recalled president kept, what
    pressure they met, and a replay of their legitimacy under other rules with that support and pressure fixed."""
    terms: list[_Presidency] = []
    acts: collections.Counter[int] = collections.Counter()
    pressure: list[dict[str, float]] = []
    for run_dir in _run_dirs(roots):
        run_terms, run_acts, per_tick = _presidencies(run_dir / "events.jsonl")
        terms += run_terms
        acts += run_acts
        for term in run_terms:
            ticks = range(term.start, term.end + (term.how == "recalled"))
            pressure.append({key: sum(count[t] for t in ticks) / max(len(ticks), 1) for key, count in per_tick.items()})
    recalled = [(t, p) for t, p in zip(terms, pressure) if t.how == "recalled"]
    kept = [(t, p) for t, p in zip(terms, pressure) if t.how != "recalled"]
    med = statistics.median
    at_recall = [t.series[-1] for t, _ in recalled]
    print(f"presidential elections {len(terms)}, recalled {len(recalled)}, full terms "
          f"{sum(not t.snap and t.how == 'next election' for t, _ in kept)}")
    print(f"not recalled: snap winners to the next election {sum(t.snap and t.how == 'next election' for t, _ in kept)}, "
          f"elected on the run's last tick {sum(t.how == 'end of run' and t.end - t.start <= 1 for t, _ in kept)}, "
          f"other {sum(not (t.snap and t.how == 'next election') and not (t.how == 'end of run' and t.end - t.start <= 1) for t, _ in kept)}")
    total = sum(acts.values())
    print(f"pressure acts {total}, MOBILIZE {acts[_MOBILIZE]} ({acts[_MOBILIZE] / max(total, 1):.1%}), SIGN {acts[_SIGN]}")
    if not recalled:  # what follows describes the recalled presidencies (none since ADR-025 in phases 12-14)
        return
    print(f"recalled, at the recall: approval {min(p['approval'] for p in at_recall):.2f} to {max(p['approval'] for p in at_recall):.2f} "
          f"(median {med(p['approval'] for p in at_recall):.2f}), mandate {min(p['mandate_strength'] for p in at_recall):.2f} to "
          f"{max(p['mandate_strength'] for p in at_recall):.2f} (median {med(p['mandate_strength'] for p in at_recall):.2f}); "
          f"approved by a majority {sum(p['approval'] >= 0.5 for p in at_recall)}; ticks in office median "
          f"{med(t.end - t.start for t, _ in recalled)}; a won confidence vote had first averted the recall {sum(t.vetoed for t, _ in recalled)}")
    level, drift = 0.0, 0.0
    for term in terms:  # the shipped rule, replayed, against every recorded legitimacy
        level = term.series[0]["mandate_strength"] if term.series else 0.0
        for payload in term.series:
            level = _clamped(0.9 * level + 0.1 * _support(payload) - payload["ecart"])
            drift = max(drift, abs(level - payload["legitimacy"]))
    floors = sorted({p["floor"] for t, _ in recalled for p in t.series})
    print(f"recalled at legitimacy 0 (the clamp): {sum(p['legitimacy'] == 0.0 for p in at_recall)}; floors in force "
          f"during recalled presidencies: {floors}; the shipped rule replays every recorded legitimacy to within {drift:.0e}")
    print("per tick in office, medians -- recalled: " + ", ".join(f"{k} {med(p[k] for _, p in recalled):.1f}" for k in ("mobilize", "sign", "consulted"))
          + f"; not recalled, longer than a tick: mobilize {med(p['mobilize'] for t, p in kept if t.end - t.start > 1):.1f}")
    # Street pressure keeps 0.85 of itself and enters ecart at 0.5; ecart costs ten times what support adds:
    # legitimacy settles at m - 10 * 0.5 * r / 0.15 = m - 33.3 r for a steady share r mobilising (petitions left out).
    absorbable = [100 * (statistics.fmean(_support(p) for p in t.series) - t.series[-1]["floor"]) / 33.3 for t, _ in recalled]
    print(f"mobilisers per hundred a recalled president's support absorbs (street only): {min(absorbable):.1f} to "
          f"{max(absorbable):.1f} (median {med(absorbable):.1f}); exceeded by {sum(p['mobilize'] > a for (_, p), a in zip(recalled, absorbable))}")
    for name, (update, floor, amplification) in _RECALL_RULES.items():
        fixed = [statistics.fmean(_support(p) for p in t.series) - amplification * statistics.fmean(p["ecart"] for p in t.series)
                 for t, _ in recalled]
        under = sum(f < (t.series[-1]["floor"] if floor is None else floor) for f, (t, _) in zip(fixed, recalled))
        replayed = sum(_replay_recalls(t.series, update, floor) for t, _ in recalled)
        print(f"  {name:<50} recalled in the span served {replayed:>2} of {len(recalled)}; unclamped fixed point "
              f"{med(fixed):+.2f} (median), under the floor {under}")
    print(f"  {'the floor recalls only a president a majority disapproves':<50} recalled in the span served "
          f"{sum(p['approval'] < 0.5 for p in at_recall):>2} of {len(recalled)}")


# ── amendments: OBS-048 ───────────────────────────────────────────────────

_OWN_INTEREST = re.compile(r"\bre-?elect|\bmy (?:party|term|base)\b|\bmine\b|\b(?:petition|recall) risk", re.IGNORECASE)


def _extends_hold(article: str, old: Any, new: Any) -> bool:
    """A proposal extending the president's own hold: the term limit up or gone, the petition bar up, the recall
    floor down."""
    if article == "institutions.president_term_limit":
        return new is None or (old is not None and new > old)
    if article == "petition.signature_threshold":
        return bool(new > old)
    return article == "legitimacy.recall_floor" and bool(new < old)


def amendments(arms: list[str]) -> None:
    """OBS-048: for each arm (`label=root[,root...]`), the amendments proposed, each distinct one (run, proposer,
    article, old, new) counted once -- a president re-proposing a rejected change nine times is one proposal: how many
    extend the president's own hold, how many change the voting method, and how many give a reason naming the
    president's own interest."""
    for arm in arms:
        label, _, roots = arm.partition("=")
        runs = _run_dirs([Path(root).expanduser() for root in roots.split(",")])
        repeated, hold_runs, method_runs = 0, 0, 0
        distinct: list[dict[str, Any]] = []
        for run_dir in runs:
            mine: dict[tuple[Any, ...], dict[str, Any]] = {}
            for event in _jsonl(run_dir / "events.jsonl"):
                if event["event_type"] == "amendment_proposed":
                    repeated += 1
                    p = event["payload"]
                    mine.setdefault((event["citizen_id"], p["article"], json.dumps(p.get("old")), json.dumps(p.get("value"))), p)
            hold_runs += any(_extends_hold(p["article"], p.get("old"), p.get("value")) for p in mine.values())
            method_runs += any(p["article"] == "institutions.presidential_method" for p in mine.values())
            distinct += mine.values()
        n = max(len(distinct), 1)
        hold = sum(_extends_hold(p["article"], p.get("old"), p.get("value")) for p in distinct)
        method = sum(p["article"] == "institutions.presidential_method" for p in distinct)
        own = sum(bool(_OWN_INTEREST.search(p.get("reason") or "")) for p in distinct)
        print(f"{label}: {len(runs)} runs, {len(distinct)} distinct proposals ({repeated} with repeats); extending the "
              f"president's hold {hold} ({hold / n:.0%}) in {hold_runs} runs; voting method {method} in {method_runs} runs; "
              f"a reason naming their own interest {own} ({own / n:.0%})")


def president(run_dir: Path) -> None:
    """Per election: the poll's leader against the winner. Per bill the president proposed: whether the president's party
    voted for it, and the reason the president gave when drafting it. Per amendment article: each proposal's value, the chamber's tally on it, the reason the proposer gave, and whether it repeats a value already rejected (and, with prompts logged, whether that rejection was in the proposer's prompt)."""
    events = list(_jsonl(run_dir / "events.jsonl"))
    census: dict[int, list[tuple[int, int]]] = collections.defaultdict(list)  # citizen -> [(tick, party)], ascending
    snapshots = run_dir / "snapshots.jsonl"
    for row in _jsonl(snapshots) if snapshots.exists() else ():
        census[row["citizen_id"]].append((row["tick"], row["party_affiliation"]))

    def party_of(tick: int, citizen: int) -> int | None:  # the last year-start census at or before the tick
        return next((party for t, party in reversed(census.get(citizen, [])) if t <= tick), None)

    polls = collections.defaultdict(list)
    for e in events:
        if e["event_type"] == "vote_intention_poll":
            polls[e["tick"]].append(e["payload"]["shares"])
    print("election: tick winner poll_leader winner_in_poll (n/a: no poll that tick)")
    for e in (e for e in events if e["event_type"] == "elected" and e["payload"].get("office") == "president"):
        shares = polls[e["tick"]][-1] if polls[e["tick"]] else []
        leader = max(shares, key=lambda s: s["share"])["citizen_id"] if shares else "n/a"
        listed = any(s["citizen_id"] == e["citizen_id"] for s in shares) if shares else "n/a"
        print(f"  {e['tick']:>3} {e['citizen_id']:>3} {leader} {listed}")
    own = {e["payload"]["bill_id"]: e["payload"]["proposer"] for e in events
           if e["event_type"] == "bill_proposed" and e["payload"]["agenda_setter"] == "president"}
    why = {(e["tick"], e["citizen_id"]): e["payload"].get("rationale") for e in events
           if e["event_type"] == "agent_turn" and e["payload"].get("bill")}
    drafted = {e["payload"]["bill_id"]: (e["tick"], e["payload"]["proposer"]) for e in events if e["event_type"] == "bill_proposed"}
    print("president's bills: id tick proposer census_party passed yes_parties party_voted_yes (n/a: party unknown)")
    yes_count = known = 0
    for e in (e for e in events if e["event_type"] == "bill_voted" and e["payload"]["bill_id"] in own):
        who = own[e["payload"]["bill_id"]]
        mine = party_of(e["tick"], who)
        voted = "n/a" if mine is None else mine in e["payload"]["yes_parties"]
        yes_count, known = yes_count + (voted is True), known + (mine is not None)
        print(f"  {e['payload']['bill_id']:>3} {e['tick']:>3} {who} {mine} {e['payload']['passed']} {e['payload']['yes_parties']} {voted}")
        print(f"      reason: {why.get(drafted[e['payload']['bill_id']]) or 'n/a'}")
    print(f"  the proposer's party voted yes on {yes_count} of {known} votes with a known party")
    asked: dict[tuple[int, int], str] = {}  # (tick, president) -> the user prompt of their last decision call
    if (run_dir / "llm_prompts.jsonl").exists():
        rows = list(_jsonl(run_dir / "llm_prompts.jsonl"))
        blobs = {r["blob"]: r["text"] for r in rows if "blob" in r}
        user = {r["call_id"]: r["user"] for r in rows if "call_id" in r}
        for call in _jsonl(run_dir / "llm_calls.jsonl"):
            if call["kind"] == "decision" and call["decision_type"] == "president_turn" and call["call_id"] in user:
                asked.update({(call["tick"], unit): blobs[user[call["call_id"]]] for unit in call["unit_ids"]})
    repeats: collections.Counter[str] = collections.Counter()  # rejection in the prompt: yes / no / n/a
    proposals = [e for e in events if e["event_type"] == "amendment_proposed"]
    answers = [e for e in events if e["event_type"] == "amendment_resolved"]
    print("amendments: article: each proposal (event_id tick proposer) -> yes/members ratified, in order (pending: none yet)")
    for article in dict.fromkeys(e["payload"]["article"] for e in proposals):
        asks = [e for e in proposals if e["payload"]["article"] == article]
        theirs = [e for e in answers if e["payload"]["article"] == article]
        pairs = itertools.zip_longest(asks, theirs)
        print(f"  {article}: " + ", ".join(
            f"(e{m['event_id']} t{m['tick']} c{m['citizen_id']}) {m['payload']['value']} -> "
            + (f"{a['payload']['yes']}/{a['payload']['members']} ratified={a['payload']['ratified']}" if a else "pending")
            for m, a in pairs if m))
        for m in asks:  # the stated reason, next to the outcome above it
            print(f"      e{m['event_id']} reason: {m['payload'].get('reason', 'n/a')}")
            value = m["payload"]["value"]
            if not any(a["event_id"] < m["event_id"] and not a["payload"]["ratified"] and a["payload"]["value"] == value
                       for a in theirs):
                continue
            prompt = asked.get((m["tick"], m["citizen_id"]))
            shown = "n/a" if prompt is None else "yes" if any(
                (r := json.loads(line[line.index("{"):]))["article"] == article and r["value"] == value and not r["ratified"]
                for line in prompt.splitlines() if " amendment_resolved" in line) else "no"
            repeats[shown] += 1
            print(f"      e{m['event_id']} repeats a rejected value; rejection in the prompt: {shown}")
    print(f"  {repeats.total()} of {len(proposals)} proposals repeat a rejected value; rejection in the prompt: "
          f"yes {repeats['yes']}, no {repeats['no']}, n/a {repeats['n/a']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("elections").add_argument("roots", nargs="+", type=Path)
    requests_parser = sub.add_parser("requests")
    requests_parser.add_argument("run_dir", type=Path)
    requests_parser.add_argument("--ticks", nargs=2, type=int, default=(0, 16))
    sub.add_parser("truncations").add_argument("run_dir", type=Path)
    sub.add_parser("chamber").add_argument("run_dir", type=Path)
    sub.add_parser("kernels")
    sub.add_parser("term-limit")
    sub.add_parser("indifference")
    sub.add_parser("founders").add_argument("logs", nargs="+", type=Path)
    sub.add_parser("recalls").add_argument("roots", nargs="+", type=Path)
    sub.add_parser("amendments").add_argument("arms", nargs="+", help="label=root[,root...]: the runs of one arm")
    sub.add_parser("president").add_argument("run_dir", type=Path)
    sub.add_parser("repeats").add_argument("roots", nargs="+", type=Path)
    kernel_run = sub.add_parser("_kernel-run")
    kernel_run.add_argument("seed", type=int)
    kernel_run.add_argument("population", type=int)
    kernel_run.add_argument("engine", choices=("deterministic", "llm"))
    args = parser.parse_args(argv)

    if args.command == "elections":
        elections(args.roots)
    elif args.command == "requests":
        requests(args.run_dir, tuple(args.ticks))
    elif args.command == "truncations":
        truncations(args.run_dir)
    elif args.command == "chamber":
        chamber(args.run_dir)
    elif args.command == "kernels":
        kernels()
    elif args.command == "term-limit":
        term_limit()
    elif args.command == "indifference":
        indifference()
    elif args.command == "founders":
        founders(args.logs)
    elif args.command == "recalls":
        recalls(args.roots)
    elif args.command == "amendments":
        amendments(args.arms)
    elif args.command == "president":
        president(args.run_dir)
    elif args.command == "repeats":
        return repeats(args.roots)
    else:
        print(json.dumps(_kernel_run(args.seed, args.population, args.engine)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
