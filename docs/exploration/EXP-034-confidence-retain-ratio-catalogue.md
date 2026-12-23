# EXP-034 — A confidence vote above one half, as a catalogue dimension (ADR-031 C, Stage 4c)

- **Date**: 2026-12-22 · **Status**: measured, preregistered; the setting adopted at 0.55 in the scenario profile by the owner (2026-12-23) · **Real cost**: about 2 h of CPU on 8 workers (10,000 runs), no GPU
- **Verdict in one sentence**: raising the confidence vote's retain bar above one half multiplies recalls by up to twenty, without moving the archetype mix. Over the whole range 0.5-0.7 it fails ADR-031's registered gate (36% of recalls remove a president above 0.6 approval, the bar is 25%). The lowest third (0.5-0.567) passes the gate but recalls in only 1.8% of runs.

## Starting hypothesis

ADR-031: since ADR-025, a president is never recalled. Gate G2 failed, so the instrument is the rule engine. Stage 4a measured 93 recalls in 10,000
runs on it, at any recall floor or petition threshold. The owner chose option C (2026-12-22): restate ADR-025's rule so that a vote can retain only
above a share higher than one half. It was built as `petition.confidence_retain_ratio` (#1230, 0.5 by default) and tested as a catalogue dimension,
gated by ADR-031's own registered condition: it fails if more than a quarter of recalls remove a president whose approval is above 0.6.

## Protocol

Preregistered before the run: `polity-runs/bench/retain/PREREGISTRATION.md`; runner `run.py`, reader `read.py`.

- **Points and seeds:** Stage 4a's design ([EXP-033](./EXP-033-institutional-catalogue-ten-seeds.md)): 1,000 points of `sample(1000, seed 1)`, ten seeds a point, the same seeds, 15 years, 100 citizens, the rule-only scenario twin, on a9251723 (profile 8).
- **The retain ratio:** each point gets one, drawn in [0.5, 0.7] by its own Latin hypercube.
- **What a row records:** every confidence vote, and every recall with the president's last journaled approval (`legitimacy_updated`) at or before it.
- **Readings:**
  - G, the share of recalls above 0.6 approval (fails above 25%), pooled and by thirds of the ratio;
  - S, ADR-031's success parts (at least 30% of runs with a recall; at least half of the recalls below 0.5 approval);
  - E, the ratio's eta² over the points;
  - D, the same points and seeds against Stage 4a (ratio 0.5).

## What it found

10,000 runs, 0 errors, 37,426 confidence votes, 1,077 lost, 1,077 recalls, approval known for all.

| retain ratio | runs | recalls | G: above 0.6 approval | S: runs with a recall | S: recalls below 0.5 approval |
|---|---:|---:|---:|---:|---:|
| pooled | 10,000 | 1,077 | 35.6% **fail** | 8.3% (short) | 30.2% (short) |
| [0.500, 0.567) | 3,340 | 63 | 17.5% pass | 1.8% (short) | 50.8% ok |
| [0.567, 0.633) | 3,330 | 263 | 29.7% **fail** | 6.8% (short) | 29.7% (short) |
| [0.633, 0.700] | 3,330 | 751 | 39.1% **fail** | 16.3% (short) | 28.6% (short) |

- **E:** the ratio explains 19% of the variation in recalls a run (eta² 0.191), and at most 0.009 of any archetype share.
- **D:** on the same points and seeds, recalls a run go from 0.009 (4a) to 0.108. The label shares barely move:
  - alternation 0.598 → 0.597;
  - churn 0.155 → 0.154;
  - stasis 0.131 → 0.124;
  - realignment 0.116 → 0.107.
- **Not registered, read to choose a value:**
  - In 0.01-wide bins of 500 runs (4 to 18 recalls each, so rough), 0.53 to 0.56 sits at 18-22% of recalls above 0.6, with a recall in about 2% of runs.
  - The 0.56-0.57 bin reads 28%. Bins from 0.58 up read 22-54%.

## What it cost

About 2 h of CPU on 8 workers (19:33 to 21:30), no GPU. Run folders on tmpfs, deleted per run; the rows are in `polity-runs/bench/retain/out/rows.jsonl`.

## Verdict and why

- **By its registered reading, C is not adopted at any value that ADR-031 would accept.**
  - The ranges that recall often enough to matter mostly remove presidents the population still approves: OBS-047's failure, which the gate exists to catch.
  - The range the gate accepts recalls in under 2% of runs, against the 30% ADR-031 asked for.
- **Either way, the institutional map does not change:** recall is a rare event on the rule engine at every setting tried.
- **The owner adopted 0.55 in the scenario profile anyway** (2026-12-23, profile 9). It is inside the third that passes the gate, and clear of the 0.56-0.57 bin that read 28%.
  - Expected effect: a recall in about 2% of runs instead of under 1%, with about a fifth of them removing a president above 0.6 approval.

**What this note does not show:**
- The model engine: the profile change applies to both engines, but only the rule twin was run.
- Another population or length.
- Why so many lost votes remove approved presidents. The keep share and the journaled approval are two tolerance tests, read at different times; their gap was not read.

## What I take from it (portable)

- **A gate taken from the ADR's own failure case is what decided this.** Without it, "recalls go up twentyfold" reads as success.
- **Draw a new dimension's values over the existing catalogue's points and seeds.** That gives a paired comparison with the earlier sweep for free (reading D), without a control arm.
