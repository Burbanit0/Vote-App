# Press and places to talk: build order

> **status:** step 4 run twice: not passed at weight 1 (2026-12-19); at weight 10 it passes the verdict for one script and breaks a guard (2026-12-22). Steps 5 and 6 are not built. Nothing is built in the engine. The decision record is [ADR-046](../../adr/ADR-046-press-and-places-proposed.md); this note says in which order to
> build it and under which gate. Written 2026-12-18 at the owner's request ("a real place to chat", "journalists or any counter power").

**Why.** The forum is the largest cost of a model run and moves nobody (OBS-068); the engine reads no words. Two direct ways to give talk or opposition a weight (ADR-043,
ADR-044) have been tried and did not pass. What no one has tried is controlling **who is informed of what**.

## Order

| # | Step | Needs | Gate to continue | Cost |
|---|---|---|---|---|
| 0 | Confirm in code how the vote reads the record per voter, and read the scenario profile's values for `vote.approval`, the legitimacy loop and `floor_calls_vote`. Fix ADR-046 if wrong. | nothing | the two facts written into the preregistration | an hour, CPU |
| 1 | Define the pledge gap the press reports (pledged platform against `revealed_position`) and choose `pledge_scope: full_platform` or the press's own deviation. | step 0 | story and vote term use one number | CPU |
| 2 | Preregister the test in `polity-runs/bench/press/PREREGISTRATION.md` (arms, reaches 0.2 and 0.5, the reading, guards, the press-free arm's expected sign). | step 1 | written before any run | CPU |
| 3 | Build the rule-only press behind a config flag, off by default: stories, reach, the salience step with its own per-citizen bound, and a per-reader pledge-gap term in the vote. New vote code gets its own tests. | step 2 | existing tests unchanged with the flag off; parity not touched | a PR |
| 4 | Run the CPU test, 30 seeds, scripted leaders. | step 3 | ADR-046's pass rule | hours, CPU |
| 5 | If it passes: a model journalist (option E), one or two calls a tick, stories only from cited event ids, same delivery rule. Prompt and field order measured on their own (ADR-030). | step 4 passed | a GPU readout on the 27B seeds, preregistered | GPU, ask first |
| 6 | Only then: places to talk (threads, caucuses, channels) and posts read as structured features (TR-011 step 2). | steps 4 and 5 | owner's decision | later |

**Step 4 result (2026-12-19):** the verdict fails at WEIGHT 1 (L at reach 0.5 minus 0: +0.10 for both drifter scripts, Holm p = 0.50; the dose ordering holds), so steps 5 and 6 are not built and ADR-046 records the result. A larger weight and a salience step were then tested separately (2026-12-22, ADR-046): weight 10 passes the verdict for the `median` script (Holm p = 0.023) and moves the archetype counts by 6 of 30, over the registered 2; weight 3 and the salience step alone do not pass. Whether that counts for step 5 is the owner's call.

If step 4 fails, steps 5 and 6 are not built and ADR-046 is closed with the result, as ADR-044 closed its parts 2 and 3.

## What stays out

- Another opposition mechanism, and a president who persuades (ADR-044, ADR-043).
- Other counter-powers (an auditor, a court, unions): not until step 4 shows that voters respond to information.
- A GPU run before step 5.

## Open for the owner

The three decisions listed at the end of ADR-046.
