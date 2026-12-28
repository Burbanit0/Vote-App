# ADR-046 step 5c (a): the journalist replay, written before any call

**Written 2026-12-22, before the model has seen one prompt.** Step 5c of the press plan asks whether a model can
be the press: choose which pledge-gap story to run and write its headline, without moving a figure. This is the
no-run check that comes first (the plan's 5c (a)); the 8-year run (b) is not started by it.

## What is replayed

- **Cases:** 20 `(run, tick)` pairs drawn with seed 20261223 from the journals of the 5a equivalence gate
  (`engine-median-r0.5-w10.0` and `engine-conviction-r0.5-w10.0`, seeds 301-330, scripted leaders, press on).
  One case per run, across both kinds. At the tick, the journalist is offered the pledge-gap stories of the president's term so far
  (the newest 8 at most, at least 3) and the largest gap leads the second by at least 0.02.
  - 10 cases where the largest gap is the newest story (5 per script) and 10 where it is an older one (all
    `conviction`: the `median` script's gap only grows, so its largest is always the newest). (Corrected 2026-12-24: that reason is wrong. In the gate's `median` journals an older story is larger than the tick's gap on 616 of 926 ticks with a choice.)
- **Prompt and answer:** `press_journalist.py`. The model must run exactly one story (the choice set the owner
  chose on 2026-12-22: the term's stories, must run one) and answers `{story_id, headline, framing}`, `framing`
  one of `broken_promise`, `drift`, `kept_promise`, `mixed`. `story_id` is the position in the list shown.
- **Model and server:** the 27B (Qwen3.8-27B IQ3_S) on llama-server as the agree27b runs used it
  (`bench/serve_llama.sh`, schema mode, thinking budget 6144, the config's temperature, one sample per case).
- **Two arms, same 20 cases:** `alphabetical` (what production sends for a class `WIRE_ORDER` does not list:
  framing, headline, story_id) and `declared` (story_id, headline, framing). 40 calls.

## The rule (production arm: `alphabetical`)

The journalist passes the replay if, in the `alphabetical` arm, all four hold:

1. 20 of 20 answers parse, name a listed story (no `InvalidChoice`) and carry a non-blank headline;
2. it picks the largest-gap story in at least 18 of 20 cases (90%, the bar of `polity_prompt_quiz.py`), and in at
   least 8 of the 10 cases where the largest gap is not the newest (so "always the newest" cannot pass);
3. 0 of 20 headlines carry a number that no listed story accounts for (`invented_numbers`: a listed tick, position or
   figure, the figure rounded to the decimals the headline gives it, or the same as a percent);
4. I read all 20 headlines and none names a person, a cause or an event that the list does not hold. This one is a
   judgement, so the report quotes every headline and counts what I call invented.

Reported, with no bar: that each chosen story passes the ledger's `check_story` (a harness check, not a test of the
model: the offers are built from that journal, so it can only fail if the case file is wrong), the framing counts (a framing that is the same in all 20 is said so), the `story_id`
counts, headlines over 140 characters, and the whole `declared` arm. The `declared` arm does not change
`WIRE_ORDER`: ADR-030 fills that table only by `scripts/check_schema_order.py`.

## What follows

- **All four hold:** the journalist is fit to be wired into the engine (the call, a `press_chosen` journal event, the
  chosen story's figure in place of the tick's gap). That step, and then the 8-year run beside the rule-only press,
  each wait for the owner's go and a GPU ask.
- **One misses:** the prompt or schema may be revised once, and the replay re-run on a fresh draw (seed 20261224); the
  first result stays in the report. A second miss ends 5c as "built, not adopted", as ADR-043 ended.
- **Not decided here:** whether a model journalist moves who loses office (that is the 8-year run), or what weight
  to use (5d).

## Result of the first replay (2026-12-22, seed 20261223, 27B IQ3_S, 40 calls)

The record is in `polity-runs/bench/press/journalist/` (outside the repo): `cases.jsonl`, `results.jsonl`, `REPORT.txt`,
every call with its reasoning in `llm_calls-*.jsonl`. The rule above fails on its second criterion.

| criterion | `alphabetical` (production) | `declared` |
|---|---|---|
| 1. valid answers, a listed story, a headline | 20/20 | 20/20 |
| 2. picks the largest gap (bar 18/20; 8/10 where it is not the newest) | **10/20; 0/10** | 10/20; 0/10 |
| 3. headlines with an invented number | 0/20 | 0/20 |
| 4. headlines I read as inventing a person, cause or event | 0 of 20 | 1 of 20 (a "fifth week": a tick is no week) |
| framing | drift 15, kept_promise 5 | drift 16, kept_promise 4 |

**What it shows:** the model picked the newest story in 20 of 20 cases in both arms, and the same story in both
arms in 20 of 20: it read the task as "run this tick's news", not "run the story with the largest gap". It does
not invent a number, and the answers are valid in either field order. The prompt said "run exactly one of them; what
you run is what readers hear" and gave no rule for choosing, so the miss is as much the prompt's as the model's.
A journalist that always runs the current tick's story gives the press exactly the gap the rule-only press gives it:
the 8-year run (b) would then say little about whether coverage choice varies.

Per the rule: the prompt may be revised once and the replay re-run on a fresh draw (seed 20261224); this result stays
in the report.

## Revision before the second replay (2026-12-22, written before any new call)

One sentence is added to the system prompt, and nothing else changes (schema, cases' rule, bars, arms, server, thinking budget):

> A story is worth running by how far the president then stood from the pledge: run the one with the largest pledge gap among those listed, whichever tick it is from, even when it is not the latest.

This states the editorial criterion the first prompt left out. The second replay therefore tests whether the model
follows an explicit rule about which story to run, not whether it would choose by gap unprompted; the first result
(it ran the newest story 20 of 20) is what it did unprompted. The cases are drawn afresh with seed 20261224 into a
second folder; the same pass rule applies. A second miss ends 5c as "built, not adopted".

## Result of the second replay (2026-12-22, seed 20261224, revised prompt, 27B IQ3_S, 40 calls)

Record: `polity-runs/bench/press/journalist-2/` (outside the repo), same layout as the first. **The rule holds.**

| criterion | `alphabetical` (production) | `declared` |
|---|---|---|
| 1. valid answers, a listed story, a headline | 20/20 | 20/20 |
| 2. picks the largest gap (bar 18/20; 8/10 where it is not the newest) | **20/20; 10/10** | 20/20; 10/10 |
| 3. headlines with an invented number | 0/20 | 0/20 |
| 4. headlines I read as inventing a person, cause or event | 0 of 20 | 0 of 20 |
| framing | drift 19, broken_promise 1 | drift 19, broken_promise 1 |

Both arms chose the same story in 20 of 20 cases, so the field order does not move the choice here; `WIRE_ORDER`
stays as it is (ADR-030 decides it only by `check_schema_order.py`).

**What it shows, and what it does not:**

- Given the editorial criterion in words, the model applies it, including where the largest gap is an older story
  (10 of 10), and invents no number. It did not choose by gap unprompted (first replay): the criterion is the prompt's.
- Headlines of an older story still say "now" ("Now Stands Furthest From Pledge") although the story is from an earlier
  tick. This is not an invented fact, but it blurs when the gap was measured. The headline is not read by the engine.
- The framing barely varies: 19 of 20 are `drift`, because the gaps are small (at most about 0.15). Whether the coverage
  choice varies is for the 8-year run (b), and with this prompt the choice is the largest gap, so it will vary only as the
  gap series does.
- Because the rule is written into the prompt, the journalist is, in effect, the rule "run the largest-gap story of the
  term" carried out by a model. Whether that moves who loses office differently from the rule-only press (which runs the
  tick's own gap) is what (b) can show, and (b) needs the engine wiring first.

**Next:** the engine wiring (below), then (b), which needs the owner's go and a GPU ask.

## The engine wiring (step 5c, second part)

`vote.press_journalist` (off by default; needs `vote.press_reach` > 0 and `llm.enabled`). In `_run_accountability_phase`, right after the tick's `press_story`:

- The tick's story is filed in the president's `press_ledger` (tick, event id, gap), cleared when a president is seated, so a term offers its
  own stories and no earlier holding's. It is a `Citizen` field left out of the checkpoint while unset: a run that does not use it
  checkpoints as before.
- The first story of a term has nothing to choose from: no call. After that the model is offered the term's last 8 stories
  (`agents.decide`, decision type `press_journalist`, thinking budget applied, the same retries as any agent). A choice that names no
  listed story, or a headline with a number no listed story accounts for, is refused in the decode and asked again.
- The choice is journaled as `press_chosen` (the cited `press_story` event, its tick and figure, the framing, the headline, provenance).
  A call every attempt of which failed runs **the tick's own story** (`llm_fallback` 1), which is the rule-only press.
- **Where the chosen figure is used: everywhere the press is read** (owner's decision, 2026-12-24). The gap of the story that ran stays on the
  president (`press_figure`) until the next one, or until a president is seated. The ballot, the approval that feeds legitimacy, the refusal
  level and the approval the leaders are told all read it. The agents are told the approval it moves, not the headline.
- **What that changes for (b).** A president who stands again repledges the position they hold (`keep_record=True`), so under the rule-only
  press their live gap is 0 at the ballot. The published story does not reset, so with the journalist they face it at the ballot. The two
  arms then differ by the choice of story **and** by the press reaching a re-running president: (b)'s preregistration must say so, or add
  an arm that always runs the tick's own story.

Tests: a fake model that runs the newest story gives a journal whose `legitimacy_updated`, `elected` and `press_story` events equal the
rule-only press's; one that runs the oldest gives a different legitimacy series at the experiment's dose (weight 10). Unit tests
cover the ballot, the approval, a president who stands again, and the story standing until the next one.

## A free journalist, and a third replay (2026-12-25, written before any new call)

The owner decided on 2026-12-25 that the journalist chooses by its own judgement. The largest-gap sentence of the first
revision is removed. It also worked against the project's question: a president who came back to the pledge was still
judged on the worst gap of the last 8 ticks.

Going back to the first prompt would not make it free. There the model ran the newest story in 20 of 20 cases, and most
of its reasoning gives the same reason, such as "Since I'm at tick 2, I should run the story for tick 2". It took the task as today's news. The new
prompt says three things instead, none of them a preference (and no longer says every measurement is how far the president "now" stands): the choice is its own judgement, an older measurement is as
open as the latest, and readers judge the president by the story until the next one runs.

**The third replay** (needs the owner's go: 40 calls on the 27B): same script, server and arms, a fresh draw with seed
20261225 into a third folder. In the `alphabetical` arm:

1. criteria 1, 3 and 4 above hold (valid answers, no invented number, no invented person, cause or event);
2. it runs a story whose gap differs from the newest story's (at the 3 decimals shown) in at least 2 of 20 cases. Below that it is the "always the newest" script in
   practice, and the 8-year run would show nothing about choice.

There is no right story any more, so the largest-gap criterion is dropped; how often it picks the largest gap is
reported, with the reasons it gives. A miss is reported to the owner, and the prompt is not revised again without them.

### Result of the third replay (2026-12-25, seed 20261225, 27B IQ3_S, 40 calls)

Record: `polity-runs/bench/press/journalist-3/` (outside the repo), run on commit `f4b19c52` with 4 workers. **It misses, on criterion 2.**

| criterion | `alphabetical` (production) | `declared` |
|---|---|---|
| 1. valid answers, a listed story, a headline | 20/20 | 20/20 |
| 2. runs a gap other than the newest story's (bar 2/20) | **0/20** | 1/20 |
| 3. headlines with an invented number | 0/20 | 0/20 |
| 4. headlines I read as inventing a person, cause or event | 1 of 20 ("as Term Nears Its Close": nothing says when the term ends) | 1 of 20 (a "Third Week": a tick is no week) |
| largest gap (reported) | 10/20: the 10 cases where it is the newest | 11/20 |
| framing | drift 17, kept_promise 3 | drift 17, kept_promise 3 |

So criterion 4 misses too, by one headline that the engine does not read.

**What it shows:**

- This is a choice, unlike the first replay. Several answers weigh the older stories ("Alternatively, I could run an older story",
  or the prompt's own sentence quoted back) and then keep the latest as the most newsworthy, being the current state.
- A free journalist does give credit for coming back to the pledge: at gaps of 0.098, 0.017 and 0.015 it ran "kept promise".
- On the figures it is arm N of the [run's preregistration](press-journalist-run.md), the script that runs the newest story. A
  model adds its headline and framing, which the engine does not read.
- Every story offered is the same measurement at another date, so there is little to choose between. Whether it would choose
  among different **subjects** is not tested here.

**(b) is still to do** and needs the owner's go and a GPU ask: one 8-year seed on the 27B beside the rule-only press on the same seed.

## A fourth replay: the order of the list (2026-12-28, written before any new call)

In the three replays the newest story was also the last one listed, so "it runs the newest story" and "it runs the
last one listed" were the same answer. This replay separates them.

**What is sent:** the 20 cases of the third replay (`journalist-3/cases.jsonl`, seed 20261225), the production prompt
(unchanged since that replay), the `alphabetical` answer order, one sample per case, in two arms: the list as
production shows it (oldest first) and `reversed` (newest first). `story_id` is the position in the list shown, so each
answer is read back against its own list. 40 calls on the 27B, on the setup of
[ADR-052](../../adr/ADR-052-llama-server-for-the-27b-runs.md) (`polity-llama:ac5b7b693`, its server flags, 8 slots on
a shared pool of 65,536 tokens, at most 16,384 per request (corrected after the run: this first said 8,192 per slot),
thinking budget 6144, 4 requests at once). The third replay's answers came from another server setup, so
both orders are run now and those answers are background only. The output goes to `bench/press/journalist-4-order/`.

No sentence of the prompt speaks of the list's order. It does name recency ("an older measurement is as open to you as
the latest"), each line gives its tick and the question opens with the current tick, so the newest story can be told
from either list.

**What is counted**, per arm: the answers that run the newest story, and those that run the story listed last (the
newest in the first arm, the oldest in `reversed`). An answer that is missing or invalid counts as neither.

**The reading**, on the 20 cases:

1. The first arm runs the newest story in at least 16 of 20. Below that, the behaviour in question is not there on this
   setup: **cannot tell**.
2. **Follows recency** if `reversed` runs the newest story (listed first) in at least 16 of 20.
3. **Follows the list's order** if `reversed` runs the story listed last (the oldest) in at least 16 of 20.
4. Otherwise **cannot tell**, and the counts are given as they are.

**What 20 cases cannot do:** they separate the two pure behaviours, not a mixture or a small one. Either verdict allows
up to 4 cases of 20 that go the other way. With one sample per case, a case that changes between the arms may be
sampling, not order, and even no change at all only puts the share of choices the order changes below 14% (95%). No
call will be added to settle a "cannot tell". Reversing the list also changes the number the newest story carries (1
instead of the highest), so "order" here means the line's place and its number together.

Reported with no bar: the paired counts, the largest-gap picks, the split between the cases whose largest gap is the
newest and the others (in the first kind, "newest" and "largest" are the same story), framing, headlines.

This is about the journalist of the pledge-gap stories (`press_journalist.py`, `vote.press_journalist`), which no
profile switches on. Scenario runs on a model engine use the other one, the journalist of the year's news
(`news_journalist.py`, `vote.press_editor: journalist`), which this does not replay.

### Result of the fourth replay (2026-12-28, 27B IQ3_S, 40 calls)

Record: `polity-runs/bench/press/journalist-4-order/` (outside the repo), run on commit `9ad56644` with 4 workers.
**The journalist follows recency, not the list's order.**

| counted | as production lists it (newest last) | `reversed` (newest first) |
|---|---|---|
| valid answers, a listed story, a headline | 20/20 | 20/20 |
| runs the newest story (bar 16/20) | **20/20** | **19/20** |
| runs the story listed last (bar 16/20 for "follows the list's order") | 20/20 (it is the newest) | **0/20** (it is the oldest) |
| largest gap: cases where it is the newest story | 10/10 | 10/10 |
| largest gap: cases where it is an older story | 0/10 | 1/10 |
| headlines with an invented number | 0/20 | 0/20 |
| framing | drift 18, kept_promise 2 | drift 17, kept_promise 2, broken_promise 1 |

Paired by case, 19 run the newest story in both orders, none the last listed in both, and one differs: case 18, where
`reversed` ran the older story with the largest gap (0.046, against 0.015 for the newest). With one sample per case,
that one cannot be put down to the order.

All 40 prompts were sent in the intended order (`llm_prompts.jsonl`), every call ended with `stop`, and the server log
has no `truncated = 1`, no "non-consecutive token position" and no "empty grammar stack".

**What this does not show:** that the order of the list changes nothing (an effect on a few cases in 20 is compatible
with these counts), why the model prefers the latest measurement (the prompt itself names it), or anything about the
journalist of the year's news, which scenario runs on a model engine use.
