# Does the journalist tell varied stories, and does it make societies alike?

> **status:** done, 2026-12-26. **The press does not make societies end up more alike** ([stage 1](#stage-1-results-2026-12-26), confirmed with a
> [corrected editor](#stage-1-again-with-a-corrected-editor-2026-12-26)). **The journalist passes the variety limits, at the very edge**: 59.8% pledges for a limit of 60%
> ([stage 2](#stage-2-results-2026-12-26)). Both owed measures are closed and the journalist stays on. Stage 3 is not needed.

The model journalist is on in the `scenario` profile since version 16, by the owner's call. When this plan was written, [its page](press-news-attention.md) said two measures
were still owed:

1. **Variety.** Over a run, does it tell different stories, or always the same one?
2. **Alikeness.** Do societies with this press end up more alike than societies without it?

## In short

- They are two different questions, and they need different runs. Variety is about the model's choices, so it needs the model: **four runs**.
  Alikeness is about chance between societies, so it needs hundreds of runs: **the CPU, with scripted leaders and a scripted editor**.
- Ten runs with the press against ten without, on the model, would take about 18 hours and could only see a difference of **about a third**. That is
  why the plan does not ask for them.
- Neither answer turns the journalist off by itself. The owner decides.

## What the studies say

| Question | Finding | Read in | What it means here |
|---|---|---|---|
| How to measure how varied a news agenda is? | With Shannon's entropy, raw or normalised, rather than a concentration index | [Boydstun, Bevan and Thomas, 2014](https://core.ac.uk/download/43712184.pdf), search summary only (the page refused the download) | entropy is the variety measure below |
| Are real newspapers varied? | Not very: the agenda is "skewed", with few issues reaching and staying on the front page of the New York Times | Boydstun, *Making the News*, search summary of the publisher's page; no figure found | an uneven choice is not a fault in itself |
| Do real newspapers prefer broken promises? | Yes: "between 1.5 and 2 times more about broken than fulfilled promises", four countries | [Müller, 2019 thesis](https://tara.tcd.ie/handle/2262/86085), search summary of the abstract | a journalist that likes the pledge story is plausible. It says nothing on pledges against laws or petitions |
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
| 4 | 55 to 57% | 15 to 18% | 1.0 bit |
| 10 | 30 to 34% | 10 to 11% | 0.5 to 0.9 |
| 30 | 16 to 18% | 6% | 0.2 to 0.6 |
| 100 | 9 to 10% | 3 to 4% | 0.1 to 0.4 |

"Distance" is the project's own measure ([divergence test](plan-scenarios-v1.md)): how far apart two runs are, year by year, on eight readings (legitimacy,
number of parties, turnout, spread of opinions and so on). It is read here over the **last third of the years**, where the societies end up: two runs of one seed
start nearly the same, and the first years would hide a difference. For scale: societies led by
`conviction` leaders are 18% further from each other than societies led by `median` ones.

## Stage 1: alikeness (CPU, about 11 minutes)

**Runs.** `scenario` profile, forum off, 8 years, 100 citizens, 15 seats. Seeds **601-1000**, never run (the pilot stopped at 600). Two leader scripts, read separately: `conviction` (acts
on their own views) and `median` (follows the public). Four editors, 3,200 runs:

| Editor | What it runs | Why |
|---|---|---|
| none | no press at all | the comparison |
| like27b | picks as the 27B did on its 84 answers: a weight per kind of story, and one for the newest | **the owed measure** |
| random | any story of the list, evenly | the most varied editor |
| pledge | the pledge whenever it is listed, otherwise the newest story | the most repetitive editor |

**Readings.** Each comparison is paired by seed. Distances are standardised over the four editors together. The 95% interval comes from redrawing the seeds 1,000 times.

| | Reading | Bar |
|---|---|---|
| **D1** | distance between societies over the last third of the years, like27b against none | 10% |
| **D2** | spread of opinions inside a society in the last year, like27b against none | 5% |
| D3 | D1 and D2 for pledge against random: does the editor's variety matter at all? | same bars |
| D4 | labels and their entropy, share of runs in the plausible band, seeds with other winners, kinds told; D1 over all years | reported, no verdict |

**Verdict**, for each reading and each script:

- **matters**: the difference reaches the bar, and the interval does not contain zero;
- **too small to matter**: the whole interval is inside the bar;
- **unclear**: anything else.

**D1 alone answers "do societies end up more alike?"** Its two verdicts, one per script, combine so:

- one or both "matters": **the press matters**, and the page says under which script and in which direction;
- both "too small to matter": **the press does not matter**;
- otherwise: **unclear**. No seeds are added afterwards.

D2 answers another question, whether the citizens **inside** a society end up closer to each other. It has its own verdict, combined the same way, and never changes D1's.

The bars are choices, not findings: 10% is a bit over half of what changing the leader script does. With 400 seeds, chance alone should stay near 5% on D1.

**Check first.** No fallback in any run, and 3,200 runs present. Otherwise the reading script stops before any result. The commit the runs were made from is written beside them.

**Why compare with "no press" at all.** The project's rule is to compare runs with each other, never with a control arm. That holds for judging what one run does. Here the
question itself is "than without", so each group is measured for its own diversity, and the two diversities are compared. **This is an exception to the rule, and it is the
owner's to grant**: a go on stage 1 grants it for this plan only. Without it, D3 (two editors, both with a press) is what remains.

### Stage 1, results (2026-12-26)

3,200 runs in 11 minutes, no fallback, code at `a4e829c3`. The owner's go covered the comparison with "no press". All figures come from `stage1/READINGS.txt`.

| | `conviction` leaders | `median` leaders | Verdict |
|---|---|---|---|
| **D1**, distance between societies, like27b against none | -1.1% [-2.2, +0.1] | -0.2% [-1.7, +1.1] | too small to matter, twice: **the press does not matter** |
| **D2**, spread of opinions inside a society, like27b against none | -0.7% [-0.8, -0.6] | -0.8% [-0.9, -0.7] | too small to matter |
| D3, distance, pledge against random | +0.1% [-1.0, +1.2] | -0.6% [-1.7, +0.6] | too small to matter |
| D3, spread, pledge against random | +0.7% [+0.6, +0.8] | +1.0% [+0.9, +1.1] | too small to matter |

- **Societies do not end up more alike.** The bar was 10%. The whole interval stays within about 2%.
- **Citizens of one society end up a little closer to each other.** The effect is real, since the interval excludes zero, and tiny: under 1%, for a bar of 5%.
- **The editor's variety does not change this.** One that always tells the pledge and one that picks evenly give the same distances. So the variety measured in stage 2 is a
  question of realism, not of results.
- **The press still changes some elections.** The list of presidents differs from the same society without a press in 82 of 400 seeds (`conviction`) and 69 of 400 (`median`). It changes
  who wins in some societies without pushing them all the same way.
- The labels, their entropy (0.75 against 0.75 bits, 0.97 against 0.96) and the share of plausible runs (82% against 81%, 72% against 74%) barely move.

All three predictions held. The limits below apply in full: scripted leaders, and a scripted editor that copies the 27B on one society. It told scandals 8% of the time, against 6% in the 84 answers.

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

V1 and V2 are the journalist's existing limits, kept as they are: over 60% is a miss. **A miss is more likely than a pass**: the 84 answers gave 63%.
With 112 choices the share is known to about 9 points either way, and the page says so beside the verdict.

**These four runs say nothing on alikeness**: chance alone moves four against four by more than half. Their winners, recalls and labels are listed without conclusion.

**Back to stage 1.** The scripted editor is drawn 20,000 times on **the lists the four runs really offered**. If the 27B's share of any kind, or of the newest story, falls outside what 95% of those draws give
(for all these shares together, see the note below),
it was not a good copy. Its weights are then refitted on the four runs and stage 1 is run again on the same seeds. Both results are reported.

**Note of 2026-12-26, before any of these runs.** The plan first said "95%" for each share taken alone. With seven shares, a perfect copy would then fail about one time in four by
chance. The 95% now holds for all of them together. The rest is unchanged. A **choice** is an edition with at least two stories to pick from; a run cut short is continued from its last checkpoint.

### Stage 2, results (2026-12-26)

Four runs, 49 to 65 minutes each, code at `e95e512d`, same settings and same server image (`run_metadata.json`). The owner paused between seeds 12 and 13
to use the GPU for something else. 122 choices. All figures come from `stage2/READINGS.txt`.

| | Seed 11 | Seed 12 | Seed 13 | Seed 14 | Verdict |
|---|---|---|---|---|---|
| **V0**, fallbacks | 0 | 0 | 0 | 0 | pass |
| **V1**, kinds told | 4 | 3 | 3 | 4 | pass |
| Pledges, of the choices | 15 of 30 | 16 of 32 | 25 of 31 | 17 of 29 | |
| **V2**, pledges, four runs together | | | | | **59.8%** (73 of 122), known to about 9 points either way: pass, limit 60% |
| V4, issues covered (even draw: median, 95% range) | 7 (8, 6 to 9) | 9 (7, 5 to 9) | 6 (6, 5 to 6) | 7 (8, 6 to 10) | reported |
| V4, longest streak (even draw: median, 95% range) | 5 (3, 2 to 7) | 4 (3, 2 to 6) | 6 (3, 2 to 6) | 4 (3, 2 to 6) | reported |

- **V2 passes by one story.** 74 pledges would have been a miss. Read it as "at the limit", not as "varied".
- **It depends on the society.** Pledges are 50 to 59% of the choices in three runs and 81% in seed 13.
- **It is less varied than an even draw.** Entropy 1.37 bits, against 1.66 to 1.88 for even draws from the same lists; the most told kind of an even draw has 32 to 42%.
- **It covers as many issues as an even draw.** Its **streaks on one subject look a little longer**: each run is inside its own range, but all four are above the median. Added up they make 19, against a
  median of 14, and about 4% of even draws reach that. This sum was computed after seeing the results, and is not in `READINGS.txt`: a hint, not a finding.
- **V5, told out of the lists that offered it**: pledge 73 of 121, law 38 of 94, petition 7 of 119, scandal 4 of 22, coalition split 0 of 1. The newest story: 114 of 122.
- **Petitions miss an older rule.** V1 and V2 are the two limits this plan kept. [The journalist's page](press-news-attention.md) also asks for two others: petitions at least 1 time in 10 when offered, and
  laws 1 in 4. Petitions make 7 of 119 (5.9%): **a miss**, where the 84 answers had 10.7%. Laws make 38 of 94 (40%): held, where the 84 answers had 24.6%.

Listed without conclusion, as planned: all four runs are labelled `alternation` and in the plausible band, and none had a recall. Presidents elected: 73, 20, 43 (seed 11); 85, 54, 96 (seed 12); 66, 66, 22
(seed 13); 44, 30, 30 (seed 14).

**Stage 1's scripted editor was not a good copy.** On the same lists, the 27B told laws 38 times (copy: 13 to 32) and the newest story 114 times (copy: 93 to 111). The other kinds were inside.
So stage 1 was run again.

### Stage 1 again, with a corrected editor (2026-12-26)

The weights were refitted on the 122 choices, by the same method. Against an even draw:

| | pledge | petition | law | scandal | newest |
|---|---|---|---|---|---|
| First copy (84 answers, one society) | 1.67 | 0.29 | 0.53 | 3.97 | 5.88 |
| Corrected copy (122 choices, four societies) | 1.76 | 0.29 | 1.71 | 1.79 | 17.21 |

The corrected copy matches the four runs on every line. That is a check of the fit, not a test: they are the runs it was fitted on.

Same seeds, 3,200 runs, no fallback, simulation code unchanged. The 2,400 runs of the other three editors came out identical to the first time, as they should. like27b against none:

| | `conviction`, first | `conviction`, corrected | `median`, first | `median`, corrected | Verdict |
|---|---|---|---|---|---|
| **D1**, distance between societies | -1.1% [-2.2, +0.1] | -1.3% [-2.4, -0.1] | -0.2% [-1.7, +1.1] | +0.2% [-1.2, +1.7] | too small to matter: **the press does not matter** |
| **D2**, spread of opinions inside a society | -0.7% [-0.8, -0.6] | -0.9% [-1.1, -0.8] | -0.8% [-0.9, -0.7] | -1.2% [-1.3, -1.2] | too small to matter |

- **The answer does not change.** With `conviction` leaders the interval now just excludes zero: societies may end up about 1% more alike, for a bar of 10%.
- Citizens of one society end up about 1% closer to each other: slightly more than first measured, still far from the bar of 5%.
- The list of presidents differs from the same society without a press in 83 and 65 of 400 seeds (82 and 69 the first time).
- The labels, their entropy (0.78 against 0.75 bits, 0.99 against 0.96) and the share of plausible runs (83% against 81%, 72% against 74%) barely move. D3 is unchanged, and D1 over all years stays under 1%.
- Scandals are now 4% and 5% of the stories (8% before). The weakest part of the first copy, its taste for scandals, did not carry the result.

**By the table below**: alikeness does not matter and variety passes, so both measures are closed and the journalist stays on.

## Stage 3, not recommended: alikeness on the model

Ten seeds with the press and ten without: about 18 hours. It would only see a difference of about 30 to 34% (table above), nearly twice what changing the leader script does. It is worth asking
only if stage 1 says "matters" and the owner wants to know whether model leaders, who see their approval, soften or strengthen it.

## What follows

| Alikeness (stage 1) | Variety (stage 2) | Then |
|---|---|---|
| does not matter | passes | both measures are closed and the journalist stays on |
| does not matter | misses | the repetition is dull but harmless: the journalist stays on, "improve later" stays on the list |
| matters, more alike | either | the owner decides: keep, lower the readers' reactions, or turn off |
| matters, less alike | either | reported; nothing to fix |
| matters, in opposite directions | either | reported as it is; the owner decides |
| unclear | either | reported as unclear; the owner decides whether it is worth more runs |

If D2 matters, whatever D1 says, it is reported to the owner as a separate finding: "the press brings the citizens of one society closer" (or further apart).

## What I expect

- **D1**: too small to matter, slightly more alike if anything. **D2**: 0 to 4% less spread, as in the 390 runs of the reader test, so under the bar.
- **D3**: too small to matter. If so, the variety of the stories is a question of realism, not of results.
- **V1** passes. **V2** a narrow miss. Entropy below the even draw, about 1.3 to 1.6 bits.

**What came out.** D1, D2 and D3 as expected. V1 passed, and V2 was a narrow pass where I expected a narrow miss. Entropy was at the low end (1.37).

## Limits

- Leaders never read the story, in either stage: it is not in their briefing. They feel it only through approval, legitimacy and votes. The model's leaders see those figures and may
  react, the scripted ones do not. An effect through the leaders would be missed by stage 1.
- The first scripted editor copies a taste measured on **one society**, the corrected one on four. Confidence votes were on no list of either, and a coalition split on one list of the four runs: both get a neutral weight.
- **The first editor's taste for scandals is its weakest part**: the largest weight of any kind of story, from 6 answers on 2 lists. In the trial it told scandals 13% of the time, against 6% in the 84 answers, because those
  runs had more of them. A scandal costs the president approval, so an effect may come from there: the kinds told are printed beside each result.
- One model, 100 citizens, 8 years, half the citizens reading, one size of reaction.
- Variety counts kinds and issues, not wording. Headlines are written and logged, but nobody reads them in the simulation.

## Stop rules

- Stage 2 only on the owner's go, and never while another session uses the GPU. Stop it on more than one fallback in a run.
- Any change to these rules is a dated note here, written before the run it affects.

## Material

Outside the repo, in `polity-runs/bench/press/diversity/`: `pilot.py` and `size.py` (chance alone, `SIZING.txt`), `fit.py` and `variety.py` (the 27B's taste, `VARIETY.txt`),
`run.py` and `read.py` (stage 1, **ready**). They were tried on 5 pilot seeds (401-405) for time and errors: 40 runs, no fallback, about 2.4 seconds each.
That trial's comparisons were not looked at.

`stage1b.sh` and `stage1b.py` (stage 1 again, `stage1b/`).

`stage2.sh` and `read2.py` (stage 2, `stage2/`). The launcher was rehearsed with stand-ins for the server, the GPU and the runs: it stops on a second fallback or a crash, then continues where
it stopped. The reading script was tried on the run of 2026-12-25 and gives back its known figures (pledge 27 of 28). `check2.py` compares its reading of the lists with the journal on three scripted runs,
for all six kinds of story.

SHA-256, first 12 characters: `run.py` aaa28baa0fe3, `fit.py` c1e8e7832f44, `stage2.sh` 6c0b367adc01, `read2.py` 4df22ea20929, `read.py` 0ea2f1afd646, `stage1b.py` 952b70b06f35, `stage1b.sh` 9d6f7fe87899, `scripted_tip.py` b35557b50429, the 84 answers
(`news-late-check/answers.jsonl`) 901bd9098dab.
