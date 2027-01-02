# Blame filter: the test on seeds

> **status:** rules written 2027-01-02, **approved by the owner on 2027-01-02** ("Approve and run", B1 to B5 as
> written), **run the same day**. By the rules 0.33 passes and is [the proposal](#results-2027-01-02); 0.65 passes too.
> The setting tested is [ADR-059](../../adr/ADR-059-blame-filter.md)'s `vote.blame_discount`, built and still off.

**The question.** If citizens who approve of the president discount bad results, is a president who runs again
re-elected more often, and does a president who keeps their pledge lose office less often, without breaking the other
[realism targets](realism-targets.md) or making the runs alike?

## Results (2027-01-02)

**By the rules, strength 0.33 passes and is proposed.** 0.65 passes too, with larger gains; the ceiling passes the
readings and cannot be proposed (B2). Nothing is turned on.

- **0.33 passes by little on M1:** +5.4 points of re-election against a margin of 5, with an interval of 2.8 to 7.9.
- **0.33 does not reach the re-election target:** 58.6% [55.1, 62.1] against 60% or more, so the seeds do not say. At
  0.65 it is met, 67.4% [64.4, 70.5].
- **The filter was not shown to help the faithful president more than the follower:** at no strength is the change of
  the gap told from 0.
- **More runs are labelled stasis as the strength rises:** 19 of 240 off, then 22, 32 and 54 (no verdict on this).

Scenario profile 23, seeds 6001-6240, 1,920 runs in 59.6 minutes on 4 processes (not the 40 expected), at commit
`a9096a4f`, which holds the code merged as #1420. Rows and the reading's whole output:
`/data/polity-runs/blame-filter-test-2027-01-02/`.
After the run, code review had the runner's two off arms set the discount to 0 instead of inheriting it from the
profile; seeds 6001-6004 of both give the same rows as recorded.

### Main figures (faithful president; on less off, 95% interval)

| strength | M1 re-elected when running | verdict | M2 terms lost per run | verdict |
|---|---|---|---|---|
| off | 53.2% | | 1.608 | |
| 0.33 | 58.6%, +5.4 [+2.8, +7.9] points | better | 1.400, -0.21 [-0.31, -0.11] | better |
| 0.65 | 67.4%, +14.2 [+10.6, +17.8] | better | 1.117, -0.49 [-0.63, -0.36] | better |
| 1 (ceiling) | 74.4%, +21.2 [+17.3, +25.0] | better | 0.863, -0.75 [-0.89, -0.60] | better |

### Guards and targets

**Every guard reads no visible change at every strength.** The largest moves at a strength that can be proposed are at
0.65: bills enacted -1.4 points [-3.1, +0.2] and runs inside the band -2.1 points [-5.8, +1.3].

| guard | off | 0.33 | 0.65 | 1 |
|---|---|---|---|---|
| eligible presidents who run | 69.1% | 68.3% | 70.3% | 70.4% |
| R1 bills enacted | 57.8% | 57.7% | 56.4% | 57.0% |
| R3 legislative turnout change, median | -0.075 | -0.075 | -0.080 | -0.085 |
| runs inside the band | 32.9% | 32.1% | 30.8% | 31.7% |
| turnout, presidential | 80.9% | 81.0% | 81.1% | 81.2% |
| turnout, legislative | 77.5% | 77.5% | 77.5% | 77.6% |
| effective parties by seats | 4.25 | 4.25 | 4.26 | 4.25 |
| distance between an arm's runs, against off | | +0.0% | -0.4% | -0.4% |
| turnout check, runs inside (of 238) | 199 | 199 | 194 | 192 |

- The turnout check is not worse: two runs in three or more stay inside with the setting on.
- **Targets:** R1 is not met, off or on (56% to 58%). R3 is met off and on. R2 is not met off; at 0.33 the seeds do not
  say, at 0.65 and 1 it is met. No target met with the setting off stops being met.
- **Bankrupt:** one run in each of the four faithful arms (seed 6120 off, 6069 at 0.33 and 0.65, 6156 at 1). Turnout,
  parties, R3, the turnout check and the distance are read on 238 runs.
  A target is read arm by arm, so R3's target leaves out only that arm's own bankrupt run (239 runs).
- The table's off column is read on all 240 runs or on the 238 of the 0.33 comparison. The other comparisons' off
  figures differ in the last digit.

### Expected effects

| # | reading | result |
|---|---|---|
| E2 | mean approval | **held**: 0.673, 0.686, 0.698, 0.711; each step +0.012 to +0.013, its interval above 0 |
| E3 | re-elected higher at 0.65 than at 0.33 than off | **held**: +5.4 [+2.8, +7.9] points from off to 0.33, +8.8 [+6.0, +11.6] from 0.33 to 0.65 |
| E4 | terms lost lower at 0.65 than off | **held** |
| E5 | recalls not higher at any strength | **held**: 0.037 a run off, 0.033 at each strength (-0.004 [-0.013, 0.000]) |

E1 was not part of the run.

### Faithful against follower

Terms lost by the faithful president less those lost by the follower. It is above 0 at every strength: the faithful
president still loses more.

| strength | gap | change from off [95%] |
|---|---|---|
| off | +0.40 | |
| 0.33 | +0.39 | -0.004 [-0.125, +0.117] |
| 0.65 | +0.29 | -0.108 [-0.263, +0.046] |
| 1 | +0.35 | -0.050 [-0.208, +0.108] |

## The choices, approved before the run

| # | choice made here | what else it could be |
|---|---|---|
| B1 | **240 seeds an arm**, so that a gain of 5 to 6 points of re-election is seen 4 times in 5 | 120, the largest block of the [table](realism-targets.md#what-they-can-show): half the runs, and only a gain of 7 to 9 points is seen 4 times in 5 |
| B2 | **Strengths 0.33 and 0.65** can be proposed; **1** is a ceiling that cannot | Other strengths |
| B3 | **The weakest strength that passes** is proposed | The strongest that passes |
| B4 | **"Faithful" against "follower"** is the profile's president, who never moves, against one who moves 0.05 a year toward the citizens' mean (`candidacy.president_step`, [ADR-049](../../adr/ADR-049-re-election-of-a-sitting-president.md)) | The scripted leaders of [ADR-046's press test](../../adr/ADR-046-press-and-places-proposed.md#test-for-c-to-register-before-any-run) (keep the pledge, drift to the median): they answer in a model's place, on the model engine, which this setting refuses |
| B5 | **Each strength is compared with the setting off**, on the same seeds. The [current rule](polity-state-2026-11.md#4-the-plan) is that runs are compared with each other, never with a control arm: your go grants the exception, as for the [budget](budget-test.md) | No comparison with off: only the targets read on each arm |

## Arms

Rule runs of the scenario profile at the version of the day, no model, 30 years, 100 citizens, 14 seats.

| president | off | 0.33 | 0.65 | 1 (ceiling) |
|---|---|---|---|---|
| faithful (the profile) | `off` | `low` | `survey` | `ceiling` |
| follower (`president_step` 0.05) | `follow-off` | `follow-low` | `follow-survey` | `follow-ceiling` |

0.65 is about the ratio of the [survey's two shares](../../adr/ADR-059-blame-filter.md#the-evidence), and 0.33 half of
it. **The verdicts are read on the faithful arms.** The follower arms answer one question only: whether the filter helps
the faithful president more than the follower.

## Seeds

**6001-6240.** No run under `/data/polity-runs/` and no tracked file of a remote branch was found to use a seed from
6000 to 6999 on 2027-01-02. They are outside 5001-5120, which are kept for
[reading versions](realism-targets.md#amendment-2027-01-02-one-block-of-120-seeds).

**Why 240.** Version 22 reads 51% re-elected on 120 seeds, and about 54% with version 23's budget settings
([budget test](budget-test.md#stage-2-half-weak-passes-under-all-five-variations)): 6 to 9 points under the target. The
table of [smallest visible changes](realism-targets.md#what-they-can-show) gives, for re-election on the same seeds with
every run redrawn, 7 to 9 points at 120 seeds. The width shrinks with the square root of the seeds, so 240 gives about 5
to 6 (computed from the table, not from new draws). 8 arms × 240 seeds is 1,920 runs, about 40 minutes on 4
processes if the machine is otherwise idle (one 30-year development run took 4.4 s).

**For lost office the table has no row.** From the recorded rows of the budget test's setting now on (seeds 4001-4200,
no new run), a run loses about 1.5 presidents at the ballot, with a standard deviation between runs of 1.07. At 240
seeds that gives a change of about **0.2 to 0.3 a run** seen 4 times in 5 (0.27 if the two arms' runs were unrelated,
less as far as the same seed gives alike runs); 6 points of re-election would be about 0.2. So M2 is the blunter of the
two, and "cannot tell" on it is a likely result.

## Readings and verdicts (fixed before the first run)

Differences are on minus off, seed by seed, with a 95% interval from 10,000 resamples of the seeds. The rule is the
[oriented-issues test's](orient-issues-test.md#readings-and-the-rule-for-each-fixed-before-the-first-run): inside the
margin, **no visible change**; otherwise if the interval holds 0, **cannot tell**; otherwise **better** or **worse**
(**higher** or **lower** where neither is better).

**Main figures**

| reading | margin | better |
|---|---|---|
| **M1** re-elected when running (R2) | 5 points | nearer 60% to 80% |
| **M2** terms the faithful president loses, per run: ran again and lost, plus recalled | 0.15 | fewer |

A better M1 does not count if the share of eligible presidents who run reads lower. M2's margin is what 5 points of R2
are worth at the 3 or so re-election bids a run holds.

**Guards** (faithful arms, each against `off`)

| reading | margin | better |
|---|---|---|
| eligible presidents who run | 5 points | neither |
| R1 bills enacted | 5 points | nearer 60% to 85% |
| R3 legislative turnout change, median | 0.02 | nearer -0.10 to 0.00 |
| runs inside the plausibility band | 10 points | more |
| turnout, presidential and legislative | 2 points | neither |
| effective parties by seats | 0.25 | neither |
| distance between an arm's runs | 10% | more varied; **more alike is worse** |

- **Turnout check:** worse if two runs in three or more are inside 0.5-0.85 with the setting off and fewer with it on.
- **A target** is read on the arm with its margin: met when the whole 95% interval is in the range, not met when none of
  it is, otherwise the seeds do not say.
- A bankrupt run is read as in the [budget test](budget-test.md#how-a-bankrupt-run-is-read).
- Reported, no verdict: mean approval, recalls, run labels, and for each strength **the gap**: M2 of the faithful less
  M2 of the follower, on and off, with the interval of its change.

**A strength passes** when M1 is **better**, M2 is not worse, no guard is worse, and no target met with the setting off
stops being met. The weakest that passes is proposed; if none passes, the proposal is to leave the setting off. The
ceiling shows what the mechanism could do at most: if even it leaves M1 without a visible change, say so. The test turns
nothing on: that takes your word and a new profile version.

### Expected effects

They decide nothing, and a failed one is reported as failed.

| # | reading | held if |
|---|---|---|
| E1 | setting off changes nothing | not part of this run: the golden journals and tests hold it |
| E2 | mean approval | higher at every strength, rising with it (by construction: a check of the run) |
| E3 | re-elected when running | higher at 0.65 than at 0.33 than off |
| E4 | terms the faithful president loses | lower at 0.65 than off |
| E5 | recalls | not higher at any strength |

## Before the run

- **The runner** is `fast_api_voter/scripts/polity_blame_test.py`, committed before the run. It reuses the readings of
  [`polity_budget_test.py`](../../../fast_api_voter/scripts/polity_budget_test.py), with the recalls and the mean
  approval counted from the same journal. The expected effects are read on the figures themselves, each step's interval
  printed beside.
- **Seen while checking the runner** (after the approval, before the run): its whole output on seeds 1-6, which the
  test does not use. No rule, margin or arm changed after it.
- If a command or a check fails, the fault is fixed and every arm is run again on the same seeds. No seed is replaced. A
  margin or a rule changed after a result is a dated amendment here, with the reason.

**Seen before these rules were written** (development, to check the code): the scenario profile on seeds 1-3, 30 years,
off (identical to the code before the setting) and at 0.65, where the mean approval rose on all three (by about 0.02),
and the flagship on seed 1, off. An 8-year, 40-citizen run on seed 3 in the tests, off and at 1. No re-election or
office loss was read.

## Limits

- Rule runs only. No model president, no press: nothing here says how a pledge story and the filter act together.
- Only the president is spared: the governing parties' legislative vote is untouched.
- Who approves is noted once a quarter, at each reading, from the reading before.
- "Terms lost" counts a president who loses at the ballot or is recalled, not one whose party drops them.
