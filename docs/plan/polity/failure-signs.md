# The four failure signs: measures and sources

> **status:** run 2026-12-26 with `scripts/polity_failure_signs.py`: **all three measurable signs fail** the pass rule
> below (see [Results](#results)). The owner approved the measures and the rule before any run. Press freedom (sign 4)
> is a later step of its own.

**Question.** When has a simulated democracy failed? The owner's definition: people are no longer drawn to
take part, their ideas are not heard, and power concentrates in a few hands. The four signs accepted on
2026-12-23 are: lost belief that taking part changes anything, a main issue ignored for years, no turnover
of the people in power, and press freedom.

**Where this stands.** Signs 1 to 3 are coded and tested on 30 seeds; none is usable yet. Sign 4 cannot be
measured: nothing in the engine can restrict the press.
A [control for sign 1](#control-for-sign-1-withdrawal-at-random) (2027-01-02) shows that it does read which citizens
withdraw.

## The measures

| sign | reading (one number per run) | healthy society | damaged on purpose | engine change needed |
|---|---|---|---|---|
| 1. Withdrawn and unheard | share of citizens who stopped taking part **and** are unheard (sign 2's test) | scenario profile | `dynamics.radical_step` 1.5 instead of 0.5 | record engagement and priorities in the yearly snapshot |
| 2. Main issue ignored | share of citizens whose top-priority issue is more than 0.15 from the law, the law not having come 0.02 closer to their view in 8 years | scenario profile | `legislation.assembly_majority_ratio` 1.0: no bill can pass | record priorities in the yearly snapshot |
| 3. No turnover | changes of the governing camp in 30 years; beside it, the longest hold by one person | scenario profile | `institutions.president_term_limit` null | none |
| 4. Press freedom | share of facts that damage the government which still reach readers | not possible yet | not possible yet | a way to censor the press (new ADR) |

Signs 1 and 2 are averaged over the yearly censuses from year 22 on.

### 1. Withdrawn and unheard (a stand-in for lost belief)

- The engine has no belief that taking part changes anything. A citizen withdraws from **anger** alone,
  and anger follows only the distance to the sitting president.
- The reading therefore separates **resigned** silence (stopped, and unheard) from **satisfied** silence
  (stopped, but heard). The second is reported beside it, with no alarm.
- It does not show that being unheard *causes* withdrawal. That needs a belief per citizen, updated by
  what their participation produced: a new mechanism, so a separate step.
- Source for the concept: the survey item "people like me don't have any say in what the government
  does" ([Understanding Society module](https://www.understandingsociety.ac.uk/?p=121225), read through a
  search summary).

### 2. A main issue ignored for years

- "Main" is **each citizen's own** top issue. The society has no main issue: priorities are drawn flat
  over 20 issues.
- Source for the idea (representation is matching the public's priorities, not only its positions): Jones
  and Baumgartner,
  [*The Politics of Attention*](https://fbaum.unc.edu/books/attention/Attention_Complete_Oct_6_2004.pdf);
  responsiveness by policy area: Soroka and Wlezien,
  [*Degrees of Democracy*](https://assets.cambridge.org/97805216/87898/excerpt/9780521687898_excerpt.pdf).
  Neither was read in full.
- The thresholds (0.15, 0.02, 8 years) are those of the December 23 prototype. **No source.**
- Risk: only 15% of bills pass today ([realism targets](realism-targets.md)), so the healthy society may
  already sit close to the one where none pass.

### 3. No turnover

- Alarm: fewer than 2 changes of camp in a run. Source: Huntington's
  [two-turnover test](https://socialsci.libretexts.org/Bookshelves/Political_Science_and_Civics/Book:_Introduction_to_Comparative_Government_and_Politics_(Bozonelos_et_al.)/04:_Democracies_and_Democratization/4.04:_Democratic_Consolidation).
  It was made to judge young democracies, so using it over 30 years is our choice.
- "Camp" as in ADR-050. The digest already computes it.
- "Elite" can only mean presidents, nominees and parties: no other officeholder is a person. The
  prototype's reading by wealth is dropped: the engine has no wealth, and it never moved in the tests.

### 4. Press freedom

- One outlet, whose reach and editor are fixed for the run. No actor or event can censor, buy or pressure
  it. The press is also off in rule-engine scenario runs.
- The prototype measured general liberties through its own rule. That is not press freedom.
- Source for the measure once it exists: V-Dem's `v2mecenefm`, "Does the government directly or
  indirectly attempt to censor the print or broadcast media?"
  ([indicator record](https://archive.ourworldindata.org/api/v1/indicators/1209862.1u3iq9xgrc.metadata.json)).

## What passes

Fixed before any damaged run is looked at, the same for every sign:

1. Run seeds 1 to 30 healthy. Set the alarm at the 95th percentile (sign 3 keeps its own, above).
2. Run seeds 1 to 30 damaged, and seeds 31 to 60 healthy.
3. A sign passes if it alarms in **at least 80%** of damaged runs and **at most 10%** of the new healthy ones.

The 80% and 10% are our choice. A sign that fails is reported as failed, not retuned on the same seeds.

This compares a society with a damaged one, which the plan otherwise forbids (no control arm). It tests the
instrument, as the request to see each sign react "in a society damaged on purpose" requires.

Cost: rule engine only, CPU, a few seconds per run.

## Results

2026-12-26, rule engine, 30 years, 100 citizens, seeds 1-30 (healthy and damaged) and 31-60 (healthy).

| sign | healthy (median) | fresh healthy | damaged | alarms: damaged / fresh healthy | verdict |
|---|---|---|---|---|---|
| 1. Withdrawn and unheard | 0.193 | 0.174 | 0.295 | 47% / 3% | **fail** |
| 2. Main issue ignored | 0.539 | 0.501 | 0.559 | 20% / 10% | **fail** |
| 3. No turnover (camp changes) | 5.0 | 5.0 | 4.5 | 3% / 0% | **fail** |

Also reported: satisfied silence 0.046 (median healthy), longest hold 2 terms.

Each damage did happen (same 30 seeds):

| run | bills enacted | citizens stopped at the end (median of 100) | runs with one holder over 2 terms |
|---|---|---|---|
| healthy | 236 of 1600 | 24 | 0 |
| sign 1's damage | 258 of 1596 | 34 | 0 |
| sign 2's damage | 0 of 1710 | 23 | 0 |
| sign 3's damage | 178 of 1629 | 23 | 17 |

**Readings.**

- **Sign 1** moves the right way, but healthy societies differ too much among themselves: under half of the damaged
  runs pass the alarm.
- **Sign 2** barely sees the difference between 15% of bills passing and none. A healthy society already leaves half
  of its citizens unheard: there is almost nothing left to damage. It should be read again once bills pass at the
  target rate (R1, 60% to 85%).
- **Sign 3**: removing the term limit lets one person stay (17 runs of 30) without changing how often the camp changes.
  The longest hold reacts, but the term limit caps it at 2 in a healthy run, so it would only be reading the setting.

No threshold was changed after the runs.

## Control for sign 1: withdrawal at random

Rules written on 2027-01-02, before any run (DATA-15). Sign 1's verdict above does not change.

**Question.** Does sign 1 read the citizens: does it matter *which* of them withdraw?

- **Withdraw** means what it means above: a citizen stops voting and signing, for a time (disengaged) or for good
  (exited), from anger at the sitting president (ADR-021). *(In this profile some of them still come back to vote
  blank for president, ADR-051: line added after the spec check.)*
- **The sign** is the one reading that carries sign 1's alarm: the share of citizens both withdrawn and unheard,
  averaged over the yearly censuses from year 22 on.
- **The control** replaces that one anger rule with a random draw. Anger is still felt and still acts elsewhere
  (the mobilisation threshold, the signing tolerance). The engine is not changed: the script
  `fast_api_voter/scripts/polity_failure_sign_control.py` swaps the function for the length of a run.
- **Same rate.** Each seed's control takes its numbers from that seed's real run, tick by tick: as many withdrawn
  (disengaged and exited together), as many leaving for good, and as many coming back. Leaving stays final. The
  withdrawn share of each arm is printed, to show that the match held.

**Reading.** On each seed, the sign in the real run less the sign in the control run. Their mean over the seeds, with
a 95% interval from 10,000 resamples of the seeds. Applied in this order:

| the interval and the mean | reading |
|---|---|
| the whole interval within 0.02 of 0 | **does not move**: the sign does not read the citizens. It counts how many withdraw and how many are unheard, not whether they are the same people |
| the whole interval above 0, mean 0.02 or more | **moves**: it reads the citizens. The withdrawn are unheard more often than chance |
| the whole interval below 0, mean -0.02 or less | **moves**, the other way: the withdrawn are unheard *less* often than chance, and the sign's name misleads |
| anything else | **these seeds cannot tell** |

0.02 is our choice: a fifth of what sign 1's damage did to its median (0.193 to 0.295). The
[widths of the realism targets](realism-targets.md#what-30-60-and-120-seeds-can-show) were not computed for this
reading; its own interval says what 30 seeds can tell.

**Seeds.** 1-30, the question's own, on which sign 1 was tested. Then **7001-7030**, to confirm: no run or page was
found to use them on 2027-01-02. The answer is the reading of 1-30; it stands only if 7001-7030 give the same one,
and otherwise the seeds cannot tell. No seed is added after this.

**Also printed, decides nothing:** the same difference against what the sign would read in the *real* run if its
withdrawn were redrawn at random at each census (withdrawn share times unheard share). The laws are then the same
in both, which the control run does not guarantee.

**Why a control at all** (line added after the first run, from the code review). Runs are compared with each other,
not with a control arm. This one tests the instrument, as the damaged society above does, not a mechanism; the owner
picked it from the Inbox on 2027-01-02.

**What no outcome shows.** That being unheard makes anyone withdraw: anger follows the distance to the president,
and the law follows those who govern, so a link between the two is partly built in.

### Results of the control

2027-01-02, rule engine, scenario profile **version 23**, 30 years, 100 citizens, the script at commit 6fd8bd9c.

| | seeds 1-30 | seeds 7001-7030 |
|---|---:|---:|
| sign 1, mean: real run | 0.153 | 0.152 |
| sign 1, mean: control run | 0.129 | 0.122 |
| **real less control, 95% interval (decides)** | **+0.024 [+0.012, +0.035]** | **+0.030 [+0.022, +0.038]** |
| seeds where the real run reads higher | 21 of 30 | 27 of 30 |
| real less chance, same run (described) | +0.044 [+0.037, +0.051] | +0.041 [+0.034, +0.047] |

**The sign moves, on both blocks: it reads the citizens.** Those who withdraw are unheard more often than citizens
drawn at random. On seeds 1-30 the figure is not far over the 0.02 margin, and its interval reaches down to 0.012.
Half-width 0.012 and 0.008: narrow enough for 30 seeds to tell a difference of 0.02 from none.

How well the control matched the real runs, all 30 seeds added up:

| | seeds 1-30: real, control | seeds 7001-7030: real, control |
|---|---:|---:|
| newly gave up | 1722, 1707 | 1629, 1632 |
| came back | 401, 398 | 414, 394 |
| left for good (all had given up first) | 1049, 1037 | 989, 979 |
| withdrawn share of citizens | 0.256, 0.260 | 0.250, 0.254 |
| unheard share of citizens | 0.421, 0.440 | 0.431, 0.435 |
| bills enacted | 726 of 1386, 748 of 1353 | 796 of 1330, 669 of 1369 |

The counts are not exact because newcomers replace citizens who differ from one run to the other. The largest gap on
one seed: 14 new stops, 9 returns, 3 leavers, 0.027 of the withdrawn share.

- **Most of the sign's level is still arithmetic.** The control reads 80% to 85% of it (0.129 of 0.153, 0.122 of
  0.152), much of that being how many withdraw times how many are unheard (0.116 and 0.114 in the control runs).
- **The control sits a little above that product** (by 0.013 and 0.008), where the real run sits 0.044 and 0.041
  above it. Random leavers stop voting too, which could itself leave them unheard; not tested.
- **This does not make the sign usable.** Its pass rule failed on an earlier profile and was not run again.
- The control runs of 7001-7030 enacted fewer bills (49% against 60%); those of 1-30 did not (55% against 52%). The
  difference was not tested and is not read.

**Two corrections to the script, each followed by a new run of the same seeds.** The rules above did not change.

| run | fault found | by | seeds 1-30 | seeds 7001-7030 |
|---|---|---|---:|---:|
| first | a citizen brought back could be withdrawn again in the same tick | code review | +0.037 [+0.026, +0.048] | +0.032 [+0.023, +0.041] |
| second | leavers were drawn among the active too, so about three times as many citizens came back as in the real run | spec check | +0.038 [+0.027, +0.049] | +0.029 [+0.019, +0.039] |
| third (the table above) | none known | | +0.024 [+0.012, +0.035] | +0.030 [+0.022, +0.038] |

The reading is the same in all three. The second run was first written up with "the match held": only the withdrawn
share had been checked.

Rows and output of all three runs: `/data/polity-runs/failure-sign-control-2027-01-02/`, with checksums.

## What the prototype showed

From the 2026-12-23 handover, on its own mechanisms (not the repository's): about 23% to 41% of citizens
resigned and 52% to 59% unheard. Radicalisation raised resigned by 0.13 and unheard by 0.10. The wealth
reading stayed near zero whatever was done.

## Next

1. Sign 2 with coalition discipline and the override on: done 2026-12-27 on seeds 61-120, **still fails** (63% of damaged runs, 13% of fresh healthy ones; [results](coalition-rules-tests.md#results)).
2. Signs 1 and 3: new readings or new damage, registered here before they are run, on new seeds.
3. Later, each on its own: censorship of the press (sign 4), and a belief in efficacy (sign 1).
