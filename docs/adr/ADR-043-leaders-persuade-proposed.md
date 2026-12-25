# ADR-043: a president's stated position can persuade

**Status**: Option C built (PR #1192); **no step adopted**. Step 0.05 was adopted at first (PR #1194), on a CPU test that rested on a
fault: one joint least-squares step for the restated issues could move the factors without bound. Fixed (each issue's own step, summed,
with a restated issue the sum would drag back held still), the test finds no step up to 0.2 that passes its first reading, and the
scenario profile goes back to 0 (profile version 6, 2026-12-16, below). **Closed: built, not adopted** (the owner's call,
2026-12-17). The effect that looked real at 0.05 came from the fault, and on the fixed code even 0.2 misses the Holm-corrected test.
The mechanism stays in the code, off by default and in every profile; no larger step is tested.
**Date**: 2026-12-14
**Context**: citizens' opinions follow almost the same path whoever governs (OBS-062, PR #1174; ADR-032 saw it first). Independent of
[ADR-042](ADR-042-coalition-agreement-proposed.md). It should come after [ADR-044](ADR-044-opposition-and-conviction-proposed.md)'s conviction goal has been read on full runs (the 27B's four
8-year seeds): the owner wants presidents who act on their convictions, and persuasion by presidents who follow the median would pull everyone together.

## What the runs show

- Two 8-year runs on seed 42 elected different presidents at two of three elections. The yearly spread, bimodality and mean shift of opinions never differ by more than 0.004.
- Opinions move by neighbours, noise and generational turnover (ADR-012, ADR-035), and by a forum speaker's own choice (ADR-017). A president acts on them only through anger:
  an angry citizen steps away (ADR-033). Nothing brings anyone closer.
- A president's restated position does count for approval and for the vote. It changes how citizens judge the president, not what they think.
- In the four model runs a president restates 2.0 issues a turn on average, so there is something to listen to.

## What is known outside

