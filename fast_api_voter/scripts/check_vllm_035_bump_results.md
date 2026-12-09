# vLLM 0.31.0 to 0.35.0 (measured 2026-12-09)

Image `vllm/vllm-openai:v0.35.0` (`sha256:626d4b152473`, pushed 2026-12-08; Python 3.14, CUDA 13.2.1, xgrammar 0.2.9) against the pinned `v0.31.0` (`sha256:c1c9f6fd5c10`), same day, same code, same flags
(`docker-compose.llm.yml`: Qwen3-8B-AWQ, EAGLE-3, `disable_any_whitespace`), one server at a time, RTX 5070 Ti.
Run by `scripts/vllm_bump_protocol.sh v0.35.0` (`NEED_GB=30`; the image was already pulled). Data:
`~/Documents/Dev/polity-runs/vllm-v0.35.0-full/` (`chain.log`, `bank/scorecard.md`, `order/`).

**Verdict: a DRAFT pin, with open items that moved and were not resolved.** Nothing crashed and the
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

## Not settled

1. **Two of ten `chamber_poles` calls run their reasoning to the length limit** (13,296 and 14,061 reasoning tokens
   of a 16,384 context, `finish_reason=length`, no answer: `LlmResponseError: content is None`). The 0.31.0
   control had none; the family's mean cost went from 13.5 s to 38.1 s. Output is deterministic, so this is
   the server's drift, not noise. But this family flipped both ways at earlier bumps (0.31.0 had two runaway generations that
   0.30.0 did not, 0.34.0 had one), so it is one session against one session, not a proven rate. Those bank cases carry no thinking
   cap; production caps `vote_cast` and `chamber` at 2048 thinking tokens (`docker-compose.llm.yml`, which says the
   runaways appear only without it), and the 2-year runs on 0.35.0 show no `finish_reason=length` call. So this
   is a risk to the bank, not yet shown for a production run.
2. **A 256-token thinking budget no longer leaves room for the answer** on the checked case (`vote_first_choice`
   `68bf7b06c7662e6f`): reasoning stops at exactly 256, `finish_reason=stop`, and the answer does not decode.
   The tracked `check_thinking_token_budget_results.md` (0.31.0) has it decoding (972 reasoning tokens with no
   budget; 1034 now). The protocol does not run this step on the control, so the same-day comparison was not made;
   a budget of 64 still decodes. The production cap of 2048 was not run on 0.35.0 at all.
3. **The trajectory shift** above (more `pressure_action` calls, a slower `campaign_positioning` call): not explained.
4. OBS-020 is unchanged: one same-seed pair, xfail as before.

## Not verified

- The profiles `llm-4b`, `llm-nvfp4`, `llm-gemma4` and `llm-granite` move with the pin but were not run on 0.35.0
  (a different model or flags for the last two). The 4b and nvfp4 files say "identical server build to the shipped
  stack" and follow it; gemma4 and granite are probes.
- `docker-compose.llm-h100.yml` and the rented-pod template (`plan-rented-gpu-runs.md`) stay on v0.31.0: this
  image is CUDA 13.2.1 and was only run here, on an RTX 5070 Ti.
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
