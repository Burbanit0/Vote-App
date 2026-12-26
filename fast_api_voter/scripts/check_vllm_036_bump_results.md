# vLLM 0.35.0 to 0.36.0 (measured 2026-12-26)

Image `vllm/vllm-openai:v0.36.0` (`sha256:690e6f539ad5`, release published 2026-12-25; Python 3.14, CUDA 13.2,
xgrammar 0.2.9) against the pinned `v0.35.0` (`sha256:626d4b152473`), same day, same code, same flags
(`docker-compose.llm.yml`: Qwen3-8B-AWQ, EAGLE-3, `disable_any_whitespace`), one server at a time, RTX 5070 Ti.
Run by `scripts/vllm_bump_protocol.sh v0.36.0`, then two follow-ups. Data:
`~/Documents/Dev/polity-runs/vllm-v0.36.0-full/` (`chain.log`, `bank/scorecard.md`, `order/`, `bank-cap/`,
`budget-*.md`, `followups.sh`).

**Verdict: pin it (draft). Nothing measured blocks it, and the gain is small** (more KV cache, speed unchanged).

## Release notes (v0.36.0)

Read for what touches this stack (highlights, dependencies, build, breaking changes): `transformers 5.25.1`,
`huggingface-hub 2.6.0`, `meteorjson` replaces `orjson`. The removals (the gRPC `Render` service, `gptq_gemm` and
`ExllamaLinearKernel`, `oss-harmony`, `nixl-cu12`) name nothing in our compose flags. The notes do not mention
xgrammar, `disable_any_whitespace` or `--model`. `backend_xgrammar.py` at the tag still passes
`separators=(",", ":")` for a schema (line 139), with no setting for it.

## The gate

| check | v0.35.0 | v0.36.0 |
|---|---|---|
| `response_sweep` probe (50 answers) | 48/50 | 48/50 |
| grammars regenerated inside the image (`gen_wire_grammars.py --check`) | committed | 87 equal, xgrammar 0.2.9 |
| determinism within a run (batch 1, 5, 25, 50, 10 sequential) | | PASS |
| determinism across a restart | | PASS |
| three restarts | | healthy in 26 to 27 s each |
| live suite | | 11 passed, 1 xpassed (OBS-020's same-seed test) |
| KV cache | 30,208 tokens (1.84x), one cold start | 33,792 tokens (2.06x), three starts |

The live suite and the determinism steps run on the new tag only.

## The frozen bank (174 cases, scored against the 0.35.0 control)

Validity is the same (171 of 174: two `response_sweep` rows and one `chamber_poles` call on each side), as are the
thinking gate (341 reasoning tokens on, 0 off) and the logprob gate (16 of 16 aligned, separation +0.996 against
+0.997). On the first pass over the 174 cases (the bank re-runs 17 of them), 13 give another answer text, 11 of them
another answer:

| family | cases with another text | with another answer |
|---|---:|---:|
| `positioning_poles` | 7 of 10 | 7 |
| `chamber_poles` | 3 of 10 | 3 |
| `coalition_diagonal` | 2 of 25 | 0 |
| `reaction_scandal` | 1 of 10 | 1 |
| every other family | 0 | 0 |

`positioning_poles` has no ground truth to score. In `chamber_poles` each server has exactly one call that reasons
to the length limit (about 14,000 tokens, no answer), on a different case; the bank runs it uncapped. On 0.36.0 it
lands on a level-1 case, which is why the scorecard shows no level 1 for that family.

The scorecard's agreement with the control variants also moves in two families: `chamber_poles` (`codes` and
`rendering:indented`, 10/10 to 5/10) and `reaction_scandal` (`codes`, 50/50 to 25/50). Each comes with a changed
base answer or a runaway in that family; whether that is the whole cause was not examined.

The scorecard's "acceptance" lines read `False` for `candidacy` and `representative_response`: they are read on the
control and compare it with fixed 0.28.0 expectations, so they say nothing about the new server.

## The simulation (A/B)

The decision mix is close: `pressure_action` is 221 calls in all four 2-year runs, `vote_cast` 15 on 0.36.0 against
14 on 0.35.0 in both runs of each, and `chamber_deliberation` 110 and 113 against 113 and 115. Mean throughput is
461 tok/s against 454, within the spread of two runs of one version.

| run | calls | wall | tok/s |
|---|---:|---:|---:|
| 1-year warm-up, 0.36.0 / 0.35.0 | 199 / 198 | 176 s / 135 s | 403 / 491 |
| 2-year, 0.36.0 | 365, 368 | 239 s, 254 s | 469, 453 |
| 2-year, 0.35.0 | 367, 369 | 260 s, 270 s | 463, 444 |

The two warm-ups did not start from the same server state (one followed the restarts and the live suite, the other
a fresh start), so they are not compared.

## The production cap and the 256-token budget

With the production 2048-token thinking budget (`run_bakeoff.py --arm thinking_budget_2048 --families
vote_first_choice chamber_poles`), all 14 `vote_first_choice` and all 10 `chamber_poles` cases decode on both
servers, none stops on length, and every answer is the same (one `vote_first_choice` text differs).

`check_thinking_token_budget.py` is **not stable**:

| server, when | uncapped reasoning tokens | 256 budget decodes |
|---|---:|---|
| 0.36.0, in the chain (after the probe) | 1,034 | no |
| 0.36.0, fresh server | 972 | yes |
| 0.35.0, fresh server, twice | 972 | yes |
| 0.35.0, 2026-12-10, twice (`check_vllm_035_bump_results.md`) | 1,052 | no |

The check reads one case, and whether 256 tokens leave room for its answer follows how long the model happens to
reason. Why the length moves between runs was not examined. So one failure of this step is not a version
regression, and the 0.35.0 entry that called it one is not supported by today's runs.

## Field order (ADR-030)

`check_schema_order.py isolation`, `run` and `decide`: "the controls' order stands". The production order is
unchanged.

## Disposition

Pin `vllm/vllm-openai:v0.36.0` in the compose files of the local profiles (not the H100 one), as a draft. Only
`docker-compose.llm.yml` was run; the four other profiles follow it so the server build stays one. Rollback: revert
the change and `docker compose -f docker-compose.llm.yml up -d`; the 0.35.0 image stays local.

Not done here: pinning the image by digest (`PLAN_AI_TOOLING_2026-12.md`, I1).

## How it was run

`PULL=1 PROBE_ONLY=1 scripts/vllm_bump_protocol.sh v0.36.0` for the probe, then
`scripts/vllm_bump_protocol.sh v0.36.0 ~/Documents/Dev/polity-runs/vllm-v0.36.0-full` detached: 03:17 to 08:10 UTC
(4 h 53, of which the field-order run was 3 h 40). The follow-ups ran 14:22 to 14:35 UTC.
