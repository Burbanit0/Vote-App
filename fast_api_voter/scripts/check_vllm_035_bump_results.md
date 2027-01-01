# vLLM 0.31.0 to 0.35.0 (measured 2026-12-09)

Image `vllm/vllm-openai:v0.35.0` (`sha256:626d4b152473`, pushed 2026-12-08; Python 3.14, CUDA 13.2.1, xgrammar 0.2.9) against the pinned `v0.31.0` (`sha256:c1c9f6fd5c10`), same day, same code, same flags
(`docker-compose.llm.yml`: Qwen3-8B-AWQ, EAGLE-3, `disable_any_whitespace`), one server at a time, RTX 5070 Ti.
Run by `scripts/vllm_bump_protocol.sh v0.35.0` (`NEED_GB=30`; the image was already pulled). Data:
`~/Documents/Dev/polity-runs/vllm-v0.35.0-full/` (`chain.log`, `bank/scorecard.md`, `order/`).

**Verdict: a DRAFT pin; the two items that were open are now measured (below), what remains is the trajectory and chamber drift.** Nothing crashed and the
gate passes; the owner decides whether the two open items matter.

## Release notes (v0.35.0, read 2026-12-09)

Read in full for what touches this stack: Python 3.14 and CUDA 13.2.1 become the image default, `xgrammar==0.2.9`,
`transformers >= 5.16.1, < 5.26.0`. Removed: the `lm-format-enforcer` structured-outputs backend (we use xgrammar),
Mamba1 models, `--mamba-cache-mode`, `--log-config-file`, `--disable-cascade-attn` (none is in our compose flags).
Added: several structured-output backends on one server under `backend=auto`. Nothing in them mentions Qwen3, AWQ,
EAGLE-3, `disable_any_whitespace` or the `--model` option. The compact-separators code was read in
`backend_xgrammar.py` at the tag (line 133).

## The gate

