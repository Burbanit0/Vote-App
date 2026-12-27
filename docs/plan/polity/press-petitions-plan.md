# Getting petitions told more often

> **status:** plan written 2026-12-26. Nothing is built and nothing was run for it. Building needs the owner's go, and the list check (GPU, under an hour) a second one.

The model journalist told a petition 7 times out of the 119 lists that offered one (5.9%), over four runs of the 27B. [Its page](press-news-attention.md) asks for 1 in 10.

## In short

- **The likely cause: the journalist is not told what the petition is about.** Its line says only "Citizens launch a petition against the president". In 6 of the 11 launches it passed over while
  they were fresh, its own reasoning complains about that.
- **The proposal: give it the missing facts** (the subject, the support so far, what a petition can lead to). No instruction, no quota: the choice stays its own.
- **It may not be enough.** Every petition in these runs failed, and real newspapers ignore most small protests too. I put the chances at about even.
- **It is about realism, not results.** A petition story has no effect on its readers today.

## What the four runs show

Read again from the 27B's answers of 2026-12-26 (seeds 11 to 14, `polity-runs/bench/press/diversity/stage2/`).

| The petition on the list | Told | Offered |
|---|---|---|
| Launched this quarter | 4 | 15 |
| Ended this quarter | 2 | 16 |
| Older than this quarter | 1 | 88 |

1. **Three times out of four, the petition offered is old news.** A petition stays on the list for a year, so each one is counted about four times. Old stories are almost never told, whatever they are: the
   journalist took the newest story 114 times out of 122. So the 1 in 10 can only come from fresh petitions, and it needs **about 35% of them told**, against 19% now (6 of 31).
2. **A launch says too little.** "It's so vague - we don't know what the petition is about", "what's the petition about? The lines don't say". Six of the 11 fresh launches it did not tell got a remark
   like these, and none of the 4 it told. A bill and a pledge name their issue and give figures.
3. **An ending is a failure.** All 16 ended with 3% to 18% of signatures, for 25% needed. The journalist calls them "less dramatic" or "a 'nothing happened' story". That is a fair judgement.

These are the model's own words about its choice. They suggest a cause and do not prove it: hence the test.

## What the studies say

