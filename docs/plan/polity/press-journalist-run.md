# ADR-046 step 5c (b): the model journalist in a run, written before any run

> **status:** written 2026-12-24, nothing run. Stage 1 (CPU) needs the engine wiring (PR #1244); stage 2 (GPU) needs
> that PR merged and the owner's go.

Step 5c (b) of [the press plan](plan-press-and-places.md) asks for one 8-year seed on the 27B beside the rule-only press,
reading who loses office and whether the coverage choice varies.

**Two facts shape the design.**

- One seed per arm cannot attribute a difference in who loses office to the journalist: a rerun of one seed lands as far
  from the first run as another rule does (OBS-071).
- The journalist that passed the [replay](press-journalist-replay.md) ran the largest-gap story in 20 of 20 cases because
  the prompt says to. That rule can be played by code, on many seeds, with no noise between two arms.

So the effect is measured on the CPU (stage 1), and the model run (stage 2) checks that the 27B carries the rule out inside
the engine. The one-seed outcomes of stage 2 are reported, not interpreted.

## Common settings

- Profile `scenario`, forum off, 8 years, 100 citizens, 15 seats, as the agree27b runs.
- Press on in every arm: `vote.press_reach` 0.5, `vote.press_weight` 10 (the dose test 2 passed at; not a calibration).
- The chosen story's figure reaches **only the approval that feeds legitimacy**. The ballot, the refusal level and the
  president's briefing keep the live gap in both arms. So the channel to losing office is legitimacy: the floor, then the
  confidence vote.
- Arms differ only by `vote.press_journalist`. The launcher has no press flag, so a runner outside the repo
  (`polity-runs/bench/press/journalist-run/`) sets these on top of the scenario profile. Its commit and SHA-256 go in the report.

| arm | `press_journalist` | who chooses |
|---|---|---|
| R (rule-only press) | off | the tick's own story |
| J (journalist) | on | stage 1: a script that runs the largest gap; stage 2: the 27B |

## Stage 1: what the rule does (CPU, scripted leaders)

Seeds 301-330, both arms, leaders scripted as in test 2 (`conviction`, then `median`).

**Check first, on `median`.** Its gap only grows, so the largest story is always the newest. J's journal, without
`press_chosen` events and event ids, must equal R's on all 30 seeds. A difference is a wiring bug: stop.

**Readings on `conviction`,** paired by seed. Both arms are deterministic, so any difference is the arm's.

| | reading |
|---|---|
| C1 | coverage: the share of ticks with a choice (2 stories or more) where J's figure differs from that tick's gap, and by how much |
| C2 | approval and legitimacy: J minus R, per tick |
| C3 | confidence votes, recalls, and seeds where the sequence of presidents differs |
| C4 | guards, as test 2: turnout within 0.03 of R; plausibility band not down by more than 3 of 30 |

**Verdict.** The journalist's rule **moves who holds office** if at least 3 of 30 seeds have a different sequence of
presidents or recalls. With 0 to 2, it does not at this dose, whatever it does to approval. The bar is a choice about what
is worth a model: it is not a significance test.

## Stage 2: the 27B in the engine (GPU, one seed)

Seed 42, both arms, J first. Qwen3.8-27B IQ3_S on llama-server (`bench/serve_llama.sh`, schema mode, 4 slots x 16,384
tokens, at most 6,144 tokens of reasoning), 24 workers, relaxed, at most 2 replays, prompts logged. Both arms from one
commit. About 1 h per arm by the four-seed runs' timing.

| | reading | rule |
|---|---|---|
| A1 | the story run is the largest gap among those offered, on ticks with a choice | **at least 90%** |
| A2 | journalist calls that fell back to the tick's story | **at most 2%** |
| A3 | headlines with an invented number that reached the journal | **none** (the engine refuses them; refusals are counted) |
| D1 | coverage: as C1; framing counts; headlines over 140 characters | reported |
| D2 | confidence votes, recalls, presidents, legitimacy, R and J side by side | reported, **no conclusion** |

**Verdict.** The journalist is **fit to keep** (still off by default) if A1, A2 and A3 hold. It is never adopted or
rejected on D2.

## What follows

| stage 1 | stage 2 | then |
|---|---|---|
| moves who holds office | A1-A3 hold | the owner decides on 5d (calibrating the dose) |
| moves who holds office | a miss | the effect belongs to the rule; a rule "largest gap of the term" would give it without a model |
| does not move | not run unless the owner asks | close 5c as "built, not adopted", as ADR-043 ended |

## Stop rules

- Stage 2 only on the owner's go, and never while another session may be using the GPU.
- Stop a run on a fallback alert, more than 2% invalid president answers, or an answer type that hits the token limit in
  more than 10% of its calls.
- A failing check or guard is reported to the owner before anything changes. A change to these rules is a dated amendment
  here, written before the run it affects.

## Not covered

- One model, one dose, 100 citizens, 8 years.
- Headlines and framing are journaled but read by nothing in the engine, so no reading says they persuade anyone.
- A journalist that chooses without being told the rule: the first replay showed it runs the newest story, which is arm R.
- The chosen story reaching the ballot: the owner's open decision. It would change what this measures, so it needs a new
  preregistration.
