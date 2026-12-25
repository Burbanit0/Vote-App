# ADR-042: a coalition agreement that binds

**Status**: Accepted, option D (the owner's call for realism, 2026-12-17): built behind `parties.agreement_issues`, on at 2 in the
scenario profile (version 7). On the CPU test it adds laws, not variety; see the decision below.
**Date**: 2026-12-14
**Context**: the 27B runs of December 2026 (OBS-055, OBS-056, OBS-063; the last is in PR #1174). Party leaders negotiate a
coalition (ADR-019) and then nothing they agreed to has any effect.

## What the runs show

- Each party votes for a bill if and only if it brings policy strictly closer to its platform (`assembly_vote`, ADR-009). The rule
  never reads the coalition.
- Four 8-year model runs (seeds 42, 1, 2, 3): the partners voted the same way on 15 of 51 bills, and 23 of the 51 passed. Of the 28 defeated,
  25 had at least one partner in favour.
- The leaders ask for "concrete guarantees" on issues before they join. No event records an answer.
- A coalition holds a majority by construction (`form_coalition`, `assemble_coalition`), in all 51 votes. So any rule that makes every partner vote
  yes passes every bill.

## Options

**A. Leave it.** Coalitions stay a label. Cost: none. The negotiation stays without consequence.

**B. Full discipline.** Partners vote for every bill of the president or the government. All 51 bills pass: the assembly stops mattering. Rejected.

**C. An agreement on a few issues (recommended).** Each partner gets a few issues of its own. The others stop opposing it there, and judge the
rest of each bill as they do today.

**D. C, plus rupture.** A partner leaves when the agreement is ignored, and the government falls. This is the more interesting politics, and it needs a
rule for what follows a fall (a new negotiation, a snap election). Better as a second step, once C is measured.

## Option C in detail

One setting, `parties.agreement_issues` (0 by default: today's rule, byte for byte).

1. **What is agreed.** When a coalition forms, its partners take turns, largest party first, each taking the free issue on which its platform is
   farthest from current policy, until each owns `agreement_issues` of them. The kernel does it, in the rule-only twin and in the model runs alike.
2. **How it binds.** On a bill, a partner ignores every issue another partner owns, if the bill moves that issue toward the owning partner's platform. It then applies
   the current rule to the remaining issues, and votes yes when none remain. A bill cannot carry an unwanted change through on the back of an agreed one.
3. **How long.** Until the next legislative election, or until the partner that owns the issue is dissolved.
4. **What is journaled.** `coalition_formed` gains the agreement (issue, owning partner), and `bill_voted` the parties that conceded. The agreement is checkpointed.
5. **What the model is told.** Leaders see what each partner would own before they answer yes or no; the president sees the agreement
   in force. Without that, neither can act on it. This changes two prompts, so it is measured first (ADR-030).

Nobody can break the agreement in C. That is the simplification; D is where breaking it would have a price.

## Size, estimated on bills already voted

The logged bills and policy path were replayed with the new rule, with no engine run. The same code reproduces the logged vote on all 181 bills below when
the rule is off. In a real run the bills would change too, so this is a first-order reading.

| issues per partner | model runs: passed, of 51 | rule-only twin, seeds 1-10: passed, of 130 |
|---:|---:|---:|
| 0 (today) | 23 (45%) | 40 (31%) |
| 1 | 25 (49%) | 40 (31%) |
| **2** | **30 (59%)** | **56 (43%)** |
| 3 | 35 (69%) | 66 (51%) |

I would start at 2: the effect is visible, and 4 bills in 10 still fail in the model runs (nearly 6 in 10 on the rule-only twin, the arm the CPU test runs).

## Risks

- **Policy moves away from citizens.** A small partner can own an issue on which it stands alone. Watched by guard 3 below.
- **More laws, same story.** The pass rate rises almost by construction. Whether runs then differ more is the real question, so it is the test's outcome.
- **Approval moves with policy** (`vote.policy_retrospection` is 2.0 in this profile), so presidents may gain or lose for laws a partner wanted.

## Test, to register before any run

**On the CPU first.** The rule-only twin of the scenario profile already forms coalitions and votes bills, and takes 2 to 3 seconds a seed. 30 seeds, setting 0
against 2, paired by seed.

1. **Outcome:** the mean distance between seeds' policies at year 8 is larger than at 0 (permutation test within seed pairs, p < 0.05).
2. **Not a rubber stamp:** at most 80% of bills pass.
3. **Guard:** the citizens' mean distance to policy (`policy_status`, `mean_citizen_distance`) at year 8 is at most 10% above the control's.
4. **Guard:** at least two thirds of the seeds stay inside the plausibility band, as in the divergence test.

Adopt in the scenario profile if all four hold. If only 1 fails, the mechanism works and does not add variety: it stays off and the owner decides whether realism
alone is worth it. The 80% and 10% are proposals, not measured facts.

**On the GPU only if the CPU test passes.** Four seeds on the 27B at `medium` effort with and without the agreement: eight runs of about two hours, one of which
(seed 42 without) exists.

## Decision asked (2026-12-14, answered below)

1. Build option C behind `parties.agreement_issues`, default 0, and run the CPU test? 2. Are the 80% and 10% limits acceptable?

## Background

Giving each partner the issues it cares most about follows the portfolio-allocation view of cabinets (Laver and Shepsle, *Making and Breaking Governments*, 1996; cited from memory).
Coalition governments fulfil fewer election pledges than single-party ones ([Thomson et al., 2017](https://ideas.repec.org/a/wly/amposc/v61y2017i3p527-542.html); abstract read, not the paper),
so an agreement that passes nearly everything would be the less realistic result.

## Decision (2026-12-17)

The owner had both options prototyped on the CPU (`polity-runs/bench/agree`, preregistered: `PREREGISTRATION.md`, `PREREGISTRATION-D.md`;
results in `RESULT.txt`, `RESULT-D.txt`), then chose **D, on, for realism**, knowing it adds no variety.

- **C on the rule-only twin, as registered**: 1 passed (policy spread +6%, p 0.031), 2 passed (28% -> 47% of bills), 3 passed (1.003), 4 failed: 16/30
  in band, the same as without the agreement (the twin keeps ADR-039's turnout; ADR-045 is the model engine's). With ADR-045's 0.05 on the twin too,
  C misses 1 (p 0.19).
- **D, the owner's choices**: a partner leaves when an *enacted* law moves an issue it owns away from its platform; the others form again at once
  by `form_coalition`'s rule without it (excluded until the next legislative election); the twin runs with ADR-045 at 0.05. On 30 seeds, D against no
  agreement: 1 failed (spread +8%, p 0.0625), 2 passed (22% -> 42%), 3 passed (1.005), 4 passed (24/30, control 25/30). By this ADR's rule, only 1
  failing means it works and adds no variety.
- **Why so little**: ruptures are rare (0.2 a run on the twin, 0.7 on the scripted-conviction stand-in), 24 of 27 come from a president's bill, every
  re-form but one finds a majority, and the same party leads in 21 of 27. Most of the extra bills the agreement carries are the government's under
  cohabitation, and the president then blocks them (twin: 58 more blocks for 71 more passes).

**As built** (`legislation.draw_agreement`, `assembly_vote`, `broken_by`; `run_polity_simulation._rupture`):

- Step 2 of option C, read literally, could turn a partner's yes into a no (setting aside an issue it liked). The agreement only ever concedes: a
  partner votes yes when today's rule or the agreement's says so. The literal reading would have changed 17 votes on the D test.
- A partner that voted for the law does not leave over it: only a law its allies carried against it breaks the agreement (the owner's
  trigger, "its allies voted it through against it"). The prototype did not check the vote; on the D test this removes 1 of 28 departures
  (0 of 6 on the twin, 1 of 22 on the conviction stand-in).
- A re-form takes no talks, on either engine: the rule path, the leavers and dissolved parties left out, their seats still counted.
- The next legislative election judges the coalition in office at its end (`_governing_record`, unchanged): a partner that left mid-term
  is judged as opposition, and the parties that joined late carry the term's record. `coalition_lifespan` counts a re-formed coalition
  as a new one, so scenario lifespans from version 7 are shorter than before by construction.
- Journal: `coalition_formed` carries `agreement` (issue -> owner); `bill_voted` carries `conceded` while an agreement is in force; a new
  `coalition_ruptured` (bill, leavers, issues; institutional, on the explorer's timeline) is followed the same tick by the `coalition_formed` or `coalition_failed` of the new coalition. The
  agreement and the leavers are checkpointed.
- Prompts: the party leaders and the president are told the rule; each leader in the talks sees the agreement of the coalition the talks
  would form now with them in (the kernel's assembly rule on last round's answers); the president sees the agreement in force. With the setting at 0 every prompt is unchanged.
- The built engine reproduces the prototype exactly on the 30 test seeds (votes, policy, elections, ruptures).

## Measured on the 27B (2026-12-18)

`polity-runs/bench/agree27b`, preregistered (`PREREGISTRATION.md`, three amendments made before any `on` call): settings as the fixed4 bench (scenario
profile, forum off, 8 years, 100 citizens, 15 seats, seeds 42, 1, 2, 3, Qwen3.8-27B IQ3_S on llama.cpp, `medium` effort). `off` is the commit before
#1198, `on` the commit after #1201. Readings in `READINGS.txt`. Four seeds give sizes, not tests.

- **The prompts (ADR-030)**: a quiz on 24 real prompts of each kind, every question at 90% or more, gated the `on` arm. It took four rounds. Two faults
  were the quiz's (choices listed only in the schema; a question whose premise did not hold for a non-member). Two were the talks prompt's, fixed by
  #1199 (the seat line counted every party that answered join as the coalition) and #1201 (the agreement line did not say it assumes the party joins).
  The fourth round scored 24/24 on all seven questions.
- **Stop rules**: none hit in either arm (no fallback, 0 invalid president answers, no answer cut at the token limit).
- **Guard A fails**: conflicts won by conviction 91% pooled (103 of 113, ahead in 4 of 4 seeds), above the 90% ceiling. The `off` arm, without the agreement,
  read 92% (169 of 184), so in this bench the ceiling does not separate the arms. The same model, settings and seeds read 84% (118 of 141) in the fixed4
  bench, on an earlier tree; whether the rise to 92% comes from the commits in between or from run-to-run variation is not measured. Two `on` seeds had
  only 8 and 11 such conflicts. **Guard F1 holds**: the only
  refusals to leave (one per arm in seed 42, one more in `on` seed 1) are term-limited presidents on the last tick.
- **What the agreement does** (`off` -> `on`, 52 bills voted in each): 31 -> 41 passed, 17 -> 22 enacted; 25 concessions (the conviction script on the
  same commit: 5); 2 ruptures, one by a president's bill and one by a government's, both re-formed with a majority (the script: 2, both by a
  president's bill); 6 bills drafted against an owned issue, 5 by the president, 2 enacted. In the talks, 31 of 82 statements name an issue the
  leader would own. Too few ruptures to say whether the model's presidents break agreements less than a script that ignores them.
- **The society** (paired by seed): small differences with mixed signs across seeds (legitimacy +0.019, pressure -0.010; sizes only, no noise
  measure between two runs of one seed); alternations and re-elections equal; every run of both arms is inside the plausibility band.
- **Cost**: 3.7 h and 1.10M completion tokens against 3.2 h and 0.93M (+17% tokens).

**Decision (2026-12-18)**: the owner keeps D on in scenario profile v7, with guard A's failure recorded as is.
