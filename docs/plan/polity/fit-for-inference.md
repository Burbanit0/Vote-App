# Fit for inference: which LLM decisions a claim may rest on

> **status:** reference — a living table: update a row when its evidence changes, and cite the source.
> Started 2026-10-08 for `docs/plan/PLAN_BEYOND_CI.md` W2.3. Re-read 2026-11-16: OBS-048 to OBS-054, ADR-030
> and EXP-026 folded in below (OBS-046 and OBS-047 concern the engine, not a decision's fit). No new measurement was made for this update.

**The rule.** A result may rest only on decision types marked **validated** here, or on a
type whose role in that claim has been checked directly. For the threshold experiment,
that check was W2.1's gate probe on forum `found`, and it said STOP (2026-10-09, OBS-045).

Every row comes from an existing measurement; this table adds no new evidence. The terms
follow `plan-decision-quality-validation.md`:

- **Validated**: at least 90% agreement with a deterministic rule on unambiguous cases
  (Group A).
- **Collapse**: the answer stays fixed whatever the input.
- **Sensitivity**: the answer moves with the state it should depend on, more than with the
  wording. Measured by `check_agent_prompt_neutrality.py`.

**Where this differs from the plan's provisional list (W2.3).** That list was written
before these sources were reread.
- `candidacy_considered` keeps "unverified", but with its measured agreement shown.
- `vote_cast` is validated **at the bar**, not above it.
- `pressure_action` is **unverified**, not collapsed: the collapse was measured on the prompt that shipped before 2026-09-10.
- Forum `party_move` is unverified for accuracy. It is sensitive to the co-founder count; no response to the stated threshold was detected (3% vs 7%, n=60, near the ceiling; the W2.1 gate, OBS-045).

## Crowd decisions (batched, closed codes)

| Decision type | Verdict | Evidence | Open |
|---|---|---|---|
| `vote_cast` | **Validated, at the bar, on the bank; the live audit is not** (audit only in production) | Agreement with the first-choice rule: 36/40 = 90.0% [76.9, 96.0] (`fast_api_voter/scripts/bakeoff_request_arms_results.md`). Logprob instrument: 16/16 aligned on 2026-09-10 (synthesis §1). Qwen's own gate has read 13/16 since the 2026-09-15 control on vLLM 0.28, and the 0.30/0.31 bumps left it there (`fast_api_voter/scripts/check_vllm_031_bump_results.md`). On live prompts, scored against the prompt's own rule (OBS-054, 2026-10-21), the 8B's first choice is not the nearest acceptable candidate for 60.4% of voters at a 2,048-token thinking budget, 24.9% at 4,096, 12.0% at 8,192 and 10.2% with no budget; the 27B blanked against the rule in 0 of 63 units. | Production ballots are `utility_ballot` in both engines. The LLM answers a 10% sample, which is not counted. OBS-023 and OBS-024 are open. OBS-054's registered verdict is unresolved and no budget is adopted. |
| `candidacy_considered` | **Unverified** | No collapse: 5/5 on the signature test (`plan-adversarial-framing-collapse.md`). The Group A protocol on unambiguous cases was not run. Agreement with the ambition threshold over *all* cases is 318/500 = 63.6% (S2.4 bank, `plan-polity-build-order.md`) and 69% on the p100 runs (OBS-011). | About 40% of citizens declare at every election (OBS-011), and the outcome and the motif disagree. |
| `party_nomination_choice` | **Unverified** | Pilot with ground truth: 4/5 = 80%, no collapse (`plan-decision-quality-validation.md`, `plan-adversarial-framing-collapse.md`). | OBS-006 (out-of-range answers), OBS-013 (choices lean toward the last-listed candidate). |
| `pressure_action` | **Unverified** (no longer collapsed) | Since 2026-09-10 (da83b287) the prompt sends the citizen's threshold as data, one citizen per call. Live end to end: 12/12 against the rule, both sides of the threshold (`fast_api_voter/scripts/check_pressure_shipped_wiring_results.md`). On the bake-off bank: 15/24 for Qwen (`fast_api_voter/scripts/bakeoff_s24_first_wave_results.md`). Batched (5 or 25), the calibrated prompts fall to about a constant's 50% (`fast_api_voter/scripts/check_pressure_calibration_matrix_results.md`). Before the fix, the prompt never sent the threshold and was collapsed: P(act=4) ≥ 0.976 for every citizen, separation +0.004 (synthesis §2); Group A pilot 25.0% then 41.7% disagreement (`plan-decision-quality-validation.md`). | Not in `_UNVERIFIED_DECISION_TYPES`, so digests do not flag metrics derived from it. Batching it again would undo the fix. Field order matters here: sending `motif` before `act` made the model act for 23 of the 24 bank citizens (and for all 1,143 consulted in the live runs), 45.8% right against 62.5% alphabetical (OBS-051, EXP-025). The shipped order is `cid, target, act, motif`, `act` before `motif` (ADR-030). |
| `representative_response` | **Collapsed** | P(stance=1) = 1.000000 ± 0.000001 over 9 points (synthesis §2). After the partial fix of 2026-09-11 (OBS-007, Track B1), real runs still answer CONCESSION: 299 of 304 non-fallback answers on p100, 33 of 33 in p500 seed 1, 25 of 32 in seed 2 (the other 7 are SILENCE) (OBS-007). The probe is flat on Granite and Gemma too (`fast_api_voter/scripts/bakeoff_s24_first_wave_results.md`). It is listed in `_UNVERIFIED_DECISION_TYPES`. Separately, newer vLLM breaks its output format, not the model's behaviour: the 45-case probe gives 48/50 valid answers on 0.31.0 and 0/50 on 0.33.0 (every answer stance 1 or 2 with no shifts, rejected by the validator), because the server then sends compact JSON; 0.32.0 broke it the same way (EXP-026, EXP-025). | OBS-007 is open. The pin stays on 0.31.0. |
| `coalition_decision` | **Collapsed** | P(action=1) = 0.965–0.999 everywhere, at real batch size too (synthesis §2). Flat on Granite 4.2 8B and Gemma 4 12B (`fast_api_voter/scripts/bakeoff_s24_first_wave_results.md`). It is listed in `_UNVERIFIED_DECISION_TYPES`. | In the exploration profile, party-leader agents negotiate coalitions instead (ADR-019). |
| `reaction_to_event` | **Unverified** | SCANDAL: the collapse was already resolved on vLLM (synthesis §6), with no accuracy measure since. ECONOMIC_SHOCK: P(motif=402) = 1.0 at every magnitude, "measured, not classified as a collapse" (synthesis §2). | The ECONOMIC_SHOCK reading. OBS-025: batches of 25 fall back whole when the model overshoots the reaction cap. |
| `campaign_positioning` | **Unresolved** | No collapse; its content varies between nominees and poles (`plan-adversarial-framing-collapse.md`). | A separate defect is open (`plan-decision-quality-validation.md`). OBS-022: positioning prompts hit the token limit. |
| `chamber_deliberation` | **Unresolved** | The prescribed pole is correct (3/3). On the derived pole, an "active adjustment" motif came with no adjustment; that label is corrected in production (`plan-adversarial-framing-collapse.md`). | OBS-021: 5–12% fallback from shift caps. |

## Agent turns (free text plus a schema, one citizen at a time)

These are gated by sanity checks and OBS entries (`plan-polity-agency-roadmap.md` D4).
None is validated for accuracy, and no ground-truth case family exists for them in the bake-off bank. The
rows below have had their sensitivity checked at most, which is weaker. Two facts hold for all of them:

- **The declared field order is not what the model writes.** The client sorts every request's keys, so each object is
  generated alphabetically and `rationale` often follows the moves it was meant to precede (OBS-050). ADR-030 makes
  the order part of the prompt: four decisions have an order the owner chose from the best-scoring orders of the first sweep,
  none of which passed the rule alone; the rest still go out alphabetically.
- **The crowd's batch prompts say "the schema given" and never show it.** The agents' prompts did too until 2026-12-14 and
  now list their fields. Without them the 27B rebuilt the schema in its reasoning on nearly every thinking call (494 of 495
  forum turns), the 8B almost never (OBS-053).

| Turn | Verdict | Evidence | Open |
|---|---|---|---|
| Forum `party_move` | **Unverified; sensitive to its state; one dead option** | Neutrality probe, n=30: `found` moves 97% with the co-founder count, the paraphrase moves 6%, and `leave` is never chosen (PR #861, `fast_api_voter/scripts/check_agent_prompt_neutrality_d2_results.md`). Wording alone once kept `found` at 0 (OBS-029, fixed by rewording). The 27B set `shift_issue` to -1 in all 495 forum turns, so its forum never changes a mind; the 8B moved in 4.0% (OBS-053). | **The W2.1 gate said no** (2026-10-09, OBS-045): told 3% or 7%, able founders found 59/60 both times, exact McNemar p = 1. Of the 14 whose backing is below 7, at least 13 founded at 7%. On the 8B, founders re-founded their own party every tick (47 parties founded, 30 dissolved in 8 years); a founding lock (ADR-018, amendment 2026-10-21) cut parties dissolved inside their first year from 8 to 1 on one seed pair (OBS-052). |
| Amendment ballot (chamber) | **Unverified; sensitivity checked** | OBS-030 and OBS-038; the neutrality harness `ballot` probe. | Ballot reasons echo the proposer's (OBS-038). |
| President, nominee, coalition leader, extra-legal act | **Unverified; sanity checks only** | OBS-028, OBS-035, OBS-041, OBS-043; the neutrality harness `president` and `campaign` probes. OBS-048 (one president's reasons turn self-interested) and OBS-049 (a president pushed a voting method the stakes said would gain them nothing) are single-seed readings. | No accuracy measure. The thinking budget binds on 62-100% of leader and chamber calls, on both models (`plan-rented-gpu-runs.md`). |

No scenario-profile run with the model playing the leaders exists yet, so none of the rows above has been read on that
path (`polity-state-2026-11.md`, Stage 2).

## What this means for W2.1

**The gate said STOP (2026-10-09, OBS-045), so the experiment does not run.** The notes below
are kept as the reasoning it was designed with.

- **The primary outcome is the forum's `found` rate.** It is an agent turn, not a crowd
  decision. It becomes fit only once the gate shows `found` responding to the stated
  threshold; until then the experiment does not run.
- **`leave` is a dead option in the probe.** W2.1 names "the `found` and `leave` rate". A
  leave rate would measure nothing, so the pre-registration should report it and not test
  it. That is a change to W2.1's wording, to be made in the pre-registration.
- **The gate compares 3% with 7%; the main run compares 3% with 5%.** A gate PASS shows the
  channel exists, but does not promise a response at 3 vs 5. The pilot should size n on the
  3-vs-5 difference.
- **ENP by votes is not LLM-free in the exploration profile.** The legislative vote itself
  is a rule (`choose_party`). But with `policy_retrospection` at 2.0 it weighs the governing
  parties' record, and several of its inputs come from agent turns that are not validated:
  - party-leader agents negotiate the governing coalition (ADR-019);
  - citizens' positions drift through forum opinion change (ADR-016/017);
  - issue weights move with campaign salience (ADR-023).

  A vote-ENP result is a result about this whole society and should be stated that way. The
  re-seating script (W2.2 item 4) separates the threshold's purely mechanical part.
