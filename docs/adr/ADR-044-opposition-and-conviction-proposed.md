# ADR-044 (proposed): an opposition leader, and a president who governs by conviction

**Status**: Proposed. Nothing is built. The direction is the owner's (2026-12-14): a president should apply their own ideas rather than always align with the
median, face an opponent, and need a strategy to keep the lead. How to get there is for the owner to decide.
**Date**: 2026-12-14

## What the runs show

Four 8-year runs of the 27B (seeds 42, 1, 2, 3), 265 restated positions, each compared with the president's own conviction and with the public median:

| the move goes | count |
|---|---:|
| toward both | 81 |
| toward the median, away from the conviction | 127 |
| toward the conviction, away from the median | 48 |
| toward neither | 9 |

**When the two disagree, the median wins 127 times out of 175 (73%).** The seed 42 run at `medium` effort is closer to even: 22 of 39. The 8B does the same (EXP-029).

Three reasons, read in the code:

- **The prompt shows the median and not the conviction.** The table of issues (`president_user_prompt`) has a "public median" column. The president's convictions are only in the
  system prompt, far from the numbers they are asked to move.
- **The median pays and drifting is free.** Approval counts the citizens who stand close enough to the president, so the middle maximises it. The gap from the pledge is public and
  weighs nothing on legitimacy: `legitimacy.passive_erosion_weight` exists and is 0.
- **There is nobody to beat.** Rivals exist only during an election. Between two elections no one answers the president, polls against them or gains from a mistake.

## Proposal

### 1. Convictions in view, the median out of the way

- The table gains "your conviction". "Public median" is replaced by "citizens nearer to you than to your opponent", issue by issue: who wins where, instead of a point to move to.
- The goal says what the president came for: "You ran for office to put your convictions into law, and you need to stay ahead of your opponent to do it." It replaces D8's sentence and
  ADR-028's three. Ambition stays in the persona. It is a motive and names no act, as the prompt contract asks (C1, C4).
- Drift gets a price: `legitimacy.passive_erosion_weight` above 0, its value set on the rule-only twin.

### 2. An opposition leader

- **Who.** The runner-up of the last presidential election, if from another party than the president's; else the leader of the largest other party. They hold the role until the next
  election, where they are their party's nominee if they may stand.
- **What they do.** One turn a tick, played by the model like the president's: restate up to 3 positions, speak, put one issue forward. No bill, no amendment.
- **What both see.** The other's stated positions and last speech, and the lead.

### 3. A lead, and a way to fight for it

- **The lead** is the share of citizens who would rank the president above the opposition leader, minus the reverse. The kernel computes it every tick from the existing ballots.
- **The agenda.** Each of the two may put one issue forward a tick. The citizens who hear it weigh it more when they compare leaders (`raise_salience`, as in ADR-023).
  That is the strategy: keep your ideas, and make the contest about the issues where more citizens stand with you than with your opponent.
- With [ADR-043](ADR-043-leaders-persuade-proposed.md), both could also win people over. Without it, a leader can change what counts, not what people think.

## Risks

- **Presidents who lose more.** Conviction costs approval. That is the point, and the turnover may leave the plausible range.
- **One-issue citizens.** Campaigns without a cap did that (OBS-036: the median citizen's biggest issue went from 0.17 of their attention to 0.56). Two leaders with 12
  listeners each is 7.7 hearings per citizen in 8 years. If all were on one issue, it would end at 0.73 with the campaign's step of 0.15 and 0.36 with 0.05
  (`1 - 0.95 x (1 - step)^7.7`, OBS-036's formula). I would start at 0.05 with the cap at 12.
- **A conviction written by the prompt.** If every turn goes to the conviction, we replaced one reflex by another. Hence the ceiling in test 1.
- **Cost.** About 33 more leader calls in an 8-year run, at most 40 minutes if they ran one by one; the two turns can run in parallel.

## Tests, to register before any run

**Test 1, on the GPU, about an hour, no engine change.** The 48 logged president prompts already used for the effort replay, at `medium`: as they are; with the new goal; with the
conviction column in place of the median; with both. The opponent's column waits for part 2.
*Passes if* the moves go to the conviction in more than half of the conflicts and fewer than 90%, and at most 2% of the answers are invalid.

**Test 2, on the CPU, after building parts 2 and 3 switched off by default.** Scripted leaders, 30 seeds.
*Passes if* a leader who picks their best issue keeps a larger lead than one who picks at random (sign-flip test, p < 0.05): strategy has to pay. *Guards:* at year 8 the median citizen's
biggest issue holds at most 0.30 of their attention, and two thirds of the seeds stay inside the plausibility band.

**Test 3, on the GPU.** Seed 42 for 8 years, then seeds 1, 2 and 3 if it holds up. Read: does the lead change hands, do presidents lose elections they led, do runs differ more.

The thresholds are proposals, not measured facts.

## Order

1. Test 1: cheap, and it answers whether the model will hold a conviction at all. 2. The opposition leader and the agenda. 3. ADR-043: persuasion by leaders who follow the median would
only pull everyone together. ADR-042 is independent and can go at any time.

## Decision asked

1. Should the new goal replace ADR-028's for every president, or should the most ambitious still put office first? 2. Run test 1?
