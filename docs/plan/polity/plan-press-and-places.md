# Press and places to talk: build order

> **status:** live — step 5 is under way: 5a (the rule-only press, #1233), 5b (the story ledger, #1235) and 5c's journalist (replay, gate a, #1237; engine wiring, #1244) are built, all off by default; since 2026-12-25 the journalist chooses freely, and its replay shows it always runs the newest story; whether to go on (gate b, the 8-year run) is the owner's decision. Step 4 was run twice: not passed at weight 1 (2026-12-19); at weight 10 it passes the verdict for one script and breaks a guard, and the owner counted that as a pass (2026-12-22). Step 6 is closed for now (ADR-046). (Updated 2026-12-25.) The decision record is [ADR-046](../../adr/ADR-046-press-and-places-proposed.md); this note says in which order to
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

## Step 5 in detail (planned 2026-12-22; 5a and 5b merged 2026-12-24)

The owner counted test 2 as a pass at weight 10 (the `median` script; the archetype shift of 6 of 30 accepted). The dose is the prototype's, not a calibration, so the engine's press takes it as a setting.

| # | Step | Gate | Cost |
|---|---|---|---|
| 5a | **The rule-only press in the engine**, as the prototype does it: `press.reach` (0 by default, so every profile and fixture is byte-identical), `press.weight`, readers fixed per citizen id from the run seed, the pledge gap from `unified_mandate_deviation`, the per-reader term added where `_retrospective_term` is read (the vote and the approval). Journal one `press_story` event per tick with the gap and the reader count. | Existing tests unchanged with `reach` 0; new tests for the term, the reader draw and the null control (a leader with gap 0); re-run test 2's `median` weight-10 reach-0.5 arm in-engine and match the prototype's L within the sampling error of 30 seeds. Needs `/code-review high`: it touches the vote rule (parity files not touched, to be confirmed by the parity test). | a PR, then the owner's human review gate |
| 5b | **A story ledger.** Stories become data before any model writes them: each story is `{kind, tick, cited_event_ids, figure}` and the kernel checks that every figure is read from the cited events. Only the pledge gap kind at first. | A story with no cited event, or a figure not in it, is invalid and rejected in a unit test. | a PR |
| 5c | **The model journalist**, one or two calls a tick (about 32 to 64 over 8 years). The model picks which story to run and how to frame it from the ledger; the kernel applies the same reach and weight to the chosen story. Structured output: `{story_id, headline, framing}`, grammar-constrained like every agent. Prompt and field order measured on their own before a run (ADR-030). | Preregistered before any call: (a) a 20-prompt replay on the 27B, no run, checking the journalist picks the largest gap story and invents nothing (since 2026-12-25 it chooses freely, so this is replaced by the third replay in [the replay page](press-journalist-replay.md)); (b) then one 8-year seed on the 27B beside the rule-only press on the same seeds, reading who loses office and whether the coverage choice varies. GPU: ask first, and never occupy it while another session's plan may use it. | GPU, about 2 h for (b) |
| 5d | Decide, with the owner, whether to run the CPU test again in-engine at a lower weight if a calibration target exists (for example the real size of the record term). | owner | |

Guards carried from test 2: turnout within 0.03, plausibility band not down by more than 3 of 30, and the label shift reported against test 2's 6 of 30.
What stays closed: B, D, other counter-powers (ADR-046 options B, D and F).

