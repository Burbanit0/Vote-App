# Budget: the test on seeds

> **status:** rules written 2026-12-30 and approved by the owner; **run, both stages** ([results](#results), 2026-12-31):
> all six settings pass, `half-weak` is proposed by the order agreed beforehand, and it passes under each of the five
> variations. **The owner turned it on the same day, with the president's block** ([below](#after-the-results-the-owners-choice-and-the-block-on-seeds-1-30)). The design tested is [budget.md](budget.md)'s B, as built
> ([ADR-053](../../adr/ADR-053-budget-money-and-journal.md)).

**The question.** The budget is built and off. If it is turned on in the scenario profile's rule runs, with which
interest to cover and which reaction to a cut; does the debt stay believable; how often does a society go bankrupt; are
governments that cut punished; do the [realism targets](realism-targets.md) and the plausibility band hold; and are the
runs still as varied?

## For you to decide, before anything runs

| # | choice made here | what else it could be |
|---|---|---|
| C1 | **A setting is proposed only if it passes [four guards](#which-setting-is-proposed)**: bankrupt in at most **1 run in 10**, a believable debt in two runs in three, nothing worse than with the budget off, no target lost | Another limit on bankruptcy. 1 in 10 is a choice: no published figure was read |
| C2 | **A believable debt at year 30** is between savings of 50% of GDP and a debt of 150% of GDP (−1.25 to 3.75 years of budget). No published figure gives this range | Report the debt only, with no guard, as [budget.md](budget.md) planned ("no target for the debt level"). This guard departs from that because you asked whether the debt stays believable |
| C3 | **The first setting that passes, in this order:** half the interest covered with the weak reaction, half with strong, all with weak, all with strong, none with weak, none with strong. Half: the debt is read, without forcing the whole bill. Weak: it adds no multiplier that no study gave | Another order, for example strong first if E6 holds |
| C4 | **Confirmation on seeds 4001-4200**, not 701-730: those **were used** ([below](#seeds)) | Another unused block |
| C5 | **Two stages, not every combination:** the six settings first, then five variations of the one proposed | All 108 combinations, about 10 times the runs |
| C6 | **A society that goes bankrupt is left out of the whole-run readings** and counted apart ([below](#how-a-bankrupt-run-is-read)) | Read it as far as it went |
| C7 | **Each setting is compared with the budget off.** The [current rule](polity-state-2026-11.md#4-the-plan) is that runs are compared with each other, never with a control arm: "do the targets still hold" and "as varied as before" need a "before". Your go on these rules grants the exception for this test, as for the [oriented issues](orient-issues-test.md) | No comparison with the budget off: only the guards read on a setting's own runs (bankruptcy, debt, targets) |

## Settings compared

**Stage 1**, 30 years, 100 citizens, 14 seats, the scenario profile's rule runs, no model: the budget **off**, and six
settings with it on, on the same seeds.

| interest the budget must cover | weak reaction | strong reaction (a cut counts three times) |
|---|---|---|
| none | `none-weak` | `none-strong` |
| half | `half-weak` | `half-strong` |
| all | `all-weak` | `all-strong` |

All six have the **base** case for the rest: 70% of spending committed (your figure), a rate that rises 1.5 points per
year of budget owed, no president's block on the budget.

**Stage 2**, on the confirmation seeds only: the proposed setting (or `half-weak` if none passes) with one thing changed
at a time: **50%** committed, **85%** committed, **0.5** points, **3** points, **the president's block**.

**Left out:** the other combinations (so nothing says how, say, 85% and the block act together); a reaction where every
citizen judges a cut (`cut_reaction: none`, not one of your two versions); 500 citizens; model runs; and the figures no
arm moves (a tax rise weighs 0.3, a 2% rate with no debt, bankruptcy at 200% of GDP, "cares" from 0.10).

## Seeds

| seeds | role |
|---|---|
| 1-30 | working block. **Not new**: most tests read it, and example budget runs for the screen used 7-22. Decides nothing, except that a target is "met" only if met here too |
| **4001-4200** | confirmation. **Decides** |

- **701-730 are not unused.** The [budget page](budget.md) set them aside as named by no page or script of the
  repository. The [press variety test](press-diversity-plan.md#stage-1-alikeness-cpu-about-11-minutes) ran seeds
  **601-1000** on 2026-12-26 (8 years, forum off, scripted leaders), which holds them. They are not used here.
- **4001-4200:** no tracked file of a remote branch and no run under `/data/polity-runs/` was found to use one. 3001-3200
  are set aside by the [first rule-against-AI comparison](first-comparison.md).
- **200 and not 30.** From the [last test](orient-issues-test.md#results)'s intervals, scaled to the number of seeds
  (95%, plus or minus). The budget changes more than that setting did, so these may be too hopeful.

| reading | margin | 30 seeds | 120 seeds | 200 seeds |
|---|---:|---:|---:|---:|
| bills enacted | 5 points | 8 | 4 | 3 |
| re-elected when running | 5 points | 11 | 6 | 4 |
| runs inside the band | 10 points | 15 | 8 | 6 |
| share bankrupt, around 10% | (limit 10%) | 11 | 5 | 4 |

## How a bankrupt run is read

A debt above 200% of GDP ends the run (your rule). **Cut short** means it ended before year 30. A run that goes
bankrupt on the books of year 30 lived all its years: it counts as bankrupt and is read whole.

| reading | a run cut short |
|---|---|
| share bankrupt, year of the end | counted: this is its own reading |
| bills, re-election, presidents who run, budgets passed, cuts punished, cuts per year, ruptures per year, gifts | everything up to the end counts |
| runs inside the band | **not inside**, so that dying cannot improve the share |
| debt believable at year 30 | **not believable** |
| runs ending in debt (E3) | ends in debt |
| turnout, parties, R3, turnout check, distance between runs | **left out**, and the same seed is left out of the arm it is compared with; the number of runs read is printed |
| spread of the debt at year 30 (E9) | left out |
| run labels | counted, over the years it lived |

`polity_realism.py` now follows the same rule (R3 and the band) and says how many runs were cut short. Without a budget
its output is unchanged. The other measurement scripts do not follow it: none turned the budget on when this was
written. A reading that compares runs year by year cuts every run to the shortest (`trajectory.py`): do not read such a
figure on a set of runs that holds a bankrupt one.

Since version 23 the scenario profile has the budget on, so those scripts do run with one (`polity_budget_count.py`
excepted, which turns it off). The setting turned on went bankrupt in none of 230 runs.

## Readings and verdicts (fixed before the first run)

Differences are on minus off, seed by seed, with a 95% interval from 10,000 resamples of the seeds. **The rule and the
margins are those of the [oriented-issues test](orient-issues-test.md#readings-and-the-rule-for-each-fixed-before-the-first-run)**,
which you approved: inside the margin, "no visible change"; otherwise if the interval holds 0, "cannot tell"; otherwise
**better** or **worse** (nearer or farther from a range), **higher** or **lower** where neither is better. As there, a
**better** R2 does not count if the share of eligible presidents who run reads lower.

| reading | margin | better |
|---|---|---|
| R1 bills enacted (budgets are not bills) | 5 points | nearer 60% to 85% |
| R2 re-elected when running | 5 points | nearer 60% to 80% |
| eligible presidents who run | 5 points | neither |
| R3 legislative turnout change, median | 0.02 | nearer -0.10 to 0.00 |
| runs inside the plausibility band | 10 points | more |
| turnout, presidential and legislative | 2 points | neither |
| effective parties by seats | 0.25 | neither |
| distance between an arm's runs, against the budget off | 10% | more varied; **more alike is worse** |

- **Turnout check:** worse if two runs in three or more are inside 0.5-0.85 with the budget off and fewer with it on.
- **A target is met** in an arm only if in range on both blocks.
- **Read on the arm itself** (no comparison): share bankrupt and the year; share of runs with a believable debt; the
  spread of the debt at year 30; the run labels.

### The expected effects (budget.md, section 5)

They decide nothing, and a failed one is reported as failed. Read on 4001-4200.

| # | reading | held if |
|---|---|---|
| E1 | setting off changes nothing | not part of this run: the golden journals and tests hold it |
| E2 | budgets that move a line: share enacted when the president drafts, against when the government drafts under cohabitation; and against ordinary bills | the two differ by no more than 10 points (the whole interval), and the president's budgets pass less often than the president's bills (both read from the printed shares). With the block: the government's budgets pass less than half the time |
| E3 | with none covered, share of runs ending in debt | between 20% and 80%. Outside: a drift built into the money |
| E4 | size of the cuts and tax rises enacted, added up, per year lived | half above none and all above half, with both reactions |
| E5 | the same, 50% and 85% committed against 70% | more at 85%, less at 50% |
| E6 | presidents who ran again: re-elected after a term that cut more than the median term, against the others | weak: within 10 points (the whole interval). Strong: its gap is below weak's (interval wholly under 0). Not held if the two gaps' difference lies within 5 points; otherwise cannot tell |
| E7 | coalitions broken per year | more with all covered than with none |
| E8 | given away (spending up, less taxes up) by budgets a year before a presidential election, against the other years | an interval that holds 0. The last budget of a term can differ for another reason (it is the most settled), so a gap is reported, not called a gift |
| E9 | the debt at year 30 differs between runs | its 10th and 90th percentiles are at least a quarter of a year of budget apart, and the distance between runs does not read "worse" |

## Which setting is proposed

A setting of stage 1 **passes** when, on seeds 4001-4200:

1. it is bankrupt in **at most 10%** of runs;
2. **two runs in three or more** end with a believable debt;
3. **no reading is "worse"** than with the budget off (bills, re-election, R3, runs inside the band, distance between
   runs, turnout check);
4. it **loses no target** that the budget off meets in both blocks.

**The first that passes, in the order of C3, is proposed. If none passes, the proposal is to leave the budget off**, with
the guard each setting failed. "Cannot tell" blocks nothing and is listed. The test turns nothing on: that takes your
word and a new profile version.

**Stage 2 does not change the proposal.** Each variation is put to the same four guards, its targets read on 4001-4200
alone (the only block it runs on). If the proposed setting fails a guard under a variation, the result says it
depends on that figure (for example: "holds at 1.5 points, not at 3"). Stage 2 also never rescues a failed test.

## Commands

`run.sh`, run with `sh` from `fast_api_voter/`, with the backend's Python, on a commit that holds PR #1354
(`9b482223`) and version 22 of the scenario profile (PR #1359) or later; `commit.txt` records it.

```bash
set -eu
export PYTHONHASHSEED=0 PYTHON_CPU_COUNT=4
git merge-base --is-ancestor 9b482223 HEAD
python -c 'from api.domain.polity.profiles import PROFILE_VERSIONS as v; assert v["scenario"] >= 22, v'
OUT=/data/polity-runs/budget-test; mkdir -p "$OUT"; git rev-parse HEAD > "$OUT/commit.txt"
nice python scripts/polity_budget_test.py "$OUT" run
python scripts/polity_budget_test.py "$OUT" read > "$OUT/reading-main.txt"
nice python scripts/polity_budget_test.py "$OUT" run --sensitivity
python scripts/polity_budget_test.py "$OUT" read > "$OUT/reading.txt"
cat "$OUT/reading.txt"
```

- [`polity_budget_test.py`](../../../fast_api_voter/scripts/polity_budget_test.py) runs each arm and reads it. It reuses
  the counts of `polity_realism.py` and the verdicts and distance of `polity_orient_read.py`, and holds the guards above.
- **Runs:** 2,610 (7 arms × 230 seeds, then 5 × 200), 4 processes.
- **Time:** about 1 h 15 min; 1 h to 1 h 50 depending on what else uses the processor. From timing runs on other seeds: 5
  to 10 s a run.
- **If a command or a check fails**, the fault is fixed and every arm is run again on the same seeds. No seed is
  replaced. A margin or a guard changed after a result is a dated amendment here, with the reason.

**Seen before these rules were final:** runs with the budget on, on seeds 9001-9016 and 9101-9108, to time them and to
try the script's format, its figures masked. Verdict words on those few runs may have been seen. No margin or guard was
changed after. A quick trial before this page gave 1 bankrupt run in 10 (its seeds are not recorded here): not a measurement.

## Limits

- Rule runs only. Nobody reads the debt or a tax rise: a debt acts only through the cuts and rises it forces.
- The 200% of GDP and the slope of the rate rest on an assumed budget of 40% of GDP; the rate's slope is not sourced for
  this use, and the 0.3 on taxation and the 2% are choices.
- The budget changes which bills are drafted, so two arms of one seed soon differ: pairing removes little noise.
- Six settings × about six readings that can be "worse": one could be by chance, and one is enough to fail a setting.
  A "worse" whose sign differs on seeds 1-30 is said to be so; it still counts.
- Leaving bankrupt runs out of the whole-run readings keeps the societies that stayed solvent. Guard 1 is what answers
  for the others.
- Turnout and parties have no better direction, and legislative turnout is in no guard.
- Guard 4 reads a target on the figure itself, not on an interval: a target the budget off only just meets can be lost by
  chance.
- [budget.md](budget.md) expects those who care and lose to **move away**. Only presidents' re-election is read (E6);
  no reading says who leaves a governing party.
- With **none** covered, the committed share and the rate change the books and not the budgets: if a `none-*` setting is
  proposed, those variations say little about cuts, only about the debt.

## The owner's go, and the run

The owner answered on 2026-12-30, by question tool, relayed by the project manager. His selections:

| asked about | his answer |
|---|---|
| how often a society may go bankrupt | "At most 1 run in 10 (Recommended)" |
| a believable debt (savings of 50% to a debt of 150% of GDP) in two runs out of three | "Yes, keep this check (Recommended)" |
| which setting first when several pass | "Half, weak reaction (Recommended)", then half with strong, all with weak, all with strong, none with weak, none with strong |
| the rest of the rules and the run | "Approve and run (Recommended)" |

So C1 to C7 stand as written. No rule or margin above was changed.

**The run** started on 2026-12-30 at 21:35 (UTC-5) on commit `d20c4cd4` of `polity` (1362 merged; the rules and scripts
are those of its head `b53a2b87`). Every block of both stages runs on that one commit. Outputs are in
`/data/polity-runs/budget-test/`, with the commit in `commit.txt`. The commands are the block under [Commands](#commands),
split after the first reading into `run-stage1.sh` and `run-stage2.sh`, to look at stage 1 before stage 2.

**Check before the run:** the budget-off arm on seeds 1-30 gives the rows of the
[version 22 realism reading](https://github.com/Burbanit0/Vote-App/pull/1365), run by run (741/1349 bills, 45/97
re-elected): `check/`.

**If the run is cut:** each block is saved as it ends (`ARM-FIRST.json`). Resume from a checkout of the commit in
`commit.txt`, never a newer one: either run the two scripts again (the runs are seeded, so finished blocks come out the
same), or run only the missing blocks with the script's `run` function.

**The first attempt at stage 2 was cut.** It started on 2026-12-30 at about 22:23 (`commands.log`) and the machine was shut down at 22:28
(system journal), before its first block was saved. **The second** ran on 2026-12-31 from 07:48 to 08:17, from a fresh
checkout of `d20c4cd4` (the first one, in a temporary folder, was lost at the restart), with `run-stage2.sh` as it
was: same seeds, output in `stage2.log` and `reading.txt`. Before it, `off` and `half-weak` on seeds 1-30 were run again
in that checkout and gave stage 1's rows, 60 of 60. The stage 1 files are unchanged (checksums), and `reading.txt` starts
with `reading-main.txt` line for line. The rows, written before stage 2 started, and the checksums are in
`check-stage2/`.

**Amendment, 2026-12-31, after the results: the script's guard 4 in stage 2.** The rule reads a variation's targets on
4001-4200 alone. The script compared them with the targets the budget off meets in **both** blocks, which is none, so it
could not fail any variation. It now reads the budget off on 4001-4200 alone. This departs from "every arm is run
again" under [Commands](#commands): the fault was in the reading and not in the runs, so no arm was run again. The same rows read again give the same
output, line for line: no result changes. The table of stage 2 is written by the rule.

## Results

### Stage 1: every setting passes, so the order proposes `half-weak`

Rule runs, 30 years, 100 citizens. Figures are on the deciding seeds 4001-4200 unless said. Full reading:
`reading-main.txt` in the run folder.

**The four guards.**

| setting | 1. bankrupt, at most 10% | 2. believable debt, two in three | 3. nothing "worse" | 4. no target lost | passes |
|---|---:|---:|---|---|---|
| `half-weak` | 0/200 | 91.0% | none | none to lose | **yes** |
| `half-strong` | 0/200 | 91.5% | none | none to lose | **yes** |
| `all-weak` | 0/200 | 91.0% | none | none to lose | **yes** |
| `all-strong` | 0/200 | 91.0% | none | none to lose | **yes** |
| `none-weak` | 4/200 (2.0% [0.5, 4.0], years 28-29) | 88.5% | none | none to lose | **yes** |
| `none-strong` | 3/200 (1.5% [0.0, 3.5], years 28-30) | 89.5% | none | none to lose | **yes** |

- **All six pass.** The guards do not tell the settings apart: `half-weak` is proposed because it is first in the order
  agreed beforehand, not because it did better.
- **Guard 4 could not fail anything:** with the budget off, no target is met in both blocks.
- No reading is "worse" on seeds 1-30 either.

**Against the budget off**, seeds 4001-4200, difference on minus off in points (95% interval):

| reading | off | `half-weak` | `half-strong` | `all-weak` | `all-strong` | `none-weak` | `none-strong` |
|---|---:|---:|---:|---:|---:|---:|---:|
| bills enacted | 58.0% | +0.3 | -0.4 | +1.5 | -0.1 | +0.5 | -0.2 |
| re-elected when running | 50.2% | +2.5 ? | +3.8 ? | +1.9 ? | +3.1 ? | +1.9 ? | +4.2 better |
| eligible presidents who run | 67.5% | +1.0 | +1.1 | +0.8 | +1.3 | +1.2 | +1.6 |
| runs inside the band | 29.5% | +1.5 | -1.0 | +1.5 | -0.5 | +1.0 | -1.5 |
| assembly turnout change, median | -0.070 | -0.005 | -0.005 | -0.005 | -0.005 | 0.000 | -0.005 |
| distance between runs | | +1.3% | +1.3% | +1.7% | +1.7% | +1.4% | +1.3% |

"?" is **cannot tell**; every other cell except "better" is **no visible change**. The same holds for presidential and
assembly turnout and for the number of parties, which are not in the table.

- **Every "cannot tell" on the deciding seeds** is re-election when running, for five settings of six. `none-strong`
  reads better (+4.2 [+0.2, +8.2]); one such verdict among some sixty could be chance.
- **On seeds 1-30** (which decide nothing) most readings are "cannot tell", and the share of runs inside the band is 7 to
  10 points lower with the budget on, a sign the deciding seeds do not repeat (-1.5 to +1.5).
- **Targets:** bills enacted and re-election are met in no arm. The assembly turnout change is inside its range on both
  blocks' figures in four settings, a target the budget off does not meet (-0.110 on seeds 1-30, -0.070 on 4001-4200):
  `half-weak` -0.085 and -0.075, `half-strong` -0.095 and -0.075, `all-weak` -0.085 and -0.075, `none-weak` -0.092 and
  -0.070. `all-strong` and `none-strong` miss it by 0.003 on seeds 1-30 (-0.103). No verdict tells any of these apart
  from the budget off, so this is not a gain the runs show.

**The debt** at year 30, in years of the starting budget (10th percentile / median / 90th), and the share ending in debt:

| setting | p10 / median / p90 | ends in debt |
|---|---|---:|
| `half-weak` | -1.15 / -0.03 / +1.20 | 48% |
| `half-strong` | -1.10 / -0.03 / +1.05 | 49% |
| `all-weak` | -1.15 / -0.05 / +0.92 | 45% |
| `all-strong` | -1.14 / -0.04 / +0.90 | 48% |
| `none-weak` | -1.12 / -0.02 / +1.45 | 50% |
| `none-strong` | -1.08 / +0.02 / +1.55 | 51% |

**Are governments that cut punished? Not visibly.** Among presidents who ran again, the share re-elected after a term
that cut more than the median term, less that of the others: -1.4 to +3.2 points across the six settings, every interval
holding 0. The strong reaction does not visibly punish cuts more than the weak one (strong less weak: +0.6 to +1.9 points,
each "cannot tell"). Only presidents are read: nothing here says whether a governing party loses members or votes.

**Variety between runs.** The distance between an arm's runs does not visibly change. Run labels on 4001-4200:

| arm | alternation | stasis | churn |
|---|---:|---:|---:|
| off | 176 | 24 | 0 |
| `half-weak` | 178 | 21 | 1 |
| `half-strong` | 180 | 18 | 2 |
| `all-weak` | 179 | 20 | 1 |
| `all-strong` | 180 | 19 | 1 |
| `none-weak` | 178 | 21 | 1 |
| `none-strong` | 177 | 21 | 2 |

**The expected effects** (they decide nothing):

| # | result |
|---|---|
| E2 | **not held.** The president's and the government's budgets pass about as often (within 10 points), but the president's budgets pass **more** often than the president's bills, not less (81.0% against 77.9% in `half-weak`). The government's budgets pass at about 80%, its bills at about 30% |
| E3 | held: with none covered, 50% and 51% of runs end in debt (20% to 80%) |
| E4 | held: more cuts and tax rises with half covered than none, and with all than half, under both reactions. The steps are small (+0.004, then +0.002 to +0.003 a year, in the policy's units) |
| E6 | weak reaction: held (no gap of 10 points). Strong reaction: **cannot tell** whether it punishes cuts more |
| E7 | coalitions break more often with all covered than none under the weak reaction; cannot tell under the strong one |
| E8 | held: no visible gift before a presidential election (every interval holds 0) |
| E9 | held: the 10th and 90th percentiles of the debt are 2.1 to 2.6 years of budget apart, and variety does not read worse |

E5, and the second half of E2 (with the president's block), are read in stage 2.

### Stage 2: `half-weak` passes under all five variations

`half-weak` with one thing changed at a time, seeds 4001-4200 only. Full reading: `reading.txt` in the run folder. **It
changes nothing about the proposal.**

**The four guards.**

| variation | 1. bankrupt, at most 10% | 2. believable debt, two in three | 3. nothing "worse" | 4. no target lost | passes |
|---|---:|---:|---|---|---|
| (stage 1: 70%, 1.5 points, no block) | 0/200 | 91.0% | none | (none to lose) | yes |
| 50% committed | 1/200 (0.5% [0.0, 1.5], year 28) | 85.5% | none | none | **yes** |
| 85% committed | 3/200 (1.5% [0.0, 3.5], years 25-29) | 89.0% | none | none | **yes** |
| 0.5 points per year of budget owed | 0/200 | 91.0% | none | none | **yes** |
| 3 points | 0/200 | 90.0% | none | none | **yes** |
| the president's block | 0/200 | 91.0% | none | none | **yes** |

- **No value that was tried makes it fail**: committed 50%, 70% and 85%; 0.5, 1.5 and 3 points; with and without the
  block. So the test found no figure where the result turns, and says nothing beyond these values or about two changed
  together.
- **Guard 4 had one target to lose**, unlike in stage 1: on seeds 4001-4200 alone, the budget off meets the assembly
  turnout change (-0.070). Every variation keeps it in range (-0.075).

**Against the budget off**, difference on minus off in points (the intervals are in `reading.txt`), and the debt at year 30 in years of the
starting budget:

| reading | off | `half-weak` | 50% | 85% | 0.5 points | 3 points | block |
|---|---:|---:|---:|---:|---:|---:|---:|
| bills enacted | 58.0% | +0.3 | +1.0 | +1.3 | +0.5 | +1.2 | -1.6 |
| re-elected when running | 50.2% | +2.5 ? | +2.4 ? | +3.5 ? | +2.6 ? | +2.9 ? | +4.2 better |
| eligible presidents who run | 67.5% | +1.0 | +0.8 | +1.0 | +0.9 | +0.8 | +0.9 |
| runs inside the band | 29.5% | +1.5 | +0.5 | +1.0 | +1.5 | +1.5 | +1.0 |
| assembly turnout change, median | -0.070 | -0.005 | -0.005 | -0.005 | -0.005 | -0.005 | -0.005 |
| distance between runs | | +1.3% | +1.1% | +1.7% | +1.2% | +1.8% | +1.5% |
| debt, p10 | | -1.15 | -1.50 | -1.19 | -1.15 | -1.22 | -1.14 |
| debt, median | | -0.03 | +0.03 | -0.09 | -0.03 | -0.04 | -0.08 |
| debt, p90 | | +1.20 | +1.79 | +1.02 | +1.20 | +1.23 | +1.38 |
| ends in debt | | 48% | 51% | 44% | 48% | 48% | 48% |

"?" is **cannot tell**; every other cell except "better" is **no visible change**. The one "better" is one verdict among
many and could be chance. Bankrupt runs are left out of turnout, R3 and distance (1 run at 50%, 3 at 85%).

**The president's block** changes much more than the other variations:

- **The government's budgets pass 34.2%** of the time (n=1973), against 79.9% without the block. The president's still
  pass 79.4%.
- **Cuts and tax rises enacted fall by 0.0245 per year lived** [-0.0280, -0.0211] against `half-weak`, from 0.107 to
  0.083. No other variation moves them by more than 0.002.
- The guards still hold: no run goes bankrupt and 91% end with a believable debt.

**Cuts and tax rises enacted, the variation less `half-weak`**, per year lived, in the policy's units:

| variation | difference (95%) | verdict |
|---|---:|---|
| 50% committed | -0.0009 [-0.0027, +0.0008] | cannot tell |
| 85% committed | +0.0008 [-0.0015, +0.0030] | cannot tell |
| 0.5 points | -0.0020 [-0.0031, -0.0010] | lower |
| 3 points | +0.0008 [-0.0005, +0.0020] | cannot tell |
| the block | -0.0245 [-0.0280, -0.0211] | lower |

**The two expected effects left:**

| # | result |
|---|---|
| E5 | **not held: cannot tell.** The signs are the expected ones (less at 50%, more at 85%), but both intervals hold 0 |
| E2, with the block | held: the government's budgets pass less than half the time (34.2%). E2 as a whole stays **not held**, by its first half (stage 1) |

## After the results: the owner's choice, and the block on seeds 1-30

**His choice** (2026-12-31, by question tool): **"On, with the block"**, described to him as: "Same setting, but the
president can block budgets. It also passed; the government's budgets then pass 34% of the time instead of 80%, with fewer
cuts and tax rises." It is on in the scenario profile's rule runs since that day (version 23).

**Stage 2 ran that arm on seeds 4001-4200 only.** It was then run on seeds 1-30, with the budget off beside it, on the
test's commit (`d20c4cd4`), before the setting was turned on. As any run of this page's working block, it decides nothing
except whether a target is met. Outputs: `/data/polity-runs/budget-block-seeds-1-30/`. The budget-off rows are stage 1's,
30 of 30.

| reading, seeds 1-30 | off | with the block | on less off (95%) | verdict |
|---|---:|---:|---:|---|
| bills enacted | 54.9% | 52.4% | -2.5 [-7.7, +2.6] | cannot tell |
| re-elected when running | 46.4% | 47.3% | +0.9 [-5.8, +7.7] | cannot tell |
| eligible presidents who run | 66.4% | 61.6% | -4.8 [-8.8, -1.1] | lower |
| assembly turnout change, median | -0.110 | -0.085 | +0.025 [+0.000, +0.045] | cannot tell |
| runs inside the band | 43.3% | 33.3% | -10.0 [-23.3, +0.0] | cannot tell |
| turnout, presidential | 80.4% | 80.9% | +0.5 [+0.0, +1.0] | no visible change |
| turnout, assembly | 77.1% | 77.7% | +0.6 [+0.1, +1.2] | no visible change |
| parties (effective, by seats) | 4.26 | 4.18 | -0.08 [-0.13, -0.03] | no visible change |
| distance between runs | 3.25 | 3.19 | -2.0% [-6.7%, +2.3%] | no visible change |

- **Nothing reads "worse", and no run goes bankrupt** (0 of 30; 0 of 200 on seeds 4001-4200). The turnout check counts 25
  runs of 30 inside in both arms. 90% of runs end with a believable debt (10th percentile / median / 90th: -1.01 / -0.05 /
  +1.28), 43% in debt.
- **Two readings point down here and not on the deciding seeds:** the share of runs inside the band (there +1.0) and of
  eligible presidents who run (there +0.9).
- **The government's budgets pass 32.4%** of the time (n=339), the president's 73.8%. Cuts and tax rises enacted are
  0.025 a year lower than in `half-weak` on the same seeds [-0.034, -0.017].
- **Targets:** bills and re-election are met in neither arm. The assembly turnout change is inside its range on both blocks
  with the block (-0.085, -0.075) and not on seeds 1-30 without a budget (-0.110). No verdict tells the two arms apart, so
  this is not a gain the runs show.

