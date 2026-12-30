# ADR-046 (proposed): a press, and places to talk

**Status**: Proposed. In the engine, off by default (the real-news journalist is on in the scenario profile's model runs since 2026-12-25, see the owner's decision 5): the rule-only press (#1233) and its story ledger (#1235), and the model journalist (replay #1237, engine wiring #1244), which has not had its 8-year run. **Test for C run on 2026-12-19: it did not pass**; a second test with larger weights (2026-12-22) passes its verdict at weight 10 for one script and breaks a registered guard (both below); **The owner counted test 2 as a pass on 2026-12-22** (weight 10 for the `median` script, the label shift of 6 of 30 accepted), so option E (a model journalist) is the step under way, planned in `docs/plan/polity/plan-press-and-places.md`. The owner asked on 2026-12-18 for "a real place to chat" and for roles such as journalists or a
counter-power. This ADR says what to build first and why, and what the two earlier counter-power attempts already rule out.
**Date**: 2026-12-18
**Context**: [ADR-016](ADR-016-forum.md) (the forum), [ADR-017](ADR-017-opinion-change.md) (opinion change),
[ADR-043](ADR-043-leaders-persuade-proposed.md) (a president persuades: built, not adopted),
[ADR-044](ADR-044-opposition-and-conviction-proposed.md) (an opposition: five prototypes, none recommended).

## What the runs show

- **The forum is the largest cost and moves nobody (OBS-068, OBS-053).** On the 27B's four 8-year seeds, `shift_issue` is -1 in all 1,320 forum turns, two turns changed
  party, and the forum is 65% of completion tokens. Its posts are read only by other forum speakers. Shown to the president, they change the president's speech (195 pressed issues
  named against 118) and not their moves (acted on 89 against 91). The forum was therefore switched off in the scenario runs (`--without forum`, PR #1188).
- **A second model does the same.** A Qwen4 8-year run on seed 42 with the forum back on (PR #1202, not merged; TR-005 and TR-011 are in that PR's
  `docs/plan/polity/tech-radar.md`) took 2.36 h against 1.53 h without it, and 330 forum posts used 444,000 of its 885,000 completion tokens. Qwen4 answered
  `shift_direction: none` on all 330, the same three presidents won, 17 posts asked for a party move and one party was founded.
- **The engine never reads the words.** A post reaches other speakers' prompts through the feed (the last 8 posts, from graph neighbours, the president and
  nominees, and for a chamber member the other members), and the crowd only through two structured fields: the stance shift and the party move. The forum prompt says
  "Do not move for the sake of it: most turns change nothing" (OBS-068's option D, not tested on its own).
- **Two direct ways to give talk or opposition a weight have been tried and failed.** ADR-043 built a president's persuasion; on the fixed code no step up to 0.2
  passes its test. ADR-044 prototyped one opponent, an election pact, an assembly bloc, party loyalty and endorsements: none adds a counterweight a test can see while
  runs stay plausible. The reasons that matter here: voters choose by distance and owe nothing to a party, and the president's party already loses 58% of elections
  through the record vote, the term limit and the run-off.

So the problem is not that there is too little talk, nor that there is no counter-power. It is that nobody *reads* what is said, and that nobody outside the
leaders decides what the citizens get to know.

## What this ADR is not

It is not another opposition mechanism (ADR-044 closed that), and not a president who persuades (ADR-043 closed that). It is about **who is informed of what**.

## Options

**A. Leave it.** The forum stays off in the scenario runs (PR #1188) and nothing reads the talk. Cost: nothing.

**B. Places to talk first** (threads with replies, party caucuses, neighbourhood and public channels). Realistic, and ADR-016 left it out until "the logs must show
demand". The logs show the opposite: plenty of talk, no reader. More places would add text and no effect. Not first.

**C. A rule-only press (recommended first).** A deterministic press office, no model, that turns events the journal already holds into stories and delivers them to part of
the citizens.
1. **Stories.** One kind first: the pledge gap, the distance between the president's declared `pledged_platform` (`mandate_pledge_declared`) and where they now stand
   (`revealed_position`, the `mandate_deviation_recorded` and `representative_response` series). Later kinds, each a new derived quantity to define before use: a bill
   passed against the share of citizens who opposed it, turnout, a recall, a scripted economy shock (ADR-034). A comparison of the pledge with bills proposed or signed
   would be new derived data, not a reading of events.
2. **Reach.** Each citizen reads the press with a probability set by an outlet's reach (a setting), through the social graph's degrees and their engagement
   (ADR-021). Those who read are informed; the others are not. That is the new thing: the vote reads one record per incumbent for every voter, and nobody is
   uninformed.
3. **Effect, two parts, one of them new vote code.**
   - **Salience:** a `raise_salience` step on the story's issue for readers, as ADR-023's campaigns. Campaigns are bounded by `campaign.max_reached` (who is reached each
     tick) and the OBS-036 fix; a press that reaches a fraction of all citizens every tick is not. It needs its own per-citizen bound (a per-tick budget, or a ceiling on one
     issue's share), written before any run; the 0.30 attention guard below only detects the failure after it.
   - **Record:** the vote today reads `record = 2 x legitimacy_capital - 1` (`incumbent_record`), identical for every voter, plus a voter-specific policy term and a
     voter-independent economy term. A per-reader pledge-gap term is not an existing lever: it is a new term in `_retrospective_term` (or a per-voter record),
     so a new vote rule with its own tests. The only existing way for the gap to weigh is `legitimacy.passive_erosion_weight`, which is global and 0 in every profile.
     Option C therefore needs one new vote term; the ADR does not claim otherwise.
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
Arms: no press; press with reach 0.2; press with reach 0.5. Leaders: a script that keeps its pledge and one that drifts to the median (the conviction and median scripts
of `bench/tenseeds`).
- **Profile.** The scenario profile, with `vote.approval`, the legitimacy loop and `floor_calls_vote` read from the config actually used and written into the
  preregistration. At defaults `vote.approval` is 0 and the record weighs nothing, so a run there could not show an effect at any reach.
- **Pledge scope.** Under the shipped `pledge_scope: top_k_priorities`, the deviation that feeds the vote (`mandate_deviation`) can read exactly 0.0 for drift outside the
  president's top priorities (`accountability.py`); `unified_mandate_deviation` is measurement only. The arms use `full_platform`, or the press computes its own
  deviation from `revealed_position`. Either way the story and the term that moves the vote use the same number.
- **What decides E.** Not the sign of the gap alone: a coded penalty on the drifter guarantees one. The reading is the **size of the gap in elections lost, and whether it
  grows with reach** (0 against 0.2 against 0.5). The expected sign in the press-free arm is written before the run: the median pays there (ADR-044), so a drifter
  may win slightly more. Passes if the drifter's disadvantage against the keeper is larger at reach 0.5 than at 0.2 and than without the press (sign-flip test, p < 0.05,
  Holm over the two reaches). Recalls and snap elections are counted as losses of office with the elections, since `floor_calls_vote` lets a falling legitimacy call a vote.
- **Guards:** turnout inside the band; two thirds of the runs inside the plausibility band; at year 8 the median citizen's heaviest issue holds at most 0.30 of
  their attention; no more than 2 extra points of stasis or alternation against the press-free arm unless the divergence test also passes.
- Thresholds are proposals, not measured facts.

If C fails, E is not built and the idea stays closed like ADR-044's parts 2 and 3. **C failed (below).**

## Result of the test for C (2026-12-19)

Run as written in `polity-runs/bench/press/PREREGISTRATION.md` (written before the registered runs; the sizing look used seeds 101 to 103 at reach 0 only), as a prototype outside the engine, on
the commit of the tenseeds scripted runs (94bd5795): the newer `polity` prompts are in a different column layout that the scripted driver cannot parse. 12 arms (three scripts, reach 0, 0.2, 0.5, 1.0), 30 seeds,
360 runs, no fallback, WEIGHT 1, no salience step. The press was a wrapper on `simple_rules._retrospective_term` (the vote's and the approval's record term).

- **Control held.** The `silent` leader never moves, so its gap is exactly 0, and its four arms were identical on every seed (winners, losses, turnout).
- **The verdict fails.** Offices lost per run, L = presidents who stood and lost, plus recalls (there were none), at reach 0 / 0.2 / 0.5 / 1.0:

| script | L at 0 | 0.2 | 0.5 | 1.0 | L(0.5) - L(0), paired | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| median (drifts to the public median) | 0.30 | 0.33 | 0.40 | 0.47 | +0.10 | 0.50 |
| conviction (drifts to its own views) | 0.80 | 0.87 | 0.90 | 0.93 | +0.10 | 0.50 |

  At reach 1.0 (a ceiling, no verdict) the differences are +0.17 (p = 0.13) and +0.13 (p = 0.38).
- **The direction is right and the dose ordering holds**, but 30 seeds see an effect of the size of about 0.3 per run, and the press adds 0.1 at reach 0.5 and under 0.2 at reach 1.0. At this weight the press moves who holds
  office by about one election in ten runs, not enough to read.
- **Guards:** the press moved stasis and alternation counts by at most 1 of 30, turnout and margin by under 0.01. Plausibility: the `median` script is inside the band in 16 of 30 runs in every arm, press or not, so the "20 of 30" guard fails
  at reach 0 already and says nothing about the press. The other two scripts are at 24 and 25 of 30 in every arm.
- **What else the arms show.** The keeper (`silent`) loses office more often (0.73 per run) than the median-following leader (0.30) and about as often as the conviction one (0.80). In this world a leader who keeps their pledge
  is not rewarded for it, and the press is the only thing here that would. That is the case for a larger weight, not a result for it.

What it changes: at WEIGHT 1 an informed minority or majority does not change who rules, and ADR-046's own rule says E is then not built. Two things are not tested and would be a different, unregistered question: a larger weight
(a reader's penalty here is about 0.1 at the mean gap), and the salience step. The harness is a bench prototype and nothing of it is in the engine.

## Test 2: a larger weight and a salience step (2026-12-22)

Asked for by the owner after test 1, and registered separately before any run (`polity-runs/bench/press/PREREGISTRATION-2.md`): the same harness, weights 3 and 10 (a reader's penalty at the mean gap of 0.1
becomes 0.3 and 1.0, against 0.1 for the whole range of the record term), and a salience arm (weight 0, `raise_salience` 0.05 on the issue where the holder stands furthest from the pledge, for readers whose weight on it is
under 0.30). Reach 0, 0.2, 0.5, 30 seeds, 810 runs, Holm over all six (arm, script) tests.

| arm | script | L at 0 | 0.2 | 0.5 | L(0.5) - L(0) | Holm p (6) | verdict |
|---|---|---:|---:|---:|---:|---:|---|
| weight 3 | median | 0.30 | 0.40 | 0.57 | +0.27 | 0.078 | no |
| weight 3 | conviction | 0.80 | 0.90 | 0.97 | +0.17 | 0.76 | no |
| weight 10 | median | 0.30 | 0.47 | 0.67 | +0.37 | **0.023** | **pass** |
| weight 10 | conviction | 0.80 | 0.90 | 1.03 | +0.23 | 0.60 | no |
| salience | median | 0.30 | 0.27 | 0.40 | +0.10 | 1.00 | no |
| salience | conviction | 0.80 | 0.83 | 0.87 | +0.07 | 1.00 | no |

- **Weight 10 passes the verdict for the `median` script**, with the dose ordering 0 < 0.2 < 0.5. Weight 3 shows the same direction and does not survive Holm. The salience step alone does nothing readable.
- **It breaks a registered guard.** The archetype counts must move by at most 2 of 30; at reach 0.5 `median` goes from 27 stasis and 3 alternation to 21 and 9, and `conviction` from 18 and 12 to 14 and 16. Weight 3 moves them by 4 and 3. The move
  is toward more turnover, not toward the collapse of variety the guard was written against, and test 1's version of the guard had an exception for a passing divergence test that test 2's text dropped. By the letter registered, the pass is not "with its guards intact".
  Turnout moved by less than 0.01 and the plausibility band by at most 1 of 30.
- **The controls.** The weight arms' `silent` control held. The salience arm's did not, as registered (53 of 60 differ): a leader who never moves has a gap of 0 and `argmax` still names issue 0, so the salience arm acts on a story with no gap.
  Its `silent` rows are therefore not a clean null, and its result is read with that in mind.
- **The dose.** A pass needs a reader's penalty of about 1.0 at the mean gap, ten times the existing record term, so a reader would decide by the pledge gap above everything the vote reads today. That is a statement
  about the size of the lever, not a calibration to any real electorate.

What it changes: the press is readable in this world only at a weight that makes informed voters judge by the pledge gap more than by anything else, and then only for the leader who drifts toward the median. It does
not show that voters "respond to information" at a realistic strength.

## Risks

- **Read as a global lever it adds nothing.** At reach 1, C is close to `passive_erosion_weight` (not equal: that weight also lowers legitimacy and so can call a recall) plus a
  salience step. The reach is the whole point, so the test uses two reaches and not one.
- **One-issue citizens** (OBS-036). The salience step is capped as campaigns are.
- **Prompts write the behaviour.** A model journalist told to hold leaders to account will do so every tick. As with ADR-030, its prompt and its field order are measured
  on their own before a run.
- **Checked while writing this ADR:** the vote's record term is the same for every voter (`incumbent_record`), the policy term is voter-specific, the economy term is not.
  Not checked: the scenario profile's exact values for `vote.approval` and the legitimacy loop; the preregistration fixes them from the config.

## Decisions (2026-12-22)

1. **Test 2 counts as a pass for E** (the owner's call). Recorded as accepted: weight 10 is a penalty ten times the existing record term, the pass is for the `median` script only, and the archetype counts moved by 6 of 30 (registered limit 2) toward more turnover.
   The dose is the experiment's, not a calibration to any real electorate; the engine's press takes it as a setting, default 0.
2. E stays unbuilt until its plan's first step (the rule-only press in the engine, behind a flag) has passed review; the model journalist comes after, and needs the GPU only for its own preregistered test, asked first.
3. B (places to talk) and D (posts as features) stay closed.
4. **The journalist chooses freely (2026-12-25).** Its prompt no longer tells it to run the largest gap: it knows any story of the term is open and that readers judge the president by the one it runs. It still
   has to run one, and still cannot change a figure. Replayed on the 27B the same day, it ran the newest story in 20 of 20 cases by its own judgement, so on the figures it equals a script (`docs/plan/polity/press-journalist-replay.md`, third replay). Its 8-year run is not started.
5. **The journalist that picks among the year's real news is on in the scenario profile (2026-12-25, version 16)**, with a model president only, with its readers' reactions. The owner's call, although its run and
   its recheck missed their plans: 73% of its stories are about the pledge (`docs/plan/polity/press-news-attention.md`).
