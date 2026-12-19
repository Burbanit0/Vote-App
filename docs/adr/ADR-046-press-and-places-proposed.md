# ADR-046 (proposed): a press, and places to talk

**Status**: Proposed, nothing built. The owner asked on 2026-12-18 for "a real place to chat" and for roles such as journalists or a
counter-power. This ADR says what to build first and why, and what the two earlier counter-power attempts already rule out.
**Date**: 2026-12-18
**Context**: [ADR-016](ADR-016-forum.md) (the forum), [ADR-017](ADR-017-opinion-change.md) (opinion change),
[ADR-043](ADR-043-leaders-persuade-proposed.md) (a president persuades: built, not adopted),
[ADR-044](ADR-044-opposition-and-conviction-proposed.md) (an opposition: five prototypes, none recommended).

## What the runs show

- **The forum is the largest cost and moves nobody.** A Qwen4 8-year run on seed 42 with the forum on (PR #1202, TR-005) took 2.36 h against 1.53 h without it.
  The 330 forum posts used 444,000 of its 885,000 completion tokens. On every one of them the model answered `shift_direction: none`, so no stance changed,
  and the same three presidents won as without the forum. 17 posts asked for a party move, and one party was founded.
- **The engine never reads the words.** A post reaches other speakers' prompts through the feed (the last 8 posts, from graph neighbours, the president and
  nominees, and for a chamber member the other members). It reaches the crowd only through two structured fields: the stance shift and the party move.
  The prompt itself says "Do not move for the sake of it: most turns change nothing."
- **That is not only Qwen4.** Across about 1,900 earlier runs with at least 100 forum posts (several models and profiles, not separated here), 2.3% of
  posts carried a shift, and the best runs about 10%. No run was checked to see which model wrote which.
- **Two direct ways to give talk or opposition a weight have been tried and failed.** ADR-043 built a president's persuasion; on the fixed code no step up to 0.2
  passes its test. ADR-044 prototyped one opponent, an election pact, an assembly bloc, party loyalty and endorsements: none adds a counterweight a test can see while
  runs stay plausible. The reasons that matter here: voters choose by distance and owe nothing to a party, and the president's party already loses 58% of elections
  through the record vote, the term limit and the run-off.

So the problem is not that there is too little talk, nor that there is no counter-power. It is that nobody *reads* what is said, and that nobody outside the
leaders decides what the citizens get to know.

## What this ADR is not

It is not another opposition mechanism (ADR-044 closed that), and not a president who persuades (ADR-043 closed that). It is about **who is informed of what**.

## Options

**A. Leave it.** The forum stays an expensive record. Cost: nothing, and half the tokens of a forum-on run.

**B. Places to talk first** (threads with replies, party caucuses, neighbourhood and public channels). Realistic, and ADR-016 left it out until "the logs must show
demand". The logs show the opposite: plenty of talk, no reader. More places would add text and no effect. Not first.

**C. A rule-only press (recommended first).** A deterministic press office, no model, that turns events the journal already holds into stories and delivers them to part of
the citizens.
1. **Stories.** Read off existing events, with no new facts: the pledge a president declared (`mandate_pledge_declared`) against what they then proposed and
   signed; a bill passed or failed against the share of citizens who opposed it; turnout; a recall or a refusal to leave; an economy shock the scenario scripted (ADR-034).
2. **Reach.** Each citizen reads the press with a probability set by an outlet's reach (a setting), through the social graph's degrees and their engagement
   (ADR-021). Those who read are informed; the others are not. That is the new thing: today the record counts the same for every citizen, and `legitimacy.passive_erosion_weight`,
   which would let the pledge gap weigh, is 0 for everyone.
3. **Effect.** Only through levers that already exist and were measured: a small `raise_salience` step on the issue of the story (as ADR-023's campaigns, so with the
   OBS-036 cap on one-issue citizens), and the pledge gap entering the record of the citizens who read it. No stance shift.
4. **Off by default**, like every new mechanism here.

**D. Read the posts as structured features** (TR-011 step 2): a post becomes issue, direction, number of concrete claims and the sender's track record, and a calibrated
rule updates the receivers. Closest to the human data. It is a mechanism decision (the owner's), and ADR-043 shows a stance-moving rule can pass a first reading on a fault,
so it comes after C, not before.

**E. A model journalist, after C.** One or two agents a tick (about 32 to 64 calls over 8 years, so cheap next to the forum). The model chooses what to cover and how to frame
it, but only from event ids it is shown: a story that cites no event, or that states a figure not in the event, is invalid and retried. The kernel then
applies the same delivery and effect as C. The choice of coverage is the new variable (which outlet shows which story), so the model's choices matter. Needs C first, so
that there is a measured channel for the stories to act through.

**F. Other counter-powers** (an auditor, a court that reviews amendments, unions and NGOs beyond petitions). Not now. ADR-044 found that a counterweight adds
nothing in this world unless voters respond to it, and C is the test of whether they respond to information.

## Recommendation

C, then E, then B and D only on what C measures. A, F stay as they are.

## Test for C, to register before any run

CPU only, scripted leaders, 30 seeds, the pattern of ADR-044's prototypes (rules written first, in `polity-runs/bench/press/PREREGISTRATION.md`).
Arms: no press; press with reach 0.2; press with reach 0.5. Leaders: a script that keeps its pledge and one that drifts to the median (the conviction and median scripts of
`bench/tenseeds`).
- **Passes if** with the press a president who drifts from their pledge loses elections more often than one who keeps it (sign-flip test, p < 0.05, Holm over the
  two reaches), and the press-free arm shows no such gap. That is accountability, and it is what a press is for.
- **Guards:** turnout inside the band; two thirds of the runs inside the plausibility band; at year 8 the median citizen's heaviest issue holds at most 0.30 of
  their attention; no more than 2 extra points of stasis or alternation against the press-free arm unless the divergence test also passes.
- Thresholds are proposals, not measured facts.

If C fails, E is not built and the idea stays closed like ADR-044's parts 2 and 3.

## Risks

- **Read as a global lever it adds nothing.** If reach is 1, C is `passive_erosion_weight` and a salience step, both already available. The reach is the whole point,
  so the test uses two reaches and not one.
- **One-issue citizens** (OBS-036). The salience step is capped as campaigns are.
- **Prompts write the behaviour.** A model journalist told to hold leaders to account will do so every tick. As with ADR-030, its prompt and its field order are measured
  on their own before a run.
- **Not checked while writing this ADR:** how the vote reads the record today, in code. The option C text assumes it counts equally for every citizen. The first step of
  the build is to confirm that, and to change the ADR if it is wrong.

## Decisions asked

1. Register and run the CPU test for C (no GPU, a few hours)?
2. Keep E (a model journalist) as a later step, built only if C passes?
3. Keep B (places to talk) and D (posts as features) closed until C has been read?
