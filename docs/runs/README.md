# Run stories

The story of a Polity run (what the simulated society went through, election by election, and what
the population did), written from the run's `digest.json` by the `run-narrator` agent (`/log-run`).
Every factual claim carries an anchor such as `[e7921: elected t28 c463]`: the `event_id`, type,
tick and citizen of the journal event that backs it, checked with
`python scripts/check_timeline_claims.py <run_dir> --timeline <story>` (from `fast_api_voter/`).

Run directories are not in the repository: they are gigabytes, and `.gitignore` keeps them out. The
stories here are copies, so the runs can be read without them. The `/polity` explorer of the static
site reads a compact export (`voter-app/polity-export/`); an explorer key opens a run there
(`/polity?run=<key>`). Since 2026-12-23 the export carries the three reference runs below, not the
three full runs.

## The three reference runs (Stage 5, 2026-12-23)

30 simulated years, 500 citizens, a 75-seat chamber, the **scenario profile, version 10**, on the
**rule engine** (no model: after gate G2 the rule engine is the instrument, `polity-state-2026-11.md`
Stage 2). Same seeds as the full runs. Code `850c3e6f`, clean tree; command, from `fast_api_voter/`:
`python scripts/run_polity_flagship.py --profile scenario --engine deterministic --years 30
--population 500 --seats 75 --seed <seed> --run-id reference-scenario10-30y-p500-seed<seed>`.

| Run | Seed | Archetype (blocks) | Presidents | Alternations | Re-elections | Recalls | Plausibility | Wall clock | Explorer key |
|---|---|---|---|---|---|---|---|---|---|
| `reference-scenario10-30y-p500-seed1` | 1 | stasis (stasis, stasis, alternation) | 8 terms | 5 | 2 | 0 | fails turnout (mean 0.866, band 0.50-0.85) | 162 s | `447499c6938eee3f` |
| `reference-scenario10-30y-p500-seed2` | 2 | stasis (stasis, stasis, alternation) | 8 terms | 6 | 1 | 0 | fails turnout (mean 0.854, band 0.50-0.85) | 118 s | `2a2e774fa8b82e8a` |
| `reference-scenario10-30y-p500-seed42` | 42 | alternation (alternation, stasis, alternation) | 8 terms | 7 | 0 | 0 | passes (turnout 0.833) | 62 s | `757330a4f9c2c87d` |

The rule engine journals no individual ballots, so the explorer's vote lens is unavailable on these
runs (`vote_coverage` "none") and biographies carry no votes; the full runs had the 10% audit
sample (ADR-011). They illustrate the profile; they do not measure it. Seed noise carries most of a run's label
(EXP-033: ICC 0.02-0.17), so a label here says what one seed did, not what the profile does.
No story is written for them (Stage 4d writes one only for a run kept as an archetype's example).

## The three full runs (no longer in the export)

30 simulated years, 500 citizens, the flagship profile (the LLM, accountability, events, the social
graph and a 75-seat chamber on; emotions, opinion dynamics and legislation off: plan-full-run D5),
model `qwen3:8b` (`Qwen/Qwen3-8B-AWQ`) on vLLM 0.30.0, on one 16 GB RTX 5070 Ti. All three
completed their 120 ticks in one attempt. Plan and decisions:
[`plan-full-run.md`](../plan/polity/plan-full-run.md). They predate the fixes recorded in OBS-028
and later, and the exploration-profile mechanisms (ADR-014 onward).

**Dated note, 2026-12-27: these three runs predate the agent mechanisms.** They started on 26 and 27
September 2026 (UTC); ADR-014, the first of them, was added on 28 September. No agent, forum,
founded party, coalition talk or amendable constitution is in them. They are the runs the
[publication checklist](../preprint/publication-checklist.md) archives.

| Run | Seed | Code commit | Wall clock | Explorer key | Story |
|---|---|---|---|---|---|
| `full-30y-p500-seed1-20260926` | 1 | `cca7d12a` | 7,162 s | `81aa1c96f54109d1` | [story](full-30y-p500-seed1.md) |
| `full-30y-p500-seed2-20260926` | 2 | `cca7d12a` | 7,498 s | `40891af63e3d8811` | [story](full-30y-p500-seed2.md) |
| `full-30y-p500-seed42-20260926` | 42 | `e362f4d3` | 7,705 s | `f94644cd849efaa8` | [story](full-30y-p500-seed42.md) |

Commit, model and timings come from each run's `run_metadata.json` and `digest.json`.

Each story passes `check_timeline_claims.py` against its run's journal with 0 contradicted
anchors (seed 1: 75 anchors; seed 2: 61; seed 42: 37). Zeros that come from the configuration
(legislation, emotions and opinion dynamics off, a static population) are labelled as such.
The blank-vote figures in them are the model's answers on the uncounted 10% audit probe
(ADR-011), drawn from the whole population, not the electorate's blank voting.
