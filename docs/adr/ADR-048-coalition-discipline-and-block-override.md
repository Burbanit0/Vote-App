# ADR-048: a coalition backs its government, and the assembly can override the president's block

**Status**: Proposed — built, off by default (`legislation.coalition_discipline` false, `legislation.block_override_ratio` 0).
No profile turns either on.
**Date**: 2026-12-24
**Context**: on the rule-only scenario profile 15% of bills become law. Every coalition holds a majority, yet each partner votes
by its own platform, so its government's bills fail; under cohabitation the president's block (ADR-009) has no recourse.

## Decision (the owner's choice of what to build, 2026-12-24)

- **Discipline with exit.** A partner of the governing coalition votes for a bill unless it moves an issue that partner owns
  under the coalition agreement (ADR-042) away from its platform. With no agreement it owns nothing, and backs the bill.
  It only ever adds yes votes. The exit is ADR-042's rupture, unchanged: a law carried against a partner on its own issue
  makes it leave.
- **Override.** A bill carried by more than `block_override_ratio` of the seats cannot be blocked under cohabitation. It
  uses the same vote; there is no second reading. The measured value is 2/3, the United States' override share.

## Measured

Rule-only scenario profile, seeds 1-30, 30 years, 100 citizens, 14 seats. Seeds 31-60 were not looked at.

| | off | discipline | override 2/3 | both |
|---|---:|---:|---:|---:|
| executive bills enacted | 15% | 55% | 19% | 60% |
| president re-elected when running | 42% | 47% | 40% | 49% |
| eligible presidents who run | 67% | 70% | 68% | 74% |
| legislative turnout change | -0.075 | -0.078 | -0.075 | -0.070 |
| runs inside the plausibility band | 10/30 | 10/30 | 9/30 | 10/30 |
| coalition ruptures | 13 | 68 | 19 | 67 |
| runs labelled alternation / stasis / churn | 6 / 24 / 0 | 9 / 21 / 0 | 6 / 24 / 0 | 7 / 22 / 1 |

- With both on, 391 bills are still blocked and 140 voted down.
- The override alone changes little: a government rarely holds two thirds of the seats. A lower share would pass more
  bills; it was not tried, since choosing the share by the result is what the targets' rules forbid.

## Consequences

- Turning either on in a profile is a separate decision, with that profile's version bumped.
- The president agent is not told either rule. Before a model run with them on, its briefing should say so.
- An override is not journaled as such: it shows as a bill enacted under cohabitation that would have been blocked.
- A defeated bill is still tabled again unchanged, which this does not touch.
