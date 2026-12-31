# Coalition and re-election rules: two tests

> **status:** run 2026-12-27. **Test 1 holds: the coalition rules are on in the scenario profile (version 17), for rule runs. Test 2 fails: the re-election settings stay off.** The rules below were committed before any run. The owner asked for both tests ([features for 0.4.0](features-0.4.0.md), item 2).

**Question.** Can the coalition rules ([ADR-048](../../adr/ADR-048-coalition-discipline-and-block-override.md)) be turned on in the scenario profile, and which re-election settings ([ADR-049](../../adr/ADR-049-re-election-of-a-sitting-president.md)) go with them?

**Setting.** Rule engine, scenario profile, 30 years, 100 citizens, 14 seats. Processor only. The ranges and their studies are those of the [realism targets](realism-targets.md); none is changed here.

**Seeds.** 61 to 120 for confirmation: no recorded test has used them. Seeds 31-60 were used by the [failure signs](failure-signs.md).

## Test 1: the coalition rules

Discipline on, override at 2/3.

- **Decides:** on seeds 61-90, the share of bills enacted (R1) is within 60% to 85%, **and** the change in legislative turnout (R3) stays within -0.10 to 0.00. If both hold, the rules are turned on in the scenario profile, for rule runs. If not, they stay off.
- **Known beforehand:** seeds 1-30 gave 59%, just under the range. The targets page asks for both blocks to be in range, so by that stricter rule R1 is not met whatever this test says. It will be reported that way.
- **Reported, does not decide:** the sign "a main issue ignored", read again with the rules on. Alarm set on healthy seeds 61-90, damaged runs on 61-90, fresh healthy runs on 91-120. It passes as before: an alarm in at least 80% of damaged runs and at most 10% of fresh healthy ones.
- **Expected:** R1 near 59%, so close to even odds. The sign should separate better than before (20% of damaged runs), since a healthy society now has more to lose.

## Test 2: re-election with the coalition rules on

The coalition rules, plus outsiders may run again and voters are less sure about newcomers (0.13). The president does not move toward voters.

- **Holds if:** R2 is within 60% to 80% on seeds 1-30 **and** on 61-90, R3 stays in range on both, and the share of eligible presidents who run is not below today's 67%.
- **Nothing is turned on by it.** The result goes to the owner.
- **Expected:** in range. Without the coalition rules this pair gave 64%; the coalition rules alone moved re-election from 42% to 49%.

## Results

2026-12-27, about four minutes of processor time.

| | today, 1-30 | coalition rules, 1-30 | coalition rules, **61-90** | with re-election, 1-30 | with re-election, **61-90** |
|---|---:|---:|---:|---:|---:|
| R1 bills enacted (60-85%) | 15% (236/1600) | 59% (791/1333) | **62% (826/1325)** | 53% (726/1361) | 55% (745/1366) |
| R2 re-elected when running (60-80%) | 42% (42/100) | 49% (50/103) | 55% (54/98) | 70% (81/115) | **83% (97/117)** |
| eligible presidents who run | 67% | 71% | 66% | 89% | 93% |
| R3 turnout change (-0.10 to 0.00) | -0.075 | -0.070 | **-0.058** | -0.083 | -0.060 |
| runs inside the plausibility band | 10/30 | 10/30 | 11/30 | 12/30 | 15/30 |

The first two columns were run again as a check. They give the published figures.

> These are the figures of 2026-12-27, before the blank return. The last reading of the profile is at version 19, in
> [the realism targets](realism-targets.md#results-at-version-19); the profile has changed since.

**Test 1 holds.** On fresh seeds 62% of bills pass and turnout stays in range. By the stricter rule of the targets page (both blocks in range) R1 is **not** met: seeds 1-30 give 59%. The true share is near the bottom of the range, and either block could have fallen on the other side.

**The sign "a main issue ignored" still fails,** but it separates better: it alarms in 63% of damaged runs (20% before; 80% needed) and in 13% of fresh healthy ones (10% allowed). With more laws passed, fewer citizens are ignored: 43% in the median healthy run, against 54% without the rules (on other seeds). The other two signs, read by the same command, fail too: 47% and 13% of damaged runs.

**Kept on by the owner (2026-12-27), although the sign fails.** The question put to the owner had described test 1 as laws passed *and* the ignored main issue, while the rule written here let only laws and turnout decide. Asked again with the results in hand, the owner kept the rules on.

**Variety of runs, measured after the review** (`diversity.py`, same folder; not part of the registered rules). Runs by type out of 30, and entropy:

| | seeds 1-30 | seeds 61-90 |
|---|---|---|
| rules off | 26 alternation, 4 stasis: 0.57 bits | 26 alternation, 4 stasis: 0.57 bits |
| rules on | 25 alternation, 4 stasis, 1 churn: 0.77 bits | 27 alternation, 3 stasis: 0.47 bits |

One or two runs change type, in opposite directions: no visible effect on variety. Every column is under the divergence test's 1.0 bit, as before.

**Test 2 fails.** Re-election is in range on seeds 1-30 (70%) and above it on 61-90 (83%). The settings also cost laws: 53% and 55% pass, under the range. As registered, no other mix is tried on these seeds.

**What this leaves open.** Re-election stays below its target: 49% and 55% with the coalition rules alone. The two targets still are not met together.

Commands, from `fast_api_voter/`, with `PYTHONHASHSEED=0`; output in `polity-runs/bench/coalition-rules/results.txt`. They ran on version 16 of the profile, where the coalition rules had to be set by hand:

```bash
RULES="--set legislation.coalition_discipline=true --set legislation.block_override_ratio=0.6666666666666666"
ELECT="--set candidacy.outsider_president_stands=true --set vote.newcomer_uncertainty=0.13"
python scripts/polity_realism.py --first-seed 61 $RULES
python scripts/polity_failure_signs.py --first-seed 61 $RULES
python scripts/polity_realism.py $RULES $ELECT
python scripts/polity_realism.py --first-seed 61 $RULES $ELECT
```

## Limits

- About 100 elections a block: a few points either way say nothing.
- One mix is tried. If it fails, no other mix is tried on these seeds.
