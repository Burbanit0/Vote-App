"""
scripts/run_polity_seed_sweep.py

Track D (lets-build-a-solid-spicy-otter.md, 2026-09-11): the multi-seed sweep.
Every published polity result to date is n=1 on a seed (42) already shown once to
be unrepresentative (`plan-distribution-positions-seeds.md`'s own open §4.3
`seed_representativeness: unvalidated` marking) -- this is the thin driver that
finally wires `scripts/llm_test_harness/` the way that plan's own §4.1 asked for,
rather than inventing a parallel mechanism.

**Why a thin subprocess wrapper around `run_polity_flagship.py`, not an in-process
call to `run_flagship`.** Each seed is 1-6+ hours; a hang or crash in one seed's
run must not corrupt or take down the whole sweep's own driver process, and a
separate subprocess per seed is exactly what a human running the staged commands
by hand would do anyway -- this only automates the loop, not the mechanism.
`run_flagship`'s own `--resume`/`--force`/existing-run-dir guards are reused
unchanged; this script never re-implements them.

**Why `llm_test_harness` only for pre-registration + the "did every seed
complete" summary, not for the substantive analysis.** `trial.TrialResult`'s own
fields (`finish_reason`, `truncated`, `decoded_tokens`) and `registration.
Experiment`'s structured `metric: Literal["failure_rate", "success_rate"]` are
shaped for repeated LLM-call trials, not multi-hour simulation runs -- forcing
Track D's real question (does `office_occupancy`/fallback rate vary meaningfully
across seeds?) into that binary mold would answer a different, less useful
question. This script uses the harness for what it is actually built for
(pre-registration discipline, environment capture, queryable SQLite storage, a
generated "N trials, N ok" report) and writes its own seed-sweep summary,
generated from each run's own `digest.json` -- never hand-typed -- for the
variance analysis itself.

**Same-seed repeats measure a noise floor only when run alone.** `--seeds 1,1` runs seed 1 twice (the second as
`-rep2`). Two runs of one seed and one code version replay the same first ~115-151 events, then a sampled turn forks
them; how soon depends on what else the server is batching. The 2026-10-20 8-year A/B measured its floor with nine
runs on one server at once, so that floor is a nine-run-batching floor. For the floor of a code version, run the
repeat on its own (or with the same load as the arms it will be compared with) and say which in the results doc.
The summary's decision audit (decision_audit.py) also reports each seed's thinking-budget binding and, when the runs
kept their prompts (the flagship now does by default), the vote and pressure decisions against the kernel's rules.

Usage:
    docker compose -f fast_api_voter/docker-compose.llm.yml up -d
    python fast_api_voter/scripts/run_polity_seed_sweep.py \\
        --population 100 --years 8 --seeds 1,2,3,4,5,6,7,8,9,10 \\
        --output-dir scripts/seed_sweep_runs

    # resume a sweep that was interrupted partway through (skips any seed whose
    # run_dir already has a digest.json; re-launches an incomplete one with
    # --resume automatically). Refused, before anything runs, when a run already in
    # the folder was begun under other settings or another profile version.
    python fast_api_voter/scripts/run_polity_seed_sweep.py \\
        --population 100 --years 8 --seeds 1,2,3,4,5,6,7,8,9,10 \\
        --output-dir scripts/seed_sweep_runs --resume-sweep
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from api.domain.polity.checkpoint import config_hash  # noqa: E402
from api.domain.polity.config import ARTICLES  # noqa: E402
from api.domain.polity.decision_audit import audit_run, render_audit  # noqa: E402
from api.domain.polity.run_digest import read_journal_tolerant  # noqa: E402
from api.domain.polity.trajectory import ARCHETYPE_VERSION, FEATURES, divergence_by_year, divergence_verdict, diversity, pairwise_distances  # noqa: E402
from api.domain.polity.sweep_statistics import (  # noqa: E402
    RedFlag,
    SweepRun,
    clopper_pearson,
    constitution_groups,
    first_completed_runs,
    mean_bca_interval,
    prediction_interval,
    provenance_differences,
    red_flags,
    sweep_run_plan,
)
from llm_test_harness import registration, report, trial  # noqa: E402
from api.domain.polity.profiles import PROFILES, WITHOUT  # noqa: E402
from run_polity_flagship import config_from_argv  # noqa: E402

_SCRIPTS_DIR = Path(__file__).resolve().parent
_FAST_API_VOTER_DIR = _SCRIPTS_DIR.parent
_FLAGSHIP_SCRIPT = _SCRIPTS_DIR / "run_polity_flagship.py"


def _run_id_for(years: int, population: int, seed: int, repeat: int = 1) -> str:
    """A seed's first run keeps the historical id; a repeat (S0.7) gets `-rep<n>`."""
    return f"sweep-{years}y-p{population}-seed{seed}" + (f"-rep{repeat}" if repeat > 1 else "")


