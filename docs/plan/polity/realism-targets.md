# Realism targets for the simulated society

> **status:** written 2026-12-24, before any change made to reach them. The owner accepted the ranges on 2026-12-24. Last read on 2026-12-30, at version 22 of the scenario profile ([results](#results-at-version-22)).
> At version 22 **no target is met**. The figures of older versions are kept below as records.
> **Version 22 is not the current one.** Since version 23 (2026-12-31) rule runs have a yearly budget
> ([ADR-053](../../adr/ADR-053-budget-money-and-journal.md#turned-on-the-owners-2026-12-31)) and the targets have not been
> read again. To draw the societies of an older version with a command below, add `--set budget.enabled=false`.
> **Since 2027-01-02** a version is read on one block of 120 seeds, each figure with its margin
> ([amendment](#amendment-2027-01-02-one-block-of-120-seeds)). No version has been read that way yet.

**Why.** Before the next release the owner wants a more realistic society. The plausibility band
(`trajectory.PLAUSIBILITY_BAND`) checks effective parties, turnout level, volatility and how stable views are. It says
nothing about whether governments can legislate or incumbents survive. These targets add three readings, fixed before any
tuning, so that a change is judged by numbers chosen in advance.

## Targets

| | reading | target | on 2026-12-24 (seeds 1-30) |
|---|---|---|---|
| R1 | executive bills (president's and government's) that are enacted, pooled | **60% to 85%** | 15% (236 of 1600) |
| R2 | an eligible sitting president who runs again is re-elected, pooled | **60% to 80%** | 42% (42 of 100) |
| R3 | legislative turnout, mean of the last two elections minus the first two, median over runs | **-0.10 to 0.00** | -0.075 (in range) |

**Since 2026-12-27** the coalition rules (ADR-048) are on in the profile's rule runs: R1 is 59% on seeds 1-30 and 62% on 61-90, R2 49% and 55%
([test](coalition-rules-tests.md)). The last column of the table is the profile before them. Seeds 31-60 were used by the failure signs, so 61-90 served as the holdout.
Since 2026-12-28 (version 19) some citizens also come back to vote blank ([ADR-051](../../adr/ADR-051-blank-return.md)).
**Read with them at version 19, on seeds 1-30 and 61-90:** R1 58% and 63%, R2 49% and 56%, R3 -0.072 and -0.062; 10 and 6 of 30 runs
are inside the band. R3 was the only target met ([results](#results-at-version-19)). The table above, the 2026-12-27 figures
and the two 2026-12-24 figures below are older records.

**At version 22 (2026-12-30), on seeds 1-30 and 61-90:** R1 55% and 56%, R2 46% and 59%, R3 -0.110 and -0.055; 13 and 8
of 30 runs are inside the band. No target is met ([results](#results-at-version-22)).

**Reported, no target:** the share of eligible presidents who run (67%, 100 of 150, on 2026-12-24). A president the party does not
nominate has not "run", so R2 alone can be met by dropping weak incumbents: a change that lowers this share to reach R2
does not count. No published figure was found for it.

The band stays as it is. On 2026-12-24, 10 of 30 runs passed all four of its checks.

## Where the ranges come from

| | figure | source |
|---|---|---|
| R1 | parliamentary governments see roughly 80% of their proposals adopted; in presidential regimes roughly 65% of government bills become law | Saiegh, "Lawmaking", Oxford Handbook chapter, [PDF](https://pages.ucsd.edu/~ssaiegh/chapter_oxford.pdf) |
| R1 | the lower house approves 74.2% of chief executives' bills on average (99% interval 72.3 to 76.1) | Saiegh, *Journal of Politics*, [PDF](https://pages.ucsd.edu/~ssaiegh/jop.pdf) |
| R2 | incumbents who stand again win 70% of the time, 2,230 contested presidential elections, 1788-2008 | Przeworski (2015: 104), as cited by Heyl and Llanos, GIGA Focus 2020, [PDF](https://d-nb.info/1238078796/34) |
| R3 | global turnout went from 76% (1980s) to 66% (2011-15); established European democracies fell by about 10% from the end of the 1980s | Solijonov, *Voter Turnout Trends around the World*, International IDEA 2016, p. 25, [PDF](https://www.idea.int/sites/default/files/publications/voter-turnout-trends-around-the-world.pdf) |

**Limits of these figures.**

- The ranges are wider than the sources' point values, on purpose: the polity is a president with a coalition and a drawn
  chamber, which matches neither regime in the sources.
- R1 counts enactment. The 74.2% counts approval by the lower house, which a later block or veto does not undo.
- R2's source covers two centuries and includes contests in regimes that were not democracies. It is cited second-hand.
  The same GIGA Focus gives a higher rate for Latin America, late 1970s to 2017: 24 of 27 (89%), above the range.
- R3's source is lower-house turnout, so R3 is read on the legislative elections. It says "about 10 per cent" without
  saying points, stops in 2015, and covers about 25 years against the runs' 30. Presidential turnout in the runs falls
  further (about 0.14 on the same seeds, first two elections against last two); no target is set for it.
- None of the sources was chosen by a systematic review.

## How they are measured

```bash
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_realism.py            # the work seeds, 1-30
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_realism.py --first-seed 5001 --seeds 120 --out reading.json   # a version's reading
```

The rule-only scenario profile (v12 when written), 30 years, 100 citizens, 14 seats. CPU, under a minute.
Since 2026-12-28 the script also prints the runs failing each of the band's checks, and `--out` writes one row per run.
A reading keeps its rows (`reading.json`), so that the next version can be compared with it seed by seed.
Since 2027-01-02 the script prints a margin with each target and with the share who run
([amendment](#amendment-2027-01-02-one-block-of-120-seeds)).

**Note, 2026-12-28:** seeds 31-60 have since been used by the [failure signs](failure-signs.md), and 61-90 by the
[coalition rules' test](coalition-rules-tests.md) and the re-reading below. Neither is a holdout for a new change: it needs
seeds that no recorded test has used. Seeds 2121-2240 were used by the [reading at version 22](#results-at-version-22).

## Re-reading at version 19: what is read, and how

Written on 2026-12-28, before the first run. A re-reading of the published figures, **not a test**: nothing passes or
fails by it, and no setting is changed or tuned whatever it gives. **Neither block of seeds is new**: 1-30 and 61-90
were read for the [coalition rules](coalition-rules-tests.md), and the blank return's [own test](blank-vote.md#results-of-steps-1-to-3)
read the turnout band on 1-30.

- **Read:** R1, R2, R3, the share of eligible presidents who run, the runs inside the band, and the runs failing each
  of its four checks, at the page's size, on seeds 1-30 and 61-90.
- **Two arms, one commit:** the profile as it is (version 19), and the same with both blank-return shares at 0. What
  differs between them is put down to the blank return.
- **Check of the arm at 0:** it is compared with the [figures published for the coalition rules](coalition-rules-tests.md#results).
  A difference is traced to its cause, or reported as unexplained.
- **A target is read as met** only if both blocks are in range, as in the coalition rules' test.
- **Spread:** a run is the unit. Each figure gets a 95% interval from 10,000 resamples of its 30 runs, and each
  difference between the arms one from resampling seeds in pairs. A difference whose interval holds 0 is reported as
  not told apart from nothing on these runs.

Run at version 19's commit; from version 21, add `--set citizens.orient_issues=false` to both lines to draw its societies.

```bash
cd fast_api_voter && export PYTHONHASHSEED=0
ZERO="--set vote.blank_return_gave_up=0 --set vote.blank_return_left=0"
for first in 1 61; do
    python scripts/polity_realism.py --first-seed $first --out v19-$first.json
    python scripts/polity_realism.py --first-seed $first $ZERO --out zero-$first.json
done
```

### Results at version 19

Run on 2026-12-28, 19:58 to 20:01 (UTC-5), on commit `b3fb18bc` (the code of `polity` at `cabe1b26`; that commit adds
only the rules above to this page), with the script's new output lines not yet committed. Outputs are in
`/data/polity-runs/realism-v19-2026-12-28/`: `run.sh` and `commands.log` have the commands, `measurement-script.patch`
the script's change, `.txt` what it printed, `.json` one row per run, `spread.py` and `spread.txt` the intervals.

In brackets, the 95% interval from resampling the runs. "At 0" is version 19 with both blank-return shares at 0.

| | target | **version 19, 1-30** | **version 19, 61-90** | at 0, 1-30 | at 0, 61-90 |
|---|---|---:|---:|---:|---:|
| R1 bills enacted | 60% to 85% | **58%** (782/1341) [52, 64] | **63%** (832/1327) [56, 69] | 59% (791/1333) | 62% (826/1325) |
| R2 re-elected when running | 60% to 80% | **49%** (50/103) [36, 61] | **56%** (55/99) [47, 64] | 49% (50/103) | 55% (54/98) |
| eligible presidents who run | none | 71% (103/145) [63, 78] | 67% (99/148) [59, 75] | 71% (103/146) | 66% (98/148) |
| R3 legislative turnout change | -0.10 to 0.00 | **-0.072** [-0.137, -0.025] | **-0.062** [-0.085, -0.020] | -0.070 | -0.058 |
| runs inside the band, of 30 | none | **10** [5, 15] | **6** [2, 11] | 10 | 11 |
| runs failing: effective parties | | 0 | 0 | 0 | 0 |
| runs failing: turnout | | 5 | 14 | 4 | 9 |
| runs failing: volatility | | 0 | 0 | 0 | 0 |
| runs failing: stability of views | | 16 | 12 | 16 | 12 |
| presidential turnout, mean (added to explain the band) | none | 80.9% | 83.9% | 79.1% | 82.2% |

**The targets.**

- **R3 is met:** both blocks are in range. On seeds 1-30 the interval reaches below -0.10.
  *(Pointer, 2027-01-02: by the rule of the
  [amendment](#amendment-2027-01-02-one-block-of-120-seeds), seeds 1-30 do not say; 61-90 show it met.)*
- **R1 is not met:** 58% on seeds 1-30, under the range, and 63% on 61-90. Both intervals hold 60%: these runs do not say
  which side the true share is on.
- **R2 is not met:** 49% and 56%, under the range on both blocks. Both intervals reach past 60%, barely on 1-30.

**What the blank return changed** (version 19 against "at 0", same seeds):

- **Presidential turnout is up** 1.7 points on 1-30 [1.2, 2.3] and 1.8 on 61-90 [1.4, 2.2].
- **Fewer runs are inside the band on 61-90:** 6 instead of 11, a difference of -5 [-9, -1]. Seeds 62, 71, 84, 88 and 89
  leave it, all on turnout above 0.85, and none enters. On 1-30 it stays at 10: the one run that newly fails on turnout
  (seed 19) was already outside.
- **R1, R2, R3 and the share who run are not told apart from nothing:** every interval of those differences holds 0
  (R1 -1.0 and +0.4 points, R2 0.0 and +0.5, R3 -0.002 and -0.005). On R2 the runs would not see a change of a few points.

**The turnout check alone, on seeds 61-90, is under two thirds:** 16 of 30 runs are inside it (21 at 0). Two thirds is
the rule of [ADR-039](../../adr/ADR-039-turnout-cost.md) and the one the blank return's share had to pass. It passed on
its own blocks: [25 of 30 on 1-30](blank-vote.md#results-of-steps-1-to-3), the same here, and
[22 of 30 on 1001-1030](blank-vote.md#results-of-steps-4-and-5). Added up after seeing the result, the three blocks give
63 of 90 (70%). No setting is changed.

**The arm at 0 gives the published figures exactly** on all five readings and both blocks
([coalition rules' tests](coalition-rules-tests.md#results): 59% and 62%, 49% and 55%, 71% and 66%, -0.070 and -0.058,
10 and 11 runs). So the code changes since those readings (versions 17 and 18, and the tie fixes) moved none of them.

## Re-reading at version 22: what is read, and how

Written on 2026-12-30, before this reading's first run. Like the [reading at version 19](#re-reading-at-version-19-what-is-read-and-how),
**not a test**: nothing passes or fails by it, and no setting is changed or tuned whatever it gives.

Two changes move rule runs since version 19: issues oriented by hand (design A, version 21,
[ADR-055](../../adr/ADR-055-oriented-issues.md)) and the count of a two-round runoff (version 22, #1354). Version 20
(ADR-056) reaches model runs only.

- **Read, as at version 19:** R1, R2, R3, the share of eligible presidents who run, the runs inside the band and the runs
  failing each of its four checks, at the page's size (100 citizens, 14 seats, 30 years), with the same script.
- **A target is read as met** only if in range on both seeds 1-30 and 61-90, as at version 19.
- **Neither block is new, and these two are not blind:** #1354 reported R1, R2, R3 and the band on both, with the new
  count at version 21's settings, which are version 22's.
- **Added, decides nothing:** seeds **2121-2240**, which no recorded test or run was found to use, with the same
  readings. Where a target is in range on one side of the page's verdict and out on these, that is said.
- **Which change does what** (description): four arms on the same seeds, design A off or on, each with the old count and
  the new one. The old count is run at `7b8227fa`, the commit before #1354 (nothing else under
  `fast_api_voter/api/domain/polity/` or `api/engine/` differs but the three version numbers). "Version 19" is that commit
  with `--set citizens.orient_issues=false`, "version 22" is `polity` as it is.
- **Check of the setup:** the "version 19" arm on 1-30 and 61-90 must give the rows of 2026-12-28, and the "version 22"
  arm the figures of #1354. A difference is traced or reported as unexplained.
- **Spread:** as at version 19, 95% intervals from 10,000 resamples of a block's runs, in pairs for a difference.
- **Variety between runs** (reported, no threshold): the runs of one version compared with each other, never with the
  other version's, by [`polity_blank_count.py`](../../../fast_api_voter/scripts/polity_blank_count.py): run labels, their
  entropy and largest share, the mean distance between runs, and the standard deviation between runs of turnout, bills
  enacted and effective parties. Its turnout must equal the realism script's, run by run.

```bash
cd fast_api_voter && export PYTHONHASHSEED=0 PYTHON_CPU_COUNT=4   # four processes: others use the machine
OFF="--set citizens.orient_issues=false"
for block in "1 30" "61 30" "2121 120"; do
    first=${block% *}; seeds=${block#* }
    python scripts/polity_realism.py --first-seed $first --seeds $seeds --out on-$first.json
    python scripts/polity_realism.py --first-seed $first --seeds $seeds $OFF --out off-$first.json
done   # then the same at 7b8227fa; variety: polity_blank_count.py --profile scenario --workers 4, versions 19 and 22
```

### Results at version 22

Run on 2026-12-30, 20:51 to 21:20 (UTC-5): rule runs, no model, four processes. Commit `add674dd` (`polity` at
`7bb85a25` plus the rules above) and, for the old count, `7b8227fa`. Outputs are in
`/data/polity-runs/realism-v22-2026-12-30/`: `run.sh` and `commands.log` (the commands), `read.py` and `reading.txt` (the
intervals, all four arms), the rows, `SHA256SUMS`.

**Check of the setup.** The "version 19" arm gives the rows of 2026-12-28 exactly, on 1-30 and 61-90. The "version 22"
arm gives the figures #1354 reported. In the variety runs the count script's turnout equals the realism script's, run by
run.

**Blocks.** The [rules for reaching the targets](#rules-for-reaching-them) name seeds 31-60 to confirm a change. They have
been used since ([failure signs](failure-signs.md)) and were not read here: as at version 19, 61-90 is the second block.

In brackets, the 95% interval from resampling the runs (redrawn here: a version 19 bound can differ by a point from the
one [published](#results-at-version-19)).

| | target | version 19, 1-30 | version 19, 61-90 | **version 22, 1-30** | **version 22, 61-90** | met at version 22 |
|---|---|---:|---:|---:|---:|---|
| R1 bills enacted | 60% to 85% | 58.3% [53, 64] | 62.7% [56, 69] | **54.9%** (741/1349) [49, 61] | **56.4%** (770/1366) [51, 62] | **no** |
| R2 re-elected when running | 60% to 80% | 48.5% [37, 61] | 55.6% [47, 65] | **46.4%** (45/97) [38, 56] | **58.9%** (56/95) [50, 68] | **no** |
| R3 legislative turnout change | -0.10 to 0.00 | -0.072 [-0.137, -0.025] | -0.062 [-0.085, -0.020] | **-0.110** [-0.130, -0.070] | **-0.055** [-0.073, -0.030] | **no** |
| eligible presidents who run | none | 71.0% | 66.9% | 66.4% (97/146) | 65.5% (95/145) | |
| runs inside the band, of 30 | none | 10 | 6 | 13 | 8 | |
| runs failing: turnout | | 5 | 14 | 5 | 13 | |
| runs failing: stability of views | | 16 | 12 | 14 | 13 | |
| runs failing: effective parties, volatility | | 0 | 0 | 0 | 0 | |
| presidential turnout, mean | none | 80.9% | 83.9% | 80.4% | 83.6% | |

**The added block, seeds 2121-2240 (120 runs, not used before). It decides nothing.**

| | target | version 19 | version 22 |
|---|---|---:|---:|
| R1 bills enacted | 60% to 85% | 59.8% [57, 63] | 60.7% (3239/5333) [58, 64] |
| R2 re-elected when running | 60% to 80% | 49.1% [44, 54] | 50.8% (196/386) [46, 56] |
| R3 legislative turnout change | -0.10 to 0.00 | -0.080 [-0.097, -0.065] | -0.080 [-0.095, -0.060] |
| eligible presidents who run | none | 64.7% | 64.3% |
| runs inside the band | none | 28/120 | 29/120 |
| runs inside the turnout check | none | 92/120 | 99/120 |

**The targets.**

- **R1 is not met:** under the range on both blocks, where version 19 was under on one. Both intervals hold 60%, as does
  the one of the added seeds, where it is just inside (60.7%).
  *(Pointer, 2027-01-02: by the rule of the
  [amendment](#amendment-2027-01-02-one-block-of-120-seeds), these seeds do not say.)*
- **R2 is not met:** under the range on both blocks. On the added seeds it is clearly short: the whole interval is under 60%.
- **R3 is not met, where it was at version 19:** seeds 1-30 are 0.010 under the range, and the interval holds -0.10.
  Seeds 61-90 and the added seeds are inside (on the added seeds, the whole interval). Version 22 less version 19 is
  -0.038 [-0.062, +0.025] on 1-30, +0.007 [-0.025, +0.038] on 61-90 and 0.000 [-0.015, +0.020] on the added seeds: these
  runs do not show that legislative turnout falls further than at version 19.
  *(Pointer, 2027-01-02: by the rule of the
  [amendment](#amendment-2027-01-02-one-block-of-120-seeds), seeds 1-30 do not say, and 61-90 and
  the added seeds show it met.)*

**Version 22 less version 19, same seeds.** R1: -3.4 points [-10.6, +4.4] on 1-30, -6.3 [-13.1, +0.4] on 61-90, +0.9
[-2.6, +4.5] on the added seeds. R2: -2.2 [-15.4, +10.5], +3.4 [-5.9, +13.2], +1.7 [-4.9, +8.1]. None is told apart from
nothing.

**Which change does what.** Differences of points (R1, R2) or of turnout change (R3), same seeds.

| seeds | change | runs whose row differs | R1 | R2 | R3 |
|---|---|---:|---:|---:|---:|
| 1-30 | runoff count (design A off) | 4/30 | -0.7 [-2.5, +0.7] | -0.5 [-5.2, +4.0] | -0.008 [-0.038, 0.000] |
| 1-30 | design A (new count) | 30/30 | -2.7 [-10.3, +5.4] | -1.6 [-13.9, +10.4] | -0.030 [-0.060, +0.030] |
| 61-90 | runoff count (design A off) | 2/30 | +0.5 [0.0, +1.4] | -0.5 [-3.0, +1.6] | +0.005 [0.000, +0.020] |
| 61-90 | design A (new count) | 30/30 | **-6.8 [-13.6, -0.2]** | +3.8 [-6.0, +13.8] | +0.003 [-0.027, +0.035] |
| 2121-2240 | runoff count (design A off) | 23/120 | -0.7 [-2.2, +0.8] | +0.6 [-1.2, +2.4] | 0.000 [-0.005, +0.010] |
| 2121-2240 | design A (new count) | 120/120 | +1.6 [-2.0, +5.2] | +1.0 [-5.4, +7.3] | 0.000 [-0.018, +0.017] |

- **R1 on 61-90:** the point fall is design A's step, not the count's; that step's interval stops just short of 0, and the
  whole change from version 19 holds 0. The fall does not show on 1-30 (interval holds 0), on the added
  seeds, or in the [seeds test](orient-issues-test.md#results) of design A (+1.2 [-2.6, +5.2] on 2001-2120).
- **R3 on 1-30** (-0.038 in all) comes from both changes on the point figures (in the other order: -0.020 design A, -0.018
  count), and neither is told apart from nothing.
- **Presidential turnout** on the added seeds is 0.7 points lower than at version 19 [-1.3, -0.1], 0.6 of it design A's.
  The other blocks do not tell it apart from nothing.

**Variety between runs** (each version's runs compared with each other; reported, no threshold):

| seeds, version | run labels | entropy (bits) | largest share | mean distance | sd: presidential turnout, bills, parties |
|---|---|---:|---:|---:|---|
| 1-30, 19 | 24 alternation, 5 stasis, 1 churn | 0.85 | 80% | 3.27 | 0.057, 0.157, 0.28 |
| 1-30, 22 | 28 alternation, 2 stasis | 0.35 | 93% | 3.23 | 0.058, 0.171, 0.28 |
| 61-90, 19 | 27 alternation, 3 stasis | 0.47 | 90% | 3.24 | 0.041, 0.171, 0.36 |
| 61-90, 22 | 30 alternation | 0.00 | 100% | 3.24 | 0.041, 0.142, 0.31 |
| 2121-2240, 19 | 114 alternation, 6 stasis | 0.29 | 95% | 3.19 | 0.049, 0.149, 0.20 |
| 2121-2240, 22 | 109 alternation, 10 stasis, 1 realignment | 0.48 | 91% | 3.21 | 0.054, 0.155, 0.25 |

At both versions most runs carry one label. The labels are more alike at version 22 on the two blocks of 30 and less alike
on the 120 new seeds; the spreads between runs move both ways. The mean distance is standardised within each set of runs,
so it does not compare the two versions.

## What 30, 60 and 120 seeds can show

How it is computed, written on 2027-01-02 before computing it. **Not a reading of the targets:** no run is made, no
version's figure is read, and no target, setting or past verdict changes.

- **The unit is the seed** (one 30-year run): the bills and the presidents of one run are not independent.
- **Spread:** the [version 22 rows](#results-at-version-22) of 180 seeds (1-30, 61-90, 2121-2240). Groups of 30, 60 and
  120 seeds are drawn from them with replacement, 10,000 times, and each figure is computed as the page computes it (R1
  and R2 pooled, R3 a median). The [budget test](budget-test.md)'s rows with version 23's budget settings (seeds 4001-4200) check
  that the widths still hold with a budget.
- **One version:** half the width of the middle 95% of the groups' figures.
- **Two versions**, each on n seeds: the same half-width for the difference. **Different seeds:** two groups drawn apart.
  **Same seeds:** the same seeds drawn for both, on three changes already run both ways (oriented issues, the budget, the
  runoff count).
- **Error and power:** a change that does nothing is called a change 1 time in 20. The smallest change given is the one
  then seen 4 times in 5, about 1.4 times the half-width; a change as large as the half-width is seen 1 time in 2, which
  is the figure in the [first comparison's table](first-comparison.md#your-choices).

### What they can show

Computed on 2027-01-02 from the recorded rows, no new run. The script, its output and checksums are in
`/data/polity-runs/seed-resolution-2027-01-02/`.

**One version on n seeds.** The width is the 95% interval, plus or minus. A target is shown **met** when the whole
interval is in the range, and shown **not met** when none of it is; in between, the seeds do not say.

| target | | 30 seeds | 60 seeds | 120 seeds |
|---|---|---:|---:|---:|
| R1 bills enacted, 60% to 85% | width, points | ±6 | ±4 | ±3 |
| | shown met if the figure is | 66% to 79% | 64% to 81% | 63% to 82% |
| | shown not met if under, or over | 54%, 91% | 56%, 89% | 57%, 88% |
| R2 re-elected when running, 60% to 80% | width, points | ±10 | ±7 | ±5 |
| | shown met if the figure is | 70% only | 67% to 73% | 65% to 75% |
| | shown not met if under, or over | 50%, 90% | 53%, 87% | 55%, 85% |
| R3 legislative turnout change, -0.10 to 0.00 | width | ±0.036 | ±0.025 | ±0.017 |
| | shown met if the figure is | -0.064 to -0.036 | -0.075 to -0.025 | -0.083 to -0.017 |
| | shown not met if under, or over | -0.136, +0.036 | -0.125, +0.025 | -0.117, +0.017 |

The page read two blocks of 30 apart until the
[amendment](#amendment-2027-01-02-one-block-of-120-seeds), so each has the 30-seed width. Its verdicts
above compare the figures themselves with the range and are left as written.

**Two versions, each on n seeds.** The smallest change seen 4 times in 5; in brackets, the one seen 1 time in 2.

| change in | the two versions run on | 30 seeds | 60 seeds | 120 seeds |
|---|---|---:|---:|---:|
| bills enacted, points | different seeds | 11 (8) | 8 (6) | 6 (4) |
| | same seeds, every run redrawn | 9 to 11 (6 to 7) | 6 to 7 (4 to 5) | 4 to 5 (3 to 4) |
| | same seeds, most runs unchanged | 4 (3) | 3 (2) | 2 (1) |
| re-elected when running, points | different seeds | 20 (14) | 14 (10) | 10 (7) |
| | same seeds, every run redrawn | 14 to 17 (10 to 12) | 10 to 12 (7 to 9) | 7 to 9 (5 to 6) |
| | same seeds, most runs unchanged | 5 (4) | 4 (3) | 3 (2) |
| legislative turnout change | different seeds | 0.071 (0.050) | 0.054 (0.038) | 0.043 (0.030) |
| | same seeds, every run redrawn | 0.030 to 0.045 (0.021 to 0.031) | 0.021 to 0.032 (0.015 to 0.022) | 0.014 to 0.025 (0.010 to 0.017) |
| | same seeds, most runs unchanged | 0.018 (0.012) | 0.014 (0.010) | 0.011 (0.007) |

- **"Every run redrawn"** is the oriented issues and the budget: all rows differ, and pairing takes about a third off the
  width at most for bills and re-election, more for turnout. **"Most runs unchanged"** is the runoff count alone (29 of 180 rows
  differ): one example, not a rule.
- **These say what can be told from chance, not what is large enough to matter.**
- **Counting each bill apart would be wrong:** at 30 seeds it gives ±3 points on bills, less than half the width by seed.
  For re-election it changes little.
- **With a budget (version 23's settings)** the one-version widths for bills and re-election are within 1 point of those above.
  Legislative turnout's is narrower (±0.029, ±0.019, ±0.010), so its bands above are on the cautious side.
- **It agrees with the [first comparison's table](first-comparison.md#your-choices)** (AI runs against 200 rule runs,
  version 19 with the coalition rules). The same draws at 3, 5 and 10 runs give 18, 14 and 10 points on bills and 32, 25
  and 17 on re-election, against its 19, 15, 10 and 30, 23, 16.
- **Limits:** the widths are those of version 22's societies; a change that makes runs differ more or less moves them.
  The 4 times in 5 assumes a roughly normal spread. R3 is a median of figures in steps, so its widths are rough.

## Amendment 2027-01-02: one block of 120 seeds

Decided by the owner on 2027-01-02, on the [widths above](#what-30-60-and-120-seeds-can-show). Asked "Realism targets:
should we judge them on one block of 120 runs with its margin, instead of two blocks of 30?", the answer was "use 120
runs". No range changes, and the past readings and their verdicts stay as written.

**From this date a version is read on one block, seeds 5001-5120 (120 runs), and each target's figure is given with its
margin:** the 95% interval from 10,000 resamples of the block's runs, the run being the unit. The script prints it
([how they are measured](#how-they-are-measured)).

- A target is **met** when the whole interval is in the range, and **not met** when none of it is. In between, **the
  seeds do not say**.
- This replaces "in range on both blocks of 30" and, in the [rules for reaching them](#rules-for-reaching-them), the
  confirmation on seeds 31-60.
- The share of eligible presidents who run is given with its margin too. It has no range.
- The pointers above mark three verdicts that claim more than their seeds show. They are not the only past figures this
  rule would read differently: re-election "not met" at version 19, for one.

**Why these seeds.** No run or test recorded in the repository or in `/data/polity-runs` had used a seed from 5001 to
5120 when this was written, so nothing was set or chosen on them. The block is named before any run on it, so it cannot
be picked after seeing figures. It is the same block for every version, so two versions can be compared seed by seed,
which narrows the difference (see the table above).

**What keeps it worth something.** No change is developed, tuned or tested on 5001-5120: work stays on seeds 1-30, and a
test of a change names its own seeds in its own rules, as before. After the first reading the block's figures are known,
so a change built afterwards to move them is confirmed by its own test, on seeds no recorded test has used, not by the
next reading of this block.

**No version has been read on this block.** On 2026-12-31 the owner chose to read the targets again once more engine
changes are in.

## Rules for reaching them

- A change is a mechanism with a reason that does not mention the target. A setting that fixes the number directly (for
  example a bonus to incumbents) does not count.
- Every change reports all three readings, the reported share and the band, not only the one it aims at.
- Work on seeds 1-30. Whether a target is met is read on seeds 5001-5120, with its margin
  ([amendment of 2027-01-02](#amendment-2027-01-02-one-block-of-120-seeds); before it, a target was met only when
  seeds 31-60, not looked at until then, were also in range).
- A target that cannot be reached without breaking another is reported to the owner, not tuned around.
- Changing a range after seeing a result is a dated amendment here, with the reason.

## Not covered

- The model arm: these are read on the rule engine, which is the instrument (gate G2).
- Other facts worth a target later: how long coalitions last, how often a government falls, party birth and death.
