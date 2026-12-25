# What a news story does to its readers: attention

> **status:** proposal, written 2026-12-25 for the owner's approval. Nothing here is built. Follows [ADR-046](../../adr/ADR-046-press-and-places-proposed.md) and the free journalist (#1271).

**The proposal in one line.** When the paper runs a story on an issue, its readers weigh that issue more until the next story. Their
opinions do not move, and nothing says whether the news is good or bad for the president.

## Why

The journalist can only choose between dates of one number, the distance from the pledge, and left free it always runs the
latest. In a 120-call look at real 27B runs (2026-12-25, exploratory, outside the repo) it was offered the year's real events instead:
it ran 7 or 8 subjects out of 8. But only the pledge distance reaches the vote today, so those stories would change nothing.

## What the studies say

| Question | Finding | Read in | What it means here |
|---|---|---|---|
| Does coverage move attention? | Yes: mean correlation 0.49 between news and public agendas, 67 studies, 1972-2015. A correlation, so not a dose | [Luo and others, 2019](https://www.semanticscholar.org/paper/A-Meta-Analysis-of-News-Media%E2%80%99s-Public-Effects,-Luo-Burley/0ddfe4d00699da17ababe5582dacf09690d1acc0), search summary of the abstract | the direction is well supported |
| How much, when assigned at random? | Posts on the policy area rose 19.4% on day 1. Over the week, the rise was 62.7% of an average day's posts, or 10.4% of the week's | [King, Schneer and White, 2017](https://www.parkindymedia.org/wp-content/uploads/2021/07/Science-king171110.pdf), full text | small, from a few small outlets. It counts posts, not the weight people give an issue |
| How long? | About zero on average by day 6. Survey studies find spans of about 1 to 8 weeks | King and others; the spans are from [search summaries](https://www.academia.edu/49871012/Agenda_Setting_Effects_of_Television_News_Coverage_and_the_Effects_Decay_Curve) | **shorter than one tick** (a quarter): attention should not pile up |
| Does attention change how leaders are judged? | **Disputed.** Four famous cases show "little evidence of priming". A later paper finds "clear evidence" in six national elections. A preregistered replication found nothing significant | [Lenz, 2009](https://ideas.repec.org/a/wly/amposc/v53y2009i4p821-837.html); [Matthews, 2019](https://www.cambridge.org/core/product/EFBF48589A54EA3002A643F40F7A5094); [Kobayashi and others, 2017](https://www.cambridge.org/core/journals/journal-of-experimental-political-science/article/media-priming-effect-a-preregistered-replication-experiment/3079F303E8022B00B275297E66D6EAC3); abstracts only | the weakest link. "No effect" is a realistic result |
| Do voters punish attacks on the rules? | A candidate who takes an undemocratic position loses about 11.7% of their vote share | [Graham and Svolik, 2020](https://cpb-us-w2.wpmucdn.com/campuspress.yale.edu/dist/6/1038/files/2020/06/Graham-and-Svolik-2020-APSR.pdf), full text | that is judgement, which attention does not cover (see Limits) |

## The mechanism

1. **Who.** The same readers as today: half the citizens (`press_reach` 0.5), fixed for the run. The sitting president is left out, because
   their own weights are used to measure the pledge distance and draft bills.
2. **What.** The story's issue takes a share, the **step**, of the weight it does not already have; the others shrink in proportion (`raise_salience`,
   the campaigns' rule). A story on two issues splits the step.
3. **How long.** Until the next story, then readers go back to their own weights. So coverage cannot make single-issue citizens, which
   lasting campaigns did (OBS-036).
4. **Where it counts.** Wherever a citizen's weights are read: the ballot, approval, pressure on the president, the citizens' chamber and the
   party leaders' positioning rules when they are on. No vote rule changes.

| Story | Issue it raises |
|---|---|
| a law passed, rejected, sent back or blocked | the bill's issues |
| a party leaving the government | the issues it left over |
| the pledge | the issue where the president stands furthest from it |
| a change to the rules, a petition | direct democracy: an approximation |
| a scandal | none: it has no issue |

**The step** is the one number to set, and no study gives it. An average issue holds 5% of a citizen's attention.

| Step | An average issue goes from 5% to | |
|---|---|---|
| 0.02 | 7% | nearest to the experiment's size |
| **0.05** | 10% | proposed: this is the country's only newspaper |
| 0.15 | 19% | a campaign's step in the model profiles; the upper test |

In this version the pledge distance no longer costs the president votes directly (`press_weight` 0). Otherwise two effects would be mixed.

## The test (CPU, no model)

Rule-only `scenario` profile, 30 years, seeds 1-30. Scripts play the editor: one free to test many times before any model is asked.

| Arm | Editor |
|---|---|
| Off | no press |
| Watchdog | rule changes first, then petitions, government break-ups, laws, the pledge |
| Law reporter | the latest law or rejected bill, else the pledge |
| Placebo | an issue drawn at random |

The three editors run at each of the three steps: 10 arms, 300 runs.

**Main measure: does it change who wins?** At each presidential election the same voters choose among the same candidates twice, with and
without the story's attention. Comparing two whole runs would not do: any small change sends a run elsewhere, so they would differ anyway.

| | Measure | Bar |
|---|---|---|
| M1 | elections where the winner differs with and without the attention, at step 0.05 | **at least 10%**: attention matters |
| M2 | on the Watchdog's runs, elections where the Law reporter's story would give another winner | **at least 10%**: the choice of story matters |
| M3 | M1 for the Watchdog minus M1 for the Placebo | reported: is news different from noise? |
| M4 | change in the president's share of first choices, by subject | reported |
| M5 | after a story, how far policy on that issue moves toward the median citizen in a year, against the Placebo | reported |
| M6 | how often a president's pledge distance shrinks the year after a pledge story, against the Placebo | reported: the project's central question |

**Check first.** Readers' weight on the story's issue must rise by exactly the step, non-readers' not at all, and step 0 must reproduce the Off arm.

**Guards**, at step 0.05 against Off: average turnout within 0.03; at most 3 fewer runs of 30 in the plausibility band; the median citizen's top
issue at most 30% of their attention. The three [realism readings](realism-targets.md) are reported.

**What follows**

| M1 | M2 | Then |
|---|---|---|
| passes | passes | the owner decides on a 27B run with the free journalist |
| passes | misses | attention is kept as an option; a script is enough, no model |
| misses at 0.05, passes at 0.15 | | reported as "only at a campaign's strength"; not adopted |
| misses at every step | | closed as "built, not adopted" |

The bars are my proposals: "one election in ten" is a choice about what is worth a mechanism, not a significance test.

## What I expect

Probably a small effect. An earlier test of attention alone (step 0.05, lasting, pledge stories only) changed nothing readable about who
lost office: +0.10 and +0.07 offices lost per run, p = 0.51 and 0.75 (ADR-046, test 2). Here M1 is a finer measure and the subjects are wider,
but attention also fades. M5 and M6 should move little: a scripted president does not read the paper, so only votes and pressure can reach them.

## Limits

- **Attention is not blame.** Readers told that the president wants to be harder to remove would weigh direct democracy more, then
  compare candidates on it. They would not punish the attempt itself, which Graham and Svolik find real voters do. That needs the
  judgement option, a separate decision.
- **A scandal story does nothing here.** An editor who runs one gives up that tick's influence.
- **One paper.** No competition, no owner, no silencing: the press-freedom sign is not covered.
- **Narrow evidence.** Most of it is American, and some was read only as an abstract or a search summary (see the table).

## To approve

1. **Step** 0.05 as the main value, with 0.02 and 0.15 beside it.
2. **Attention lasts one tick**, with no build-up.
3. **`press_weight` 0**: the pledge distance stops costing votes directly in this version.
4. **The two bars** at 10%.