def _digest_path(output_dir: Path, run_id: str) -> Path:
    return output_dir / run_id / "run" / run_id / "digest.json"


def _completed(digest_path: Path) -> bool:
    return digest_path.exists() and json.loads(digest_path.read_text(encoding="utf-8")).get("outcome") == "completed"


def _run_flags(args: argparse.Namespace) -> list[str]:
    """The flags that make this sweep one arm (PLAN_BEYOND_CI W2.1), passed to every run."""
    return [
        "--engine", args.engine, "--profile", args.profile,
        *(["--threshold", repr(args.threshold)] if args.threshold is not None else []),
        *(["--thinking-token-budget", str(args.thinking_token_budget)] if args.thinking_token_budget is not None else []),
        *(["--freeze-amendments"] if args.freeze_amendments else []),
        *(flag for w in sorted(set(args.without)) for flag in ("--without", w)),
        *(["--stakeholders", str(args.stakeholders)] if getattr(args, "stakeholders", 0) else []),
        *(["--told"] if getattr(args, "told", False) else []),
    ]


def _claim_output_dir(output_dir: Path, run_flags: Sequence[str]) -> None:
    """One output directory is one arm: record its flags, and refuse a sweep with other flags,
    so a --resume-sweep into the wrong directory cannot count one arm's runs as the other's."""
    record = output_dir / "sweep_flags.json"
    if record.exists():
        recorded = json.loads(record.read_text(encoding="utf-8"))
        if recorded != list(run_flags):
            raise SystemExit(f"{output_dir} holds a sweep run with {recorded}, not {list(run_flags)}: use another --output-dir")
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps(list(run_flags)), encoding="utf-8")


def _flagship_args(
    *, years: int, population: int, seed: int, repeat: int, seats: int, output_dir: Path, max_batch_replays: int,
    run_flags: Sequence[str], model: str | None = None,
) -> list[str]:
    """The arguments run_polity_flagship.py gets for one run of the sweep."""
    return [
        *run_flags,
        "--years", str(years),
        "--population", str(population),
        "--seats", str(seats),
        "--seed", str(seed),
        "--run-id", _run_id_for(years, population, seed, repeat),
        "--output-dir", str(output_dir),
        "--max-batch-replays", str(max_batch_replays),
        *(["--model", model] if model is not None else []),
    ]


