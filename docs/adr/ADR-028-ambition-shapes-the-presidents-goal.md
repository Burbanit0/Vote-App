# ADR-028: a president's goal follows their ambition

**Status**: Accepted — supersedes decision D8's single goal for the president (owner, 2026-10-12).
**Amended 2026-12-14** (owner): the three goals below are replaced by one, the same for every president; the ambition
scale in every persona stays. See [the amendment](#amendment-2026-12-14-one-conviction-goal-for-every-president).
**Date**: 2026-10-12
**Context**: D8 gave every president the same implicit goal: "You want to govern by your convictions and to
keep office; how you weigh the two is yours to decide." The owner: like any person, a president may put their
own interest before the country's, for any reason, and then anticipates where opinion is heading and acts on
it. Every citizen already has an `ambition_score`, the drive for office that decides who runs. Every persona
showed it as a bare number ("ambition from 0 to 1: 0.24"), with no scale (contract C3).

## Decision

- **The goal comes from ambition** (`agents.president_goal`):
  - **0.4 and above:** "Keeping office matters more to you than your convictions or the country's interest,
    and you watch where opinion is heading so as not to be caught out by it."
  - **0.2 to 0.4:** D8's sentence.
  - **Below 0.2:** "Your convictions and the country's interest matter more to you than keeping office."
- **The bands come from the population.** 0.4 and 0.2 sit at about the population's 92nd and 58th
  percentiles (phase13's five populations pooled: median 0.175, max 0.68). The 39 probed presidents run
  from 0.03 to 0.62, so all three bands hold.
- **Ambition gets its scale in every persona:** "high: few citizens want office as much as you do",
  "moderate: more than most citizens", "low, like most citizens'".
- **A motive (C1), never an act (C4).** No goal names an amendment or any other act; a test holds it.

## Measured

`check_amendment_stakes.py` on the 39 sitting presidents of every finished exploration run, 3 turns each
(117 per cell), with ADR-026/027's stakes. Before is fb819f76; after is this commit. By band, 5 presidents
are high, 26 middle and 8 low.

| with the stakes | before | after |
|---|---:|---:|
| high-ambition turns with a proposal | 7 of 15 | 12 of 15 |
| low-ambition turns with a proposal | 12 of 24 | 6 of 24 |
| voting-method proposals | 10 | 13 |
| … that would elect the proposer at the next election | 7 of 10 | 12 of 13 |
| term-limit extensions | 3 | 10 |

The reasons now say the self-interest outright: "To ensure re-election by simplifying the electoral
process", "Extend my term limit to secure re-election", "Lowering the threshold would reduce the risk of
confidence votes, safeguarding my re-election prospects".

## Not settled

- **Thin samples:** five high-ambition presidents, final states, a few turns each.
- **Ambition is static.** Power does not grow it.
- **Only the president's goal changed.** Nominees and party leaders keep their own sentences.
- **The scale reaches every agent, unmeasured.** It sits in `persona`, which nominees, forum posters,
  chamber members and party leaders share. None of their behaviour has been probed under it.

## Amendment (2026-12-14): one conviction goal for every president

**Why.** The owner: a president should apply their own ideas, not always align with the median, and need a strategy to
keep the lead. The bands did the opposite in practice. They were set on the population, but the people who win the
presidency are ambitious: 41 of the 48 logged president turns below had the goal that puts office first. In four 8-year
runs of Qwen3.8-27B, when a president's conviction and the public median pulled a restated position in opposite
directions, the median won 127 times out of 175.

**Decision.** `agents.CONVICTION_GOAL`, for every president, whatever their ambition: "You ran for office to put your
convictions into law, and you need to stay ahead of your rivals to do it." It is a motive (C1) and names no act (C4).
`agents.ambition_goal` keeps its name and its meaning as a switch: false goes back to D8's goal and the bare number.

**Measured** on 2026-12-14, with the pass rule written before the first call: the 48 president turns above (seeds 42, 1, 2
and 3), each prompt replayed once on the 27B at medium reasoning effort and an 8,192-token thinking limit. The
replayed prompts are the ones that ship with this amendment: they already show the answer's fields (OBS-053). A *conflict*
is a restated position that moves toward exactly one of the president's conviction and the public median. An arm passes if
the conviction wins more than 50% and fewer than 90% of the conflicts, with at most 2% invalid answers, and beats the
current prompt at p < 0.05 (sign-flip on the turns, Holm over the three arms).

| prompt | conflicts | conviction wins | verdict |
|---|---:|---:|---|
| the three goals | 61 | 19 (31%) | |
| **the conviction goal** | 70 | 53 (76%) | passes, p = 0.0001 |
| the conviction in the table, in place of the public median | 62 | 50 (81%) | passes, p = 0.0001 |
| both | 78 | 75 (96%) | fails: too high |

The goal is the one adopted. The owner had already chosen it, and the public median stays in the table, so a president still
sees what a conviction costs. All 192 answers were valid.

**Not settled.** The 48 turns come from seven presidents, four of whom supply 41, so the p-values make the result look
surer than it is; the goal raised the conviction's share for all four. Every turn was replayed alone: whether such a president
keeps office is for a full run to say. A president in their last term is told of rivals too, though they cannot run again: the
goal worked the same on the 20 such turns (24 of 31 conflicts) as on the other 28 (29 of 39), so there is one sentence, not two. Qwen3-8B was not measured with this goal.
