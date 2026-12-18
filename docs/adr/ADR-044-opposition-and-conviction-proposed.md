# ADR-044 (proposed): an opposition leader, and a president who governs by conviction

**Status**: Part 1 accepted: the conviction goal, merged as #1176 (2026-12-15) and read on the 27B (below, "Decision"). Parts 2 and 3 stay proposed, not built (the owner, 2026-12-18). The direction is the owner's (2026-12-14): a president should apply their own ideas rather than always align with the
median, face an opponent, and need a strategy to keep the lead. Decided the same day: **the conviction goal is for every president**, replacing ADR-028's three. Test 1 was
run that day too: the goal alone is enough (below). Parts 2 and 3, and four other ways to oppose a president, were then prototyped with scripted
leaders: none added a counterweight while runs stayed plausible, so they are not recommended (below).
**Date**: 2026-12-14

## What the runs show

Four 8-year runs of the 27B (seeds 42, 1, 2, 3), 265 restated positions, each compared with the president's own conviction and with the public median:

| the move goes | count |
|---|---:|
| toward both | 81 |
| toward the median, away from the conviction | 127 |
| toward the conviction, away from the median | 48 |
| toward neither | 9 |

**When the two disagree, the median wins 127 times out of 175 (73%).** (The reader written later for the four-seed plan counts 45 conviction wins of 176 conflicts on the same runs, 26%; the small difference was not traced.) The seed 42 run at `medium` effort is closer to even: 22 of 39. The 8B does the same (EXP-029).

Four reasons, read in the code and the prompts:

- **Most presidents are told to put office first.** In 41 of the 48 logged turns used below, the goal was ADR-028's for high ambition: "Keeping office matters more to you than your
  convictions or the country's interest, and you watch where opinion is heading". Six had the low-ambition goal and one had D8's. People who win the presidency are nearly always ambitious,
  so the exception became the rule.
- **The prompt shows the median and not the conviction.** The table of issues (`president_user_prompt`) has a "public median" column. The president's convictions are only in the
  system prompt, far from the numbers they are asked to move.
- **The median pays and drifting is free.** Approval counts the citizens who stand close enough to the president, so the middle maximises it. The gap from the pledge is public and
  weighs nothing on legitimacy: `legitimacy.passive_erosion_weight` exists and is 0.
- **There is nobody to beat.** Rivals exist only during an election. Between two elections no one answers the president, polls against them or gains from a mistake.

## Proposal

### 1. Convictions in view, the median out of the way

- **The new goal goes first and alone.** Test 1 says it is enough, and that changing the table as well overshoots. The table below waits for part 2 and needs its own measurement.
- *Deferred, not in the decision:* the table gains "your conviction", and "public median" is replaced by "citizens nearer to you than to your opponent". Test 1 found that
  the column with the goal overshoots (96%), and the second needs part 2's opponent, which is not recommended.
