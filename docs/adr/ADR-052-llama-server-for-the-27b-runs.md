# ADR-052: the 27B runs are served by llama-server, on a setup that passed four tests

**Status**: Proposed (2026-12-27). The owner chose the direction (llama.cpp first, vLLM kept as the alternative) and asked
for this record; merging the PR that carries it is the acceptance. No code of this repository changes with it.
**Date**: 2026-12-27
**Context**: since the journalist's first run ([`press-journalist-run.md`](../plan/polity/press-journalist-run.md)) the
Qwen3.8-27B runs on the owner's 16 GB card are served by llama-server, reached through the vLLM client in schema mode, with
no decision record. [ADR-001](ADR-001-serving-layer-ollama-vs-llama-server.md) had set llama-server aside in August, for
Ollama, and vLLM then replaced Ollama. In December the three servers were compared and the useful behaviour of vLLM and
Ollama was looked for, or added, on llama.cpp. vLLM's measured leads were speed with several requests at once, the JSON
layout pinned by the client ([ADR-041](ADR-041-json-spacing-is-part-of-the-prompt.md)), and token accounting. Ollama showed
no measured advantage over llama-server.

> **Where the evidence lives**: outside this repository, on the owner's machine, in
> `~/Documents/Dev/polity-runs/bench/merge/`: `REPORT.md` (every figure below, with its folder of raw results) and
> `PREREGISTRATION.md` (the rule each test was read by, written before the test ran). The server patches are on the local
> branch `polity` of `~/Documents/Dev/llama.cpp`. Neither is pushed anywhere.

## Decision

- **llama-server serves the 27B runs.** vLLM stays what `llm.provider: vllm` means by default, the server of the 8B and
  the alternative; Ollama stays selectable. Nothing is removed. On the 16 GB card the 27B has no vLLM setup: its only vLLM
  profile is the FP8 checkpoint served on an 80 GB card (`docker-compose.llm-h100.yml`).
- **The client does not change.** A run reaches llama-server with `--provider vllm`, a `--base-url` on its port, and
  `POLITY_LLM_STRUCTURED_OUTPUT=schema` (the switch `structured_output_mode` already has: llama-server has no
  `structured_outputs.grammar` field). There is no provider of its own: the model name `qwen3.8:27b-iq3_s` selects a profile
  marked `server="llama-server"` (`model_profiles.py`), and the client refuses that model without the switch.
