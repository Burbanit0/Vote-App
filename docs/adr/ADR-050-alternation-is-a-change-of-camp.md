# ADR-050: a run alternates when the presidency changes camp, not person

**Status**: Accepted (the owner's choice between four rules, 2026-12-24)
**Date**: 2026-12-24
**Context**: the `alternation` archetype asked for two changes of president among the terms that start in a block
(ADR-035). The change at a block's first election was not seen, so a block with two presidential elections could show
one change at most and could never read `alternation`: in a 30-year run that is the middle block, in a 32-year run all
four blocks but by chance. It also counted persons, so one party handing over to its own next candidate counted like a
change of government. Found while measuring re-election ([ADR-049](ADR-049-re-election-of-a-sitting-president.md),
[OBS-074](../plan/polity/observations.md#obs-074)).

## Decision

- **Camp.** A president's camp is the party that nominated them, or the person alone when no party did. A change needs
  another president and another camp: one who stays, under whatever banner, is none. A party founded on a dissolved
  one's id is another camp. Alternation usually means power passing to another party or group, as in Huntington's
  two-turnover test. The owner chose the nominating party over party membership, which would count an outsider
  who belongs to a party for that party (2026-12-24; 25 / 5 rather than 26 / 4 on 30-year runs).
- **Every election of the block counts**, its first one included, against whoever held office before it.
- **A share, not a count.** A block reads `alternation` when the camp changed at half or more of its elections. Blocks
  hold two or three, and a fixed count is easier to meet in some than in others.

`ARCHETYPE_VERSION` is 4. `alternations` (changes of person) stays in the digest.

## Measured

Rule-only scenario profile, 30 runs a cell, seeds 1-30, 100 citizens, 14 seats. Runs labelled alternation / stasis, then
the entropy of the 30 labels in bits. These figures were seen before the rule was chosen: judge it on the reasons above.

| rule for a block | 30 years | 32 years |
|---|---:|---:|
| before: two changes of person, block's own terms | 6 / 24, 0.72 | 2 / 28, 0.35 |
| two changes of person, every election | 24 / 6, 0.72 | 14 / 16, 1.00 |
| two changes of camp, every election | 22 / 8, 0.84 | 9 / 21, 0.88 |
| one change of camp | 28 / 2, 0.35 | 27 / 3, 0.47 |
| **half or more of the elections (chosen)** | 26 / 4, 0.57 | 26 / 4, 0.57 |

## Consequences

- **The rule-only twin now reads as mostly alternating, where it read as mostly stasis.** It still fails the divergence
  test (1.0 bit), by more on 30-year runs.
- **Labels made before are not comparable**: every run, 8-year ones included (25 of 30 alternation there). That covers
  the tables of ADR-033, ADR-034, ADR-035, ADR-048 and ADR-049 (which carries the new readings) and the catalogue sweeps. The catalogue does not resume an older
  sweep and its report skips the relabelling table; the seed sweep leaves an older run's label out of its diversity
  table.
- The catalogue's table of other realignment thresholds relabels from a run's totals, so on runs of 16 years or more it
  can differ from the block labels, as it could before.
- No other rule changes, so collapse, realignment, churn and the rest come first as before.
