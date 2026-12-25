# ADR-046 step 5c (b): the model journalist in a run, written before any run

> **status:** written 2026-12-24, nothing run. **Amended 2026-12-25 (end of this page): the journalist chooses freely.** The engine wiring is merged (#1244); stage 1 (CPU) can start, and
> stage 2 (GPU) needs the owner's go.

Step 5c (b) of [the press plan](plan-press-and-places.md) asks for one 8-year seed on the 27B beside the rule-only press,
reading who loses office and whether the coverage choice varies.

**Three facts shape the design.**

- One seed per arm cannot attribute a difference in who loses office to the journalist: a rerun of one seed lands as far
  from the first run as another rule does (OBS-071).
- The journalist that passed the [replay](press-journalist-replay.md) ran the largest-gap story in 20 of 20 cases because
  the prompt says to. That rule can be played by code, on many seeds, with no noise between two arms.
- With the journalist on, the story that ran stays on the president until the next one, and the ballot, the approval, the
  refusal level and the briefings all read it (owner's decision, 2026-12-24, #1244). Under the rule-only press a
  president who stands again has a live gap of 0 at the ballot. So J against R changes two things: **which** story runs,
  and **that the press reaches a re-running president**. A third arm separates them.

So the effect is measured on the CPU (stage 1), and the model run (stage 2) checks that the 27B carries the rule out inside
the engine. The one-seed outcomes of stage 2 are reported, not interpreted.

## Common settings

- Profile `scenario`, forum off, 8 years, 100 citizens, 15 seats, as the agree27b runs.
- Press on in every arm: `vote.press_reach` 0.5, `vote.press_weight` 10 (the dose test 2 passed at; not a calibration).
- The arms differ only by `vote.press_journalist` and by who chooses. The launcher has no press flag, so a runner outside
  the repo (`polity-runs/bench/press/journalist-run/`) sets these on top of the scenario profile. Its commit and SHA-256
  go in the report.
- Three routes lead from the story to losing office: the press term in the ballot; approval, then legitimacy, then the
  incumbent's record term in the ballot (`vote.approval`); and legitimacy under the floor, then the confidence vote. The
  leaders are also told the approval, so a model president may act differently.

| arm | `press_journalist` | who chooses |
|---|---|---|
| R (rule-only press) | off | the tick's own story, read live |
| N (journalist, newest) | on | a script that runs the newest story |
| J (journalist, largest) | on | stage 1: a script that runs the largest gap; stage 2: the 27B |

**N against R is the reach. J against N is the choice.**

## Stage 1: what the rule does (CPU, scripted leaders)

Seeds 301-330, arms R, N and J, leaders scripted as in test 2 (`conviction` and `median`, reported separately).

**Check first:** in N, every `press_chosen` figure equals that tick's `press_story` gap. A difference is a wiring bug: stop.

**Readings,** paired by seed. All arms are deterministic, so any difference is the arm's.

| | reading |
|---|---|
| C1 | coverage: the share of ticks with a choice (2 stories or more) where J's figure differs from that tick's gap, and by how much |
| C2 | approval and legitimacy per tick, J minus N and N minus R |
| C3 | elections, confidence votes, recalls, and seeds where the sequence of presidents differs, for J against N, N against R and J against R |
| C4 | guards, as test 2, for J against R: mean turnout over seeds within 0.03; plausibility band not down by more than 3 of 30; `stasis` and `alternation` labels each moved by at most 2 of 30 |

**Verdict.** The journalist's **choice moves who holds office** if, on either script, at least 3 of 30 seeds have a
different sequence of presidents between J and N. The **reach** is read the same way on N against R. With 0 to 2, it does
not at this dose, whatever it does to approval. The bar is a choice about what is worth a model: it is not a significance
test. A failed guard is reported with the verdict, and the owner decides what it is worth.

## Stage 2: the 27B in the engine (GPU, one seed)

Seed 42, arms R and J, J first. Qwen3.8-27B IQ3_S on llama-server (`bench/serve_llama.sh`, schema mode, 4 slots x 16,384
tokens, at most 6,144 tokens of reasoning), 24 workers, relaxed, at most 2 replays, prompts logged. Both arms from one
commit. About 1 h per arm by the four-seed runs' timing.

A tick with a choice offers 2 stories or more. Gaps are compared at the 3 decimals the model is shown, a tie for the
largest counts as the largest, and fallbacks are left out of A1.

| | reading | rule |
|---|---|---|
| A1 | the story run is the largest gap among those offered, on ticks with a choice | **at least 90%** |
| A1-old | the same, on the ticks where the largest gap is **not** the newest story, so that "always the newest" cannot pass | **at least 80%**; with fewer than 5 such ticks, stage 2 is inconclusive |
| A2 | journalist calls that fell back to the tick's story (about 30 calls in a run) | **at most 1** |
| D1 | coverage as C1; framing counts; from `llm_calls.jsonl`, headlines over 140 characters and attempts refused for an invented number or an unlisted story | reported |
| D2 | elections, confidence votes, recalls, presidents, legitimacy, R and J side by side | reported, **no conclusion** |

**Verdict.** The journalist is **fit to keep** (still off by default) if A1, A1-old and A2 hold. It is never adopted or
rejected on D2.

## What follows

| stage 1, the choice | stage 2 | then |
|---|---|---|
| moves who holds office | holds | the owner decides on 5d (calibrating the dose) |
| moves who holds office | a miss | the effect belongs to the rule; "the largest gap of the term" in code would give it without a model |
| does not move | not run unless the owner asks | close 5c as "built, not adopted", as ADR-043 ended. If only the reach moves, the owner decides whether to keep that without a journalist |

## Stop rules

- Stage 2 only on the owner's go, and never while another session may be using the GPU.
- Stop a run on a fallback alert, more than 2% invalid president answers, or an answer type that hits the token limit in
  more than 10% of its calls.
- A failing check or guard is reported to the owner before anything changes. A change to these rules is a dated amendment
  here, written before the run it affects.

## Not covered

- One model, one dose, 100 citizens, 8 years.
- Headlines and framing are journaled but read by nothing in the engine, so no reading says they persuade anyone.
- A journalist that chooses without being told the rule (covered since amendment 1, below).

## Amendment 1 (2026-12-25, before any run): the journalist chooses freely

The owner decided that the journalist runs the story it judges best, with no rule in its prompt. The text above was written
for a journalist told to run the largest gap. What changes:

**Stage 1.** A free journalist can also be lenient, so one arm is added: **S**, on, a script that runs the **smallest** gap
offered (the newest of equals). R, N and J stay as they are. The choice is now read on **J against S**, the harshest editor
against the mildest, with the same bar (at least 3 of 30 seeds with a different sequence of presidents, on either script).
C1 to C3 are also given for J against S. J against N is still reported, and the reach is still N against R. J and S are not
strict bounds: a journalist that alternates could do something neither does.

**Before stage 2.** The [third replay](press-journalist-replay.md) of the new prompt must pass. It needs the owner's go too.
**It was run on 2026-12-25 and missed** (0 of 20): the free journalist runs the newest story, so stage 2 is not run unless the
owner asks. In stage 1 its effect is arm N against arm R.

**Stage 2.** A1 and A1-old are dropped: no story is the right one. In their place:

| | reading | rule |
|---|---|---|
| F1 | ticks with a choice where the gap it ran differs from the newest story's, at 3 decimals (an equal gap changes nothing) | **at least 3** (about 30 such ticks in a run) |
| F2 | how often it ran the largest, the smallest and the newest gap, and the reasons in its reasoning | reported |

A2, D1 and D2 stay. The journalist is **fit to keep** (still off by default) if F1 and A2 hold. If F1 fails, it is arm N in
practice, and stage 1 already says what that does.

**What follows.** J against S only says that some editor can move who holds office, not that this model does. So:

| stage 1, J against S | stage 2 | then |
|---|---|---|
| moves who holds office | holds | one more CPU arm, **M**, on the stage 1 seeds and scripts: at each tick it runs the largest, the smallest or the newest gap, drawn from the run seed with the shares stage 2 observed (a choice that is none of the three counts as the nearest gap). If M differs from N on at least 3 of 30 seeds, on either script, the owner decides on 5d. If not, the model's choice does not matter at this dose |
| moves who holds office | a miss | the effect belongs to the scripts, not to the model: the owner decides whether a coded editor is worth keeping |
| does not move | not run unless the owner asks | as before |