| Question | Finding | Read in | What it means here |
|---|---|---|---|
| How much of citizens' action makes the news? | Little: 11% of 4,582 demonstrations in Brussels reached the evening news of one of two stations | [Wouters, 2013](https://medialibrary.uantwerpen.be/oldcontent/container2608/files/Wouters%20-%20From%20street%20to%20screen.pdf), full text | 1 in 10 is a plausible bar, and 6% is not absurd |
| Or more, in a local paper? | 46% of protests in one American city were covered by at least one of two papers | [Oliver and Maney, 2000](https://users.ssc.wisc.edu/~peoliver/PROTESTS/ArticleCopies/olivermaneyajssep2000.pdf), full text | the rate depends a lot on the place |
| What decides it? | Size first. In Brussels, 4.3% for under 26 people and 51% for over 5,000, other things equal. In the American city, 18% for 1 to 5 people and all 9 protests over 500 | both | **tell the journalist how many signed.** This can also work against small petitions |
| Does the subject count? | Yes: protests about a law under discussion were the most covered | Oliver and Maney, abstract | **tell it the subject** |
| What makes a story, for editors? | Among 15 criteria: conflict, magnitude ("large numbers of people involved or in potential impact"), the power elite, follow-up, bad news ("defeat and loss") | [Harcup and O'Neill, 2016](https://eprints.whiterose.ac.uk/id/eprint/95423/11/WRRO_95423.pdf), full text | **tell it what is at stake**: enough signatures force a confidence vote |

I found no study on how newspapers pick petitions, nor on how an AI does. Demonstrations are the closest case.

## The change

Two lines of the list, nothing else. The figures below are invented examples.

| | Today | Proposed |
|---|---|---|
| Launch | Citizens launch a petition against the president. | Citizens launch a petition against the president. Its author disagrees with them most on energy: the author stands at 0.31, the president at 0.72 (0 is …, 1 is …). 9% of citizens have signed so far; 25% by tick 20 would force a confidence vote. |
| End | The petition against the president ends, signed by 18% of citizens; 25% were needed. | The petition against the president ends, signed by 18% of citizens; 25% were needed to force a confidence vote. The issue on which most signers disagreed most with the president was energy (9 of 18). |

**The subject is real, not invented for the paper.** In runs like these, a citizen launches or signs when the president stands too far from their own views, counted issue by issue with their own
priorities. The subject is the issue that weighs most in that distance. It is written as a disagreement, never as a demand: nobody in the simulation writes the petition's text.

How clear is it? Estimated on the 12 launches where the yearly snapshots allow it: the main issue is 24% to 62% of the **author's** distance, where an even split over 20 issues would give 5%. **Signers**
agree less with each other: their most common issue goes from 1 signer in 6 to half of them. So the ending gives the count, and names no issue when fewer than a third of the signers share one.

**In the code.** The subject is worked out when the petition is launched and when it ends, and written in those two journal events, only when the model journalist is on. Runs without it keep the same journal, byte for
byte. The support so far is counted from the signatures already in the journal.

**Not changed:** the journalist's instructions, the other lines, how long a story stays on the list, and what a story does to its readers.

## What I would not do

| Idea | Why not |
|---|---|
| Ask it to cover petitions, or set a quota | The owner's choice is a free journalist. It would then measure our instruction, not its judgement |
| Take old petitions off the list | The rate would rise from 6% to 19% by itself: a better figure for the same newspaper |
| Lower the bar to 5% | Changing a rule after missing it. If the test misses, the owner can decide it openly |
| Make petitions succeed more often | It would change the citizens to please the newspaper. See "Seen on the way" |

## The test

**Step 1, build (CPU, no model).** The change above, with tests: the subject is the right one, the two lines read as planned, runs without the journalist are unchanged.

**Step 2, new lists (CPU).** Never the 28 lists used so far, nor those of the four runs: this plan was written from them. The scripted leaders of the [diversity plan](press-diversity-plan.md) produce lists for free.
Seeds 1101 and up, one list per society at most, drawn at random: **120 lists with a petition of this quarter** (60 launches, 60 endings) and **40 with an older one**.

**Step 3, ask the 27B (GPU, 320 calls, under an hour).** Each list once with today's lines and once with the new ones, same model, same settings, same seed. Only the petition lines differ.

| | Reading | Rule |
|---|---|---|
| **P1** | fresh petitions told, new lines against today's, paired by list | the gain's 95% interval is above zero |
| **P2** | expected rate over a run: 26% of the fresh rate plus 74% of the older rate, the mix of the four runs | at least 1 in 10 |
| **P3** | headlines that give the petition a cause, a demand or a number that is not in its line, read by hand | at most 1 in 20 of those told |
| P4 | launches and endings apart; what the petitions replace; largest share of a kind; laws told | reported |

- **P1 and P2 hold, and P3**: the new lines go into the scenario profile, with a new version number.
- **P1 holds, P2 misses**: the facts help and do not reach the bar. The owner decides whether to keep them.
- **P1 misses**: the vague line was not the cause. The change is dropped, and there is no other rewording on these lists.
- **P3 misses**, whatever the rest: not adopted as it is.

With 120 lists, a rise from about 20% to 45% would be seen 97 times in 100, and one from 20% to 37% about 3 times in 4. A true rate just at the bar passes P2 one time in two.

**Step 4, in real runs: no special run.** The rate is read on the next four scenario runs made with the model for another reason. The list check says what the journalist prefers; only runs say what readers get.

## What I expect

- **Launches** rise clearly, from about 1 in 4 to about half. **Endings** hardly move: a failure stays a failure.
- Together, about 1 in 3 when fresh, so **P1 more likely holds than not, and P2 is close to even**.
- Petitions take their place from the pledges, which would also bring the largest share down from its limit (59.8% for 60%).

## Limits

- **Three facts are added at once.** If it works, the test does not say which one did it. A longer line may also attract by its length alone. Separating them would double the calls, and is only worth it if the owner wants to know.
- The lists come from scripted leaders. Real model leaders produce other pledges and laws around the petition.
- **Telling a petition changes nothing for readers today**: no approval, no opinion. When a petition replaces a broken pledge, readers simply judge nothing that quarter, which is a small relief for the president. Giving
  petitions an effect is another decision, and it would need its own studies.
- One model, 100 citizens.

## Seen on the way

**Petitions run like clockwork.** In all four runs one is launched at ticks 0, 8, 16, 24 and 32: as soon as the rules allow, every two years. All 16 that ended had failed, most of the signatures (117 of 153) coming in the
first quarter. A society where a petition is always open, and never succeeds, gives a newspaper little to say. This may be the deeper reason, and it concerns the citizens' behaviour, not the press. Not part of this plan.

## Cost and go

| Step | What | Time | Go |
|---|---|---|---|
| 1 and 2 | build, tests, new lists | CPU only | **needed first** |
| 3 | 320 calls to the 27B | GPU, under an hour | asked again, once the GPU is free |
| 4 | read four later runs | nothing extra | none |

Any change to these rules is a dated note here, written before the step it affects.
