# ADR-049: three things that change whether a sitting president is re-elected

**Status**: Proposed — built, off by default (`candidacy.outsider_president_stands` false, `candidacy.president_step` 0,
`vote.newcomer_uncertainty` 0). No profile turns any of them on.
**Date**: 2026-12-24
**Context**: on the rule-only scenario profile a sitting president who runs again wins 42% of the time, and the realism
target (R2) is 60% to 80%. [OBS-073](../plan/polity/observations.md#obs-073): in the vote the president is one more
candidate, their record barely counts, and a president who came in as an outsider cannot run again. The targets page
rules out a plain bonus to incumbents.

## Decision (the owner chose to build all three, 2026-12-24)

- **Outsiders may run again.** A sitting president who last won from outside a party nomination is a candidate again
  on their own, as long as the term limit allows, whatever their ambition; a party may still nominate them. It is
  journaled as `candidacy_declared` with path `incumbent`. A president recalled into a snap election is no longer sitting:
  where `recalled_barred_from_snap_election` lets them run, they stand only by declaring like anyone else.
- **The president courts voters.** At the end of each year the president's position moves up to `president_step` (a distance
  over the issues, the unit of ADR-040's party leaders) toward the mean citizen, journaled as `president_repositioned`.
- **Unknown challengers.** A voter is unsure where a candidate who never held the presidency stands. With a quadratic
  loss, their distance to that candidate is `hypot(distance, newcomer_uncertainty)`: close candidates lose the most.

## Where 0.13 comes from, and how far to trust it

The value is derived here from [Bartels (1986), *Issue Voting Under Uncertainty*](https://cdn.vanderbilt.edu/vu-my/wp-content/uploads/sites/402/2011/12/14094034/Issue_Voting.pdf),
Table 3: standard deviations of voters' placements on eight 7-point issue scales, 1980. The means are 1.63 for Carter
(the president) and 1.81 for Reagan. The excess, `sqrt(1.81² − 1.63²) / 6`, is 0.13 on this model's 0-1 issue scale.
It was derived from the source before any arm using it was run.

It is weak support:

- One election, two candidates, and Bartels infers uncertainty from who fails to place a candidate, with a scale factor
  he estimates imprecisely.
- [Eady and Loewen](https://gregoryeady.com/Papers/Measuring_Public_Uncertainty_About_Candidate_Ideology.pdf) (Table A2,
  US presidential candidates 1972-2016, one ideology scale) find **no regular gap between incumbents and major-party
  challengers**, and in 1980 find Reagan *clearer* than Carter. Only third-party and independent candidates are
  markedly less clear. Whether Polity's challengers are more like the first or the second group is a judgment.

So the setting has a mechanism and a source, not an established value.

## Measured

Rule-only scenario profile (v14), seeds 1-30, 30 years, 100 citizens, 14 seats. Seeds 31-60 were not looked at. Readings
of [`realism-targets.md`](../plan/polity/realism-targets.md), from `scripts/polity_realism.py`'s own reader with the
settings set on the profile. "Bits" is the entropy of the 30 archetype labels, the divergence test's measure of diversity
across runs. "All three" is outsiders, a step of 0.05 and 0.13; 0.05 is inside the 0.02-0.10 a year that ADR-040's sweep
explores for party leaders. The owner asked for these three (2026-12-24): the "all off" row is the reading they are
judged against, not a control arm kept for later runs.

| arm | R1 bills enacted | R2 re-elected | eligible who run | R3 turnout change | in band | bits | stasis runs |
|---|---:|---:|---:|---:|---:|---:|---:|
| all off | 15% | 42% (42/100) | 67% | -0.075 | 10/30 | 0.72 | 24 |
| outsiders only | 13% | 42% | 92% | -0.080 | 10/30 | 0.65 | 25 |
| step 0.05 only | 17% | 50% | 68% | -0.065 | 7/30 | 0.84 | 22 |
| 0.13 only | 13% | 57% | 73% | -0.095 | 13/30 | 0.65 | 25 |
| outsiders + step 0.05 | 18% | 52% | 92% | -0.060 | 6/30 | 0.47 | 27 |
| outsiders + 0.13 | 12% | 64% | 90% | -0.095 | 13/30 | 0.47 | 27 |
| step 0.05 + 0.13 | 20% | 78% | 72% | -0.082 | 12/30 | 0.35 | 28 |
| **all three** | 22% | **78%** (91/116) | 92% | -0.070 | 11/30 | **0.21** | **29** |
| all three, step 0.02 | 15% | 75% | 90% | -0.090 | 13/30 | 0.35 | 28 |
| all three, step 0.10 | 23% | 86% | 90% | -0.050 | 8/30 | 0.35 | 28 |
| all three, at 0.21 | 17% | 96% | 93% | -0.065 | 10/30 | 0.00 | 30 |
| ADR-048 both on | 60% | 49% | 74% | -0.070 | 10/30 | 0.98 | 22 |
| all three + ADR-048 | 60% | 86% | 90% | -0.073 | 12/30 | 0.00 | 30 |

What it says:

- **The "bits" and "stasis runs" columns are read under a label that has since been replaced**
  ([OBS-074](../plan/polity/observations.md#obs-074), [ADR-050](ADR-050-alternation-is-a-change-of-camp.md)). It showed
  re-election emptying the variety between runs, which was the label. Under ADR-050's (30 years, seeds 1-30), alternation /
  stasis and bits: all off 26 / 4, 0.57; all three 22 / 8, 0.84; ADR-048 both on 25 / 4 (one churn), 0.77; all three +
  ADR-048 19 / 11, 0.95. Re-election now widens the variety; every arm is still under the divergence test's 1.0 bit.
- **The size of the uncertainty decides R2**: with outsiders and a step of 0.05, it goes from 52% with none to 78% at
  0.13 and 96% at 0.21.
- **Readings are noisy**: 0.12 alone gave 63% and 0.13 alone 57%, on about 95 elections each. A few points either way
  say nothing.
- **R2 and R1 are not met together**: with ADR-048's two rules, bills reach their range and re-election goes above its own.
- Nothing is met until holdout seeds 31-60 are in range too. *(Pointer, 2027-01-02: the targets are now read
  [on one block of 120 seeds](../plan/polity/realism-targets.md#amendment-2027-01-02-one-block-of-120-seeds).)*
- **2026-12-27:** outsiders + 0.13 with ADR-048's rules, never measured above, gives 70% on seeds 1-30 and 83% on 61-90,
  above the range ([test](../plan/polity/coalition-rules-tests.md)). The settings stay off.

## Consequences

- Turning any of them on in a profile is a separate decision, with that profile's version bumped.
- `president_step` needs `incumbent_keeps_record` and is refused with `agents.president`; it and outsiders standing
  again are refused with the model crowd; `newcomer_uncertainty` is refused where a model casts the votes.
- With no former president in the field, as in a first election, every candidate carries the uncertainty, so voters
  can only rank blank above more of them.
