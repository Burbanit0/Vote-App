# Realism targets for the simulated society

> **status:** written 2026-12-24, before any change made to reach them. The owner accepted the ranges on 2026-12-24. Last read on 2026-12-28, at version 19 of the scenario profile ([results](#results-at-version-19)).
> **The figures here describe an older version.** They hold for rule runs at versions 19 and 20. Since version 21
> (2026-12-30) those runs set which ends of the issues go together ([ADR-055](../../adr/ADR-055-oriented-issues.md)), and
> the targets have not been read again; the nearest reading is the "on" arm of [that setting's seeds test](orient-issues-test.md#results).
> Since version 22 (2026-12-30, #1354) a two-round runoff also counts a ballot with the Blank above both finalists as
> blank, which changes who is elected in some rule runs. No figure here, nor in that test, was measured with this count.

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
**Read with them, on seeds 1-30 and 61-90:** R1 58% and 63%, R2 49% and 56%, R3 -0.072 and -0.062; 10 and 6 of 30 runs
are inside the band. R3 is the only target met ([results](#results-at-version-19)). The table above, the 2026-12-27 figures
and the two 2026-12-24 figures below are older records.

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
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_realism.py            # the baseline seeds, 1-30
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_realism.py --first-seed 31   # the holdout
```

The rule-only scenario profile (v12 when written), 30 years, 100 citizens, 14 seats. CPU, under a minute.
Since 2026-12-28 the script also prints the runs failing each of the band's checks, and `--out` writes one row per run.

**Note, 2026-12-28:** seeds 31-60 have since been used by the [failure signs](failure-signs.md), and 61-90 by the
[coalition rules' test](coalition-rules-tests.md) and the re-reading below. Neither is a holdout for a new change: it needs
seeds that no recorded test has used.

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

## Rules for reaching them

- A change is a mechanism with a reason that does not mention the target. A setting that fixes the number directly (for
  example a bonus to incumbents) does not count.
- Every change reports all three readings, the reported share and the band, not only the one it aims at.
- Work on seeds 1-30. A target is met only when seeds 31-60, not looked at until then, are also in range.
- A target that cannot be reached without breaking another is reported to the owner, not tuned around.
- Changing a range after seeing a result is a dated amendment here, with the reason.

## Not covered

- The model arm: these are read on the rule engine, which is the instrument (gate G2).
- Other facts worth a target later: how long coalitions last, how often a government falls, party birth and death.
