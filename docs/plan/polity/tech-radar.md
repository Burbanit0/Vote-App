# Polity — tech radar

> **status:** reference — a recurring log of tools to watch. (Set 2026-10-08; `docs/README.md` lists every plan.)

A recurring log of anything in the LLM-serving / open-model / agent-simulation space that could
matter for `polity` (the 30-year, population-500 election-history goal: autonomous citizens,
chambers, multiple voting methods, leader-countering mechanisms — currently a single Qwen model
served locally through vLLM in Docker), plus anything that's just worth knowing to keep up with a
fast-moving field even when it doesn't apply here yet. Machine-appended roughly every two days by
a scheduled session, always as a PR — nothing in here is ever adopted by the entry itself; only a
human merging real code (a compose-file pin, a config default) makes that call.

**Rules for an entry**

- Written for a reader with no prior context: no unexplained jargon. If a term like "batch
  invariance" or "speculative decoding" is used, it's explained in a sentence first.
- Every **For this project** finding has four parts: *What it is*, *Why it matters here* (which
  watch item or goal it touches), *How to test it* (a concrete, runnable check — reusing this
  project's own harnesses where they fit, naming the actual metric that would confirm or deny the
  effect), and a **verdict**: `watch` (nothing actionable yet) / `worth a probe` (cheap enough to
  try) / `adopt candidate` (probed and looks good — still needs a human to actually merge it).
