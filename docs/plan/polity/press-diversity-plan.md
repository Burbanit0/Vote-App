# Does the journalist tell varied stories, and does it make societies alike?

> **status:** plan, written 2026-12-26, before any of its runs. Stage 1 needs only the CPU (about 6 minutes). Stage 2 needs the GPU (about 3 h 30) and
> the owner's go. Stage 3 is described and not recommended.

The model journalist is on in the `scenario` profile since version 16, by the owner's call. [Its page](press-news-attention.md) says two measures are
still owed:

1. **Variety.** Over a run, does it tell different stories, or always the same one?
2. **Alikeness.** Do societies with this press end up more alike than societies without it?

## In short

- They are two different questions, and they need different runs. Variety is about the model's choices, so it needs the model: **four runs**.
  Alikeness is about chance between societies, so it needs hundreds of runs: **the CPU, with scripted leaders and a scripted editor**.
- Ten runs with the press against ten without, on the model, would take about 18 hours and could only see a difference of **about a quarter or more**. That is
  why the plan does not ask for them.
- Neither answer turns the journalist off by itself. The owner decides.

## What the studies say

| Question | Finding | Read in | What it means here |
|---|---|---|---|
| How to measure how varied a news agenda is? | With Shannon's entropy, raw or normalised, rather than a concentration index | [Boydstun, Bevan and Thomas, 2014](https://core.ac.uk/download/43712184.pdf), search summary only (the page refused the download) | entropy is the variety measure below |
| Are real newspapers varied? | Not very: the agenda is "skewed", with few issues reaching and staying on the front page of the New York Times | Boydstun, *Making the News*, search summary of the publisher's page; no figure found | an uneven choice is not a fault in itself |
| Do real newspapers prefer broken promises? | Yes: 1.5 to 2 times more on broken than on kept ones, 22 newspapers, about 430,000 statements | [Müller](https://www.ucd.ie/connected_politics/blog/newspapersfocusatleasttwiceasmuchonbrokenthanonfulfilledpromises), search summary only | a journalist that likes the pledge story is plausible. It says nothing on pledges against laws or petitions |
| Do AIs repeat themselves? | Yes: "often remains limited in diversity compared to that produced by humans", 23 open models | [Davey and others, 2026](https://www.alphaxiv.org/abs/2610.16755), abstract | expect less variety than an even draw |
| Does losing a shared paper pull voters apart? | A little: split-ticket voting "decreased by 1.9%" where a local paper closed | [Darr, Hitt and Dunaway, 2018](https://news.syr.edu/wp-content/uploads/2025/10/Darr-Hitt-Dunaway-Newspaper-Closures-jqy051.pdf), abstract | a shared paper may hold people together, and the effect is small |
| Does one shared medium make a simulated society uniform? | It depends on its strength: weak messages are "efficient in producing cultural homogeneity", strong ones build up diversity | [González-Avella and others, 2007](https://arxiv.org/abs/0705.1091), abstract | our press is weak, so expect **slightly more alike**. It is another kind of model: a direction, not a size |

The last two are about people **inside** one society. I found no study on whether a press makes separate societies resemble each other, which is the
question here. So both are measured, and only a guess is given for the second.

## What is already known

- **On 28 lists taken from one society** (84 answers, [petition check](press-news-attention.md)), the 27B ran the president's pledge 63% of the time, laws 20%, petitions 11%
  and scandals 6%. Its entropy is 1.47 bits. An even draw from the same lists gives about 1.65 bits and a top share of 38%.
- Its strongest habit is **the newest story**: 67 of 84.
- Its last full run (2026-12-25) told the pledge 27 times out of 28, but on the old list. It does not count here.
- **How far chance alone goes.** 600 runs were made for this plan **with the press off** (8 years, seeds 401-600, three leader scripts), then cut into pairs of
  groups at random. The table gives what 95% of those differences stay under:

| Runs in each group | Distance between societies | Spread of opinions in the last year | Entropy of the labels |
|---|---|---|---|
| 4 | 44 to 48% | 15 to 18% | 1.0 bit |
| 10 | 24 to 29% | 10 to 11% | 0.5 to 0.9 |
| 30 | 13 to 16% | 6% | 0.2 to 0.6 |
| 100 | 7 to 9% | 3 to 4% | 0.1 to 0.4 |

"Distance" is the project's own measure ([divergence test](plan-scenarios-v1.md)): how far apart two runs are, year by year, on eight readings (legitimacy,
number of parties, turnout, spread of opinions and so on). For scale, two different leader scripts differ by 17%.

## Stage 1: alikeness (CPU, about 6 minutes)

**Runs.** `scenario` profile, forum off, 8 years, 100 citizens, 15 seats. Seeds **501-700**, unused so far. Two leader scripts, read separately: `conviction` (acts
on their own views) and `median` (follows the public). Four editors, 1,600 runs:

| Editor | What it runs | Why |
|---|---|---|
| none | no press at all | the comparison |
| like27b | picks as the 27B did on its 84 answers: a weight per kind of story, and one for the newest | **the owed measure** |
| random | any story of the list, evenly | the most varied editor |
| pledge | the pledge whenever it is listed | the most repetitive editor |

**Readings.** Each comparison is paired by seed. Distances are standardised over the four editors together. The 95% interval comes from redrawing the seeds 1,000 times.

| | Reading | Bar |
|---|---|---|
| **D1** | distance between societies, like27b against none | 10% |
| **D2** | spread of opinions inside a society in the last year, like27b against none | 5% |
| D3 | D1 and D2 for pledge against random: does the editor's variety matter at all? | same bars |
| D4 | labels and their entropy, share of runs in the plausible band, seeds with other winners | reported, no verdict |

**Verdict**, for each reading and each script:

- **matters**: the difference reaches the bar, and the interval does not contain zero;
- **too small to matter**: the whole interval is inside the bar;
- **unclear**: anything else.

The bars are choices, not findings: 10% is a bit over half the gap between two leader scripts. If the two scripts disagree, both are reported and nothing is concluded for "the press".

**Check first.** No fallback in any run, and 1,600 runs present. Otherwise stop.

**Why compare with "no press" at all.** The project's rule is to compare runs with each other, never with a control arm. That holds for judging what one run does. Here the
question itself is "than without", so each group is measured for its own diversity, and the two diversities are compared.

## Stage 2: variety (GPU, four runs, about 3 h 30)

**Runs.** The `scenario` profile as it is, forum off, 8 years, 100 citizens, 15 seats. Seeds **11, 12, 13, 14**. Qwen3.8-27B IQ3_S on
llama-server, set up as for the journalist's first run (54 minutes; four seeds without the press took 3.2 h). Prompts logged. About 28 choices per run, so about 112.

| | Reading | Rule |
|---|---|---|
| **V0** | calls that fell back to the newest story | at most 1 per run |
| **V1** | kinds of story told | at least 3 in each run |
| **V2** | share of the most told kind, four runs together | at most 60% |
| V3 | entropy of the kinds, against 2,000 even draws from the same lists | reported |
| V4 | issues covered, and the longest streak of the same kind on the same issue, against the same draws | reported |
| V5 | each kind: times told out of times offered, and how often the newest | reported |

V1 and V2 are the journalist's existing limits, kept as they are. **V2 will be close**: from the 84 answers I expect 56 to 71%, so a miss is more likely than a pass.
With 112 choices the share is known to about 9 points either way, so between 51 and 69% the result is read as **"at the limit"**, not as a pass or a miss.

**These four runs say nothing on alikeness**: chance alone moves four against four by almost half. Their winners, recalls and labels are listed without conclusion.

**Back to stage 1.** If V2 falls outside 56 to 71%, the scripted editor was not a good copy. Its weights are then refitted on the four runs and stage 1 is run again on the
same seeds, both results being reported.

## Stage 3, not recommended: alikeness on the model

Ten seeds with the press and ten without: about 18 hours. It would only see a difference of about 24 to 29% (table above), more than what separates two leader scripts. It is worth asking
only if stage 1 says "matters" and there is a reason to think that model leaders react to the press more than scripted ones.

## What follows

| Alikeness (stage 1) | Variety (stage 2) | Then |
|---|---|---|
| too small to matter | passes, or at the limit | both measures are closed and the journalist stays on |
| too small to matter | misses | the repetition is dull but harmless: improve it when there is time |
| matters, more alike | either | the owner decides: keep, lower the readers' reactions, or turn off |
| matters, less alike | either | reported; nothing to fix |
| unclear | either | 400 more seeds (701-1100) once, about 11 minutes, then report whatever comes out |

## What I expect

- **D1**: too small to matter, slightly more alike if anything. **D2**: 0 to 4% less spread, as in the 390 runs of the reader test, so under the bar.
- **D3**: too small to matter. If so, the variety of the stories is a question of realism, not of results.
- **V1** passes. **V2** at the limit. Entropy below the even draw, about 1.3 to 1.6 bits.

## Limits

- Stage 1's leaders do not react to the story, unlike the model's, who read it in their briefing. An effect through the leaders would be missed.
- The scripted editor copies a taste measured on **one society**. Confidence votes and coalition splits were on none of its lists: they get a neutral weight.
- One model, 100 citizens, 8 years, half the citizens reading, one size of reaction.
- Variety counts kinds and issues, not wording. Headlines are written and logged, but nobody reads them in the simulation.

## Stop rules

- Stage 2 only on the owner's go, and never while another session uses the GPU. Stop it on more than one fallback in a run.
- Any change to these rules is a dated note here, written before the run it affects.

## Material

Outside the repo, in `polity-runs/bench/press/diversity/`: `pilot.py` and `size.py` (chance alone, `SIZING.txt`), `fit.py` and `variety.py` (the 27B's taste, `VARIETY.txt`),
`run.py` and `read.py` (stage 1, **ready**). They were tried on 5 pilot seeds (401-405) for time and errors: 40 runs, no fallback, about 2.4 seconds each.
That trial's comparisons were not looked at. Stage 2's reading script is not written.

SHA-256, first 12 characters: `run.py` aaa28baa0fe3, `fit.py` c1e8e7832f44, `read.py` 0fd331ef7dfa, `scripted_tip.py` b35557b50429.
