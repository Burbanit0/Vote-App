# What a news story does to its readers

> **status:** proposal, rewritten 2026-12-25 to the owner's design, approved by the owner the same day with one change (scandals count). Built, off by default (`vote.press_editor` and four sizes), **on in the scenario profile with a model president** since profile 16; tested the same day on 390 CPU runs: **no effect passes its bar at the approved sizes** (Results). Follows [ADR-046](../../adr/ADR-046-press-and-places-proposed.md) and the free journalist (#1271).

**The proposal in one line.** A reader judges the story from their own views: it changes what they think of those responsible, and moves
their own position on that topic a little. Nothing says in advance whether a story is good or bad for the president.

The owner's words: "Citizens can make their own opinion on the news according to their opinions but it should make them mouv according to
the topic", then "Both": each effect tested alone, then together.

## Why

The journalist can only choose between dates of one number, the distance from the pledge, and left free it always runs the
latest. In a 120-call look at real 27B runs (2026-12-25, exploratory, outside the repo) it was offered the year's real events instead:
it ran 7 or 8 subjects out of 8. But only the pledge distance reaches the vote today, so those stories would change nothing.

## What the studies say

| Question | Finding | Read in | What it means here |
|---|---|---|---|
| Do people judge a leader's act from their own views? | Yes. Told how their representative voted, people moved their approval by 0.09 to 0.10 per step from "no information" to "agrees with me", and as much the other way. Those who already knew did not move | [Ansolabehere and Kuriwaki](https://par.nsf.gov/servlets/purl/10227297), full text, two experiments (5,700 and 2,000 people) | **the first effect, with a size**: about 9 to 10 points of approval between readers a law suits and readers it does not (my conversion of their scale) |
| Does that change results? | Much less. People for and against cancel out: 20 points per person become about 4 in a district split 60-40 | same | expect clear effects on people, small ones on elections |
| Does information move opinions? | Yes, a little: about a tenth of a standard deviation, a third to a half of it left after ten days | [Coppock, "Persuasion in Parallel"](https://harris.uchicago.edu/files/pip_excerpts-alexander_coppock_0.pdf), 2019 draft, introduction | **the second effect, with a size**. These were arguments (op-eds, adverts), not plain news |
| Do opponents move the other way? | No sign of it: "no evidence of backlash, even under theoretically favorable conditions", three experiments | [Guess and Coppock](https://alexandercoppock.com/guess_coppock_2020_preprint.pdf), 2018 preprint | **a reader who disagrees should not be pushed away** |
| Does real news move opinions? | After articles from small outlets, the opinions people posted moved 2.3 points in the articles' direction. The authors say individuals "may or not have been persuaded" | [King, Schneer and White, 2017](https://www.parkindymedia.org/wp-content/uploads/2021/07/Science-king171110.pdf), full text | same direction, also small |
| Does coverage move attention? | Yes: mean correlation 0.49 between news and public agendas, 67 studies, 1972-2015. A correlation, so not a dose | [Luo and others, 2019](https://www.semanticscholar.org/paper/A-Meta-Analysis-of-News-Media%E2%80%99s-Public-Effects,-Luo-Burley/0ddfe4d00699da17ababe5582dacf09690d1acc0), search summary of the abstract | the direction is well supported |
| How much, when assigned at random? | Posts on the policy area rose 19.4% on day 1. Over the week, the rise was 62.7% of an average day's posts, or 10.4% of the week's | [King, Schneer and White, 2017](https://www.parkindymedia.org/wp-content/uploads/2021/07/Science-king171110.pdf), full text | small, from a few small outlets. It counts posts, not the weight people give an issue |
| How long? | About zero on average by day 6. Survey studies find spans of about 1 to 8 weeks | King and others; the spans are from [search summaries](https://www.academia.edu/49871012/Agenda_Setting_Effects_of_Television_News_Coverage_and_the_Effects_Decay_Curve) | **shorter than one tick** (a quarter): attention should not pile up |
| Does attention change how leaders are judged? | **Disputed.** Four famous cases show "little evidence of priming". A later paper finds "clear evidence" in six national elections. A preregistered replication found nothing significant | [Lenz, 2009](https://ideas.repec.org/a/wly/amposc/v53y2009i4p821-837.html); [Matthews, 2019](https://www.cambridge.org/core/product/EFBF48589A54EA3002A643F40F7A5094); [Kobayashi and others, 2017](https://www.cambridge.org/core/journals/journal-of-experimental-political-science/article/media-priming-effect-a-preregistered-replication-experiment/3079F303E8022B00B275297E66D6EAC3); abstracts only | the weakest link. "No effect" is a realistic result |

## The mechanism

Only readers are touched: the same half of the citizens as today (`press_reach` 0.5), fixed for the run, without the sitting president.

### Effect 1: what they think of those responsible

1. **The judgement.** For a bill: does it bring policy closer to where I stand, or further, counting the issues I care about? That is the
   calculation voters already make about a whole term (`policy_gain`), applied to the one bill in the story.
2. **Who gets it.** Whoever proposed the bill: the president, or the governing parties. It counts in approval and in the vote, with half of
   it for the president's party's next candidate, as for the rest of the record.
3. **Attention.** Until the next story, readers also weigh the story's issue more (step 0.05, shared between the story's issues: with one issue, an average issue goes from 5% to 10% of their attention).
4. **How long.** Until the next story.

Today every citizen already judges the laws passed in a term, at weight 2. The story adds to that, for readers, and it also covers bills that
were blocked or rejected, which today cost their author nothing.

### Effect 2: their own position

1. **Toward the bill, never away.** The reader closes part of the gap between their view and the bill's.
2. **Less when far.** The closer they already are, the larger the part; from half the scale away, nothing. So opinions decide who listens.
3. **It fades.** Citizens drift back toward their starting views by about 10% a quarter, as they already do. That is slower than the studies suggest.
4. **Linked topics move too**, since the simulation ties issues together.

"Less when far" is my reading of "according to their opinions". The studies lean toward everyone moving by about the same amount.

### Effect 3: a scandal

A scandal has no topic, so readers do not judge it from their views: it costs the president, less with their own party's voters (the owner's call,
2026-12-25). Every scandal in the simulation is about the sitting president, about five in a 30-year run. It lasts until the next story.

### By story

| Story | Judgement of those responsible | Own position |
|---|---|---|
| a bill passed, rejected or blocked | yes, on its issues | toward the bill |
| the pledge | yes: on the issue where the president moved most, are they now closer to me or further? | none |
| a party leaving the government, a petition | none, attention only | none |
| a scandal | yes, against the president, half as much from their own party's voters, and nothing against the party's next candidate; no issue, so no attention | none |
| a change to the rules | not in this test (see Limits) | none |

The flat cost of the pledge distance, the same for every reader, goes (`press_weight` 0): each reader now judges the move themselves.

## The sizes

Worked out from the three 30-year reference runs (155 bills, 500 citizens, end-of-run opinions; a calculation on finished runs, not a test).

| Judgement weight | Approval gap between readers a bill suits and the others | Change in readers' overall approval |
|---|---|---|
| 2 | 4 points | 0.9 |
| **4** | **7.5 points** | **1.8** |
| 8 | 16 points | 4.1 |

| Position step | Average move on the issue (scale 0 to 1) | |
|---|---|---|
| 0.05 | 0.004 | below what the studies leave after ten days |
| **0.10** | **about 0.0075** | inside it: 0.007 to 0.011, for opinions that spread by 0.22 |
| 0.20 | about 0.015 | above it |

| Scandal cost | Change in readers' approval, half for the president's own party |
|---|---|
| 0.03 | -3 points |
| **0.05** | **-6 points** |
| 0.08 | -11 points |

Published figures for one scandal run from about 3 points (Ostrom and Simon, 1989, cited in a [review](https://journals.shareok.org/arp/article/view/193/888)) to 9 or
10 (a [Cato commentary](https://www.cato.org/commentary/scandalous-times-bush-could-learn-clinton), an opinion piece); both read as search summaries. A meta-analysis of 78 studies
finds [mostly negative effects](https://ijoc.org/index.php/ijoc/article/viewFile/7100/2418) (search summary). On own-party voters the evidence is split: they judge
a scandal less harshly, but [one experiment](https://doaj.org/article/4d8a9c8b895e46f1bee1ba5b5343ec3d) finds their votes fall just as much (search summary).

## The test (CPU, no model)

**Amended 2026-12-25, after building and before any test run** (seeds 3 and 101 were used to check that the code works):

- **No pledge story exists here.** A rule-engine president never moves from the pledge, so "else the pledge" never applies and M6 is dropped: the
  project's central question needs a model president.
- **100 citizens**, the setting of the [realism readings](realism-targets.md) and the plausibility band. The sizes above come from 500-citizen runs.
- A scandal, a petition, a break-up or a block is news for one quarter. The latest bill of the term runs again every quarter with nothing newer; its readers' own
  positions move only the first time.
- Readers judge with their usual weights: the attention a story draws is not counted twice.
- M2 swaps the standing story and what readers think of it, not the position shifts of earlier stories.

Rule-only `scenario` profile, 30 years, seeds 1-30. Scripts play the editor:

- **Law reporter**: the latest bill, else the pledge.
- **Watchdog**: a scandal first, then a petition or a government break-up, then a blocked bill, then the pledge, then other bills.
- **Placebo**: the Law reporter's story, moved to an issue drawn at random.

| Arms | Runs |
|---|---|
| Off | 30 |
| Effect 1 alone, effect 2 alone, all three effects; each with the three editors, at the middle sizes | 270 |
| The scandal effect alone, Watchdog (the only editor that runs scandals) | 30 |
| All, Law reporter, at the low sizes and at the high sizes | 60 |

**Main measure: does it change who wins?** At each presidential election the same voters choose among the same candidates again with the
effect taken out. Comparing two whole runs would not do: any small change sends a run elsewhere, so they would differ anyway. In the "all"
arms each effect is taken out in turn, which tells them apart. The scandal cost is recounted at its three sizes on the same runs. For effect 2, what readers passed on to their neighbours stays in.

| | Measure | Bar |
|---|---|---|
| M1 | elections where the winner differs, for effect 1, effect 2 and all, Law reporter | **at least 10%**: the effect matters |
| M1s | the same for a scandal, Watchdog, among elections where a scandal is the standing story | **at least 10%**, with the number of such elections: there may be few |
| M2 | on the Law reporter's runs, elections where the Watchdog's story would give another winner | **at least 10%**: the choice of story matters |
| M3 | M1 against the Placebo's | reported: is news different from noise? |
| M4 | president's approval among readers and non-readers after a story, by subject | reported |
| M5 | opinions on the story's issue a year later, readers against non-readers | reported |

**Check first.** Non-readers must not change at all from a story alone, no reader may pass the bill's position, and all sizes at 0 must reproduce the Off arm.

**Guards**, against Off, at the middle sizes: average turnout within 0.03; at most 3 fewer runs of 30 in the plausibility band; the
spread of opinions at year 30 within 10%, and their split into two camps (`bimodality`) reported. The three [realism readings](realism-targets.md) are reported.

**What follows**, for each effect on its own

| M1 | M2 | Then |
|---|---|---|
| passes | passes | the owner decides on a 27B run with the free journalist |
| passes | misses | kept as an option; a script is enough, no model |
| misses at the middle sizes, passes at the high ones | | reported as "only when stronger than the studies"; not adopted |
| misses everywhere | | closed as "built, not adopted" |

The high sizes run only with the effects together; taking each out in turn gives the reading per effect. The bars are my proposals: "one election
in ten" is a choice about what is worth a mechanism, not a significance test.

## Results (2026-12-25, 390 runs, commit `63380969`)

This is the second run of the test. The first (commit `4330eb31`) had two faults found in review: about a fifth of the placebo's stories used one of the bill's
own issues, and a reader too far on one issue of a bill could be carried along it by the other. No verdict changed; the placebo no longer comes out ahead
of the real news (all effects: 9.4% then, 5.2% now).

An independent check then found two more. A scandal also cost the president's party's next candidate, against decision 4: corrected, and the two arms it touches, rerun, gave the same
results to the last digit. And effect 2 moved readers about half as far as approved, so it was run again alone at the step that does (below).

Outside the repo: `polity-runs/bench/press/readers/`. The recount found the engine's own winner at every election.

**Winners changed by an effect**, out of about 212 presidential elections per arm, Law reporter:

| Effect | Middle sizes | High sizes | Placebo, middle sizes | Verdict |
|---|---|---|---|---|
| 1, view of those responsible (with attention) | 6.1% (3 to 10%) | 11.8% (8 to 16%) | 3.8% | misses at the middle, passes only when stronger than the studies: **not adopted** |
| 2, own position | 5.2% (2 to 8%); at the size approved, 7.5% (4 to 11%) | 4.2% (2 to 7%) | 4.2% | misses everywhere: **not adopted** |
| 3, scandal (Watchdog) | 0 of 6 | 0 of 6 | | **cannot be judged**: a scandal was the standing story at only 6 votes |
| All | 7.5% (5 to 11%) | 10.8% | 5.2% (2 to 8%) | misses at the middle, passes only when stronger than the studies: **not adopted** |

Ranges are 95% intervals over seeds. The high-size figures come from the runs with all effects on, each taken out in turn.

- **On people, effects 1 and 3 have the intended size.** After a new bill of the president's, approval rose 2.6 points among readers it suited and fell 6.0 among the
  others: a gap of 8.6, for 7.5 to 10 intended. A scandal cost 6.3 points. Non-readers did not change.
- **Effect 2 moved readers half as far as intended**: 0.004 closer to a bill at step 0.10, where the table above says 0.0075. That table counts each issue on its own; a bill on
  several issues moves readers less, because their views on those issues are tied together. At step 0.20, alone, readers moved 0.008 and the winner changed at 16 of 212
  elections (7.5%): still under the bar. A year later readers still stood about as much closer than other citizens (0.004 at step 0.10).
- **They cancel out at the ballot**, as in the US studies. The president's share of first choices moved by half a point on average, and presidents stood again at under half of the elections.
- **What the news is about is not shown to matter.** The random issue changed somewhat fewer winners than the real one (all effects: 5.2% against 7.5%), but the ranges overlap.
- **Attention does more than judgement**: alone, it changed 3.8% of winners, judgement 1.9%.
- **M2 says little** (0 to 0.9%): with no pledge story, the two editors were running the same bill before about 96% of votes.
- **Guards pass**: turnout within about 0.01, 10 to 14 runs of 30 in the band against 10 without the press, opinions 0 to 4% less spread out, never more. The split into two camps (`bimodality`) stays at
  0.44 to 0.46 against 0.46. Laws passed go from 12 to 17% of bills against 15%, and presidents re-elected from 39 to 47% against 42%; at the high sizes re-election reaches 53% (51 of 96), which 30 seeds
  cannot tell from chance.

**What the CPU test does not show.** Whether a president who reads the paper behaves differently, how citizens react to an attack on the rules, or what a journalist with real subjects
to choose from would do. It says only that readers' reactions alone rarely decide who wins.

## One run with a model president (2026-12-25)

Outside the repo: `polity-runs/bench/press/readers-27b/` (plan written before the run, runner, readings). The 27B on the `scenario` profile without the forum, 8 years, 100
citizens, one seed, 49 minutes. Watchdog, middle sizes, **attention at 0**: the settings refuse it together with campaigning, which this profile has on. One run shows whether the
mechanism works and what stands in its way, not a rate. It finished with no fallback, and a replay of its recorded answers gives the same run.

- **A model president is nearly always a little off the pledge**: 31 of 33 quarters, by at most 0.12 on one issue and often 0.07 to 0.09.
- **So the Watchdog ran almost nothing else**: 27 pledge stories, 4 petitions, 1 scandal, and none of the 9 bills. Its script puts any gap, however small, before a bill that was voted down.
- **Effect 2 therefore never acted**: only a bill moves readers' own views.
- **Such small gaps make small news.** Approval moved by -0.3 points on average among readers (+3.0 where the change suited them, -2.0 elsewhere), and by 9 points at most. The scandal cost 3.4.
- **No winner changed**, at two elections. At one the president stood, with 31.5% of first choices, against 32.9% without the press.
- **The president already watches the gap without the press.** Their briefing gives it, and their reasons cite it often ("pull back to reduce public distrust"). A smaller gap cannot be
  credited to the news. Nor is there one: a year after the pledge story turned to an issue, the gap on it was smaller 2 times and larger 4 times out of 6.

Two things to settle before another such run: how large a gap is news, and whether a bill voted down counts as a blocked bill for the Watchdog.

## The model journalist with real news (built 2026-12-25; first run and recheck missed; on in the scenario profile by the owner's call)

After that run, the owner chose to let the model journalist pick the story instead of tuning the Watchdog's order. `vote.press_editor: journalist`
([news_journalist.py](../../../fast_api_voter/api/domain/polity/news_journalist.py)) offers it the last year's news of the president's term: bills and what became of them, scandals,
petitions, confidence votes, a party leaving the government, and where the president now stands on the issue furthest from the pledge, dated when they last moved on it. No rule says which to run, and the list is in random order.

- **Its role** is the "independent" one of the 120-call check: the paper belongs to its readers and owes nothing to those in power.
- **It chooses, it does not measure.** Readers react to the story as in this page; the headline is only journaled.
- **When it does not answer**, the newest story runs, counted as a fallback. With one story to run, it is not asked. In a year without news, the last story stands.
- **Left out**: changes to the constitution, until it is decided how a reader judges one, and approval figures, which were an easy pick at every tick of the check.
- **No effect on readers yet** from a petition, a confidence vote or a party leaving the government, as with the scripted editors: running one costs the story it replaces.

**First run (2026-12-25), missed.** Outside the repo: `polity-runs/bench/press/news-journalist-27b/` (plan written before the run). Same society as the Watchdog's run, 8 years, one
seed, 54 minutes, no fallback, and a replay gives the same run.

| | Reading | Rule | Result |
|---|---|---|---|
| J1 | asked, no usable answer | at most 1 | 0 of 28: holds |
| J2 | kinds chosen, and the largest share | at least 3, none over 60% | 2 kinds; the pledge 27 of 28 (96%): **misses** |
| J3 | bills run when one was offered | at least 1 in 4 | 1 of 23: **misses** |

- **It always picks the pledge.** Petitions were offered 23 times and a scandal twice, and never run.
- **The menu pushes it there**, by our wording. The pledge line alone is dated this quarter every time, and says "their largest gap from the pledge". Its reasoning cites both ("the freshest",
  "flagged as their largest gap"). That is the flaw that kept approval figures off the menu. It is not the whole cause: of 10 quarters with other news of the same date, it still ran the pledge in 9.
- **Reported all along, the president did not come back to the pledge**: the largest gap reached 0.34 in the second term. One run, so no conclusion about the press.
- Readers' approval moved by -5.5 points on average under a pledge story. No winner changed at the one vote where a president's record was judged.

**The list corrected, then asked again (2026-12-25): better, still missed.** The pledge line now reads "The president now stands at 0.85 on social mores; the pledge was 0.60". It carries
the date of the president's last move, on the issue furthest from the pledge among those moved in the past year. The 27B chose three times from each of the run's 28 lists, in both
wordings (no unusable answer; plan written before: `polity-runs/bench/press/news-menu-check/`).

| | Reading | Rule | Old list | Corrected list |
|---|---|---|---|---|
| K1 | kinds chosen, and the largest share | at least 3, none over 60% | 2 kinds; pledge 94% | 4 kinds; pledge 73% (61 of 84): **misses** |
| K2 | bills run when one was offered | at least 1 in 4 | 5 of 69 (7%) | 17 of 69 (24.6%): **misses, by one answer** |
| K3 | pledge run when it was offered (always) | reported | 79 of 84 (94%) | 61 of 84 (73%); a random draw gives 34% |
| K4 | the newest date on the list | reported | 84 of 84 | 73 of 84 (87%) |

- **A first reading was withdrawn.** It gave the pledge 63% and bills 35%, but a bug hid the president's recent move on 6 lists when an older gap was larger. Those 6 were asked again:
  they now offer a pledge on another issue than the first run did, so more than the wording and the date changed there. On the 22 others, the pledge has 51 of 66 (77%); on these 6, 10 of 18.
- **A gap the president has not touched for a year is no longer news**, however large. That follows from dating it, like every other story.
- **The wording and the date were part of the cause, not all of it.** When the pledge is as recent as anything else, it wins 51 times of 57; when something newer is on the list, 10 of 27.
- **Petitions and confidence votes started a tick late.** They happen after the tick's edition, so the next one listed them as a tick old, beside moves and bills dated that tick. With a
  journalist this drawn to the newest, that counted against them (petitions: 1 of 69). Corrected after this check: every line now carries the tick of the first edition that could run it, and the prompt
  says so. On the 28 lists, a petition is offered in 28 instead of 23 and among the newest in 8 instead of 5. The table above is the list before.
- 84 answers, but from 28 lists of one society: they are not 84 independent cases.
- The list is not adjusted again to these answers: it would then be fitted to them.

**Asked again with fresh petitions (2026-12-26): petitions do run now, the rest hardly moves.** Same 28 lists, model and seeds, 84 answers, none unusable; plan written before:
`polity-runs/bench/press/news-late-check/`.

| Reading | Rule | Before | Now |
|---|---|---|---|
| petitions run, where one was offered | at least 1 in 10 | 1 of 69 | 9 of 84 (10.7%): holds, narrowly |
| kinds chosen, and the largest share | at least 3, none over 60% | 4; pledge 73% | 4; pledge 63% (53 of 84): **misses** |
| bills run when one was offered | at least 1 in 4 | 17 of 69 (24.6%) | 17 of 69 (24.6%): **misses, by one answer** |
| petitions run where one is among the newest | reported | 1 of 15 | 7 of 24 |

- **The new date, or the sentence that explains it, lets petitions through.** Both changed at once, so they are not told apart. The petitions' gain comes from the pledge, not from bills.
- The 9 answers come from 5 lists only, of one society.

**On all the same (the owner's call, 2026-12-25: "keep it on we will try to improve later").** The scenario profile, version 16, runs it when a model plays the president, with the
readers' reactions at the sizes of the first run: half the citizens read, judgement 4, own position 0.10, scandal 0.05, no attention effect. Rule-only runs and the other profiles have no press.
Model runs of profile 15 and before are not comparable with those of 16 on this point.

Two measures were owed, now that it is on: how varied its stories are, and whether runs with it end more or less alike than without.
[Both are done](press-diversity-plan.md) (2026-12-26). The press does not make societies end up more alike (3,200 CPU runs, done twice). Over four runs on the 27B (122 choices), by the rules of the table above:
at least three kinds of story in each run, and 59.8% pledges for a limit of 60% (**holds, by one story**); laws 38 of 94 (40%, **holds**); petitions 7 of 119 (5.9%, **misses** the 1 in 10).
That counts a petition once per list. Counted once each, 7 of the 16 petitions were told (44%): see [the plan for the petitions](press-petitions-plan.md), which recommends leaving them as they are for now.

## What I expected

- **Effect 1**: visible in approval, uncertain for winners. Readers for and against a bill partly cancel out.
- **Effect 2**: probably nothing on winners. A president persuading people directly changed nothing readable up to a step of 0.2
  ([ADR-043](../../adr/ADR-043-leaders-persuade-proposed.md)), and one story moves people less.
- **Scandals**: visible in approval, rarely decisive, since there are so few.
- **All together**: close to effect 1 alone.

## Limits

- **Attacks on the rules are not tested here.** Without a model nobody proposes to change the constitution, so no such story exists on the CPU. Real voters
  punish them: about 11.7% of the vote share ([Graham and Svolik, 2020](https://cpb-us-w2.wpmucdn.com/campuspress.yale.edu/dist/6/1038/files/2020/06/Graham-and-Svolik-2020-APSR.pdf), full text).
  How a citizen judges one must be settled before any 27B run.
- **Few laws.** The reference runs hold 1.7 bills a year and pass about one in six, so many quarters have only an old story to run.
- **The reader is always right about the bill.** No false or slanted story, and no trust in the paper.
- **One paper.** No competition, no owner, no silencing: the press-freedom sign is not covered.
- **Narrow evidence.** Most of it is American, and some was read only as an abstract or a search summary (see the table).

## Decided by the owner, 2026-12-25

1. A reader far from a bill stays put; nobody is pushed away.
2. The middle sizes: judgement 4, position 0.10, attention 0.05.
3. Whoever proposed the bill is judged for it, even when it was blocked or rejected.
4. A scandal hurts the president, less with their own party's voters. Its size, 0.05, was approved the same day.
5. The bars stay at 10%.
6. The model journalist is on in the scenario profile with its readers' reactions, although it missed its plan; to be improved later.