- The goal says what the president came for: "You ran for office to put your convictions into law, and you need to stay ahead of your rivals to do it." ("your opponent" was
  written for part 2; #1176 ships "your rivals", as tested). It replaces D8's sentence and
  ADR-028's three. Every president gets it (decided). Ambition stays in the persona. It is a motive and names no act, as the prompt contract asks (C1, C4).
- *Deferred, not in the decision:* drift gets a price, `legitimacy.passive_erosion_weight` above 0, its value set on the rule-only twin. Not measured, and not needed for the goal.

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
- **Convictions move.** They are the president's current opinions, which drift and follow friends like everyone's: 0.02 to 0.04 per issue in a quarter. They cross to the other side of
  the median in 4% of quarters (97 of 2,261; 11% in seed 42). Steady enough to govern by, so no fixed conviction is proposed.
- **Cost.** About 33 more leader calls in an 8-year run, at most 40 minutes if they ran one by one; the two turns can run in parallel.

## Tests, to register before any run

**Test 1, on the GPU, about an hour, no engine change.** The 48 logged president prompts already used for the effort replay, at `medium`: as they are; with the new goal; with the
conviction column in place of the median; with both. The opponent's column waits for part 2, and the goal says "your rivals", since these prompts have no opponent.
*Passes if* the moves go to the conviction in more than half of the conflicts and fewer than 90%, and at most 2% of the answers are invalid.

**Result (2026-12-14, 192 calls, 67 minutes, no invalid answer):**

| prompt | conflicts | conviction wins | inside 50-90%? | against "as they are", per turn (sign-flip, Holm) |
|---|---:|---:|---|---|
| as they are | 61 | 19 (31%) | no | |
| new goal | 70 | 53 (76%) | **yes** | +1.23, p = 0.0001 |
| conviction column | 62 | 50 (81%) | **yes** | +1.27, p = 0.0001 |
| both | 78 | 75 (96%) | no, too high | +1.98, p = 0.0001 |

- The goal and the column each pass, and do not differ from each other (p = 0.94). The rule written beforehand prefers the smallest change, and does not choose between these two. I take the goal: it is
  already decided, and it leaves the public median in view, so a president still sees what a conviction costs.
- The direction is the same in all four seeds (goal: seed 1 16-7, seed 2 10-8, seed 3 20-0, seed 42 7-2). Seed 2 is the closest to even.
- Bills: every issue in the goal arm's bills went toward the conviction (26 of 26, against 17 of 25). Not a pre-registered verdict.
- *Limits.* The 48 turns come from **seven presidents**, and four of them supply 41, so the p-values make the result look surer than it is. President by president, the goal raised the
  conviction's share in all four of those (by 0.83 to 2.00 per turn), by 1.00 in a fifth with a single turn, and changed nothing in the last two, who had no median-following to lose. Each was
  asked once per prompt, at moments the old presidents had led to. Nothing here says whether such a president keeps
  office, or how far they drift from the public over eight years: only a run can.
- *A scoring bug, fixed.* The first scoring counted 10 cases per prompt as invalid because the script could not read the "-" the table shows when there is no assembly or pledge. The rules did not change.

**Test 2, on the CPU, after building parts 2 and 3 switched off by default.** Scripted leaders, 30 seeds.
*Passes if* a leader who picks their best issue keeps a larger lead than one who picks at random (sign-flip test, p < 0.05): strategy has to pay. *Guards:* at year 8 the median citizen's
biggest issue holds at most 0.30 of their attention, and two thirds of the seeds stay inside the plausibility band.

**Result of a prototype (2026-12-14, before building anything):** parts 2 and 3 as one extra step outside the engine, every leader on the conviction script, 30 seeds, five arms
(no opponent; president and opponent each picking their issue at random or by "most citizens nearer to me"), 150 runs, no fallback. Written before the runs:
`polity-runs/bench/opponent/PREREGISTRATION.md`.

- **Strategy does not pay at the proposed dose** (step 0.05, 12 listeners): the best issue raises the president's mean lead by 0.023 (p = 0.23); the opponent's best issue lowers it by 0.002 (p = 0.81). Fails.
- Guards hold: the median citizen's heaviest issue ends at 0.17 (worst run 0.20, when both pick their best issue), 23 of 30 runs inside the band.
- **Nothing varies more.** 17 stasis and 13 alternation with the opponent, 18 and 12 without; 3 runs of 30 change label; mean pairwise distance -0.03 (p = 0.53).
- Not registered, to size the lever: at three times the step the best issue pays (+0.043, p = 0.0004) and still re-elects nobody more (16 and 16 of 30); with 50 listeners
  as well, the heaviest issue reaches 0.30 and only 17 runs stay in the band.
- **Why: one opponent is not the contest.** Elections here have 4 to 7 candidates. At 60 elections with an opponent (both leaders picking their best issue), the president was barred by the term limit 20 times, and
  the opponent won 11. A third candidate won 32, and in 17 of those the president had led the opponent the tick before.

What it changes: parts 2 and 3 as written would not give a president a contest worth fighting. A rival who matters must be read off the field (whoever would beat the
president today), and the lever must act on votes, not only on salience. And an 8-year run has one coin to flip: in 143 distinct 8-year runs on disk, `stasis` is exactly one
re-election and `alternation` none, so the divergence test's two label criteria measure that coin unless parties are shaken too.

**An opposition pact, also prototyped (2026-12-14, the owner's follow-up: "a coalition of opponents to the current president, to counterbalance the lead").** Before each
election with a sitting president, the opposition parties outside the poll's top two stand down for the strongest opposition candidate if their platform is nearer to them than to
the government's (`pact`), or all of them (`all`, the ceiling). 30 seeds, conviction scripts, rules written first (`polity-runs/bench/pact/PREREGISTRATION.md`).

| presidential vote | government's party kept office, of 60 elections: no pact / pact / all | divergence test |
|---|---|---|
| two rounds (the scenario's) | 25 / 23 / 27 | fails in every arm |
| one round (not registered) | 19 / 15 / 22 | passes without a pact (15-15, by a hair), fails with one |

- **It does not counterbalance** (pact minus none: -0.07 per run, p = 0.63; one round: -0.13, p = 0.12), and uniting everyone helps the government in both systems.
- Why: **citizens vote by distance and owe nothing to a party** (`vote.partisanship` is 0 in the scenario). A party that stands down does not hand its voters to the common
  candidate; some go to the government. And with two rounds the run-off already merges the opposition.
- **The counterweight already exists**: without any pact, the president's party loses 35 of the 60 elections (58%), through the record vote, the term limit and the run-off.

What it changes: an opposition coalition can only weigh where parties are blocs, that is in the assembly. Between elections, a majority of opposition seats could reject the
president's bills together and call a confidence vote (the one ADR-025 gives citizens' petitions). That is ADR-042's agreement seen from the other side, and the next thing to
prototype if the owner wants one.

**The assembly bloc, prototyped (2026-12-14, the owner chose it).** On the president's bills the opposition parties vote as one, as most of their seats would; with a seat
majority, a rejected bill and approval under one half, the bloc may call the citizens' confidence vote once a term. 30 seeds, conviction scripts, rules written first
(`polity-runs/bench/bloc/PREREGISTRATION.md`).

- **The bloc never held a majority**: 0 of 285 votes on a president's bill. So no censure was ever called, and the test says nothing about censure.
- Why: after each legislative election the parties form a coalition that holds a majority by construction, and the president's party sat in it for 216 of the 239 bills
  read after the first assembly. The other 23 came under cohabitation, where the opposition already governs and sets the agenda. **An opposition in this assembly is a minority
  by construction, or it is the government.**
- Voting as one changed 52 of 285 outcomes, both ways: 32 bills the president would have passed failed, and 20 that would have failed passed, because a bloc that mostly
  favours a bill carries its dissenters. The government's party kept office in 21 of 60 elections, against 25 without a bloc (p = 0.12, Holm 0.25). Fails. Nothing else moved.

What it changes: this world already balances the president, through the run-off, the record vote, the term limit and cohabitation (their party loses 58% of elections).
None of the three opposition mechanisms tried adds to that, because voters owe nothing to parties and the assembly's majority is the president's or the government's by construction.
The lever left is party loyalty among voters (`vote.partisanship`, 0 in the scenario), which changes every election and is a choice about the whole world, not a mechanism.

**Party loyalty, tested (2026-12-14, the owner chose it).** Loyalty L at 0.02, 0.05 and 0.10, each with and without the pact, 30 seeds, rules written first
(`polity-runs/bench/loyalty/PREREGISTRATION.md`).

| L | own party first | government kept office, of 60: no pact / pact | runs in band, no pact |
|---|---:|---|---:|
| 0 | - | 25 / 23 | 25 |
| 0.02 | 68% | 24 / 22 | 23 |
| 0.05 | 75% | 25 / 24 | 18 |
| 0.10 | 86% | 27 / 26 | 12 |

- **The pact still does not counterbalance**, at any level (Holm-adjusted p = 1.0 for each). Loyalty here is to one's own party: when that party stands down, the loyalty goes with it,
  and its voters choose among the others by distance, as before.
- **Loyalty costs plausibility**: turnout rises above the band (0.83 to 0.87), and from 0.05 fewer than two thirds of the runs stay inside it. It also tilts runs slightly
  toward stasis (18 to 20 of 30), the wrong way for variety.

For a pact to deliver votes, voters would have to follow their party's endorsement, a second new mechanism on top of loyalty, at a cost in turnout already measured here.

**Endorsements, tested (2026-12-14, the owner chose it).** When a party stands down, its members give the common candidate the loyalty they give their own party, for that
election. Same pact rule, 30 seeds, rules written first (`polity-runs/bench/endorse/PREREGISTRATION.md`).

| L | members of standing-down parties putting the common candidate first: with / without the endorsement | government kept office, of 60: no pact / endorse | runs in band, endorse |
|---|---|---|---:|
| 0.02 | 676 / 630 of 928 | 24 / 22 | 23 |
| 0.05 | 695 / 588 of 898 | 25 / 23 | 19 |
| 0.10 | 867 / 673 of 999 | 27 / 21 (p = 0.07, Holm 0.21) | 13 |

- **The transfer works** (at 0.10, 87% of those members back the common candidate, against 67%), **and still does not counterbalance** at any level by the registered test.
- The one level where it comes close, 0.10, has fewer than half its runs inside the band: turnout is too high. Plausibility and a counterweight do not meet.

**Conclusion of the five tests.** In this world a president is already balanced (their party loses 58% of elections), and no opposition mechanism tried (one opponent, an
election pact, an assembly bloc, party loyalty, endorsements) adds a counterweight a test can see while runs stay plausible. Parts 2 and 3 are not recommended. Part 1 (the
conviction goal) stands on its own and is what the 27B four-seed run will test.

**Test 3, on the GPU.** Seed 42 for 8 years, then seeds 1, 2 and 3 if it holds up. Read: does the lead change hands, do presidents lose elections they led, do runs differ more. *Superseded:* with parts 2 and 3 not built there is no lead.
Part 1 is read on the 27B's seeds 42, 1, 2 and 3 instead, by the plan registered in `polity-runs/bench/tenseeds/PREREGISTRATION.md`: the share of conflicts the conviction wins over
whole runs (pass 50-90%), and what it costs in legitimacy and pressure against scripted presidents on the same seeds.

The thresholds are proposals, not measured facts.

## Order

1. The new goal, alone (test 1 passed; draft PR #1176). 2. Parts 2 and 3 are not recommended: five prototypes failed (above). 3. ADR-043 is not recommended before
part 1 has been read on full runs: persuasion by leaders who follow the median would only pull everyone together. ADR-042 is independent and can go at any time.

## Decision asked (2026-12-14, answered below)

1. Ship the goal alone (#1176), and read it on the 27B's four 8-year seeds (decided 2026-12-14; `polity-runs/bench/tenseeds/PREREGISTRATION.md`)?
2. Drop parts 2 and 3 as written, and leave the opposition out until a world change (party loyalty with endorsements) is wanted for its own sake?

## Decision (2026-12-18)

1. **Part 1, the goal alone: shipped and read.** #1176 merged on 2026-12-15. Two blocks of the 27B's seeds 42, 1, 2 and 3 (8 years, `medium` effort,
   scenario profile), each preregistered, read the conviction winning **84%** of conflicts, ahead on all four seeds, inside the 50-90% band: 152 of 180 with
   the forum on (`polity-runs/bench/tenseeds`), 118 of 141 with the forum off and #1190's prompt fixes (`polity-runs/bench/fixed4`, [OBS-070](../plan/polity/observations.md#obs-070)).
   With the fixes, no president who could run again refused to leave office (4 refusals in the first block). Against scripted presidents on the same seeds,
   legitimacy is lower than under median-following ones (-0.117, then -0.108) and close to conviction-scripted ones (+0.022, then +0.031); with four seeds none of these differences is significant (sign-flip p >= 0.125).
   A later bench on the commit before ADR-042's agreement read 92% (169 of 184, `polity-runs/bench/agree27b`), above the band; whether the commits in between
   or run-to-run variation explain the rise is not measured.
2. **Parts 2 and 3: kept proposed, not built.** The prototypes above are their redesign brief: the rival who matters is read off the field (whoever would
   beat the president today), not fixed as one opponent, since elections here have 4 to 7 candidates; and the lever must act on votes, not only on salience.
   The five other ways to oppose a president (above) are not recommended as written.
