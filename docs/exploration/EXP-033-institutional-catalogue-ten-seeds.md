# EXP-033 — The institutional catalogue with ten seeds per point (Stage 4a)

- **Date**: 2026-12-18 · **Status**: measured, preregistered; CPU only, rule-only scenario twin · **Real cost**: about 2 h 10 min of CPU on 8 workers (10,000 runs), no GPU
- **Verdict in one sentence**: with ten seeds per point, one of the three registered institutional cuts holds (plurality and two-round favour realignment, lift 1.80); the method and seat-rule cut for alternation and the largest-remainder cut for stasis do not; seed noise carries most of each label's variance, and the environment settings (economy volatility, polarization pressure), not the institutions, explain most of what varies between points (exploratory).

## Starting hypothesis

Stage 4a of `docs/plan/polity/polity-state-2026-11.md`: sweep 5 of the catalogue (`fast_api_voter/scripts/run_polity_catalogue_results.md`) ran
one seed per point, so its PRIM boxes mix a setting's effect with seed noise. The cuts expected to hold were written down before the run: the
method and the seat rule for alternation, plurality and two-round for realignment, largest remainder for stasis.

## Protocol

Preregistered in `polity-runs/bench/catalogue10/PREREGISTRATION.md` before any run of the data. The scripts there (`run.py`, `read.py`) use
the catalogue's own `run_point` and `sample`. They were checked on a pilot of 24 points × 2 seeds with seed base 9, which is not the data.

- Commit 9fcfd35c (polity then moved to 4a48ba18: CI and docs only). Rule-only scenario twin, profile version 7, 15 years, 100 citizens, 14 seats.
- Sweep 5's 1,000 Latin-hypercube points (`catalogue.sample(1000, seed=1)`), each run with ten seeds: seed of point i, repeat j = 100000 + i + j·10,000,000.
  Repeat 0 is sweep 5's seed, but the profile has changed since and sweep 5's rows are gone, so no comparison with sweep 5 was registered.
- **Unit: the point.** Each point's share of its ten runs carrying each archetype (archetype version 3).
- **R1:** for each registered cut, the difference in mean share inside minus outside, one-sided permutation test (10,000 permutations), Holm over three.
- **R2, negative control:** `amendment_threshold` >= 0.7 against below. The setting is inert on the twin.
- **R3, seed noise, descriptive:** ICC(1) of each label across points, and how often a one-seed map gives a point's modal label.

Run log: the first launch was disk-bound beside another session's llama-server, at about 5 s a run. It was stopped at 297 rows, the per-run
folders were moved to tmpfs, and it resumed. One pair left behind by the stop errored and was run again. 10,000 of 10,000 runs, 0 errors. None of
this changes the readings.

## What it found

Labels over all runs: alternation 59.8%, churn 15.5%, stasis 13.1%, realignment 11.6%, one collapse and one dominant-party run. Inside the
plausibility band: 33.3%.

**R1, the registered cuts** (`read.py runs`):

| archetype | cut (inside) | inside | outside | lift | p | Holm | |
|---|---|---:|---:|---:|---:|---:|---|
| realignment | method in {plurality, two_round} | 0.165 (n=333) | 0.092 | 1.80 | 0.0001 | 0.0003 | **holds** |
| alternation | method in {irv, borda, copeland, schulze} and seat_rule = dhondt | 0.613 (n=224) | 0.594 | 1.03 | 0.124 | 0.124 | does not hold |
| stasis | seat_rule = largest_remainder | 0.141 (n=333) | 0.126 | 1.11 | 0.032 | 0.063 | does not hold |

**R2, negative control:** no effect on any of the three shares (diffs +0.011, -0.001, +0.008; p 0.41, 0.91, 0.29).

**R3, seed noise:**
- **ICC(1):** alternation 0.107, churn 0.135, stasis 0.016, realignment 0.170. Most of a label's variance lies between the seeds of one point,
  not between points.
- **One-seed map:** a single seed (repeat 0) gives a modal label of its point at 687 of 1,000 points (69%; 75 points have tied modes). On average,
  64% of a point's runs carry its modal label.

**Exploratory, not registered** (`explore.py runs`, output in `EXPLORE.txt`). The share of the between-point variance of each archetype's share
that each dimension explains (eta², levels or tertiles):

| archetype | largest | second | method | seat rule |
|---|---|---|---:|---:|
| alternation | economy volatility 0.35 (low 0.74, high 0.43) | polarization pressure 0.05 | 0.027 | 0.003 |
| churn | economy volatility 0.49 (low 0.02, high 0.31) | polarization pressure 0.03 | 0.007 | 0.005 |
| stasis | economy volatility 0.12 (low 0.18, high 0.08) | recall floor 0.01 | 0.007 | 0.005 |
| realignment | polarization pressure 0.29 (low 0.01, high 0.22) | economy volatility 0.09 | 0.067 (plurality 0.20) | 0.001 |
| inside the band | economy volatility 0.16 | method 0.073 (plurality 0.44) | 0.073 | 0.006 |

## What it cost

About 2 h 10 min of CPU and one stop. Reading takes 18 s.

## Verdict and why

- The single-seed map overstated what the institutions do on the twin. Of its institutional cuts, only plurality and two-round favouring
  realignment survives ten seeds.
- Seed noise is the larger part of each label. Stasis in particular is almost all noise: its ICC is 0.016.
- The two environment settings carry most of what does vary between points: economy volatility (alternation, churn, stasis) and polarization
  pressure (realignment).

For Stage 4, the most distinct cells for 4b are economy volatility × polarization pressure, rather than method × seat rule; the owner
confirms that choice. The decisions of 4c (ADR-031, ADR-032's options) are the owner's, on these numbers and 2b's.

## What I take from it

A map built from one run per point should be read as a hypothesis. Ten seeds turned four of its boxes into one cut that holds.

Not covered: the model engine; one population size and one run length; other realignment and churn thresholds.