- **AI/LLM culture** findings skip the test plan (there's nothing to adopt) but keep the
  plain-language "what it is" and add "why it's worth knowing".
- Entries are append-only, oldest watch-items list at the top stays static, dated log entries go
  at the bottom in order, sourced and dated. Nothing here is ever deleted or rewritten after the
  fact — a stale verdict gets a new entry saying it's stale, same as `observations.md`'s status model.

## Watch items

Seeded from this project's own explicitly-written "reopening conditions" — the things the project
has already decided are worth revisiting later, plus a general-purpose slot for anything else:

1. **Deterministic ("batch-invariant") concurrent serving cost.** Today, running vLLM with more
   than one worker at once makes `vote_cast` outcomes diverge by about 4% between runs of the
   *same* config — unacceptable for a reproducible 30-year history. The fix that exists today
   (`VLLM_BATCH_INVARIANT=1`) removes the divergence but makes generation about 11x slower, which
   is why the flagship 30-year run is currently planned strictly sequential (~22.5h). Any serving
   engine or vLLM release that gets cheaper determinism directly unblocks running this project's
   simulations in parallel instead of one at a time.
2. **AWQ-vs-bf16 reliability re-verification.** The model's weights were quantized (AWQ, 4-bit) to
   fit VRAM; several reliability tunings (thinking-token budgets, chunk sizes) were originally
   measured on the unquantized weights and haven't all been re-checked against the quantized ones.
   Not itself "new tech", but a newer/cleaner quantization format could make the question moot.
3. **NVFP4 precision probe / EAGLE-3 speculative decoding.** Both already tried as probes (not
   switched to production): NVFP4 keeps a known behavioural issue ("the collapse") but shifts which
   citizens end up as candidates; EAGLE-3 measured about 1/3 faster on real runs. Watch for either
   maturing enough in a new vLLM release to be worth a real production switch, not just a probe.
4. **New Qwen releases.** The model family currently in use is `Qwen3-8B-AWQ`. Watch for a
   quantized (AWQ/GGUF), `enable_thinking`-capable build of a newer generation to actually ship and
   get vLLM support — a bigger/better base model is only useful once it's actually servable on this
   project's hardware.
5. **Decision-quality techniques for the still-"unverified" decision types.** `representative_response`
   and `coalition_decision` are flagged as still not reliably answering based on their real input,
   and about 40% of citizens declare candidacy at every election (likely too high). Watch for
   prompting/serving techniques (structured output grammars, decision-specific fine-tunes, etc.)
   that could plausibly help with either.
6. **General radar (broad scope).** Anything else notable for long-horizon, high-determinism,
   many-agent simulation — a new serving engine (e.g. SGLang, TensorRT-LLM), a new open-weight
   model family, or an agent-simulation technique from an unrelated field — even without a specific
   tie to items 1–5 above.

## Index

| ID | Date | Category | Title | Verdict |
|---|---|---|---|---|
| [TR-001](#tr-001) | 2026-09-26 | project | Baseline snapshot of the six watch items | watch |
| [TR-002](#tr-002) | 2026-09-26 | project | Qwen4 preview family announced (Max/Flash/Plus/27B) | watch |
| [TR-003](#tr-003) | 2026-09-26 | culture | Jev: a non-generative "decision" model, not an LLM | — |
| [TR-004](#tr-004) | 2026-12-17 | project | llama.cpp IQ quants are not batch-invariant on RTX 50-series (#28111) | worth a probe |
| [TR-005](#tr-005) | 2026-12-17 | project | Qwen4-35B-A3B: a 3B-active MoE that runs on 16 GB with RAM offload | watch |
| [TR-006](#tr-006) | 2026-12-17 | project | SGLang 1.0 and its deterministic mode | watch |
| [TR-007](#tr-007) | 2026-12-17 | project | Qwen3.8-27B ends its turn inside the thinking block: an error class to count | watch |
| [TR-008](#tr-008) | 2026-12-17 | project | Hiding or moving the median in the leader prompt (anchoring test) | worth a probe |
| [TR-009](#tr-009) | 2026-12-17 | project | Verbalized Sampling: stated probabilities over enum options against run-alike | worth a probe |
| [TR-010](#tr-010) | 2026-12-17 | project | GEPA offline prompt optimisation on a frozen case bank | worth a probe |
| [TR-011](#tr-011) | 2026-12-17 | project | Forum posts mapped to engine-read features; no-interaction twin and interaction share S | worth a probe |
| [TR-012](#tr-012) | 2026-12-17 | project | Quantisation ladder: 3.23-bit IQ3_S against Q4/Q5 on polity's own decisions | worth a probe |
| [TR-013](#tr-013) | 2026-12-17 | project | Gemma 4 26B-A4B as a second model family for claim robustness | watch |
| [TR-014](#tr-014) | 2026-12-29 | project | The watch items and TR-001 to TR-013, re-read against the llama-server setup and gate G2 | watch |
| [TR-015](#tr-015) | 2026-12-29 | project | Speculation changes llama.cpp's answers: the upstream issue, and a fix not merged | watch |
| [TR-016](#tr-016) | 2026-12-29 | project | llama.cpp since the pinned build: what a bump would bring, and what it would cost | watch |
| [TR-017](#tr-017) | 2026-12-29 | project | vLLM 0.36.0 cheapens batch-invariant mode, but not for AWQ (the 8B) | watch |
| [TR-018](#tr-018) | 2026-12-29 | project | 0.4.0 includes large runs with a strong model: what that changes in TR-014 to TR-017, and the six probes again | worth a probe |
| [TR-019](#tr-019) | 2027-01-02 | project | Muse Glimmer 1.5 (a dense 30B): passes the comprehension quiz, one answer under the 27B | worth a probe (probe done 2027-01-02; owner's decision open) |

## Log

### TR-001

**What it is.** This is the seed entry, not a new finding — it restates where each of the six
watch items above stands today, so the next real radar pass has a documented "before" to diff
against, instead of silently assuming everyone remembers the current state.

**Why it matters here.** Without a documented baseline, a future entry saying "no change on item 1"
is unverifiable. This entry is that baseline: item 1 (batch invariance) unresolved, 11x cost;
item 2 (AWQ reliability) partly unresolved; item 3 (NVFP4/EAGLE-3) both probe-only; item 4 (Qwen
releases) currently on Qwen3-8B-AWQ; item 5 (decision quality) two decision types still flagged;
item 6 open by definition.

**How to test it.** Not applicable — nothing to test, this is a status restatement sourced from
the project's own docs (`docs/plan/polity/plan-flagship-30y-run.md`,
`docs/claude-memory/project_polity_vllm_switch.md`, `docs/plan/polity/observations.md` OBS-007 and
OBS-011).

**Verdict:** `watch` — no action, reference point only.

### TR-002

**What it is.** Alibaba previewed a new generation of its open Qwen model family — "Qwen4", in
four sizes (Max, Flash, Plus, and a 27-billion-parameter model) — on 2026-09-22. It builds on an
architecture first previewed in late August via "Qwen3.8-Flash-Next", an open-weight model. In
plain terms: this is a newer, presumably more capable version of the same model family this
project already runs (`Qwen3-8B-AWQ`), from the same source.

**Why it matters here.** Ties to watch item 4. A better base model is only useful once it's
actually servable here — as of this entry (4 days after the preview), there's no confirmed
quantized (AWQ/GGUF) build and no confirmed vLLM support for it, so it isn't switchable yet.

**How to test it.** Not yet testable. Once (if) a quantized 8B-or-smaller variant with
`enable_thinking` support and vLLM compatibility ships, run it through
`fast_api_voter/scripts/check_llm_stack_versions.py --discover` (already gates a candidate on VRAM
fit and `enable_thinking` support before recommending it), then — only if it passes — run the
project's own `scripts/bakeoff_request_arms_results.md`-style bake-off against the current
`Qwen3-8B-AWQ` baseline before considering any switch, exactly as the AWQ-vs-bf16 change was
treated as a confounding variable requiring its own re-verification.

**Verdict:** `watch` — nothing servable yet.

### TR-003

**What it is.** "Jev" is a proprietary model from a startup (TypeSafe AI), released mid-September
2026. It is *not* a chat/text-generating LLM: instead of writing sentences, it outputs a typed
decision (e.g. a category) with a confidence score, directly — the company calls this a "System 1"
model, after the fast/intuitive half of human thinking. The pitch is that this makes it far cheaper
and faster than a full LLM for tasks that are really just classification, at the cost of not
producing readable text.

**Why it's worth knowing.** It's a useful concept to know even though it doesn't fit `polity`
directly: this project's core value is the deliberation text itself (citizens reasoning, taking
positions, reacting to events), which a decision-only model can't produce — it could, in principle,
only replace a narrow sub-step that's already just a single categorical output (e.g. the final
yes/no of `vote_cast` once the deliberation text already exists). Jev itself is proprietary and not
free, so it isn't a real option here regardless — but the general category ("skip full generation,
output a typed decision with a confidence score, for the sub-steps that are really just
classification") is a pattern worth recognizing if it ever shows up in a free/open form.

**Verdict:** — (culture note, not project-actionable; no test plan)

### TR-004

**What it is.** llama.cpp is the engine that serves polity's 27B model (llama-server). "Batch invariance" means a request gets bit-identical output whether the GPU processes it alone or together with other requests in the same step. llama.cpp issue #28111, open since 2026-08-31, shows that on RTX 50-series GPUs (architecture "SM120") the matrix multiply used for IQ-format quantised weights is bit-exact when 1-4 rows are processed together, but not at 5 or 8. The issue's test shapes are Qwen3.8 dense projections with `iq3_s` and `iq4_xs`, which is polity's model and quantisation family. A second contributor reproduced it on an RTX 5060 Ti and found that pinning one kernel parameter (`nwarps`) makes widths 2-8 bit-exact; that fix was not merged as of 2026-12-17. The server README separately warns that logits are not guaranteed bit-identical across batch sizes.

**Why it matters here.** Watch item 1 (determinism). Production runs use `--parallel 4` on this exact card and quantisation. Four decoding slots stay inside the bit-exact range, but steps that mix a prefilling request with decoding ones do not, so two runs of the same seed may diverge depending on request timing. Polity measured about 4% of events diverging under vLLM concurrency (20 of 497); nobody has measured the llama.cpp figure.

**How to test it.** Requests only share a batch when the client sends them concurrently. The 27B runs do: `bench/fixed4`'s run metadata records `parallel.intra_run_workers: 24` against the server's 4 slots. Reuse `scripts/check_intra_run_concurrency_determinism.py`, the harness behind the 20/497 figure (short config, 2 years, population 100; check its provider settings first, as it was written for vLLM), pointed at llama-server with `POLITY_LLM_STRUCTURED_OUTPUT=schema` and the 27B's model profile, on one llama.cpp build at `--parallel 4`. Compare like with like: client workers 1 against workers 8, as the vLLM baseline did, plus a second workers-8 run for run-to-run divergence and a second workers-1 run as the zero control. Diff `events.jsonl`, and in `llm_calls.jsonl` find the first call whose request matches but whose response differs. Metrics: the share of differing events at workers 8 against workers 1, against vLLM's 20/497, with the workers-1 control expected at 0. Divergence confirms the issue affects polity; none means it does not bite at this geometry. GPU step: ask first.

**Verdict:** `worth a probe`. Sources: [llama.cpp #28111](https://github.com/ggml-org/llama.cpp/issues/28111) (read 2026-12-17); [llama.cpp #28108](https://github.com/ggml-org/llama.cpp/issues/28108); [llama-server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

### TR-005

**What it is.** Qwen4-35B-A3B is Alibaba's new open model (released 2026-12-03/04, Apache 2.0). It is a "mixture of experts": 35 billion parameters in total, but only about 3 billion are used for each token, so it runs much faster than a dense model of similar quality. It also has a 20.5-billion-parameter embedding table that can sit in system RAM. Users report 80 tok/s at IQ4_XS (100K context) and 38 tok/s at Q4_K_M on an RTX 5070 Ti with llama.cpp, with experts partly in RAM. A third-party harness at extra-high effort reports IFEval 82.4, BFCL 74.3 and GPQA-D 86.9, and switching thinking off halves IFBench. There is no official model card in the research, and no same-harness comparison with Qwen3.8-27B.

**Why it matters here.** Watch item 4 (new Qwen releases), and run time. The December Tech Radar judged it "16 GB: no" under an FP8/vLLM assumption; community reports contradict that for 4-bit GGUF with RAM offload. If it held polity's decision quality, the 3.2-hour four-seed blocks could become much shorter, allowing more seeds. The risk is that 3 billion active parameters per token hold personas and issue positions less well across 4-12K prompts.

**How to test it.** First, a fit check: load an IQ4_XS GGUF on the 5070 Ti with `--n-cpu-moe` or the expert cache, 4 slots of 16K, and record VRAM, RAM and tok/s. Then serve it as the 27B is served on llama-server: with `POLITY_LLM_STRUCTURED_OUTPUT=schema` (the default grammar route is a vLLM-only field that llama-server ignores) and `reasoning_effort: medium`, under an alias and a model profile of its own in `model_profiles.py` (thinking switch, effort, context limit). OBS-058 shows a model served under an existing alias inherits that profile's settings and recorded name, so check that `run_metadata.json` names the served file. Then run `polity_prompt_quiz.py` on the same logged prompts as the 27B. Metrics: quiz accuracy per question type, grammar/parse failure rate, thinking cap-hit rate, and tokens per call. Only if the quiz is within the 27B's range, run the preregistered four-seed block (forum off) and compare conviction-wins share (84% baseline, OBS-070), refusals and wall time. GPU step: ask first. Switching model is the owner's decision.

**Result (2026-12-18, measured on polity).** The rule was fixed before any GPU step, in `polity-runs/bench/qwen4/PREREGISTRATION.md`, with one amendment written before the second quiz draw. Qwen4 was served as the 27B is: the UD-IQ4_XS file (4.25 bits per weight; the 27B is 3.23), llama.cpp build b13186, 4 slots of 16K, q8_0 KV cache, the 27B's client profile (thinking budget 6,144, `POLITY_LLM_STRUCTURED_OUTPUT=schema`). Qwen4's chat template raises an error on the `medium` effort that the 27B's profile sends, so `medium` was read as Qwen4's own default, `high` (owner's choice). The 27B therefore got no effort line and Qwen4 got "Reasoning effort is set to high.", so the two did not get the same instruction.

- **Fit.** `--n-cpu-moe 8` ran out of memory, 12 loaded but used 15,778 MiB (above the 15,300 MiB limit), **16 fits at 14,114 MiB**, loads in 9 s and uses 6 GB of system RAM.
- **Speed (one 512-token request, thinking on).** Decode 100.2 tok/s against the 27B's 60.2; prompt 106 against 210 tok/s (a single cold request; the quiz prompts are about 4,300 tokens for both). On the first quiz draw Qwen4 wrote a median 248 tokens per decision against 533, and a call took 15.6 s on average against 20.3 s.
- **Quiz** (`polity_prompt_quiz.py` on the four fixed4 runs, 108 unique cases over two draws: 65 president turns, 43 nominee turns). Neither model gave an invalid or unanswered answer. The 27B was right on every question. Qwen4 was also at 100% on 9 of the 13 question types; the others:

| Question type | 27B | Qwen4 | Gap |
|---|---|---|---|
| nominee_turn / rival_nearer | 43/43 | 40/43 (93.0%) | 3 |
| president_turn / amendment_now | 65/65 | 62/65 (95.4%) | 3 |
| president_turn / bill_now | 65/65 | 64/65 | 1 |
| president_turn / elected_today | 65/65 | 64/65 | 1 |

- **Against the rule** (90% on every type, no type more than 2 cases below the 27B, no more invalid answers than the 27B): the first and third clauses pass; the second **fails on two types by one case each**. No seed block is proposed.
- **Reading.** The three `rival_nearer` misses were all in draw 1 and did not recur in draw 2 (32/32). `amendment_now` misses recurred, two of them on cases both draws share, and every wrong answer was "no" (it said a president could not propose when it could). The full runs below do not show that: its presidents proposed more amendments, not fewer. The 27B's perfect score leaves no room for any miss rate under a gap clause of 2, so a few misses in 65 to 108 cases settle it. Part of the gap may be the effort line or the quantisation rather than the model; neither was separated.

- **Quiz at `low` effort (2026-12-18; preregistered in Amendment 2 before the run, same 108 unique cases, `medium` read as `low`).** Neither model gave an invalid answer. The rule fails on three types, each 4 cases below the 27B: `blank_share` 39/43 (90.7%), `rival_nearer` 39/43 (90.7%) and `elected_today` 61/65 (93.8%); `amendment_now` was 63/65. In total Qwen4 missed 14 answers at `low` against 8 at `high`. The four `blank_share` misses were all in draw 1 (28/32) and did not recur in draw 2. So comprehension drops somewhat at `low`, and no seed block is proposed at either effort level.
- **Full 8-year try-outs (2026-12-18; seed 42, forum off, the code of the 27B's fixed4 run, commit a358c297; one seed each, not preregistered).** Served as for the quiz; runs at the 27B's 6,144-token thinking cap and at 10,240 (leader prompts are at most 4,820 tokens, so it fits the 16K slots), both at `high` effort, and one at `low` effort. All four runs completed with no fallbacks, no refusals and no invalid presidents:

| Seed 42 | 27B, cap 6,144 | Qwen4 `high`, cap 6,144 | Qwen4 `high`, cap 10,240 | Qwen4 `low`, cap 6,144 |
|---|---|---|---|---|
| Wall time | 0.96 h | 1.53 h | 1.72 h | **0.64 h** |
| Completion tokens | 272,000 | 519,000 | 544,000 | **192,000** |
| Tokens per call, president / nominee | 3,113 / 4,976 | 5,244 / 6,244 | 6,747 / 9,734 | 1,687 / 3,112 |
| Leader turns that reached the cap | 11 of 48 | 33 of 49 | 20 of 49 | 3 of 48 |
| Conviction against median (presidents) | 34 to 0 (100%) | 12 to 8 (60%) | 10 to 6 (62%) | 19 to 12 (61%) |
| Nominee moves toward the median | 22 of 34 | 21 of 35 | 22 of 34 | 33 of 38 |
| Amendments proposed / adopted | 4 / 3 | 16 / 13 | 12 / 7 | 13 / 8 |
| Presidents (citizen ids) | 21, 36, 14 | 21, 36, 13 | 21, 36, 14 | 21, 21, 36 |
| Pattern, refusals to leave | alternation, 0 | alternation, 0 | alternation, 0 | **stasis, 1** (term-limited, last tick) |

  Qwen4 decodes faster but a whole run is 60% to 79% slower, because it writes 1.9 to 2.0 times as many tokens. At the 6,144 cap, 163,500 of the 247,000 extra tokens come from 240 amendment votes against 60 (each vote costs about the same as before): there were four times as many amendments to vote on. Another 75,600 come from presidents thinking 68% longer per turn, and two thirds of the leader turns then ran into the cap. Lifting the cap to 10,240 let leaders think longer still (nominees nearly 9,700 tokens per turn), cost 12% more time and left the conviction signal unchanged (60% to 62%, against the 27B's 100%), so the cap is not what limits Qwen4 here. No empty or content-less stop appeared at 10,240 (the TR-007 re-check). The first two presidents are the same as the 27B's in every run. A fourth run at `low` effort (a level the template accepts, same cap of 6,144) finished in 0.64 h, 33% faster than the 27B, with 192,000 tokens and only 3 of 48 leader turns at the cap. Conviction against median did not move (61%, against 60% and 62% at `high`), so that signal is set by the model and not by its thinking time; what the effort changed was the regime. The low run ended in stasis (the first president was re-elected), one president refused to leave at the last tick, and nominees moved toward the median in 33 of 38 cases against about 60-65% elsewhere. Stasis also occurred for the 27B on another seed (fixed4 seed 1), so one seed cannot say whether `low` effort causes it. One of the 196 amendment votes at `low` ended with `finish_reason: stop`, empty content and the answer text inside the thinking field, the same symptom as TR-007; the client's retry recovered it. It is the first such case in any log scanned for TR-007. These are leads from one seed, not results.

- **Full 8-year try-out with the forum on (2026-12-18; seed 42, Qwen4 `high`, cap 6,144, otherwise the same as the forum-off column above; one seed, not preregistered).** The run completed with no fallbacks, no refusals and no invalid presidents. It differs from the forum-off Qwen4 run only in the forum (10 speakers a tick, 330 posts), so it is the matched pair TR-011 asked for, for this model and one seed. It took 2.36 h against 1.53 h (54% slower) and wrote 885,000 completion tokens against 519,000: the 330 forum posts cost 444,000 of them (half the run, about 1,350 tokens per post) and drew on 66 different citizens (up to 15 posts each). Nothing else moved much. The same three presidents won (21, 36, 13); conviction against median was 5 to 4 (56%, against 60%; nine decisions, so it says nothing); nominees moved toward the median in 22 of 34 cases (21 of 35 without the forum); 10 of 17 campaigns served a rival (9 of 15). Amendments proposed and adopted were 13 and 10 (16 and 13), and there were 195 amendment votes (240); one run each cannot tell that apart from noise. The forum's own mechanism never fired: on all 330 posts Qwen4 answered `shift_direction: none` (ADR-017's stance step was 0.25), so no citizen's stance changed. 17 posts asked to join or found a party, and one party was founded. So for Qwen4 at `high`, the forum is expensive talk that changes no opinion and none of the headline outcomes. No 27B forum run exists, so we cannot say whether this is the model or the mechanism. These are leads from one seed, not results.

**Verdict:** `watch` (was `worth a probe`; changed after the quiz). Faster and cheaper, not yet as reliable on the quiz; switching is the owner's decision. Re-check if Qwen4 is served with a tuned profile or another effort level, if the quantisation changes (Q4_K_M or above), if the `amendment_now` prompt changes, or if a new draw is wanted. Sources: [oinf.org Qwen4-35B-A3B](https://oinf.org/llms/qwen4-35b-a3b) (to 2026-12-11); [llamaperf RTX 5070 Ti](https://llamaperf.com/gpu/rtx-5070-ti) (community, 2026-12-08 to 12-17); Tech Radar Nov 28-Dec 7 (owner's Notion radar, private).

### TR-006

**What it is.** SGLang is an LLM serving engine, an alternative to vLLM, that reached its first 1.x release (1.0.0) on 2026-12-04. Its "deterministic mode" uses batch-invariant kernels, so the same request gives identical output however many others share the GPU. Its own blog (2025) gives a 25-45% throughput cost, and an independent paper measured 24-36%, up to 56%, on datacenter GPUs. In 1.0.0, per-request seeds are honoured even without deterministic mode, and reasoning-token counts are always reported. It needs a CUDA 13 driver. An open issue (2026-12-15) shows Qwen4's sparse-attention decode on SM120 still depending on batch size in deterministic mode.

**Why it matters here.** Watch items 1 and 6. It has the most mature deterministic mode of the large engines, and a 25-45% cost would be far below the 11x polity measured for vLLM's flag. But it cannot serve a dense 27B on 16 GB: it would need 4-bit AWQ/NVFP4 weights of about 14-15 GB, which leaves almost no KV cache. It is only usable for the 8B, for a mixture-of-experts model, or on a rented card.

**How to test it.** Only on a rented 24-32 GB card, or if polity moves to a model SGLang serves locally. Serve the same model twice, with and without `--enable-deterministic-inference`. Replay a fixed set of prompts taken from a polity call log at concurrency 8, twice per mode. Metrics: the share of byte-identical responses across the two passes, and the throughput ratio of deterministic to normal, compared with vLLM's 11x on the 5070 Ti.

**Verdict:** `watch`. Sources: [SGLang v1.0.0](https://github.com/sgl-project/sglang/releases/tag/v1.0.0); [LMSYS blog 2025-09-22](https://www.lmsys.org/blog/2025-09-22-sglang-deterministic/); [arXiv 2601.17768](https://arxiv.org/pdf/2601.17768); [SGLang #57022](https://github.com/sgl-project/sglang/issues/57022).

### TR-007

**What it is.** Qwen3.8-27B sometimes produces its end-of-turn token (`<|im_end|>`) while still inside its `<think>` block. The server then returns HTTP 200 with `finish_reason: stop` and empty content: no answer, and no error. In the report, the token sits among the two most likely for thousands of steps (log-probability -3 to -8) before winning, and the stops scatter between about 4K and 16K generated tokens. It was reported on vLLM (issue #55420, open as a feature request), where one user masks the token inside thinking with a logits processor. Because the cause is the model's own sampling, any engine can show it.

**Why it matters here.** Watch item 5 (decision quality). Polity's thinking budget is 6,144 tokens, inside the reported range. Structured output is only constrained after thinking ends, so such a call produces no JSON. It is not hidden among OBS-008's truncations: `llm_client` rejects `finish_reason == "length"` before reading content, while an empty `stop` passes that check and fails later as a JSON parse failure (then a retry). It is counted, but under a generic parse-failure label, not under its cause.

**How to test it.** No GPU needed. Scan the surviving 27B call logs (for example `bench/fixed4`, `bench/agree27b`) among parse failures and retries for calls with `finish_reason == "stop"` (recorded per call in `llm_calls.jsonl`), empty or missing content, and reasoning tokens below the budget. Report the count per decision kind, the share of all calls, and the distribution of reasoning tokens at the stop. If it is non-zero, the proposal is to log it as a distinct error class in the call log and digest, separate from `length` truncations. Any mitigation (a logit bias or a mask inside thinking) would be a later, separate arm.

**Result (2026-12-17, the scan above, CPU only).** Zero cases. The scan covered every `llm_calls.jsonl` under `polity-runs` whose `run_metadata.json` names a model:

| Model | Logs | Calls | Empty `stop` | Non-JSON `stop` |
|---|---|---|---|---|
| `qwen3.8:27b-iq3_s` (fixed4, tenseeds, agree27b, persuade27b, effortsetting) | 18 | 6,306 | 0 | 0 |
| `qwen3.8:27b` (rented RTX Pro 6000) | 2 | 3,071 | 0 | 0 |
| `qwen3:8b` | 4,095 | 349,207 | 0 | 0 |

- Every `finish_reason == "length"` record is a `budget_probe` with `completion_tokens == 1`: a deliberate one-token prompt-size probe, not a truncation.
- Every `decision` call ended with `stop` and parseable JSON. Only one was retried (`attempt == 1`, a chamber deliberation on the rented card).
- The risk window was sampled. 221 of 3,137 IQ3_S decisions (7%) generated at least 4,000 tokens, 91 reached the 6,144 thinking cap, and the longest ran to 6,551. None ended empty.
- The cap is what keeps polity out of the 6K-16K part of the reported range.

**Verdict:** `watch` (was `worth a probe`; changed after the scan). Re-check by re-running the scan if the thinking budget goes above 6,144, if the model or its quantisation changes, or if the engine changes. Sources: [vLLM #55420](https://github.com/vllm-project/vllm/issues/55420) (2026-09-05 and 2026-11-02, read 2026-12-17); [Unsloth Qwen3.8 docs](https://unsloth.ai/docs/models/qwen3.8).

### TR-008

**What it is.** "Anchoring": when a number appears in a prompt, LLM estimates move toward it. Log-probability studies show that the whole output distribution shifts, and instructions to ignore the anchor, or chain of thought, do not remove it. Separately, nine flagship LLMs voting on 48 real Swiss referenda behaved as centrists and change-averse, even though they lean left on questionnaires. And classical Downsian theory says a rational candidate moves to the median anyway.

**Why it matters here.** Watch item 5. Nominees (candidates seeking office) give ground to the public median that their prompt shows them: 85% of their moves in the first conviction block, 59% after PR #1190's prompts (OBS-070). Presidents mostly do not: conviction wins 84% of their conflicting moves (OBS-069, OBS-070). The nominees' drift could come from the anchor, from the model's centrist prior, or from the real incentive of polity's electorate. Each cause calls for a different response, and no published study has measured this in a spatial-voting setting.

**How to test it.** A preregistered three-arm comparison on matched seeds, with the forum off, the OBS-070 configuration as arm (a), and the quiz run first to confirm leaders still read their inputs:

- (a) the current prompt;
- (b) the median hidden, with poll shares only;
- (c) the median shown shifted by a fixed offset along the axis.

Metrics: the share of nominee moves toward the public median and the distance of nominee platforms to the true median at each election, with the presidents' conviction-wins share as a guard, as distributions across seeds against the rule-only twin. If (c) pulls toward the shown value, the cause is the anchor. If (b) still drifts as much as (a), the cause is the prior or the incentive, and the twin tells those two apart. Changing what the prompt shows is a mechanism change, for the owner to decide.

**Verdict:** `worth a probe`. Sources: [arXiv 2511.05766](https://arxiv.org/html/2511.05766v1); [Springer s42001-025-00435-2](https://link.springer.com/10.1007/s42001-025-00435-2); [arXiv 2606.00048](https://arxiv.org/abs/2606.00048) (v3 2026-08-02); [arXiv 2601.07108](https://arxiv.org/html/2601.07108).

### TR-009

**What it is.** "Verbalized Sampling" (ICML 2026) is a training-free method against "mode collapse", the tendency of aligned models to give the single most typical answer. The model is asked for several options with stated probabilities, and code samples from them. Related work finds that log-probabilities concentrate mass on a few options and are miscalibrated, while probabilities the model states in words are better calibrated. The owner's radars reached the same idea through "Decision Models", which output a distribution over fixed options.

**Why it matters here.** Watch item 5, and the persistent "runs look alike" pain point. Today a leader picks one enum value, so different seeds mostly reproduce the same modal choice. A stated distribution, sampled by polity's seeded random number generator, would make variation across seeds controllable and logged, instead of depending on sampling temperature.

**How to test it.** Pick one discrete leader decision (for example coalition accept or reject, or a strategy enum). Add an arm whose grammar asks for a probability per enum option, normalised in code, with the engine sampling from it under the run seed. Metrics: between-seed divergence of trajectories and the variance of the decision's outcomes, against the current arm and the rule-only twin. On quiz cases with a known right answer, check that probability mass lands on that answer. If between-seed variance rises without losing quiz accuracy, the probe confirms. Evidence so far is abstract-level: exact Verbalized Sampling numbers were not retrieved.

**Verdict:** `worth a probe`. Sources: [arXiv 2510.01171](https://arxiv.org/abs/2510.01171); [PMLR v306](https://proceedings.mlr.press/v306/zhang26hy.html); [arXiv 2411.05403](https://arxiv.org/abs/2411.05403); Research Radar Oct 31-Nov 6 (owner's Notion radar, private).

### TR-010

**What it is.** GEPA is an offline prompt optimiser (ICLR 2026 oral). A strong "reflection" model reads execution traces and feedback in plain language and proposes improved prompts, keeping a set of the best ones. The paper reports +6% on average over GRPO (a reinforcement-learning method), with up to 35x fewer rollouts, and more than 10% over the earlier optimiser MIPROv2. It ships in DSPy 3.x, marked experimental, and as a standalone `gepa` package.

**Why it matters here.** Watch item 5. Prompt wording moves polity's results (OBS-019: a count went from 6 to 44 on a prompt change). GEPA would search the wording systematically against ground truth instead of by hand. It runs entirely outside the simulation loop, so runs stay reproducible.

**How to test it.** Freeze one decision prompt and a case bank with ground truth (`bakeoff_cases.py`, quiz cases), split into train and hold-out. Run standalone `gepa` with the 27B as the task model and a strong reflection model, using the scorecard's per-case diagnoses as textual feedback. Metric: hold-out quiz and scorecard accuracy of the optimised prompt against the current one. If it improves, freeze it as a new prompt source (runs stamp it as `prompt_source_sha256` in `run_metadata.json`) and treat it as an arm in a preregistered seed block. Watch for overfitting to the bank, and for a cloud reflection model adding cost.

**Verdict:** `worth a probe`. Sources: [arXiv 2507.19457](https://arxiv.org/abs/2507.19457); [dspy.ai GEPA](https://dspy.ai/api/optimizers/GEPA/overview/); [gepa-ai/gepa](https://github.com/gepa-ai/gepa).

### TR-011

**What it is.** Two measurement ideas for whether talk changes anything. The "interaction share" S (Couture, 2026) is the share of a no-interaction twin's forecast error that the interacting group removes; groups that do not interact get S = 0. The "flip rate" (PoliticalSim, November 2026) is the share of outcomes that reverse when one channel is removed; there, party discipline flipped 29% of bills and briefings 16%. The design pattern that gives talk an effect in hybrid simulations works differently from today's forum. The LLM writes a message, the message is turned into structured features (issue, direction, number of concrete claims, the sender's track record), and a calibrated rule updates the receivers. In human data, the number of fact-checkable claims was the main driver of persuasion.

**Why it matters here.** Watch items 5 and 6. OBS-068 shows the forum is most of the model's output and changes almost nothing, which is expected while the rule crowd reads no text. Measuring S or the flip rate first gives a baseline. Any wiring of features into the crowd would be a new mechanism, which is the owner's decision.

**How to test it.** Step 1: no matched pair exists yet. The forum-on block (`bench/tenseeds`) and the forum-off block (`bench/fixed4`) also differ in prompts (PR #1190), and OBS-070 does not attribute their difference to the forum. So step 1 needs a forum-on block on fixed4's commit and seeds (GPU, about 7 h at the earlier forum-on timing; ask first). Then compute the flip rate of headline outcomes (election winners, referendum results, party splits). Compare it with the seed-to-seed noise of the forum-off arm. Polity has no real-world target, so S applies only where a reference target is defined. Step 2, only on the owner's go: an arm where each post is reduced to features that a small, preregistered rule feeds into citizens' salience or position, then re-measure the flip rate and S. Effects should be small and decaying, as in human studies.

**Update 2026-12-18 (one matched pair, Qwen4, seed 42).** A forum-on run of Qwen4 at `high` effort exists next to its forum-off twin (same model, code, seed and caps; see the TR-005 try-outs). Of the three headline outcomes, the election winners were identical (0 of 3 flipped). The forum drew half of the run's tokens, 330 posts, and Qwen4 declared no change of mind on any of them (`shift_direction: none` 330 times), so the engine's forum stance step never moved a citizen. 17 posts proposed a party move and one party was founded. That suggests a flip rate near 0 for this model on this seed, but one seed gives no noise band, so it neither confirms nor rules out an effect for the 27B; step 1 still needs the 27B block on fixed4's commit and seeds.

**Verdict:** `worth a probe` for step 1; step 2 is a mechanism decision. Sources: Research Radar Nov 7-27 (owner's Notion radar, private) (Couture, 2611.10367); [arXiv 2611.39340](https://arxiv.org/html/2611.39340v1); [arXiv 2507.13919](https://arxiv.org/abs/2507.13919); [arXiv 2610.37687](https://arxiv.org/abs/2610.37687).

### TR-012

**What it is.** "Quantisation" stores model weights in fewer bits to fit VRAM, at some cost in fidelity. Fidelity is measured by KLD, the divergence of the quantised model's next-token probabilities from full precision, and by top-token agreement. For Qwen3.8-27B, a vendor table gives a 13.84 GB IQ3_S file a KLD of 0.0325 and 92.4% agreement, against about 0.010 and 96% for Q4-class files. An independent test found Q2 to Q5 statistically tied on short benchmarks, but with thinking off. Polity's file is IQ3_S at 3.23 bits per weight, about 11 GB: smaller than any row in those tables.

**Why it matters here.** Watch item 2 (quantisation reliability). Schema-constrained decoding removes broken JSON but not a valid but wrong enum choice. An 8% or larger top-token disagreement compounds over thousands of leader calls, and the repo's observations cite a paper linking 3.23-bit quantisation to longer reasoning, which would hit the 6,144 cap more often. If quantisation is a confound, every preregistered comparison inherits it.

**How to test it.** On a rented 24-32 GB card running the same llama.cpp build and flags (`POLITY_LLM_STRUCTURED_OUTPUT=schema`, each file under its own alias so `run_metadata.json` records which one ran), serve IQ3_S 3.23, IQ4_XS and Q5_K_M (or Q6_K as the reference). Run `polity_prompt_quiz.py` and a replay of a fixed set of logged decision prompts through each. Metrics: quiz accuracy, the decision flip rate against the Q6 reference on identical prompts, mean reasoning tokens, and the cap-hit rate. Locally, UD-Q3_K_XL or IQ4_XS can also be tried with fewer slots or less context, to see what fits.

**Verdict:** `worth a probe`. Sources: [Kingy AI](https://kingy.ai/blog/qwen3-8-27b-best-quantization-gguf/) (modified 2026-12-12); [QuantDiff](https://quantdiff.com/models/qwen3.8-27b/) (2026-11-19); [arXiv 2606.00206](https://arxiv.org/abs/2606.00206) (cited in polity's OBS log).

### TR-013

**What it is.** Gemma 4 is Google's 2026 open model family. Its 26B-A4B member is a mixture of experts with about 3.8 billion active parameters per token. It reports GPQA-D 82.3 in thinking mode, and runs at about 138 tok/s at 4-bit on an RTX 5070 Ti in a single community report. Google documents no thinking-budget control.

**Why it matters here.** Watch item 6, and validity. The owner's radars repeatedly asked for "a second model family", because base-model effects can dominate persona effects. A seven-model study found that model identity explains under 3% of political-position variance, while framing explains 88-93%, so a second family will not fix median drift. Conformity and opinion dynamics, however, do vary by model, so a second family tests whether a headline claim depends on Qwen.

**How to test it.** After TR-005 (the same loading recipe), run the quiz and one short preregistered seed block on Gemma 4 26B-A4B, with `POLITY_LLM_STRUCTURED_OUTPUT=schema` and a model profile of its own: Gemma has no Qwen `enable_thinking` switch, so serving it under a Qwen alias (OBS-058) would apply the wrong thinking settings. Metrics: dispersion and saturation of leader positions (the audit 2607.23519 recommends), the conviction-wins share, and whether each headline claim of the current block keeps its sign.

**Verdict:** `watch`. Sources: [DeepMind Gemma 4](https://deepmind.google/models/gemma/gemma-4/); [llamaperf RTX 5070 Ti](https://llamaperf.com/gpu/rtx-5070-ti); [arXiv 2607.23519](https://arxiv.org/abs/2607.23519) (abstract only); Research Radar Oct 3-10 (owner's Notion radar, private).

### TR-014

**What it is.** A status pass, not a new tool. Three things changed under the older entries. First, the 27B (the Qwen3.8-27B model) is now served by llama-server, llama.cpp's HTTP server, on the setup of [ADR-052](../../adr/ADR-052-llama-server-for-the-27b-runs.md): 8 request slots sharing one memory pool, "speculation" (the model's own MTP head guesses several tokens ahead and the model checks them at once, which is faster), 24 client workers, and `--reproducibility relaxed`: a seed is not expected to give the same text twice. Second, gate G2 failed on 2026-12-18 ([`polity-state-2026-11.md`](polity-state-2026-11.md)): the rule engine (no model) is the study instrument, and the model is an optional narrator. Third, the watch items and the header above still describe Qwen3-8B on vLLM. That server still exists and is still the default for the 8B; they are just not what the 27B runs on.

**Why it matters here.** Without this pass, the index reads as six open probes, most of them for a role the model no longer has in any study.

Watch items:

| Item | Holds? | Now |
|---|---|---|
| 1. Cost of deterministic concurrent serving | Stale as written | The 4% and 11x figures are the 8B on vLLM. llama-server has no batch-invariant mode (TR-015) and ADR-052 accepts that runs do not repeat. The reference runs are on the rule engine (2026-12-23), and a recorded model run can be replayed from its call log. Reopens only for a study that needs a bit-identical model run; for the 8B see TR-017. |
| 2. AWQ against bf16 | Stale for the 27B | The 27B is a GGUF `IQ3_S` file. The same question for that file is TR-012. Still open for the 8B's AWQ, on which no planned study depends. |
| 3. NVFP4 and EAGLE-3 | Answered in part | EAGLE-3 was adopted for the 8B's vLLM server on 2026-09-26 (`docker-compose.llm.yml`). The 27B uses its MTP head (ADR-052). NVFP4 is still a probe, not adopted. |
| 4. New Qwen releases | To rewrite | The model to beat is the 27B `IQ3_S` on llama.cpp. A candidate needs a GGUF llama.cpp serves, a model profile, the quiz (`polity_prompt_quiz.py`), then ADR-052's four tests; vLLM support is no longer the bar. The newest Qwen language model in Qwen's Hugging Face listing on 2026-12-29 is Qwen4-35B-A3B (TR-005). |
| 5. Decisions that ignore their input | Open, but outside current studies | The scenario profile decides candidacy and the crowd's coalition and response answers by rule (`llm.crowd` off). OBS-007 stays open for 8B runs where the model plays the crowd. In the roles the model still has, the known case is the free journalist, which follows recency ([fourth replay](press-journalist-replay.md)). |
| 6. General radar | Holds | |

Earlier entries:

| Entry | Holds? | Now |
|---|---|---|
| TR-001 baseline | Superseded | Its baseline is the table above. |
| TR-002 Qwen4 preview | Answered | Qwen4-35B-A3B was released and tried (TR-005). No dense Qwen4 27B is in Qwen's listing. |
| TR-003 Jev | Holds | A culture note. llama.cpp v1.2.0 (2026-12-16) lists new decision models. |
| TR-004 batch invariance | To rewrite; do not run as written | It assumes 4 slots. Runs on ADR-052's setup differ anyway, so a difference would not show that #28111 caused it. Its harness, `check_intra_run_concurrency_determinism.py`, fixes `provider="vllm"`, takes no `--base-url` or `--model`, and today stops at its second arm: it does not set `llm.reproducibility: relaxed`, which `validate_config` requires above one worker (checked 2026-12-29 by validating the same config, no run). The exactness question moves to TR-015. |
| TR-005 Qwen4-35B-A3B | Holds (`watch`) | A switch would also need ADR-052's four tests. One open llama.cpp report has it collapsing with `-np 4 -kvu` on one build ([#34920](https://github.com/ggml-org/llama.cpp/issues/34920), community report). |
| TR-006 SGLang | Holds (`watch`) | Further off: the 27B runs on llama.cpp. |
| TR-007 empty answer after thinking | Holds (`watch`) | Re-scanned, speculated runs included, below. |
| TR-008 median anchoring | Not worth GPU now | It measures model leaders, which G2 took out of the studies. Still runnable. Reopen if a study uses model leaders. |
| TR-009 Verbalized Sampling | Not worth GPU now | Same reason. Also, on llama-server the client sends a JSON schema, not a grammar: the arm would be a schema. |
| TR-010 GEPA | Not worth GPU now | Same reason. The free journalist, a model role added since, has no right answer to optimise against. |
| TR-011 forum flip rate | Not worth GPU now | Step 1 needs a 27B forum-on block, and the runs ADR-052 describes are `--without forum`. Reopen if a forum is to enter a study; then add a placebo arm that replays another seed's messages ([arXiv 2612.12613](https://arxiv.org/abs/2612.12613), 2026-12-08, preprint, 200 people: simulated discussion did no better than a replayed one, and both did worse than "nobody changes"). |
| TR-012 quantisation ladder | Open, not urgent | Still a possible confound wherever the 27B's choices are read. Needs a rented card; `polity_prompt_quiz.py --base-url` still fits. |
| TR-013 Gemma 4 | Holds (`watch`) | If a second model family is wanted, the owner's December tech radar (private) also points to Muse Glimmer 1.5, a dense 30B under Apache 2.0 ([card](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B), vendor). |

So none of the six probes of 2026-12-17 (TR-004, 008 to 012) is worth a GPU run today. This is a reading of G2 and ADR-052, not a measurement, and it is the owner's to overrule.

**Areas with nothing new worth an entry** (looked on 2026-12-29, by search, not exhaustively): open-weight models that fit 16 GB beyond those above; structured output (no llama.cpp change since the pinned build was found that alters JSON spacing, and no paper found on schemas changing decisions); LLM simulation of political systems, where the December preprints seen support G2 rather than reopen it (for example [arXiv 2612.12946](https://arxiv.org/abs/2612.12946): a logistic regression passes a known "silicon sample" test more closely than GPT-3).

**How to test it.** Only TR-007 had something cheap to measure again (CPU). Same rule as 2026-12-17 (a `stop` with empty content, or content that is not JSON), on every `llm_calls.jsonl` under `polity-runs` changed since 2026-12-18 whose `run_metadata.json` names `qwen3.8:27b-iq3_s`, split by the weights file in the server command and by whether it has `--spec-type`. **Measured by us, 2026-12-29:**

| Weights served | Logs | Calls, of which one-token size probes | Empty `stop` | Non-JSON `stop` |
|---|---|---|---|---|
| 27B, with speculation | 6 | 2,712 (1,350) | 0 | 0 |
| 27B, without | 16 | 5,837 (2,902) | 0 | 0 |
| Qwen4-35B-A3B under the 27B's name, without | 4 | 2,797 (1,393) | 1 | 0 |

The one hit is the Qwen4 `low` run already reported in TR-005. No case for the 27B. Replay folders without a `run_metadata.json` are not covered.

**Verdict:** `watch`. Nothing here is a change to make.

### TR-015

**What it is.** "Speculation" is meant to change speed only: the model checks the drafted tokens, so the text should equal what it would have written one token at a time. "Batch invariance" is the property that makes this true: a token computed alone or in a group gives bit-identical numbers. llama.cpp [#25618](https://github.com/ggml-org/llama.cpp/issues/25618) (opened 2026-07-13, still open) reports that on quantised models it does not hold: speculated greedy output differs from unspeculated. A llama.cpp member wrote on 2026-10-27 that the CUDA case looks to come from different kernels for one token and for a group. A user's patch (2026-11-03, community report, written with an AI assistant, not merged) made speculated answers match unspeculated on Qwen3.8-27B `UD-IQ3_S` with a `q4_0` cache on an RTX 5080 laptop, the same GPU generation as polity's 5070 Ti: 9 of 9, against 5 of 9 unpatched, about 12% slower at 67,000 tokens of context. A draft pull request for batch invariance, [#32081](https://github.com/ggml-org/llama.cpp/pull/32081), is open and touches the CUDA code. TR-004's [#28111](https://github.com/ggml-org/llama.cpp/issues/28111) is still open too.

**Why it matters here.** Watch item 1. ADR-052 measured the same effect on polity's prompts: at temperature 0, one request at a time, 0 of 15 speculated replies equal the unspeculated ones, reasoning and answer together (the answer text alone matched on 2; measured by us). Its replay outputs (outside the repo, re-read on 2026-12-29) add this: no speculation run twice gave the same reasoning and answer on 15 of 15; at the same draft length, the full draft head and a copy trimmed to 32k words, which drafted the same tokens, also matched on 15 of 15, and copies trimmed to 16k and 8k on 13 of 15, while draft lengths 3 and 5 agreed on 1 of 15. So the text moves with speculating at all and with the draft length, and a little with the draft head. One speculated setting run twice was not tested. A merged fix would close that gap one request at a time. It would not by itself make 8 requests at once repeatable: the user's patch only treats groups of up to 4 tokens.

**How to test it.** Only once a fix is merged, and at a study boundary. `polity-runs/bench/spec/go.sh image` (needs `LLAMA_IMG` and `OUT`) with `EXACT=1` and `ARMS="1-none|;2-mtp|--spec-type draft-mtp"`: it replays logged turns at temperature 0, one at a time. The script's own report is a speed table only, so compare `solo.rows[].reasoning` and `content`, matched by `id`, between the two arm files. Metric: turns with identical reasoning and answer, 0 of 15 today, 15 of 15 to pass. This mode says nothing about concurrent requests. GPU time: unknown (no pace for it in the repo); the image build is about 22 minutes (ADR-052).

**Verdict:** `watch`.

### TR-016

**What it is.** ADR-052's image is llama.cpp b13186 plus four local patches. By b13810 (2026-12-29) upstream is 624 commits further. Those that touch this setup, all read from their pull requests:

- [#32358](https://github.com/ggml-org/llama.cpp/pull/32358) (2026-12-17): with a shared memory pool, a slot reuses another slot's identical prompt start. Author's replay of another Qwen model on an RTX 5060 Ti, 8 slots, shared system prompt: 40.5 s to 24.7 s (author's figure). The author also notes that before it, freeing one slot's memory could change another slot's numbers, which is one more source of differences in the pinned build.
- [#33562](https://github.com/ggml-org/llama.cpp/pull/33562) (2026-12-18): when the shared pool is full, a request is paused and recomputed instead of failing. It matters only for several seeds at once.
- [#35898](https://github.com/ggml-org/llama.cpp/pull/35898) (2026-12-28): changes when a conversation is saved to the prompt cache. The cross-conversation leak [#27148](https://github.com/ggml-org/llama.cpp/issues/27148) that ADR-052's first test looks for is still open, so that test stays.

A bump is a new baseline whatever these pull requests report: ADR-052 treats any new image as one.

**Why it matters here.** Watch item 6. ADR-052 left a newer llama.cpp "for a study boundary". With the model an optional narrator, speed buys little, and seeds from two builds are not compared.

**How to test it.** At the next study that uses the 27B, and only then: rebase the four patches, build (`bench/build_llama.sh`, about 22 minutes), then ADR-052's four tests in order: leak, speed, answers, one full seed. Take the commands from `polity-runs/bench/merge/REPORT.md` section 1b, with its `K` flags, `SLOTS=8 CTX=8192`, `WORKERS=8` and the new image in `LLAMA_IMG`; run without them, the same scripts test 4 slots and no speculation. A new image also needs the unit tests and a speed replay against the image it replaces. GPU time: at least about 1 h 20 (answer test two rounds of about 25 minutes, full seed about 32, from ADR-052); the leak and speed tests are not timed in the repo.

**Verdict:** `watch`.

### TR-017

**What it is.** vLLM has a batch-invariant mode (`VLLM_BATCH_INVARIANT=1`); polity rejected it in September because it ran 11.3x slower. vLLM 0.36.0 (2026-12-25) includes [#69020](https://github.com/vllm-project/vllm/pull/69020): for "compressed-tensors W4A16" weights (a 4-bit format) the mode now computes on the packed weights instead of unpacking all of them on every pass. The author's figure, on an H100, one run each, Qwen3-8B: 1.1x to 3.4x faster than the same mode before. AWQ, the format of polity's 8B, still unpacks on every pass (read in `auto_awq.py` at v0.36.0), so the change does not reach it. The repo's record of the September run (`scripts/check_vllm_batch_invariant_results.md`) blames the 11.3x on another part of the mode, the switching off of split-KV flash decoding (`num_splits=1`), which #69020 does not address. A one-author preprint ([arXiv 2611.29663](https://arxiv.org/abs/2611.29663), v2 2026-11-25; RTX 5070 Ti, vLLM 0.33.0, an unquantised 4B) found the mode gave identical text across restarts, request orders and speculation, about 4% slower. Against that, [vLLM #58899](https://github.com/vllm-project/vllm/issues/58899) (open) reports restarts that still differ with the mode on.

**Why it matters here.** Watch item 1, for the 8B only. No planned study runs the 8B in parallel, and G2 failed. The owner's December tech radar (private) proposes probing it; this entry reads that as not worth a GPU run until an 8B study is planned.

**How to test it.** (1) Serve `RedHatAI/Qwen3-8B-quantized.w4a16` on 0.36.0 with the flag off and on, and compare single-request tokens per second; stop if the flag costs more than half. (2) Compare `events.jsonl` at 1 and 8 workers with `scripts/check_intra_run_concurrency_determinism.py --years 2 --population 100 --seats 30 --workers 8`, after fixing it: its 8-worker arm lacks `llm.reproducibility: relaxed` and would be refused after the whole first arm had run (see TR-014, TR-004 row). It also takes no `--model` and asks for `qwen3:8b`, so serve the new weights with `--served-model-name qwen3:8b`; the run is then logged under the AWQ model's profile, the trap of OBS-058. The new weights are another model file, so the case bank would be re-run before any use. GPU time: unknown; the September AWQ figure with the flag (16,801 s for one arm) does not carry over to these weights.

**Verdict:** `watch`.

### TR-018

**What it is.** A correction to a reading, not a new tool. Gate G2 made the rule engine the study instrument on 2026-12-18 ([`polity-state-2026-11.md`](polity-state-2026-11.md)), and that result stands. On 2026-12-28 the owner decided that release 0.4.0 includes large runs with a strong model, so that studies can start; the local setup on his computer is to be stabilised first, with no rented GPU for now (his private todo list). Which model and which study are not decided. TR-014 to TR-017, written the next day, did not take this into account.

**Why it matters here.** Watch items 5 and 6. These statements are stale:

- TR-014, "a role the model no longer has in any study". Model runs are expected. So watch item 5 (decisions that ignore their input) is not "outside current studies" either.
- TR-014, the "Not worth GPU now" rows for TR-008 to TR-011, the "not urgent" of TR-012, and "none of the six probes of 2026-12-17 is worth a GPU run today". The readings below replace them.
- TR-016, "speed buys little". It counts for large runs. Waiting for the next study that uses the 27B still holds, and a large model study is now expected. A bump, if wanted, is decided before the first of those runs, since seeds from two builds are not compared.

TR-015 is unaffected. TR-017's reading stands for its own reason: it concerns the 8B only, and no 8B study is planned.

**How to test it.** The six probes again. None runs as written on [ADR-052](../../adr/ADR-052-llama-server-for-the-27b-runs.md)'s setup. These are readings, not measurements, and the owner's to overrule. For an 8-year forum-off seed on that setup the repo's figure is about 32 minutes ([ADR-052](../../adr/ADR-052-llama-server-for-the-27b-runs.md), 1,910 s for one seed on an older commit), which covers TR-008's arm (a) and TR-011's forum-off block; the rest is unknown.

| Probe | Reading now | What the test plan needs |
|---|---|---|
| TR-004 batch invariance | Not worth a GPU run. The reason was never G2: ADR-052 accepts that model runs do not repeat, and a difference between two of them could not be pinned on #28111. A study that needs a bit-identical model run has TR-015 to settle first. | Its harness stops at the second arm (TR-014). |
| TR-008 median anchoring | **Worth doing before those runs:** it tests whether a model leader responds to what it is given, and to which part of it. | Arm (a) runs through `polity-runs/bench/parallel.sh`, whose run flags are those of OBS-070 (set the server variables and `JOBS=1` of `bench/merge/REPORT.md` section 1, or it runs 4 slots and several seeds at once). The scenario profile has changed since, so arm (a) is a new baseline and OBS-070's figures are not its reference. The quiz runs from the same commit. Arms (b) and (c) need engine code: no option hides or moves the median. All arms are fresh runs on one setup. |
| TR-009 Verbalized Sampling | Waits for the model. Whether seeds look alike is a property of the model, so measure that on the chosen one first. | Engine code (a schema with a probability per option, and sampling), a mechanism change for the owner. |
| TR-010 GEPA | Waits for the model. A prompt optimised for one model is likely to be lost when the model changes. | A driver script, and a reflection model, which may cost money. |
| TR-011 forum flip rate | **Worth doing before those runs:** it tests whether the forum responds to what it is given, and whether it changes any outcome. Step 2 remains a mechanism decision. | A forum-on block: `parallel.sh` hard-codes `--without forum`, so the script is edited. A fresh forum-off block on the same commit and setup. ADR-052's tests ran with the forum off, so check for cut requests and fallbacks. A script for the flip rate. The placebo arm needs engine code (the `placebo` editor in the code is for the press). The 7 h figure does not carry over. |
| TR-012 quantisation ladder | Worth doing once the model is chosen, if it runs as a quantised file: a quantisation effect would be in every one of those runs. Waits, because the reference files need a rented card. | `polity_prompt_quiz.py --base-url` fits. For the replay, `polity-runs/bench/spec/go.sh image` with `DIST`, `GGUF` (the model file), its own `OUT` and ADR-052's server variables. Without renting, smaller files (Q3, IQ4_XS) can be compared with the current one if they fit, with no larger reference. |

TR-008 and TR-011 say how one model behaves: run them on the model chosen for those runs. A result from another model shows that the method works, not how that model behaves.

**Verdict:** `worth a probe` (TR-008 and TR-011). Each still needs the owner's go for the GPU.

### TR-019

**What it is.** Muse Glimmer 1.5 is a "dense" open model (every weight is used for every token, unlike the "mixture of experts" of TR-005) from Meta, sold as 30B (27.9 billion parameters in the file used here), Apache 2.0 ([card](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B), vendor). It thinks before it answers and cannot be asked not to. TR-014 pointed at it in its TR-013 row; it has its own entry because TR-013 and its test plan are about Gemma 4.

**Why it matters here.** Watch item 6, and the large runs with a strong model that release 0.4.0 includes (TR-018): it is a dense model near the 27B's size that loads on the 16 GB card.

**How to test it.** First the comprehension quiz (`polity_prompt_quiz.py`) on the cases the 27B answered, served as the 27B was then: done, below. A quiz on which the 27B scored 100% can only show another model equal or worse. The next check is polity's frozen decision bank (`bakeoff_cases.py`), with both models thinking: December's 27B was not at 100% on it (candidacy 450 of 500, without thinking). The metric that decides is candidacy accuracy, Glimmer minus the 27B, request by request; the rule is in `polity-runs/bench/glimmer15-bank/PREREGISTRATION.md`; it was running when this entry was written, and its result is to be a later update. A switch would also need ADR-052's four tests ([ADR-052](../../adr/ADR-052-llama-server-for-the-27b-runs.md)).

**Result (2027-01-02, measured on polity).** The rule was fixed before any GPU step, in `polity-runs/bench/glimmer15/PREREGISTRATION.md`: at least 90% on every question type, no type more than 2 cases below the 27B, and no more invalid or unanswered answers than the 27B. The file was ISTA-DASLab's GSQ-RCO [`IQ3_S`](https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF) (3.24 bits per weight without the 2.69 GB token embedding, the table that turns words into numbers, which stays in system RAM, 3.86 with it; the 27B's 3.23 counts all its weights). It was served as the 27B was for the December quiz (llama.cpp b13186, 4 slots of 16K tokens, the KV cache, the model's memory of the text it has read, in 8 bits, no speculation: not ADR-052's setup) with the 27B's client profile. The 27B was not rerun: its answers are those of 2026-12-18.

- **Quiz** (108 unique cases over two draws: 65 president turns, 43 nominee turns, each asked several questions). Neither model gave an invalid or unanswered answer. The 27B was right on every question. Glimmer gave **one wrong answer** (`rival_nearer` 42/43, in the second draw) and was right on the 12 other question types. **The rule passes.** Six of the 13 types have the same correct answer in every case, so they test reading only.
- **Cost per decision.** It wrote about half as many tokens (median 277 against 547) and a call took 13.4 s on average against 20.3 s (144 calls each, 4 at once), at a similar decode speed (56 against 60 tok/s, one 512-token request each). It used 11,662 MiB of GPU memory after load and 12,031 MiB during the quiz; the 27B's was not recorded then.
- **Not the same instruction.** `medium` effort renders in Glimmer's template as "Reasoning strength: 32", on a scale of 8 to 512 whose default is 512. The template also adds its own system lines, including today's date, and the two files set a different `top_k`, the number of candidate next tokens the sampler keeps (64 and 20).
- **Before any run.** For Glimmer on this llama.cpp build, a request's thinking budget is silently ignored: a request given a budget of 32 tokens wrote 1,416. No quiz call went past 436 tokens, so it changes nothing here.
- **Not done.** No seed run, none of ADR-052's four tests, no other effort level, no vision. The quiz served Glimmer under the 27B's alias, so the server answers with the 27B's name; the file served is in the `/props` answer saved with each draw (the trap of OBS-058).

The 27B stays the model of the runs. The owner wants Glimmer tested further (2027-01-02).

**Verdict:** `worth a probe`. Not `adopt candidate`: the quiz cannot show it better than the 27B, and no run was made.

**Update 2027-01-02 (the decision bank, measured on polity).** The probe above is done. The rule was fixed before any scored GPU call, in `polity-runs/bench/glimmer15-bank/PREREGISTRATION.md`; the figures are from `REPORT.md`, `analysis.txt` and `probes/probes.tsv` next to it. Both models thought at `medium` effort, which is not the same level on the two, on llama.cpp b13186 (not ADR-052's setup).

- **Candidacy: no difference shown, which is not "equal".** Glimmer answered 436 of 500 units correctly (87.2%), the 27B 435 (87.0%). The mean difference per request is +0.2 points, 95% interval -7.9 to +8.3 (20 requests of 25 citizens). The rule needed an interval within 3 points each side to say "equal".
- **How to read 87%.** Only 98 of the 500 citizens should declare, so answering no to all of them scores 80.4% (402 of 500).
- **The two models err in opposite directions.** Glimmer under-declares (47 missed, 17 wrong yes), the 27B over-declares (14 missed, 51 wrong yes).
- **A warning sign, not a measure.** On the reaction-to-a-scandal cases, the model says how much one event adds to a citizen's attention to recent events. The 27B added less when that attention was already high (0.9 against 0.0), under all five ways of writing the same input. Glimmer did the opposite under two of the five (indented, and renumbered). Each way has only 2 requests.
- **Other counts.** The first-choice votes (40 of 40) and pressure decisions (24 of 24) were right for both. Glimmer gave one invalid answer in 45 representative responses, the 27B none. With the candidates renumbered, Glimmer chose the same nominee 16 times of 23, the 27B 20; and on the renumbered coalition cases Glimmer agreed with its answer on the unchanged case 4 times of 5, the 27B 2. Small counts, no verdict.
- **The thinking limit, why it is ignored.** In b13186 the Muse Glimmer chat handler (`common/parsers/muse-glimmer.cpp`) does not declare the tags that open and close the thinking block, and the server only counts a budget when it has the closing one. llama.cpp [`5e6424ef9`](https://github.com/ggml-org/llama.cpp/commit/5e6424ef9) (2026-12-21) reworks that handler and sets both tags. Not built or tested here.
- **The fix without a new build: four fields in each request.** `reasoning_budget_tokens`, `reasoning_budget_start_tag` (`" to=self<|message|>"`), `reasoning_budget_end_tags` (`["<|eom|>"]`) and `reasoning_budget_message` (`""`; without it the budget does nothing). Tried on single probes with budgets of 32 and 300 tokens (56 and 321 written), not at the runs' 6,144 and not in polity's client. With `<|eom|>` alone as the end tag, the model may open a second thinking block with a budget of its own; the end tag `<|eom|><|start|>assistant to=user<|message|>` forces the answer (also tried). The bank sent no budget.
- **Limits.** One pass per case, 20 requests, one population and one prompt wording, temperature 0 where Glimmer's card recommends 1.0. 4 requests at once, so not bit-repeatable; the image predates llama.cpp's support for Glimmer 1.5. No seed run and none of ADR-052's four tests.

**Open, the owner's decision:** whether to pursue Glimmer as a second model. The 27B stays the model of the runs.