- **The setup**, for the next study:

  | Part | Value |
  |---|---|
  | Image | `polity-llama:ac5b7b693`: llama.cpp b13186 (the build the earlier 27B runs used) plus four patches, built locally |
  | Model | Qwen3.8-27B, GGUF IQ3_S at 3.23 bits per weight, key and value cache in `q8_0` |
  | Speculation | `--spec-type draft-mtp` (the model's own multi-token head, default draft length) |
  | Cache | `-kvu --kv-unified-per-slot 16384`: one pool for all slots, at most 16,384 tokens per request |
  | Slots | 8, on a pool of 65,536 tokens (`--parallel 8 -c 65536`); 14.6 of 16.3 GB of GPU memory |
  | Run | `--thinking-token-budget 6144`, `--reproducibility relaxed`, `--workers 24` |

- **A setup is a baseline.** Every seed of a study runs on one setup, and seeds from two setups are not compared:
  speculation and batching change the text of an answer (see Measured). The three steps measured on the way (speculation
  alone; with the shared cache on 4 slots; with 8 slots) are three baselines, and none is mixed with the stage 2 runs of
  [`press-diversity-plan.md`](../plan/polity/press-diversity-plan.md), made without speculation.
- **A new setup passes four tests before a study uses it**, in this order, each read by a rule written before it runs:

  | # | Test | Passes if |
  |---|---|---|
  | 1 | Leak test: 168 requests with a marker each, two variants; server and kernel logs | no answer holds another request's marker, 0 errors; no grammar error, no recurrent-state warning, no GPU fault |
  | 2 | Speed, on a replay of logged prompts, each arm twice | at least 5% faster alone or under load, and more than twice the gap between the two runs; at most 2% lost on the other figure; 0 errors |
  | 3 | Answers: 89 logged turns at the runs' temperature, 8 sampling seeds, against the server without speculation | 0 errors; of six comparisons (three choices, three reasoning lengths), none flagged twice with the same sign, at most one outside its 95% interval over 8 seeds against 8 |
  | 4 | One full seed through the launcher, in a new folder | completed, 0 fallbacks, 0 retries, clean server log, no request cut for lack of room |

  A new image needs all four and its unit tests. So does a flag that changes how requests are computed (speculation, the
  cache, the number of slots, how many requests are sent at once). A flag that only changes the output's format needs its
  own replay check, then test 4. The commands of the four tests are in `REPORT.md`, section 1b.
- **The patches** are four commits on llama.cpp's `polity` branch for three additions, each with a unit test: reasoning
  tokens in `usage.completion_tokens_details.reasoning_tokens`; vLLM's field name `thinking_token_budget` accepted as the
  reasoning budget (it was silently ignored; this repository's client already sends llama-server its own name);
  `--json-fixed-spacing`, one layout for schema output, and the fix of a fault in it. No run needs them today: the image
  runs a full seed at the speed of the official one.
- **`--json-fixed-spacing` is off.** In schema mode the model chooses its spacing (12 answers of 15 spaced, 3 compact),
  so ADR-041's layout is not enforced on llama-server. The option gives `", "` and `": "` and the schema's field order on
  15 answers of 15. It changes every answer's layout, so it is switched on at the start of a study, never inside one.

## How to use it from this repository

The server script, the launcher and the model file are outside this repository, in `~/Documents/Dev/polity-runs/bench/`
(`B` below). The GPU serves one thing at a time: ask the owner before starting a run, and check `nvidia-smi` and
`docker ps` first. The launcher refuses to start when the GPU or the container `bench-llama` is in use. `serve_llama.sh`
does not check: it removes a running `bench-llama` and starts its own.

**Once: the image.** `$B/build_llama.sh` builds what is checked out in `~/Documents/Dev/llama.cpp` (branch `polity`, clean
tree) with upstream's own Dockerfile and prints the tag, `polity-llama:<commit>`. About 22 minutes on every core.
`docker image inspect polity-llama:ac5b7b693` says whether it is already there.

**A set of seeds, the usual way: the launcher.** From the repository root, on a commit with no uncommitted change:

```bash
B=~/Documents/Dev/polity-runs/bench
LLAMA_IMG=polity-llama:ac5b7b693 SPEC="--spec-type draft-mtp -kvu --kv-unified-per-slot 16384" SLOTS=8 CTX=8192 JOBS=1 \
  $B/parallel.sh fast_api_voter <new output folder> "21 22 23"
```

`PY=<python>` names another Python environment than the launcher's default, which is one checkout's own `.venv`.

It starts the server, runs the seeds one after the other, stops the server and keeps its log. `JOBS=1` is what was
validated. Without it the launcher runs up to 3 seeds at once, which is not measured on this setup. The server still
computes at most 8 requests at once, the case the leak test and the answer test ran, so tests 1 to 3 hold; what is not
shown is test 4, a full run: the 8 slots then stay busy on a pool of 65,536 tokens, and requests wait longer against the
600 s timeout. So the first set made that way is its own test 4, read by the checks below. `JOBS` is part of `SETTINGS`:
a study is made at one value, and seeds made at two values are not compared. It writes the commit, the
image, the server flags and the run options to `<output folder>/SETTINGS` and refuses a folder made with other settings,
which is what keeps one study on one setup. Started again after a stop, it skips finished seeds and resumes cut ones.
`DRY=1` prints what it would do. Its run options are those of the stage 2 runs (`--profile scenario --without forum
--years 8 --population 100 --seats 15`); options given after the seeds are added to them.

**One run by hand**, to debug or for other options:

```bash
B=~/Documents/Dev/polity-runs/bench
ALIAS=qwen3.8:27b-iq3_s LLAMA_IMG=polity-llama:ac5b7b693 EXTRA="--spec-type draft-mtp -kvu --kv-unified-per-slot 16384" \
  $B/serve_llama.sh $B/models/Qwen3.8-27B-IQ3_S-3.23bpw.gguf 0 8 8192     # <gguf> <layers on CPU> <slots> <tokens per slot>
cd fast_api_voter
POLITY_LLM_STRUCTURED_OUTPUT=schema POLITY_LOG_PROMPTS=1 PYTHONPATH=$PWD python scripts/run_polity_flagship.py \
  --engine llm --provider vllm --base-url http://localhost:8001/v1 --model qwen3.8:27b-iq3_s \
  --thinking-token-budget 6144 --reproducibility relaxed --workers 24 --max-batch-replays 2 \
  --seed 21 --run-id seed21 --output-dir <output folder>      # plus the study's own options
# `python` is the backend's environment (fast_api_voter/requirements.txt); the launcher takes it as PY=<python>
docker logs bench-llama > <output folder>/server.log 2>&1; docker rm -f bench-llama
```

**What a run records.** `run_metadata.json` holds the image and its id (`vllm_image`, `vllm_image_id`), the server's whole
command line (`vllm_command`), `llm_structured_output: "schema"` and the commit. The field names say vLLM because the
client is the vLLM one; `vllm_version` is empty.

**After a run**, before its figures are used: `"llm_fallback": 1` appears in no line of `events.jsonl`, every call of kind
`decision` in `llm_calls.jsonl` has `finish_reason` `stop` (the `budget_probe` calls ask for one token and end with
`length`), and the server log has no `truncated = 1`, no "non-consecutive token position" and
no "empty grammar stack". No answer repeats one character many times, a possible sign of a corrupted cache (llama.cpp
[#34963](https://github.com/ggml-org/llama.cpp/pull/34963), open): from `fast_api_voter/`,
`python scripts/check_observations.py repeats <output folder>` exits 0 (1: it found one, and prints where, so read it, a
table rule or a long decimal also counts; 2: part of the folder could not be checked).

**Back to vLLM**: start the vLLM server as before, give the run that server's `--model` and `--base-url` (port 8000), and
leave `POLITY_LLM_STRUCTURED_OUTPUT` unset. The commands above do not work against vLLM as they are: they name the
llama-server model and port 8001.

## Measured

All on the owner's RTX 5070 Ti, image `polity-llama:ac5b7b693` unless said, 0 errors in every arm.

| What | Before | Adopted setup |
|---|---|---|
| Full run of seed 11 (scenario profile, 8 years) | 3,654 s, 11.0 s per decision (stage 2: official image, no speculation, 4 slots) | 1,910 s, 5.7 s per decision, 0 fallbacks, 0 retries |
| Tokens per second, one request at a time | 57.8 | 102 |
| Tokens per second, 8 requests pending | 212 (speculation and shared cache, 4 slots) | 294 |
| Leak test | 0 leaks in 168 requests on each of 7 earlier configurations (a cache per slot, 4 slots, the test's default of 4 requests at once) | 0 leaks in 336 requests, 8 at once |
| Answer test, 8 requests at once, 712 requests | reference: no speculation | 0 of 6 comparisons outside its interval, in each round and over 8 seeds against 8 |

- **The steps on seed 11**: speculation alone 2,043 s and 6.6 s per decision; with the shared cache 2,395 s and 6.3; with 8
  slots 1,910 s and 5.7. One seed each. The five runs of seed 11 tell different stories (15 to 90 amendment votes): under
  `relaxed` a seed does not repeat, with or without speculation, so a full seed shows that a run completes, not that
  decisions are unchanged. Only test 3 speaks to that.
- **Speculation changes the text.** At temperature 0, one request at a time, the server without speculation repeats itself
  on 15 requests of 15; with any speculation the reasoning differs on 15 of 15. The cause was measured: checking several
  drafted tokens in one batch moves the main model's numbers by up to about 0.1, which flips near-ties (90 first
  differences of 90 are the runner-up token, at a gap of 0.004 to 0.101). It does not let through tokens the model rejects.
- **The closest figure in the answer test**: the share of `no` on amendment votes, +3.8 points [+0.0, +7.8] over 8 seeds
  against 8. The interval includes 0, so the rule does not count it; the two halves of the reference differ by +3.1
  [-3.8, +10.0]. The test's weakness: a run sends one sampling seed, so the turns of a repeat share a random stream and its
  intervals may be somewhat narrow.
- **Why the shared cache**: with a cache per slot, the default, llama.cpp decodes in one pass only slots with consecutive
  numbers (`split_equal` in `src/llama-batch.cpp`), so 2 or 3 requests on scattered slots are decoded one after the
  other. Shared, 3 requests at once run 35% faster (4 slots). A run has 4 requests or more in flight 26 to 33% of its time.
- **Against vLLM**, on Qwen3-8B with 16 slots and no thinking: llama-server gives 134 tokens per second alone and 942 with
  16 requests at once, vLLM 217 and 1,529. Both scale 7.0 times from 1 to 16; the earlier "3.5 against 7.0" compared a 27B
  on 4 slots with an 8B on 16. The gap of 1.6 is not like for like (file format, vLLM's own speculation).
- **Already in the official server, nothing to patch**: `POST /v1/chat/completions/input_tokens` returns the logged prompt
  token count on 545 prompts of 545 without using the model; logprobs work with and without speculation.

## Consequences

- No strict reproducibility on this setup: speculation is not bit-exact, and several requests at once are not either. The
  27B runs stay `--reproducibility relaxed`, and conclusions rest on several seeds of one setup.
- A setup change costs the four tests. The longest: the answer test, two rounds of about 25 minutes, and the full seed,
  about 32 minutes on this setup.
- The image is a local build of a local branch. It can be rebuilt from llama.cpp b13186 and the four commits, on this
  machine only until the branch is pushed somewhere. The official image of the same build
  (`ghcr.io/ggml-org/llama.cpp@sha256:bb35e42e...`, the default of `serve_llama.sh`) runs the same setup without the
  patches' three additions.
- ADR-041's layout is not enforced on these runs until `--json-fixed-spacing` is switched on or the client sends its
  grammar to llama-server.
- Not measured: several seeds at once on 8 slots (`JOBS` above 1). The launcher's limit of 3 was worked out for 4 slots,
  from the 600 s request timeout.
- Not done, each a change of its own in this repository: a pinned llama-server setup beside the vLLM and Ollama compose
  files, with an update check like vLLM's; llama-server as a default provider; counting prompt tokens through the
  endpoint above (132 model calls in seed 11's stage 2 run, one per decision); reading `reasoning_tokens`; one
  sampling seed per call.

## Not chosen

- **A trimmed vocabulary for the draft head** (the 32k variant, draft length 5): 12 to 14% faster alone on prompts it was not
  built from, but not cleared by the answer test (amendment `no` +4.7 points [+1.2, +8.4] over 8 seeds against 8, 2
  comparisons of 6).
- **A separate draft model** (DFlash 2): 15.3 of 16 GB, no room left.
- **Longer or shorter drafts, a higher acceptance threshold**: draft length 2 gains nothing, 6 and `--spec-draft-p-min 0.5`
  lose. Lengths 4 and 5 gain under load on one seed's prompts and were not taken to the answer test.
- **`--cache-ram 0 --no-cache-idle-slots`**: the default flags do not leak, so there is nothing to fix.
- **A newer llama.cpp** (b13719: 19 to 23% faster at 4 requests without speculation, on a figure later found unstable)
  and two upstream changes: left for a study boundary, since the base is part of the baseline.
- **Moving the 27B to vLLM, or the runs back to Ollama**: not measured on this model; nothing in the comparison asks for it.
