# Getting petitions told more often

> **status:** plan written 2026-12-26 and **kept for later, the owner's decision of the same day**. Nothing is built and nothing was run for it. Its own first finding is that the problem is smaller than
> reported. To take it up again: a go to build, then a second one for the list check (GPU, under an hour).

The model journalist told a petition 7 times out of the 119 lists that offered one (5.9%), over four runs of the 27B. [Its page](press-news-attention.md) asks for 1 in 10.

## In short

- **Counted by petition, it already tells nearly half of them: 7 of 16 (44%).** The 5.9% counts each petition about seven times, once for every list it was on (its launch, then its ending, a
  year each). Both figures are true. The 5.9% makes
  the journalist look far more deaf to petitions than it is.
- **One real flaw remains: the launch line does not say what the petition is about.** In 7 of the 11 fresh launches it passed over, the journalist's own reasoning complains about that.
- **If this is built**: give it the missing facts (the subject, the support so far, what a petition can lead to). No instruction, no quota: the choice stays its own.
- **Recommendation: not now.** A petition story has no effect on its readers today, so telling more of them would change nothing but the newspaper. The better moment is when petitions are given an effect.

## What the four runs show

Read again from the 27B's answers of 2026-12-26 (seeds 11 to 14, `polity-runs/bench/press/diversity/stage2/`).

| The petition on the list | Told | Offered |
|---|---|---|
| Launched this quarter | 4 | 15 |
| Ended this quarter | 2 | 16 |
| Older than this quarter | 1 | 88 |

And by story, each counted once however many lists it was on:

| | Told at least once | Offered |
|---|---|---|
| President's moves away from the pledge | 71 (73%) | 97 |
| Laws | 28 (72%) | 39 |
| Scandals | 3 (50%) | 6 |
| **Petitions** | **7 (44%)** | **16** |

Petitions come last. With 16 of them, 44% is known to about 24 points either way. It is also the most favourable count: a petition has two chances, its launch and its ending. Counted apart, 7 of 31 were told (23%).

1. **Three times out of four, the petition offered is old news.** Each launch and each ending stays on the list for a year. Old stories are almost never told, whatever they are: the
   journalist took the newest story 114 times out of 122. So the 1 in 10 can only come from fresh petitions, and it needs **about 35% of them told**, against 19% now (6 of 31).
2. **A launch says too little.** "It's so vague - we don't know what the petition is about", "what's the petition about? The lines don't say". Seven of the 11 fresh launches it did not tell got a remark
   like these, and none of the 4 it told. A bill and a pledge name their issue and give figures.
3. **An ending is a failure.** All 16 ended with 3% to 18% of signatures, for 25% needed. The journalist calls them "less dramatic" or "a 'nothing happened' story". That is a fair judgement.

These are the model's own words about its choice. They suggest a cause and do not prove it: hence the test.

## What the studies say

