# ADR-048: a coalition backs its government, and the assembly can override the president's block

**Status**: Accepted — off by default (`legislation.coalition_discipline` false, `legislation.block_override_ratio` 0), on in the
scenario profile's rule runs since version 17 (the owner's call, 2026-12-27, after [a test on fresh seeds](../plan/polity/coalition-rules-tests.md):
62% of bills enacted on seeds 61-90).
**Date**: 2026-12-24
**Context**: on the rule-only scenario profile 15% of bills become law. Every coalition holds a majority, yet each partner votes
by its own platform, so its government's bills fail; under cohabitation the president's block (ADR-009) has no recourse.

## Decision (the owner's choice of what to build, 2026-12-24)

- **Discipline with exit.** A partner of the governing coalition votes for a bill unless it moves an issue that partner owns
  under the coalition agreement (ADR-042) away from its platform, by any amount; there is no threshold, and a bill that goes
  far against it on other issues is still backed. With no agreement it owns nothing, always backs, and can never leave.
  It only ever adds yes votes. The exit is ADR-042's rupture, unchanged: a partner leaves when a law **passes** against its
  own issue without its vote. A no vote that sinks the bill has no consequence (the owner's choice, 2026-12-24, after the
  measurement below).
  It binds a coalition to **its own government's** bill only (corrected 2026-12-26, see Measured). A bill the chamber
  suspended is voted on freely when it returns under another president, under a coalition without the president's party, or,
  for a government's bill, under a coalition another party leads. While the same president or leading party still governs, the
  bill is still the government's, and a partner that joined since is bound like the others.
  A vote turned by discipline alone is not marked in the journal: it shows in `yes_parties`; `conceded` keeps ADR-042's meaning.
- **Override.** A bill carried by more than `block_override_ratio` of the seats cannot be blocked under cohabitation. It
  uses the same vote; there is no second reading. The measured value is 2/3, the United States' override share.

## Measured

Rule-only scenario profile, seeds 1-30, 30 years, 100 citizens, 14 seats. Seeds 31-60 were not looked at. The readings are
those of `scripts/polity_realism.py` and `docs/plan/polity/realism-targets.md` (#1257, not yet merged), run once per column
with the two settings set on the scenario profile.

**Diversity across runs** (entropy of the 30 archetype labels, the divergence test's measure): 0.72 bits with both off, 0.88
with discipline, 0.72 with the override, 0.98 with both. All are under the test's 1.0 bit, and one label, stasis, holds
two thirds of the runs or more. The owner asked for realism targets and for these two rules (2026-12-24); the off column is
the reading they are judged against, not a control arm kept for later runs.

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

**Correction (2026-12-26).** The table was measured while a suspended bill returning after an election still bound the new
coalition to the old government's bill. Same seeds with that fixed: bills enacted 53% with discipline (720 of 1354; 55%
above) and 59% with both (791 of 1333; 60% above), ruptures 62 and 59 (68 and 67 above). 33 of the 60 runs change. The other
rows were not measured again.

**The stricter exit, not built.** A partner also leaving when a bill against its own issue is put and fails, simulated
from outside the engine (so approximate), with both settings on: 61% of bills enacted (60% as built), 139 ruptures (67),
23 times no majority could be formed (4); the other readings barely move. The drafter does not look at the agreement and
tables a defeated bill again, which that rule would punish.

## Consequences

- Turning either on in a profile is a separate decision, with that profile's version bumped.
- The president agent is not told either rule, so the config refuses them with `agents.president` until its briefing does.
- An override is journaled since 2026-12-27: `bill_enacted` carries `overridden: 1` when the president would have blocked the
  bill. The explorer's record view and the public page say so. Runs from before do not carry it.
- A defeated bill is still tabled again unchanged, which this does not touch.