def _refuse_other_settings(
    *, years: int, population: int, seats: int, output_dir: Path,
    max_batch_replays: int, run_flags: Sequence[str], model: str | None = None,
) -> None:
    """One folder is one way of counting. Every run of these years and population that the folder would keep,
    finished or with a checkpoint to resume from, must have been begun under the config it would get now: the same
    `config_hash` a single run's checkpoint is refused on, which holds the profile, its version and every setting. A
    run that recorded none cannot be told apart and is refused too. Seeds not asked for this time are compared as
    well: a later call, or a script reading the whole folder, counts them. Checked before anything runs; nothing is
    deleted or rerun."""
    others = []
    name = re.compile(rf"sweep-{years}y-p{population}-seed(-?\d+)(?:-rep(\d+))?")
    held = [m for path in output_dir.glob("sweep-*") if path.is_dir() and (m := name.fullmatch(path.name))]
    for seed, repeat in sorted((int(m[1]), int(m[2] or 1)) for m in held):
        run_id = _run_id_for(years, population, seed, repeat)
        digest_path = _digest_path(output_dir, run_id)
        if not (digest_path.with_name("checkpoint.json").exists() or _completed(digest_path)):
            continue  # not started, or died before its first checkpoint: nothing to count, --resume-sweep restarts it
        try:
            then = json.loads(digest_path.with_name("run_metadata.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):  # missing or torn: what it ran under is unknown
            then = {}
        now = config_from_argv(_flagship_args(
            years=years, population=population, seed=seed, repeat=repeat, seats=seats, output_dir=output_dir,
            max_batch_replays=max_batch_replays, run_flags=run_flags, model=model,
        ))
        if then.get("config_hash") == config_hash(now):
            continue
        ran = (
            f"profile {then['profile']} version {then['profile_version']}"
            if "profile_version" in then else "no profile version recorded"
        )
        same = (then.get("profile"), then.get("profile_version")) == (now.run.profile, now.run.profile_version)
        others.append(
            f"  {run_id}: {ran} (commit {str(then.get('git_sha') or 'not recorded')[:8]}); "
            f"now profile {now.run.profile} version {now.run.profile_version}"
            + (", other settings (pass the same --seats, --model and --max-batch-replays as before; "
               "see its run_metadata.json)" if same else "")
        )
    if others:
        raise SystemExit(
            f"{output_dir} holds runs that this batch would not repeat as they are, so they are not counted together:\n"
            + "\n".join(others)
            + "\nNothing was run or deleted. Use a new --output-dir for this batch, or finish the old one from the "
            "commit it began on."
        )


def _run_one_seed(
    *, years: int, population: int, seed: int, repeat: int, seats: int, output_dir: Path, max_batch_replays: int,
    resume_sweep: bool, run_flags: Sequence[str], model: str | None = None,
) -> trial.TrialResult:
    run_id = _run_id_for(years, population, seed, repeat)
    run_dir = output_dir / run_id
    digest_path = _digest_path(output_dir, run_id)

    if resume_sweep and _completed(digest_path):
        return trial.TrialResult(ok=True, detail=f"already completed (skipped): {run_id}")

    args = [
        sys.executable, str(_FLAGSHIP_SCRIPT),
        *_flagship_args(
            years=years, population=population, seed=seed, repeat=repeat, seats=seats, output_dir=output_dir,
            max_batch_replays=max_batch_replays, run_flags=run_flags, model=model,
        ),
    ]
    checkpoint_path = run_dir / "run" / run_id / "checkpoint.json"
    if resume_sweep and run_dir.exists():
        if checkpoint_path.exists():
            args.append("--resume")
        else:
            # A run_dir with no checkpoint yet means an earlier attempt was
            # interrupted before its first per-tick checkpoint -- run_flagship
            # itself refuses --resume in that case (FileNotFoundError), and
            # there is nothing worth resuming anyway. --force clears it and
            # starts this seed clean, mirroring run_flagship's own "an empty
            # or half-started run_dir is not worth preserving" judgment.
            args.append("--force")

    log_path = output_dir / f"{run_id}.log"
    output_dir.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as log_file:
        completed = subprocess.run(
            args, cwd=_FAST_API_VOTER_DIR, stdout=log_file, stderr=subprocess.STDOUT, check=False,
        )

    if completed.returncode != 0:
        return trial.TrialResult(
            ok=False, detail=f"run_id={run_id} exited {completed.returncode} -- see {log_path}",
        )

    if not digest_path.exists():
        return trial.TrialResult(ok=False, detail=f"run_id={run_id} exited 0 but no digest.json at {digest_path}")

    digest = json.loads(digest_path.read_text(encoding="utf-8"))
    summary = {
        "run_id": run_id,
        "outcome": digest.get("outcome"),
        "office_occupancy": digest.get("office_occupancy"),
        "llm_fallbacks": digest.get("llm_fallbacks"),
        "llm_fallback_alerts": digest.get("llm_fallback_alerts"),
        "last_tick_journaled": (digest.get("ticks") or {}).get("last_tick_journaled"),
        "planned_total": (digest.get("ticks") or {}).get("planned_total"),
    }
    return trial.TrialResult(
        ok=digest.get("outcome") == "completed",
        decoded_tokens=sum((digest.get("llm_decisions") or {}).values()) or None,
        detail=json.dumps(summary, sort_keys=True),
    )


def _load_run(output_dir: Path, years: int, population: int, seed: int, repeat: int) -> SweepRun:
    run_id = _run_id_for(years, population, seed, repeat)
    digest_path = _digest_path(output_dir, run_id)
    if not digest_path.exists():
        return SweepRun(seed=seed, repeat=repeat, run_id=run_id, outcome="missing")
    digest = json.loads(digest_path.read_text(encoding="utf-8"))
    # Exact per-type counts from progress.json, not the digest's rounded rates.
    progress_path = digest_path.with_name("progress.json")
    progress = json.loads(progress_path.read_text(encoding="utf-8")) if progress_path.exists() else {}
    metadata_path = digest_path.with_name("run_metadata.json")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    trajectory = digest.get("trajectory") or {}  # plan-scenarios-v1 step 1; absent in older digests
    return SweepRun(
        seed=seed, repeat=repeat, run_id=run_id, outcome=str(digest.get("outcome")),
        office_occupancy=digest.get("office_occupancy"),
        # another version's label is another rule's: left out of the table, never counted beside these
        archetype=trajectory.get("archetype") if trajectory.get("archetype_version") == ARCHETYPE_VERSION else None,
        plausibility_failed=None if "plausibility_failed" not in trajectory else tuple(trajectory["plausibility_failed"]),
        yearly=trajectory.get("yearly"),
        last_election=(digest.get("effective_parties") or [None])[-1],
        decisions_by_type=dict(progress.get("decisions_by_type") or {}),
        fallback_by_type=dict(progress.get("fallback_by_type") or {}),
        run_metadata=metadata,
        constitution=_amendments(digest_path.with_name("events.jsonl")),
    )


def _amendments(events_path: Path) -> tuple[tuple[int, str, Any], ...] | None:
    """The run's constitutional history, from its journal (the digest counts amendments but does not
    name them): None when the journal is missing or damaged beyond a torn last line, so an unknown
    history is never taken for an unamended one."""
    if not events_path.is_file():
        return None
    events, skipped = read_journal_tolerant(events_path)
    if skipped > 1:
        return None
    return tuple(
        (e["tick"], e["payload"].get("article", "?"), e["payload"].get("new"))
        for e in events if e.get("event_type") == "constitution_amended"
    )


def _rules(constitution: tuple[tuple[int, str, Any], ...] | None) -> str:
    if constitution is None:
        return "unknown (journal missing or damaged)"
    return "; ".join(f"{article.split('.')[-1]} {value} at t{tick}" for tick, article, value in constitution) or "unamended"


def _label(run: SweepRun) -> str:
    return f"seed {run.seed}" if run.repeat == 1 else f"seed {run.seed} rep {run.repeat}"


def _divergence_note(runs: list[SweepRun], divergence: RedFlag) -> list[str]:
    """S0.7's flags stay as pre-registered. The first two judge each run on its own; the third pools: its
    spread takes every seed's first run, and each repeat is set against its seed's first run, whatever
    constitution each ran under (ADR-015). Say so when that flag was evaluated across histories."""
    if divergence.status == "not evaluable":
        return []
    # The runs the flag compared: those with an office_occupancy.
    firsts = [r for r in first_completed_runs(runs) if r.office_occupancy is not None]
    histories = constitution_groups(firsts)
    first_history = {r.seed: r.constitution for r in firsts}
    parts = []
    if len(histories) > 1 or None in histories:
        known = len(histories) - (None in histories)
        mixed = [f"{known} known constitutional histor{'y' if known == 1 else 'ies'}"] if known else []
        mixed += ["runs whose history is unknown"] if None in histories else []
        parts.append(f"its across-seed spread mixes {' and '.join(mixed)}")
    crossed = [
        _label(r) for r in runs
        if r.completed and r.repeat > 1 and r.office_occupancy is not None and r.seed in first_history
        and (None in (r.constitution, first_history[r.seed]) or r.constitution != first_history[r.seed])
    ]
    if crossed:
        parts.append(f"set against a first run of another or unknown history: {', '.join(crossed)}")
    return [f"- note on the third flag: {'; '.join(parts)} (see Constitutions)"] if parts else []


def _interval(bounds: tuple[float, float] | None, fmt: str = ".4f") -> str:
    return "not computable" if bounds is None else f"{bounds[0]:{fmt}} to {bounds[1]:{fmt}}"


def _per_run_section(runs: list[SweepRun]) -> list[str]:
    lines = [
        "## Per-run results\n",
        "| seed | repeat | run_id | outcome | office_occupancy | last legislative election: tick, ENP seats / votes, parties | types above 10% fallback |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in runs:
        over = {t: f"{rate:.1%}" for t, rate in r.fallback_rates().items() if rate > 0.10}
        occupancy = "-" if r.office_occupancy is None else f"{r.office_occupancy:.4f}"
        e = r.last_election
        shown = {key: "-" if e is None or e[key] is None else e[key] for key in ("by_seats", "by_votes")}
        enp = "-" if e is None else f"t{e['tick']}: {shown['by_seats']} / {shown['by_votes']}, {e['parties_standing']}"
        lines.append(f"| {r.seed} | {r.repeat} | {r.run_id} | {r.outcome} | {occupancy} | {enp} | {over or '-'} |")
    return [*lines, ""]


def _occupancy_summary(values: list[float]) -> list[str]:
    if len(values) >= 2:
        return [
            f"- n={len(values)}, mean={statistics.fmean(values):.4f}, stdev={statistics.stdev(values):.4f}, "
            f"min={min(values):.4f}, max={max(values):.4f}",
            f"- 95% BCa bootstrap interval for the mean: {_interval(mean_bca_interval(values))}",
            f"- 95% prediction interval for one new seed: {_interval(prediction_interval(values))}",
        ]
    if values:
        return [f"- only one completed seed with office_occupancy: {values[0]:.4f} (no variance to report)"]
    return ["- no completed seed produced an office_occupancy value yet"]


def _occupancy_section(firsts: list[SweepRun]) -> list[str]:
    lines = ["## office_occupancy across seeds (first completed run per seed)\n"]
    groups = constitution_groups(firsts)
    if len(groups) <= 1 and None not in groups:
        values = [r.office_occupancy for r in firsts if r.office_occupancy is not None]
        return [*lines, *_occupancy_summary(values), ""]
    # ADR-015: the seeds did not run under one set of rules, so occupancy is pooled within a shared
    # constitutional history only.
    lines.append(f"- **not pooled across seeds:** they ran under {len(groups)} constitutional histories (see Constitutions)")
    alone = []
    for constitution, members in groups.items():
        values = [r.office_occupancy for r in members if r.office_occupancy is not None]
        if constitution is not None and len(values) >= 2:
            lines += [f"- {_rules(constitution)} ({', '.join(map(_label, members))}):", *("  " + line for line in _occupancy_summary(values))]
        else:
            alone += [_label(r) for r in members]
    if alone:
        lines.append(f"- not summarised (alone in their history, or history unknown): {', '.join(alone)}")
    return [*lines, ""]


def _constitution_section(runs: list[SweepRun]) -> list[str]:
    lines = ["## Constitutions (ADR-015; every completed run)\n"]
    lines += [f"- {_rules(constitution)}: {', '.join(map(_label, members))}" for constitution, members in constitution_groups(runs).items()]
    return [*lines, ""]


def _fallback_section(firsts: list[SweepRun]) -> list[str]:
    alerted = sum(any(rate > 0.10 for rate in r.fallback_rates().values()) for r in firsts)
    lines = [
        "## Fallback rates (first completed run per seed)\n",
        f"- seeds with any type above 10%: {alerted}/{len(firsts)}, 95% Clopper–Pearson "
        f"{_interval(clopper_pearson(alerted, len(firsts)), '.1%')}\n",
        "| decision type | fallbacks / decisions, pooled | rate | 95% Clopper–Pearson |",
        "|---|---|---|---|",
    ]
    for decision_type in sorted({t for r in firsts for t in r.decisions_by_type}):
        decisions = sum(r.decisions_by_type.get(decision_type, 0) for r in firsts)
        fallbacks = sum(r.fallback_by_type.get(decision_type, 0) for r in firsts)
        lines.append(
            f"| {decision_type} | {fallbacks} / {decisions} | {fallbacks / decisions:.2%} "
            f"| {_interval(clopper_pearson(fallbacks, decisions), '.2%')} |"
            if decisions else f"| {decision_type} | 0 / 0 | - | - |"
        )
    return [*lines, ""]


def _diversity_section(firsts: list[SweepRun]) -> list[str]:
    """plan-scenarios-v1 step 1: how varied the ensemble is and the divergence test, over each seed's first
    completed run that carries a trajectory. Reported beside refuse-to-average, not in its place: a distance
    between two runs needs no shared constitution, a pooled mean does."""
    # A digest from before step 1, or one whose series lack a feature this code expects, is left out and
    # named, so a mixed directory still gets its summary.
    runs = [r for r in firsts if r.archetype is not None and r.yearly is not None and set(FEATURES) <= set(r.yearly)]
    left_out = [_label(r) for r in firsts if r not in runs]
    lines = ["## Diversity and the divergence test (plan-scenarios-v1; first completed run per seed)\n"]
    if left_out:
        lines.append(f"- without a comparable trajectory (digest older than step 1, another label version or feature set): {', '.join(left_out)}")
    if not runs:
        return [*lines, "- no completed run carries a trajectory yet", ""]
    series = {r.run_id: r.yearly or {} for r in runs}
    ensemble = diversity({r.run_id: str(r.archetype) for r in runs}, pairwise_distances(series))
    by_year = divergence_by_year(series)
    verdict = divergence_verdict(by_year, ensemble, sum(not r.plausibility_failed for r in runs) / len(runs))
    distance = ensemble["mean_pairwise_distance"]
    lines += ["| run | archetype | band checks failed |", "|---|---|---|"]
    lines += [f"| {_label(r)} | {r.archetype} | {', '.join(r.plausibility_failed or ()) or '-'} |" for r in runs]
    lines += [
        "",
        f"- archetypes: {ensemble['archetypes']}; entropy {ensemble['archetype_entropy_bits']:.2f} bits; "
        f"largest share {ensemble['largest_archetype_share']:.0%}; "
        f"mean pairwise distance {'needs two runs' if distance is None else f'{distance:.2f}'}",
        f"- mean pairwise distance by year: {', '.join(f'{d:.2f}' for d in by_year) or 'needs two runs'}",
        "- verdict: " + "; ".join(
            f"{name} {'not evaluable' if ok is None else 'yes' if ok else 'no'}" for name, ok in verdict.items()
        ),
    ]
    return [*lines, ""]


def _provenance_section(runs: list[SweepRun]) -> list[str]:
    lines = ["## Provenance (S0.4)\n"]
    completed = [r for r in runs if r.completed]
    differences = provenance_differences(runs)
    if not any(r.run_metadata.get("git_sha") for r in completed):
        lines.append("- not recorded: these runs predate run provenance (S0.4)")
    elif not differences:
        first = completed[0].run_metadata
        lines.append(
            f"- all {len(completed)} completed runs share git_sha {first.get('git_sha')}, prompt source "
            f"{str(first.get('prompt_source_sha256'))[:16]}, vLLM {first.get('vllm_version')} "
            f"({str(first.get('vllm_image_id'))[:19]}), {first.get('served_model_repo')} @ "
            f"{str(first.get('served_model_revision'))[:8]}, dirty paths {first.get('git_dirty_paths')}"
        )
    else:
        lines.append("- **MIXED: these runs are not one experiment.** Differing fields:")
        lines += [f"  - {name}: {values}" for name, values in differences.items()]
    return [*lines, ""]


def _audit_section(output_dir: Path, firsts: list[SweepRun]) -> list[str]:
    """The decision audit (decision_audit.py) of each seed's first completed run."""
    audits = {f"seed {r.seed}": audit_run(_digest_path(output_dir, r.run_id).parent) for r in firsts}
    return render_audit(audits) if any(a.types or a.pressure for a in audits.values()) else []


def _write_sweep_summary(
    output_dir: Path, years: int, population: int, seeds: list[int], run_flags: Sequence[str] = (),
) -> Path:
    """Generated from each run's own digest.json and progress.json -- never
    hand-typed. Across-seed statistics use each seed's first completed run;
    repeats of a seed are reported against them, and S0.7's pre-registered red
    flags are evaluated here (api/domain/polity/sweep_statistics.py), so the
    results doc S0.8 needs is this file, read against the pre-registration."""
    runs = [_load_run(output_dir, years, population, seed, repeat) for seed, repeat in sweep_run_plan(seeds)]
    firsts = first_completed_runs(runs)
    flags = red_flags(runs)
    lines = [
        f"# Seed sweep — {years}y, population {population} ({len(runs)} runs)\n",
        f"- run flags (this sweep's arm): `{' '.join(run_flags) or 'none recorded'}`",
        f"- seeds requested, in order: {seeds}",
        f"- completed: {sum(r.completed for r in runs)}/{len(runs)} runs; {len(firsts)} distinct seeds completed\n",
        *_provenance_section(runs),
        *_per_run_section(runs),
        *_constitution_section(runs),
        *_occupancy_section(firsts),
        *_fallback_section(firsts),
        *_diversity_section(firsts),
        *_audit_section(output_dir, firsts),
        "## Pre-registered red flags (S0.7)\n",
        *[f"- **{flag.name}**: {flag.status} -- {flag.detail}" for flag in flags],
        *_divergence_note(runs, flags[-1]),
        "",
    ]
    summary_path = output_dir / f"sweep-{years}y-p{population}-summary.md"
    summary_path.write_text("\n".join(lines), encoding="utf-8")
    return summary_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--population", type=int, required=True)
    parser.add_argument(
        "--seats", type=int, default=None,
        help="sortition_chamber.seats -- defaults to run_polity_flagship.py's own default (75); "
             "override for a small smoke-test population where 75 would exceed it",
    )
    parser.add_argument("--years", type=int, required=True)
    parser.add_argument(
        "--seeds", required=True,
        help="comma-separated list of integer seeds; a seed listed twice runs twice (the second as -rep2), "
             "which measures inference noise at a fixed seed",
    )
    parser.add_argument("--max-batch-replays", type=int, default=2)
    parser.add_argument("--model", default=None, help="passed to run_polity_flagship.py --model (S2.3)")
    # PLAN_BEYOND_CI W2.1. One arm of a two-arm experiment is one sweep with its own --output-dir,
    # so two arms never share a summary; paired_contrast pairs them afterwards.
    parser.add_argument("--engine", choices=("llm", "deterministic"), default="llm")
    parser.add_argument("--profile", choices=tuple(PROFILES), default="flagship")
    parser.add_argument("--threshold", type=float, default=None, help="passed to run_polity_flagship.py --threshold")
    parser.add_argument("--thinking-token-budget", type=int, default=None, help="passed to run_polity_flagship.py")
    parser.add_argument("--freeze-amendments", action="store_true", help="passed to run_polity_flagship.py")
    parser.add_argument("--without", action="append", choices=sorted(WITHOUT), default=[],
                        help="passed to run_polity_flagship.py (OBS-048's arms); repeatable")
    parser.add_argument("--stakeholders", type=int, default=0, help="passed to run_polity_flagship.py (ADR-047)")
    parser.add_argument("--told", action="store_true", help="passed to run_polity_flagship.py (ADR-047's told arm)")
    parser.add_argument("--output-dir", type=Path, default=Path("scripts/seed_sweep_runs"))
    parser.add_argument(
        "--resume-sweep", action="store_true",
        help="skip seeds whose digest.json already shows outcome=completed; --resume any partial run_dir",
    )
    parser.add_argument("--hypothesis", default=None, help="override the default pre-registered hypothesis text")
    parser.add_argument(
        "--decision-criterion", default=None,
        help="the pre-registered reading, recorded with the experiment (S0.7: point at the pre-registration doc)",
    )
    parser.add_argument("--planned-n", type=int, default=None, help="defaults to len(seeds)")
    args = parser.parse_args(argv)

    article = ARTICLES["institutions.electoral_threshold"]
    if args.threshold is not None and not article.allows(args.threshold):
        parser.error(f"--threshold is a share from {article.low} to {article.high} (the article's range): 0.03 for 3%, "
                     f"not {args.threshold}")
    run_flags = _run_flags(args)
    seeds = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
    if not seeds:
        parser.error("--seeds must name at least one seed")
    _claim_output_dir(args.output_dir, run_flags)
    _refuse_other_settings(
        years=args.years, population=args.population, seats=args.seats or 75, output_dir=args.output_dir,
        max_batch_replays=args.max_batch_replays, run_flags=run_flags, model=args.model,
    )

    hypothesis = args.hypothesis or (
        f"office_occupancy and the per-type LLM fallback rate at population={args.population}, "
        f"years={args.years} are stable across seeds (low seed-to-seed variance), i.e. a single "
        "seed is representative of this configuration -- plan-distribution-positions-seeds.md's "
        "own open §4.3 'seed_representativeness: unvalidated' question."
    )
    experiment = registration.register(
        hypothesis=hypothesis,
        decision_criterion=args.decision_criterion or (
            "No structured threshold registered -- office_occupancy's stdev across seeds is read "
            "against its own mean by a human, alongside whether any seed's fallback alerts differ "
            "qualitatively from the others (see the generated sweep summary, not this report)."
        ),
        planned_n=args.planned_n or len(seeds),
        budget_description=f"{len(seeds)} seeds x ~{args.years}y/p{args.population} runs: {' '.join(run_flags)}",
    )
    print(f"registered experiment {experiment.experiment_id}: {experiment.hypothesis}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    plan = sweep_run_plan(seeds)
    for i, (seed, repeat) in enumerate(plan, start=1):
        print(f"[{i}/{len(plan)}] seed={seed} repeat={repeat} ...", flush=True)
        result = trial.record_trial(
            experiment.experiment_id, i,
            container_name="vllm-polity",
            inference_backend="vllm" if args.engine == "llm" else "none (deterministic engine)",
            run_call=lambda seed=seed, repeat=repeat: _run_one_seed(
                years=args.years, population=args.population, seed=seed, repeat=repeat, seats=args.seats or 75,
                output_dir=args.output_dir, max_batch_replays=args.max_batch_replays,
                resume_sweep=args.resume_sweep, model=args.model, run_flags=run_flags,
            ),
        )
        print(f"  -> ok={result.ok} detail={result.detail}", flush=True)

    report_path = args.output_dir / f"harness-report-{experiment.experiment_id}.md"
    report_path.write_text(report.generate_report(experiment.experiment_id), encoding="utf-8")
    summary_path = _write_sweep_summary(args.output_dir, args.years, args.population, seeds, run_flags)

    print(f"\nharness report: {report_path}")
    print(f"sweep summary: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