The client sends each schema as its xgrammar grammar (ADR-041), so the compact-JSON change that sank 0.32 to 0.34
(vLLM PR #58067, EXP-025, EXP-026) does not reach us. `backend_xgrammar.py` at v0.35.0 still passes
`separators=(",", ":")` for a schema, with no setting for it: the pass is the client's, not the server's.

| check | v0.31.0 | v0.35.0 |
|---|---|---|
| `response_sweep` probe (50 answers) | 48/50 | 48/50 |
| grammars regenerated inside the image (`gen_wire_grammars.py --check`, log `gen-wire-grammars-check.log`) | xgrammar 0.2.7, committed | 84 of 84 equal, xgrammar 0.2.9 |
| determinism within a run (batch 1, 5, 25, 50, 10 sequential) | | PASS |
| determinism across a restart | | PASS |
| three restarts | | healthy in 30 to 32 s each |
| live suite | | 11 passed, 1 xfailed (OBS-020, as before) |
| KV cache, cold start | 30,656 tokens (1.87x) | **26,112 tokens (1.59x)**, 15% smaller |
| KV cache, after a restart | | 30,208 tokens (1.84x), three times |

## The frozen bank (174 cases, scored against the 0.31.0 control)

Validity (except `chamber_poles`, below), the thinking gate (341 reasoning tokens on, 0 off) and the logprob gate (16 of 16 aligned, separation
+0.998 against +0.997) are the same. 15 of 174 rows give another answer text:

| family | rows that differ | note |
|---|---:|---|
| `positioning_poles` | 10 of 10 | same cost (26.8 s against 27.0 s), reasoning tokens +1% |
| `chamber_poles` | 3 of 10 | two of them are the open item 1 below |
| `vote_first_choice` | 1 of 14 | |
| `reaction_scandal` | 1 of 10 | |
| every other family | 0 | including the 45 `response_sweep` rows, byte-identical |

The scorecard's "acceptance" lines read `False` for `candidacy` and `representative_response`: they are read on
the control and compare it with the fixed 0.28.0 expectations, so they say nothing about the new server.

Per-stream decode on the bank is the same (`vote_cast` 8.0 s against 8.1 s, `candidacy` 2.0 s against 2.0 s).
The 2-year A/B runs are NOT the same work: the simulation takes another path on 0.35.0, deterministically (the two
runs of each arm agree: `pressure_action` 177 calls in both 0.35.0 runs against 157 in both 0.31.0 runs, 111
against 98 in the warm-up; `chamber_deliberation` 114 and 113 against 110 and 111). So the wall times differ
because the calls do, and one call grows by itself: the single `campaign_positioning` call takes 41.5 s and
5,232 tokens against 24.4 s and 3,236 on 0.31.0. Throughput is 2 to 9% lower (430 to 437 tok/s against 448 to
472). Whether that is the server or the path was not separated.

| run | calls | wall | tok/s |
|---|---:|---:|---:|
| 1-year warm-up, 0.35.0 / 0.31.0 | 201 / 189 | 185 s / 176 s | 431 / 419 |
| 2-year, 0.35.0 | 324, 323 | 280 s, 275 s | 430, 437 |
| 2-year, 0.31.0 | 300, 301 | 233 s, 249 s | 472, 448 |

## The two open items, run on both servers the same day (2026-12-10 local)

`~/Documents/Dev/polity-runs/vllm-v0.35.0-open-items/` (one detached script, 03:07 to 03:21 UTC next day by the
machine's clock): the thinking-budget step twice per server, then `run_bakeoff.py --arm thinking_budget_2048
--families vote_first_choice chamber_poles` per server.

1. **The 256-token thinking budget is a real regression, repeatable.** (Not borne out on 2026-12-26: the same server
   honoured it twice; see `check_vllm_036_bump_results.md`.) v0.35.0: 256 stops at 256 and the answer does
   not decode, twice, and "Not shown to be honoured". v0.31.0: honoured, 256 decodes, twice (972 reasoning tokens
   with no budget on 0.31.0, 1,052 on 0.35.0). A budget of 64 decodes on both. The production budget is 2048:
   with it, all 14 `vote_first_choice` cases and all 10 `chamber_poles` cases decode on both servers, and
   `vote_first_choice` is identical answers and text on 14 of 14. So a smaller budget than 2048 must not be
   adopted on 0.35.0 without re-checking.
2. **The chamber runaways need the missing cap.** Under the production 2048 cap, 0 of 10 `chamber_poles` calls
   reach `finish_reason=length` on either server, and all 10 decode. The 2 of 10 runaways above are real but only
   without the cap.
3. **The chamber answers still moved, with the cap.** 4 of 10 chamber cases give another answer on 0.35.0 (in all four
   0.35.0 picks motif 701 with delta 0 for more units). The family's drift sensitivity reads flat on 0.31.0
   (separation +0.000, P 0.577 at both levels) and moves on 0.35.0 (separation +0.578). This family flips both ways
   between bumps; there is no truth to score it against here, so it is a difference, not a verdict.

## Not settled

1. **Two of ten `chamber_poles` calls run their reasoning to the length limit without the cap** (13,296 and 14,061
   reasoning tokens of a 16,384 context, no answer). The cap removes it (item 2 above).
2. **The simulation takes another trajectory on 0.35.0** (more `pressure_action` calls, a slower
   `campaign_positioning` call): not explained.
3. **The chamber answers move under the cap** (item 3 above): whether it changes a run's outcome was not measured.
4. OBS-020 is unchanged: one same-seed pair, xfail as before.

## Not verified

- The profiles `llm-4b`, `llm-nvfp4`, `llm-gemma4` and `llm-granite` move with the pin but were not run on 0.35.0
  (a different model or flags for the last two). The 4b and nvfp4 files say "identical server build to the shipped
  stack" and follow it; gemma4 and granite are probes.
- `docker-compose.llm-h100.yml` and the rented-pod template (`plan-rented-gpu-runs.md`) stay on v0.31.0: this
  image is CUDA 13.2.1 and was only run here, on an RTX 5070 Ti.
- The only production budget is `llm.thinking_token_budget: 2048` (`polity_config.yaml:668`, a config grep), sent on
  `vote_cast` and `chamber_deliberation`; the budget runs above used the bank's cases, not a full simulation.
- The full startup log was read only through the protocol's grep, not line by line.

## Field order (ADR-030)

`check_schema_order.py isolation`, `run` (control twice, alphabetical, and the six permutations) and `decide`:
"the controls' order stands". No order beats the control on this tag, so the production order is unchanged.

## Disposition

Pin `vllm/vllm-openai:v0.35.0` in the compose files of the local profiles (not the H100 one), as a draft. Rollback: revert the change and
`docker compose -f docker-compose.llm.yml up -d`; the 0.31.0 image stays local.

## How it was run

`PULL=1 PROBE_ONLY=1 scripts/vllm_bump_protocol.sh v0.35.0` for the probe, then `NEED_GB=30
scripts/vllm_bump_protocol.sh v0.35.0 ~/Documents/Dev/polity-runs/vllm-v0.35.0-full` detached: 10:39 to 15:35 UTC
(4 h 56, of which the field-order step was 3 h 40; the "about 1 h 15" in the script's header predates it). The
v0.34.0 image was removed beforehand to make room (the owner's OK); its probe data stays in
`polity-runs/vllm-v0.34.0/`.