| Question | Finding | Read in | What it means here |
|---|---|---|---|
| How much of citizens' action makes the news? | Little: 11% of 4,582 demonstrations in Brussels reached the evening news of one of two stations | [Wouters, 2013](https://medialibrary.uantwerpen.be/oldcontent/container2608/files/Wouters%20-%20From%20street%20to%20screen.pdf), full text | to compare with the 44%, not with the 5.9%: these studies count each event once. By that count our journalist covers more than Brussels television |
| Or more, in a local paper? | 46% of protests in one American city were covered by at least one of two papers | [Oliver and Maney, 2000](https://users.ssc.wisc.edu/~peoliver/PROTESTS/ArticleCopies/olivermaneyajssep2000.pdf), full text | about the same as our 44%. The rate depends a lot on the place |
| What decides it? | Size first. In Brussels, 4.3% for under 26 people and 51% for over 5,000, other things equal. In the American city, 18% for 1 to 5 people and all 9 protests over 500 | both | **tell the journalist how many signed.** This can also work against small petitions |
| Does the subject count? | Yes: protests about a law under discussion were the most covered | Oliver and Maney, abstract | **tell it the subject** |
| What makes a story, for editors? | Among 15 criteria: conflict, magnitude ("large numbers of people involved or in potential impact"), the power elite, follow-up, bad news ("defeat and loss") | [Harcup and O'Neill, 2016](https://eprints.whiterose.ac.uk/id/eprint/95423/11/WRRO_95423.pdf), full text | **tell it what is at stake**: enough signatures force a confidence vote |

I found no study on how newspapers pick petitions, nor on how an AI does. Demonstrations are the closest case.

## The change

Two lines of the list, nothing else. The figures below are invented examples.

| | Today | Proposed |
|---|---|---|
| Launch | Citizens launch a petition against the president. | Citizens launch a petition against the president. The disagreement that counts most for its author is on energy: the author stands at 0.31, the president at 0.72 (0 is …, 1 is …). 9% of citizens have signed so far; 25% by tick 20 would force a confidence vote. |
| End | The petition against the president ends, signed by 18% of citizens; 25% were needed. | The petition against the president ends, signed by 18% of citizens; 25% were needed to force a confidence vote. The disagreement that counted most was energy for 9 of the 18 signers. |

**The subject is real, not invented for the paper.** In runs like these, a citizen launches or signs when the president stands too far from their own views, counted issue by issue with their own
priorities. The subject is the issue that weighs most in that distance, which is not always the one where they stand furthest apart: hence "counts most", never "disagrees most". It is written as a disagreement, never as a demand: nobody in the simulation writes the petition's text.

How clear is it? Estimated on the 11 launches where the yearly snapshots allow it, with the priorities of the end of the run (a rough figure, from no saved script): the main issue is 24% to 62% of the **author's** distance, where an even split over 20 issues would give 5%. **Signers**
agree less with each other: their most common issue goes from about 1 signer in 5 to half of them. So the ending gives the count, and names no issue when fewer than a third of the signers share one.

**In the code.** The subject is worked out when the petition is launched and when it ends, and written in those two journal events, only when the model journalist is on. Runs without it keep the same journal, byte for
byte. The support so far is counted from the signatures already in the journal.

**Not changed:** the journalist's instructions, the other lines, how long a story stays on the list, and what a story does to its readers.

## What I would not do

| Idea | Why not |
|---|---|
| Ask it to cover petitions, or set a quota | The owner's choice is a free journalist. It would then measure our instruction, not its judgement |
| Take old petitions off the list | The rate would rise from 6% to 19% by itself: a better figure for the same newspaper |
| Quietly replace the 1 in 10 by the count per petition | It would turn a miss into a pass after the fact. It is a better measure, and it is the owner's to adopt: see "To decide" |
| Make petitions succeed more often | It would change the citizens to please the newspaper. See "Seen on the way" |

## The test

**Step 1, build (CPU, no model).** The change above, with tests: the subject is the right one, the two lines read as planned, runs without the journalist are unchanged.

**Step 2, new lists (CPU).** Never the 28 lists used so far, nor those of the four runs: this plan was written from them. The scripted leaders of the [diversity plan](press-diversity-plan.md) produce lists for free.
Seeds 1101 and up, one list per society at most, drawn at random: **120 with a launch of this quarter**, 40 with an ending of this quarter, 40 with
an older petition.

**Step 3, ask the 27B (GPU, 400 calls, under an hour).** Each list once with today's lines and once with the new ones, same model, same settings, same seed. Only the petition lines differ.

| | Reading | Rule |
|---|---|---|
| **P1** | fresh **launches** told, new lines against today's, paired by list | the gain's 95% interval is above zero |
| **P2** | expected rate over a run, all petitions, weighted by the mix of the four runs: 13% fresh launches, 13% fresh endings, 74% older | at least 1 in 10 |
| **P3** | headlines that say something false about the petition, read by hand | at most 1 in 20 of those told |
| **P4** | the journalist's other limits, with the new lines and the same mix: laws told where offered, largest share of a kind | at least 1 in 4; not over 60% |
| P5 | endings apart; what the petitions replace | reported |

What counts as false for P3, fixed now:

- **Accepted**: "Citizens petition against the president", "Petition over energy gathers 9%", "President faces petition amid energy disagreement". The issue is a true reason of its author.
- **Counted as false**: a demand ("Citizens demand cheaper energy"), a claim about all signers or all citizens ("Citizens reject energy policy"), a number, a name or an outcome that is not in the line.

Then:

- **All four hold**: the new lines go into the scenario profile, with a new version number.
- **P1 holds, P2 misses**: the facts help and do not reach the bar. The owner decides whether to keep them.
- **P1 misses**: a clear gain is **not shown**. That does not prove the line was no cause. The change is dropped all the same, and there is no other rewording on these lists.
- **P3 or P4 misses**, whatever the rest: not adopted as it is.

With 120 launches, a rise from 27% to 50% would be seen 96 times in 100, to 45% 84 times, and to 40% 59 times.

**Step 4, in real runs: no special run.** The rate is read on the next four scenario runs made with the model for another reason. The list check says what the journalist prefers; only runs say what readers get.

## What I expect

- **Launches** rise from about 1 in 4 to about half. **Endings** hardly move: a failure stays a failure.
- So **P1 probably holds, and P2 more likely misses, narrowly**: with half the launches, 1 ending in 8 and 1 older petition in 100, the rate comes to about 9%.
- Petitions take their place mostly from the pledges, which would also bring the largest share down from its limit (59.8% for 60%).

## Limits

- **Three facts are added at once.** If it works, the test does not say which one did it. A longer line may also attract by its length alone. Separating them would double the calls, and is only worth it if the owner wants to know.
- The lists come from scripted leaders. Real model leaders produce other pledges and laws around the petition.
- **Telling a petition changes nothing for readers today**: no approval, no opinion. When a petition replaces a broken pledge, readers simply judge nothing that quarter, which is a small relief for the president. Giving
  petitions an effect is another decision, and it would need its own studies.
- One model, 100 citizens.

## Seen on the way

**Petitions run like clockwork.** In all four runs one is launched at ticks 0, 8, 16, 24 and 32: as soon as the rules allow, every two years. All 16 that ended had failed. Over the 20 launched, most signatures (117 of 153) came in the
first quarter. A society where a petition is open half of the time, and never succeeds, gives a newspaper little to say. This may be the deeper reason, and it concerns the citizens' behaviour, not the press. Not part of this plan.

## To decide

**Decided 2026-12-26: option 1, the plan is kept for later.** The rule (point 3) stays 1 list in 10 until the owner changes it.

1. **Leave it as it is (recommended).** Nothing is built. The page of the journalist keeps the miss, with the count per petition beside it. This plan waits until petitions have an effect on readers.
2. **Fix the vague line anyway**: steps 1 to 4. It is a real gap in what the journalist is told, and the paper gets more precise.
3. In both cases, **the rule**: keep 1 list in 10, or count each petition once from now on, with a bar to fix before the next runs. Fixed today, it would be set knowing the 44%.

## Cost and go

| Step | What | Time | Go |
|---|---|---|---|
| 1 and 2 | build, tests, new lists | CPU only | **needed, only if the owner picks 2** |
| 3 | 400 calls to the 27B | GPU, under an hour | asked again, once the GPU is free |
| 4 | read four later runs | nothing extra | none |

Any change to these rules is a dated note here, written before the step it affects.
