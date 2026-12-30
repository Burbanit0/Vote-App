# Issues oriented by hand: the test on seeds

> **status:** live, written 2026-12-30 (ENG-3). **Rules only: no run of the test has been made.** The owner reads them
> first.

**Variant under test:** as built ([ADR-055](../../adr/ADR-055-oriented-issues.md): each grouped issue's larger loading
goes on its group's axis, the smaller one keeps its sign; PR #1346, `polity` at `cc332afe`).

**The question.** The setting `citizens.orient_issues` makes the ends the owner grouped go together in every run. If it
is turned on in the scenario profile's rule runs, what happens to turnout, to the bills passed, to the number of
parties, to the [realism targets](realism-targets.md) and the plausibility band, and do the runs become more alike?

**What the owner approved:** "Built off by default. A processor-only test on seeds shows what it does to turnout, bills
passed and the number of parties, then you decide."

## Arms and seeds

- **Two arms:** the rule-only scenario profile (version 19), setting **off** and **on**. Same seeds, paired, one commit,
  30 years. No model.
- **Size:** 100 citizens and 14 seats, the size the targets are read at. Also 500 citizens and 75 seats, for turnout,
  parties and variety.

| seeds | size | role |
|---|---|---|
| 1-30 | 100 | working block. **Not new**: most tests read it. Decides nothing |
| **2001-2120** | 100 | confirmation. **Decides** |
| **2001-2030** | 500 | confirmation at the larger size. **Decides** what it reads |

**Seeds already used:** 1-30 (most tests), 31-60 ([failure signs](failure-signs.md)), 61-120
([coalition rules](coalition-rules-tests.md)), 101-160 and 301-1000 (model and press tests), 701-730 kept for the
[budget](budget.md), 1001-1030 ([blank return](blank-vote.md)), 100,000 and above (institutional catalogue). ADR-055
described the *draw* of positions on seeds 1-500, without a run. No Polity run or test, in a tracked file of any remote branch or
under `/data/polity-runs/`, was found to use a seed from 2001 to 2120.

120 seeds rather than the usual 30: with 30, the spread of earlier runs puts the difference in bills passed at about
±8 points, too wide to tell a small change from none.

## Readings, and the rule for each (fixed before the first run)

**One rule for every difference**, on minus off. Its 95% interval comes from 10,000 resamples of the seeds, in pairs.

1. The interval lies wholly within the **margin**: **no visible change**.
2. Otherwise, if it holds 0: **cannot tell**.
3. Otherwise a change: **better** or **worse** where a direction is better, **higher** or **lower** where none is.

| reading | margin | what is better |
|---|---|---|
| R1, executive bills enacted, pooled | 5 points | nearer 60% to 85% |
| turnout, presidential, mean of a run's elections | 2 points | neither (the band judges it) |
| turnout, legislative | 2 points | neither |
| number of parties: effective parties by seats, mean over a run's years | 0.25 | neither (the band judges it) |
| runs inside the plausibility band | 10 points | more |
| R2, re-elected when running | 5 points | nearer 60% to 80% |
| eligible presidents who run | 5 points | neither |
| R3, legislative turnout change, median | 0.02 | nearer -0.10 to 0.00 |
| variety: mean distance between an arm's runs, both arms standardised together, read as on / off - 1 | 10% | more varied; **more alike is worse** |

Where R1, R2 or R3 changes with both arms inside its range, it reads higher or lower.

**Also fixed:**

- **The turnout check** of the band (mean presidential turnout in 0.5 to 0.85): the setting reads **worse** if two
  thirds of the runs or more are inside it with it off and fewer with it on ([ADR-039](../../adr/ADR-039-turnout-cost.md)'s
  rule), and **better** in the reverse case. Otherwise only the counts are reported.
- **R2 better does not count if the share of eligible presidents who run reads lower** ([targets](realism-targets.md)).
- **A target is read as met** in an arm only if in range on both blocks (1-30 and 2001-2120).
- **Read by hand from the script's lines:** whether a target is met in both blocks, and whether a sign differs on 1-30.
- **Reported, decide nothing:** the runs failing each band check, the block labels with their entropy and largest share,
  any label that disappears, and the spread between runs of turnout, parties and bills.

**About variety.** [The period's rule](polity-state-2026-11.md#4-the-plan) compares runs with each other: that is each
arm's own distance and labels. The on / off ratio is added because the setting removes a difference between runs on
purpose. **This reading cannot see that difference itself:** none of the measured series says which way two issues go
together. It only says whether the runs' histories became more alike.

**Expected, a guess:** turnout, bills and parties unknown, as ADR-055 says. No visible change in variety, since the
drawn strengths and the directions across the groups still differ.

## What the owner can decide from it

| result on the deciding runs (2001-2120 at 100, 2001-2030 at 500) | what it says |
|---|---|
| something is worse | keep it off, unless the gain is worth that cost |
| nothing is worse, but a reading is **higher or lower** (turnout, parties, share who run, or a target's reading inside its range) | the test does not say for or against. The change and its size are put to you to judge |
| nothing is worse, higher or lower | the test gives no reason against turning it on |

Every "cannot tell" is listed with the result. The gain (the same directions in every run) holds by construction and is
not measured here.

The test turns nothing on. Turning it on takes a new profile version.

It **cannot** say whether the directions are right, whether parties become easier to read as left or right, or what
happens in model runs.

## Commands

The two existing measurement scripts are used unmodified. One small script, committed with this page, reads their rows:
[`polity_orient_read.py`](../../../fast_api_voter/scripts/polity_orient_read.py). It holds the margins above.

`run.sh`, run with `sh` from `fast_api_voter/`, with the backend's Python:

```bash
set -eu
export PYTHONHASHSEED=0 PYTHON_CPU_COUNT=4
OUT=/data/polity-runs/orient-issues-test; mkdir -p "$OUT"
for arm in off on; do
    SET=""; [ $arm = on ] && SET="--set citizens.orient_issues=true"
    for block in "1 30" "2001 120"; do
        first=${block% *}; seeds=${block#* }
        nice python scripts/polity_realism.py --first-seed $first --seeds $seeds $SET \
            --out "$OUT/realism-$arm-100-$first.json" > "$OUT/realism-$arm-100-$first.txt"
        nice python scripts/polity_blank_count.py --profile scenario --workers 4 --first-seed $first --seeds $seeds $SET \
            --out "$OUT/count-$arm-100-$first.json" > "$OUT/count-$arm-100-$first.txt"
    done
    nice python scripts/polity_blank_count.py --profile scenario --population 500 --seats 75 --workers 4 \
        --first-seed 2001 --seeds 30 $SET --out "$OUT/count-$arm-500-2001.json" > "$OUT/count-$arm-500-2001.txt"
done
python scripts/polity_orient_read.py "$OUT" > "$OUT/reading.txt"
cat "$OUT/reading.txt"
```

- **Runs:** 660. At 100 citizens, 150 seeds × 2 arms × 2 scripts (each script simulates its own run; the reading checks
  they give the same turnout). At 500, 30 seeds × 2 arms.
- **Time:** about 20 minutes with 4 processes. From one-run commands timed while a GPU run was using the machine: 5.2 to
  5.7 s at 100 citizens, 21 s at 500, start-up included.
- **Check of the setup:** the arm off on seeds 1-30 is compared with the figures published for version 19
  ([targets page](realism-targets.md#results-at-version-19)). A difference is traced or reported as unexplained.
- **If a command or a check fails**, the fault is fixed and both arms are run again on the same seeds. No seed is
  replaced.
- **One variant, one reading.** Another variant tested later needs other seeds. A margin changed after a result is a
  dated amendment here, with the reason.

**Seen before these rules were final:** seed 1, off and on, at both sizes, to time the commands. The raw outputs were not
opened. A format check of the reading script then ran on copies of those rows and printed its verdict words with the
figures masked, so the direction of some seed-1 differences was seen. The margins were written before that check and
were not changed. Seed 1 is in the block that decides nothing.

## Limits

- The same seed gives the same draws, but the positions differ from the first day, so pairing removes little noise.
- Rule runs have no party births or deaths: the five founding parties stay. "Number of parties" is how evenly the seats
  are spread among them.
- Bills and the targets are read at 100 citizens only: `polity_realism.py` has no size option.
- About fifteen deciding verdicts at 95%, uncorrected: one could be chance. A "worse" whose sign is not the same on seeds 1-30
  is reported as such; it still counts.
- From earlier runs' spread and without help from pairing, 120 seeds give roughly ±4 points on bills, ±1.3 on turnout,
  ±0.07 on parties, ±0.02 on R3, ±12 points on the share inside the band and ±7 on R2. So "no visible change" needs a
  difference under about 1 point on turnout or bills, and **R2, R3 and the share inside the band will likely read "cannot
  tell" unless the change is large**, as may the 500-citizen readings on 30 seeds.

## Choices made here that the owner may want to change

1. **120 confirmation seeds** instead of 30.
2. **The margins.** No published figure gives them. Only the 10% on variety is reused ([blank return](blank-vote.md)).
3. **Number of parties** read as effective parties by seats.
4. **Turnout and parties have no better direction.** The band and the turnout check read presidential turnout only, so
   nothing calls a lower **legislative** turnout worse: it is put to you. Say if it should count as worse.
5. **500 citizens** reads turnout, parties and variety only, on 30 seeds. Adding bills there needs a size option in
   `polity_realism.py`.
6. **Variety is judged on against off**, as the question asks. The period's rule compares runs with each other only:
   say if the ratio should be reported and decide nothing.