- Constituents often adopted a position their own legislator took, even with little justification, in two field experiments
  ([Broockman and Butler, 2017](https://ideas.repec.org/a/wly/amposc/v61y2017i1p208-221.html)).
- Campaign contact in general elections persuades nobody on average, over 49 field experiments
  ([Kalla and Broockman, 2018](https://escholarship.org/uc/item/103775sx)).

Abstracts read, not the papers. Together they argue for an office holder who persuades a little, and for keeping ADR-023's campaigns on salience only.

## Options

**A. Leave it.** The seed decides the electorate and leaders act on institutions only. Cost: none.

**B. A constant pull toward the president**, the mirror of ADR-033. Simple, but it acts whatever the president says or does, so the model's choices
would still not matter. Rejected.

**C. A restated position persuades those who already trust the speaker (recommended).** It acts only when the president speaks, and only on the issue named.

**D. Partisans follow their party's platform.** Realistic, but platforms do not move in this profile (`parties.leader_rule: sticker`), so it would mostly sort
citizens into parties. Worth a second look if ADR-040's moving platforms are adopted.

**E. Enacted laws persuade.** The direction is disputed (opinion may follow a law or react against it), so no sign can be chosen without evidence.

## Option C in detail

One setting, `dynamics.persuasion_step` (0 by default: today's rule, byte for byte).

1. **When.** The president restates a position on an issue, at most 3 a tick (`mandate.max_response_shifts`).
2. **Who.** Every other citizen, in proportion to their enthusiasm (ADR-012): 0 for a citizen at or past their tolerance of the president, up to 1 for one who
   stands exactly where the president does.
3. **How much.** On that issue the citizen closes `persuasion_step` x enthusiasm of the gap between their view and the stated one, on the logit scale, through `shift_stance`.
   They never go past the stated position. Issues that load together move together, as in the forum. As built, that share is exact for
   one issue (or issues whose loadings are orthogonal); issues of one turn that load alike and are pulled apart close less, or hold still.
4. **How it fades.** Like a forum shift: 66% is left after a year and 3% after eight (ADR-032). `dynamics.anchor_follow` would keep more; it stays 0 here.
5. **The opponent too**, only if ADR-044's parts 2 and 3 come back (their prototypes failed, and they are not recommended). Then an opposition leader's restated positions would persuade by the same rule, with enthusiasm measured from the citizen's distance to them.
6. **What is journaled.** `opinion_dynamics_step` gains `persuaded`, the citizens moved by a counted amount, as `radicalised` does.

Needs `dynamics.enabled` (and, as built, the president agent). As built, the enthusiasm is the appraisal of the president as
they stand after the turn (1 - gap / blank threshold, clamped), not the emotion carried from the last tick, which the emotions
phase updates only later in the tick; a stated 0 or 1 is read as 0.01 or 0.99; and the issues of one turn move in one factor
step, scaled down where it would carry a citizen past a stated position. That step is each restated issue's own step, summed,
with the loading of any restated issue the sum would drag away from its stated position projected out, so that issue holds still
(it was one joint least-squares step until the fault below). No prompt changes for the mechanism to act. The president's rules should say that it exists, in one sentence; that is a prompt
change, measured on its own (ADR-030).

## Size, computed from the update rule

Mean enthusiasm is 0.30 in the four model runs. The last column is an upper bound: the same issue restated every tick, neighbours left out.
Both columns are for one issue a turn; a turn that restates issues which load alike closes less (see point 3).

| `persuasion_step` | gap closed by one statement, average listener | gap closed at rest |
|---:|---:|---:|
| 0.05 | 1.5% | 12% |
| **0.1** | **3%** | **21%** |
| 0.2 | 6% | 35% |

I would start at 0.1.

## Risks

- **It may make runs more alike.** This is the main one. The 8B's presidents moved toward the public median on 76% of the issues they shifted (EXP-029), the 27B's on 78% (ADR-044). A president who
  follows the median and persuades pulls citizens together. Outcome 4 below exists for this.
- **A loop.** A persuaded citizen stands closer, so is more enthusiastic, so is easier to persuade. Popular presidents could become hard to remove.
- **Two camps.** With ADR-033, some citizens step toward the president while angry ones step away. That may be the interesting result, or it may leave the plausible range.

## Test, to register before any run

**On the CPU first.** The rule-only twin's president never restates a position, so the test scripts one, as ADR-032 did for the forum. Two scripted presidents restate 2
issues a tick: one toward their own convictions, one toward the public median. 30 seeds, steps 0, 0.05, 0.1 and 0.2, paired by seed.

1. **Outcome: leaders matter.** On the same seed, the distance between the mean opinions under the two presidents at year 8 is larger than at step 0 (sign-flip test, Holm over the
   three steps, p < 0.05). Step 0 is not zero: stated positions already act through anger.
2. **Guard:** the spread of views at year 8 is at least 0.8 of year 0's, under both presidents (ADR-012's D2).
3. **Guard:** at least two thirds of the seeds stay inside the plausibility band, panel stability included.
4. **Guard:** under the median-following president, the distance between seeds is not below step 0's by more than 10%.

Reported, not judged: re-election rate, mean approval, citizens persuaded and pushed per tick. Adopt the smallest step that meets all four. If 4 fails at every step, persuasion is safe only with
leaders who hold their convictions, and the 27B's four 8-year seeds with ADR-044's goal say whether the model's do. The 10% is a proposal, not a measured fact.

**On the GPU only if the CPU test passes**, with the same seeds and control as ADR-042's check, one mechanism at a time.

## Decision asked

Build option C behind `dynamics.persuasion_step`, default 0, and run the CPU test, once ADR-044's conviction goal has been read on the 27B's four 8-year seeds?

## Result of the CPU test (2026-12-16)

Registered before the runs in `polity-runs/bench/persuade/PREREGISTRATION.md`; scripts `run.py`, `report.py`; output `RESULT.txt`.
The scenario profile with the forum off (`--without forum`), every agent answered by the scripted controls of the 27B runs
(`polity-runs/bench/fixed4/scripted.py`): a conviction arm and a median arm, the president restating at most 2 issues a tick.
30 seeds, steps 0, 0.05, 0.1 and 0.2, paired by seed; 240 runs, no fallback. The spread is measured against year 1, as registered:
the year-0 census carries no latent factors. A first batch ran before the code review fixed four faults in the mechanism (stale
enthusiasm, overshoot across issues, a stated 0 or 1 pulling too hard, silence on restated issues); it is kept as `RESULT-v1.txt`,
and the table is the second batch, on the fixed code.

| step | 1: distance between the arms' mean opinions at year 8 | 2: spread kept, year 8 over year 1 (conviction / median) | 3: seeds in the band (conviction / median) | 4: distance between seeds, median arm |
|---:|---|---|---|---|
| 0 | 0.056 | 1.16 / 1.10 | 24 / 15 | 1 |
| 0.05 | 0.109 (Holm p 0.0015) | 1.15 / 1.08 | 23 / 16 | 0.99 |
| 0.1 | 0.193 (Holm p < 0.0001) | 1.27 / 1.08 | 18 / 11 | 1.01 |
| 0.2 | 0.277 (Holm p < 0.0001) | 1.59 / 1.48 | 12 / 8 | 1.22 |

- **Leaders matter from 0.05**: the two presidents leave electorates twice as far apart as without persuasion, five times at 0.2.
- **The main risk does not show**: under the median-following president, seeds do not grow alike (outcome 4).
- **The band fails before persuasion acts.** At step 0, 14 of 30 seeds under the median president leave it on mean turnout above
  the band's 0.85 (mean 0.852), and 4 under the conviction president (0.815). At 0.05 the failures are of the same kind and number:
  turnout on 14 seeds (median) and 4 (conviction), volatility on 3 (conviction; 2 at step 0). From 0.1 persuasion makes its own:
  opinions move so much that panel stability leaves its band (2 seeds under the conviction president and 3 under the median one at
  0.1, 11 and 11 at 0.2), volatility rises (13 under the conviction president at 0.2), and the spread grows past year 1's, toward two
  camps (the ADR's third risk).
- **Reported**: re-elections per run stay near step 0 at 0.05 (0.67 and 0.90, from 0.60 and 0.90); about 64 and 77 citizens a tick
  move by a counted amount.

By the registration, no step is adopted. 0.05 meets every guard but the band, which it fails only where step 0 already does.

## The CPU test run again after ADR-045 (2026-12-16)

The owner's call: fix turnout first, then run the same test unchanged. [ADR-045](ADR-045-habitual-abstention.md) keeps 5% of the
citizens home at each vote on the model engine. The registration is unchanged; `polity-runs/bench/persuade2` holds a note that says
so, byte-identical copies of `run.py` and `report.py`, and `RESULT.txt`. Seeds 1..30 as before, run on a local tree merging the
mechanism (c10f8aa) with ADR-045 (72b59d6b); ADR-045's later fixes (the referendum and the audit sample) change nothing here: the
240 runs hold no referendum and no audit ballot. No fallback.

| step | 1: distance between the arms' mean opinions at year 8 | 2: spread kept, year 8 over year 1 (conviction / median) | 3: seeds in the band (conviction / median) | 4: distance between seeds, median arm |
|---:|---|---|---|---|
| 0 | 0.063 | 1.16 / 1.10 | 26 / 27 | 1 |
| 0.05 | 0.115 (Holm p 0.0105) | 1.17 / 1.08 | 26 / 26 | 0.99 |
| 0.1 | 0.202 (Holm p < 0.0001) | 1.28 / 1.09 | 22 / 23 | 1.03 |
| 0.2 | 0.288 (Holm p < 0.0001) | 1.55 / 1.42 | 13 / 16 | 1.17 |

- **Step 0.05 meets all four**, and so does 0.1; the registration adopts the smallest, **0.05**. At 0.2 the band fails (13 and 16
  of 30).
- **Reported**: re-elections per run 0.70 and 0.83 at 0.05 (0.63 and 0.93 at step 0); about 64 and 77 citizens a tick move by a
  counted amount.

The scenario profile on the model engine then set `dynamics.persuasion_step` to 0.05 (PR #1194; see the fault below). What the CPU test cannot say is what a real
president restates, nor what persuasion does next to the forum's own stance shifts: both runs had the forum off, while the
profile keeps it on. The GPU check runs the 27B's four 8-year seeds (42, 1, 2, 3, forum off), registered against the block run
without persuasion (`polity-runs/bench/fixed4`).

## The fault, the fix, and the test on the fixed step (2026-12-16)

**The fault.** `persuade` solved one least-squares factor step for all the restated issues. Loadings are drawn at random per seed
(20 issues on 2 factors), and nearly every seed has a pair whose loadings are almost parallel (singular values 1.43 and 0.0001 for
issues 5 and 11 on one seed). Restated together, with the listener wanting them to move apart, the exact solution moved the factors
as far as it took: steps of norm up to 239 in one tick, and factors reaching 557 by year 8 (about 3 is normal). In the second run's
240 runs, factors went above 10 in 0, 1, 6 and 12 of 60 runs at steps 0, 0.05, 0.1 and 0.2. The overshoot rule looked only at the
restated issues, which the solution met exactly. Found by the forum-on test below.

**The fix**, reached in three steps, each the owner's call, the last two after `/code-review high`:
1. "Narrow cap": the joint step no longer than the single-issue steps laid end to end. It bounded the length but kept the direction,
   so an issue nobody restated still moved up to the cap every tick (`polity-runs/bench/persuade3`).
2. "Summed issue steps": each restated issue's own step, along its loading, summed, the never-past rule scaling the sum. Issues that
   load alike and are pulled apart cancel; but with unequal gaps the larger pull dragged the other restated issue away from its stated
   position (19% of solves at 0.2, at most 0.74 logit; `persuade4`).
3. "Drop conflicting issues", built as a projection: the loading of a restated issue the sum would drag away from its stated
   position is projected out of the step until none moves that way, so that issue holds still (taking it out of the sum alone would not
   stop the other pull dragging it). Which way is "away" is read from the side of the stated position the listener is on, so a listener
   already at or past it holds too (a third review found that reading it from the wanted move, 0 there, missed them; the CPU numbers
   came out the same to every printed digit, `persuade5` against `persuade6`). This is the code (`opinion_dynamics._held_still`). Its
   cost: holding an issue still drops what offset it, so an issue nobody restated can move further than the sum would have moved it.

After it no factor goes above 6.2 in any forum-off run, nor 6.3 with the forum on, as without persuasion
(`polity-runs/bench/factors.py persuade6 persuadeforum5`).

**The CPU test on the fixed step** (`polity-runs/bench/persuade6`: the registration, `run.py` and `report.py` unchanged, seeds 1..30):

| step | 1: distance between the arms' mean opinions at year 8 | 2: spread kept, year 8 over year 1 (conviction / median) | 3: seeds in the band (conviction / median) | 4: distance between seeds, median arm |
|---:|---|---|---|---|
| 0 | 0.063 | 1.16 / 1.10 | 26 / 27 | 1 |
| 0.05 | 0.064 (Holm p 0.74) | 1.14 / 1.08 | 29 / 25 | 1.01 |
| 0.1 | 0.065 (Holm p 0.74) | 1.13 / 1.05 | 27 / 25 | 1.03 |
| 0.2 | 0.087 (p 0.036, Holm p 0.11) | 1.11 / 1.03 | 26 / 25 | 1.02 |

- **No step passes reading 1**, so the registration adopts none, and the scenario profile goes back to 0. The guards hold at every
  step. 0.2 moves the electorates apart, but not by enough to clear the Holm correction over three steps.
- **The second run's effect at 0.05 (0.115) came from the faulty step.** The intermediate fixes gave 0.2 (adopted by the rule in
  `persuade3` and `persuade4`, Holm p 0.0006 and 0.036); on the final step it no longer clears it.
- **Reported**: re-elections per run 0.73 and 0.93 at 0.2 (0.63 and 0.93 at step 0); about 62 and 75 citizens a tick move by a
  counted amount.

**The forum.** Both CPU tests run with the forum off; the profile keeps it on. For the 27B that changes nothing measurable: over every
saved 27B run with a forum (7 runs, 2,135 forum turns) it never shifted a stance and changed party 4 times
(`polity-runs/bench/persuadeforum/measure_27b.py`). qwen3:8b did use it (3.8% of turns shift, 19% change party, on the scenario
profile), so the test was run with scripted speakers at those rates (`persuadeforum`, registered; `persuadeforum5` on the final step).
The band fails already at step 0 (1 and 2 seeds of 30 in it, on volatility, from the party churn); at the registered 0.05 the
distance does not grow (0.058 to 0.049). Reported only: at 0.2 it does (0.058 to 0.089, one-sided p 0.012), with the band at 2 and
0 of 30. A model that uses the forum as the 8B did needs its own look at the band before persuasion matters. In `persuadeforum3` one
run (0.1, median, seed 25) crashed in `agents.party_leader` (every member of a party already led another), a separate fault the
8B-rate party churn reaches.

**The GPU check on the faulty code** (`polity-runs/bench/persuade27b`, registered against `fixed4`, the 27B's four 8-year seeds at
0.05, forum off, run before the fix): no factor went above 4.0, 0 fallbacks, 3.2 h. G1 (4 of 4 seeds in the band), G2 (spread 1.00) and
F1 pass; **A fails its registered ceiling**: conviction won 142 of 150 conflicts (95%, the rule's band is 50 to 90%; fixed4 84%).
It ran on the faulty step at a size no longer adopted, so it is a record only.

**Profile versions.** `polity` carried scenario version 4 (0.05). This change is version 6 (persuasion off: the scenario profile
resolves as it did at version 3). Version 5 is skipped: the bench trees of `persuade3`, `persuade4` and `persuade5` (and their forum
runs) carried an unmerged version 5 at 0.2. Their runs set the step themselves, so their results do not depend on it.
