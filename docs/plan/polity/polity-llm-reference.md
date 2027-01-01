# Polity LLM — reference

> **status:** reference — what the simulator does, as of its 2026-09-11 snapshot, with the changes listed under
> "Refreshed 2026-11-16" below. (Set 2026-10-08; `docs/README.md` lists every plan.)

**What this is.** A precise account of what the polity simulator actually does today: the
vocabulary, the mechanisms, the nine LLM decisions, every knob, and — stated plainly — which parts
are trustworthy and which are not. Written to be read by someone deciding where to spend effort
next.

**Snapshot.** Verified against the code at commit `a691e29` (2026-09-11), §9/§10's
`representative_response` entries corrected 2026-09-13 (they went stale within hours of that same
commit — a fix landed later the same day and this document wasn't re-read). Everything below was
read from the source, not recalled; where two sources disagreed the code won. This is a snapshot,
not a contract: it will drift, and `polity-simulation-design-v2.md` (the design intent, French) and
`polity-decision-contracts.md` (the prompt-quality contract, French) remain the authorities on
*intent*. This document is the authority on *what is built* — but check `polity-decision-
contracts.md`'s own §2/§3 for anything dated after this snapshot before trusting a per-type verdict
here.

**Refreshed 2026-11-16 (partial).** A drift check against the code found this document two months behind (219
commits touch `api/domain/polity/` since the snapshot). Corrected, each from the code: the agent tier and the
profiles (§0, §3, §4.0), the counted ballot (§4.0, §5.1), the config sections and the dead-knob list (§6, §6.3),
the fallback alert and the journaled dt=10 context (§10), the file tree (§11). **Not rewritten:** §2 and §5.2 still
describe the default `flagship` profile (static population, frozen parties, one legitimacy rule); the `exploration`
and `scenario` profiles differ (see §0), and so does §7's "temperature 0" for agent turns. For the state of the
project, read `polity-state-2026-11.md`; for what each decision type may support, `fit-for-inference.md`.

**Language.** English, matching `plan-flagship-30y-run.md` and the `scripts/*_results.md` lineage
this belongs to. The design docs are French, so §1 bridges the two vocabularies.

---

## 0. The one thing to understand first

**The shipped config and the flagship config are different simulations.**

`api/domain/polity/polity_config.yaml` — what `load_config()` returns — has **the LLM off and the
entire accountability layer off**. It runs a 121-tick, 100-citizen, 5-party polity with elections
and coalitions, and *nothing else*: `_run_accountability_phase` early-returns on every single tick.

The flagship runner (`api/domain/polity/profiles.py::flagship_config`) turns everything on:
legitimacy, mandate drift, petitions, street pressure, awakening, exogenous events, the social
graph, the sortition chamber, and the LLM.

Almost every confusing result traces back to this. A run started from the bare shipped defaults
produces **zero** `pressure_action` events, and that is correct behaviour, not a bug — no awakening
gate means nobody is ever consulted.

| | shipped `polity_config.yaml` | flagship runner |
|---|---|---|
| LLM decisions | off | on |
| legitimacy / mandate / awakening | off | on |
| petitions / street pressure | off | on |
| exogenous events / social graph | off | on |
| sortition chamber | off | on |
| pressure menu | `electoral_only` — only acts 0 and 4 legal | **open**: petitions *and* mobilisation, all 5 acts legal |

There are three run profiles, set by `--profile` of `scripts/run_polity_flagship.py` and built in
`api/domain/polity/profiles.py` (`PROFILES`): `flagship` (the column above), `exploration` (adds the agent tier,
mutable parties, the forum, amendments, the referendum, legislation, emotions, opinion dynamics and the regime layer) and `scenario` (the exploration
profile with `llm.crowd` off so rules decide for the crowd, a forum of 10 speakers, views that drift, radicalisation, economic
voting, and 3% of the citizens replaced each year). The table above
is the flagship.

That last row is easy to miss and changes which findings apply. Verified in a real flagship run's
own journal: its citizens chose `SIGN_PETITION`, an act that does not exist under the shipped
config. So the closed-menu `pressure_action` collapse (P(act=4) ≥ 0.976) describes the *control*
configuration; the flagship runs the open menu, where the measured figure is the weaker 60%
agreement rather than a flat constant.

---

## 1. Lexicon

Design docs are French; identifiers are English. This table is the bridge. The project-wide
glossary, Polity included, is [`docs/overview/glossary.md`](../../overview/glossary.md).

| French (design) | Code identifier | What it is |
|---|---|---|
| citoyen | `Citizen` | One agent. 20 issue positions, priorities, thresholds |
| écart | `ecart` | The pressure term that erodes legitimacy each tick |
| éveil / seuil d'éveil | `awakening` / `awakening_threshold` | The gate deciding **who is consulted**, never what they decide |
| consulté | `select_consulted` | The cohort asked for a `pressure_action` this tick |
| mandat / promesse | `pledged_platform` | What a candidate promised. Immutable for the term |
| position révélée | `revealed_position` | Where the officeholder actually stands now. Drifts |
| dérive de mandat | `mandate_deviation` | Distance promise → current position |
| pression citoyenne | `pressure_action` (dt=10) | A citizen's act toward the officeholder |
| pétition de défiance | petition / `confidence_vote` | Signature drive → confidence vote → possible removal |
| pression de rue | `street_pressure` | Accumulator of mobilisation, decays 0.85/tick |
| rappel | `recalled` | Removal, by legitimacy floor or lost confidence vote |
| légitimité | `legitimacy_capital` / L(t) | Officeholder's standing, [0,1] |
| chambre de tirage au sort | `sortition_chamber` | Randomly drawn chamber — the control group |
| rupture (candidature) | `attempt_rupture_candidacy` | Rare path: run against your own party |
| vote blanc | `Blank` / `blank_threshold` | Blank is a real ballot option and can win |
| motif | `motif` | Closed-enum reason code attached to every LLM decision |
| tick | `tick` | One quarter. 4/year |

**dt=N** is the project's own decision-type numbering (`codebook.DecisionType`). It is not
sequential in any meaningful way — dt=3 and dt=7 do not exist as LLM decisions.

---

## 2. What is simulated

### 2.1 The world

A fixed population of `Citizen` objects (`citizen.py:42-125`), drawn once from `run.seed` and never
replaced (`static_population: true`). Each carries:

- `issue_positions` — 20 floats in (0,1), their sincere views. **Never mutated after generation.**
- `issue_priorities` — Dirichlet weights summing to 1: how much each issue matters to them.
- `blank_threshold` — `beta(3,5)`. Their tolerance: a candidate farther than this ranks below Blank.
- `ambition_score` — `beta(2,8)`. Most citizens are unambitious.
- `base_threshold` — `beta(3,5)`. Their awakening bar.

Positions are drawn with `factor_structure` (two latent factors + noise, squashed through a
sigmoid), not uniformly — because uniform positions let **Blank win the runoff outright on 68% of
seeds**. The factor structure preserves issue correlation and dropped that to 0%.

Officeholder-only fields (`legitimacy_capital`, `mandate_strength`, `street_pressure`, petition
state) live on the same dataclass but mean nothing for an ordinary citizen. **There is no
citizen-level "satisfaction" or "legitimacy" anywhere in the model** — a fact worth knowing before
asking for population-mood metrics.

Five parties (`parties.py`), platforms set by deterministic k-means over citizen positions, then
**frozen for the whole run** (no birth, no death, no platform movement).

### 2.2 The clock

`ticks_per_year: 4`, `duration_years: 30` → **121 ticks** (the loop is inclusive of the last tick,
deliberately: a half-open range silently dropped the final legislative election).

- Presidential election: `tick % 16 == 0` → ticks 0, 16, 32… (every 4 years)
- Legislative election: `(tick - 8) % 16 == 0` → ticks 8, 24, 40…
- Sortition rotation: `tick % 4 == 0`
- Yearly snapshot: `tick % 4 == 0`, taken **before** the tick runs

This is why elections are the expensive ticks: a presidential tick adds a full-population
`candidacy_considered` pass **and** a full-population `vote_cast` pass on top of the normal
per-tick work. Measured on a real 500-citizen run: an election tick took ~50 minutes against
~4-6 minutes for an ordinary tick.

### 2.3 The per-tick sequence

<!-- [[[cog
import cog
from api.domain.polity.run_polity_simulation import TICK_PHASES
WHAT = {
    "_phase_constitution": "Amendments due this tick take effect first, so the whole tick runs under them (ADR-015)",
    "_phase_snapshot": "Yearly census, written **before** the tick's decisions",
    "_phase_rupture_candidacies": "Rare path: a citizen runs against their own party",
    "_phase_exogenous_events": "Scandals, economic shock (AR(1)), event salience",
    "_phase_presidential_election": "Candidacy, nomination, campaign, ballot, blank-vote rerun; a declared refusal to leave is rolled first (ADR-022)",
    "_phase_legislative_election": "Party-list vote, seat allocation, then coalition (crowd, or leaders negotiating: ADR-019)",
    "_phase_sortition_chamber": "Rotation of the randomly drawn chamber, then its deliberation",
    "_phase_leaders": "The president agent's turn: agenda, amendment proposal, refusal to leave (ADR-014)",
    "_phase_forum": "Chamber members and recent petitioners post; a post can move its speaker or their party (ADR-016/017/018)",
    "_phase_stakeholders": "Off by default: ordinary citizens with a goal, drawn at the first tick, each take a turn in the forum's place (ADR-047)",
    "_phase_legislation": "One bill reading: assembly vote, cohabitation block, chamber's suspensive veto (ADR-009)",
    "_phase_press": "Off by default: a scripted editor runs the tick's story and its readers react to it (ADR-046)",
    "_phase_emotions": "Anger, anxiety, enthusiasm; engagement (active, disengaged, exited) (ADR-012/021)",
    "_phase_accountability": "Legitimacy L(t), awakening gate, pressure actions, petitions, recall (ADR-025)",
    "_phase_snap_election": "Schedules an election when the presidency is vacant (after a recall)",
    "_phase_opinion_dynamics": "Friedkin-Johnsen opinion update, so the next tick reads moved views (ADR-012)",
    "_phase_party_positions": "Last: at the end of each year, every party's leader moves its platform by the run's rule from the year's views; off for stickers (ADR-040)",
}
missing = [f.__name__ for f in TICK_PHASES if f.__name__ not in WHAT]
assert not missing, f"describe the new tick phase(s) here: {missing}"
cog.outl(f"The {len(TICK_PHASES)} phases of one tick, in order -- generated from `TICK_PHASES` in")
cog.outl("`api/domain/polity/run_polity_simulation.py`, checked by `scripts/check_generated_docs.sh`;")
cog.outl("a phase added without a line here fails the check. After the last phase, the tick is")
cog.outl("checkpointed and `progress.json` is updated.")
cog.outl("")
cog.outl("| # | phase | what it does |")
cog.outl("|---|---|---|")
for i, f in enumerate(TICK_PHASES, 1):
    cog.outl(f"| {i} | `{f.__name__}` | {WHAT[f.__name__]} |")
]]] -->
The 17 phases of one tick, in order -- generated from `TICK_PHASES` in
`api/domain/polity/run_polity_simulation.py`, checked by `scripts/check_generated_docs.sh`;
a phase added without a line here fails the check. After the last phase, the tick is
checkpointed and `progress.json` is updated.

| # | phase | what it does |
|---|---|---|
| 1 | `_phase_constitution` | Amendments due this tick take effect first, so the whole tick runs under them (ADR-015) |
| 2 | `_phase_snapshot` | Yearly census, written **before** the tick's decisions |
| 3 | `_phase_rupture_candidacies` | Rare path: a citizen runs against their own party |
| 4 | `_phase_exogenous_events` | Scandals, economic shock (AR(1)), event salience |
| 5 | `_phase_presidential_election` | Candidacy, nomination, campaign, ballot, blank-vote rerun; a declared refusal to leave is rolled first (ADR-022) |
| 6 | `_phase_legislative_election` | Party-list vote, seat allocation, then coalition (crowd, or leaders negotiating: ADR-019) |
| 7 | `_phase_sortition_chamber` | Rotation of the randomly drawn chamber, then its deliberation |
| 8 | `_phase_leaders` | The president agent's turn: agenda, amendment proposal, refusal to leave (ADR-014) |
| 9 | `_phase_forum` | Chamber members and recent petitioners post; a post can move its speaker or their party (ADR-016/017/018) |
| 10 | `_phase_stakeholders` | Off by default: ordinary citizens with a goal, drawn at the first tick, each take a turn in the forum's place (ADR-047) |
| 11 | `_phase_legislation` | One bill reading: assembly vote, cohabitation block, chamber's suspensive veto (ADR-009) |
| 12 | `_phase_press` | Off by default: a scripted editor runs the tick's story and its readers react to it (ADR-046) |
| 13 | `_phase_emotions` | Anger, anxiety, enthusiasm; engagement (active, disengaged, exited) (ADR-012/021) |
| 14 | `_phase_accountability` | Legitimacy L(t), awakening gate, pressure actions, petitions, recall (ADR-025) |
| 15 | `_phase_snap_election` | Schedules an election when the presidency is vacant (after a recall) |
| 16 | `_phase_opinion_dynamics` | Friedkin-Johnsen opinion update, so the next tick reads moved views (ADR-012) |
| 17 | `_phase_party_positions` | Last: at the end of each year, every party's leader moves its platform by the run's rule from the year's views; off for stickers (ADR-040) |
<!-- [[[end]]] -->

Ordering is load-bearing (the `TICK_PHASES` docstring says why): exogenous events before
accountability, which reads them; elections before the chamber (so a president elected this tick is
excluded from the sortition draw) and accountability, so a new winner's pledge and legitimacy are on
record; legislation after
the chamber, so a bill meets this tick's assembly, president and chamber; emotions just before
accountability; opinion dynamics last.

---

## 3. The two engines

`llm.enabled` is a single switch between two complete implementations of the same decisions:

- **off** → `simple_rules.py`, the deterministic baseline. Elections still happen; candidates run on
  their sincere positions; nothing ever diverges `revealed_position` from `pledged_platform`, so
  mandate deviation is **zero by construction**.
- **on** → `llm_behavior_engine.py`, nine batch LLM decisions replacing (not supplementing) those rules; with
  `llm.crowd: false` the rules keep deciding for the crowd and only the agent tier below plays the model (§4.0).

The baseline is not a fallback stub — it is the permanent §11.4 comparison arm. Every LLM decision
has, or deliberately lacks, a deterministic counterpart, and that choice is documented per type.

---

## 4. The nine LLM decisions

### 4.0 What changed since the snapshot

- **The agent tier** (`agents.py`, the `agents.*` flags in `polity_config.yaml`, ADR-014). A citizen the model plays
  in the first person, one turn at a time: the president (replaces `representative_response`), each nominee
  (replaces `campaign_positioning`), the coalition leaders (replace `coalition_decision`), forum posts and the
  chamber's amendment votes. `agent_turn`, `forum_post` and `amendment_vote` are LLM decisions in the events
  registry, so the generated table in §8 lists twelve. The switches that turn a turn on (`president`, `nominees`, `amendments`,
  `amendment_stakes`, `forum`, `party_moves`, `coalition`) are off in the shipped config; `forward_stakes` and
  `ambition_goal` (ADR-027, ADR-028) default to true. With `campaign.outsiders` (ADR-056, scenario profile) the
  candidates without a party's nomination take the nominee's turn too.
- **`llm.crowd`** (default true). False, as the `scenario` profile sets it, means the rules decide for the crowd and
  the nine batch decisions below do not run.
- **The counted ballot is not `vote_cast`.** `vote.mode: utility` is the shipped default (ADR-011): the kernel's
  `utility_ballot` fills every counted ballot, and `vote_cast` runs on a 10% audit sample (`vote.audit_fraction`),
  journaled and never counted. `--vote-mode llm` restores the old behaviour. The rows below describe the decision
  itself, not who is counted.

### 4.1 Summary

| decision | dt | unit | think | chunking | degradation if the model fails |
|---|---|---|---|---|---|
| `vote_cast` | 1 | citizen | ✅ | per served model, below | ✅ deterministic ballot |
| `candidacy_considered` | 2 | citizen | ❌ | 25 | ✅ ambition threshold |
| `party_nomination_choice` | 4 | contested party | ❌ | none | ✅ highest-ambition tiebreak |
| `campaign_positioning` | 5 | nominee | ✅ | none | ✅ sincere platform, no shift |
| `representative_response` | 6 | officeholder | ❌ | none | ✅ silence |
| `reaction_to_event` | 8 | citizen (pop-wide) | ❌ | 25 | ✅ flat baseline delta |
| `coalition_decision` | 9 | party × round | ❌ | none | ⚠️ aborts the negotiation |
| `pressure_action` | 10 | consulted citizen | ❌ | **1** | ✅ deterministic pressure rule |
| `chamber_deliberation` | 11 | chamber member | ✅ | per served model, below | ✅ sincere, no shift |

<!-- [[[cog
import cog
from api.domain.polity.model_profiles import PROFILES
cog.outl("Measured per served model (a row marked as inherited is not) -- generated from `api/domain/polity/model_profiles.py` (S2.3);")
cog.outl("`scripts/check_generated_docs.sh` fails CI when this table and the code disagree.")
cog.outl("")
cog.outl("| served model | weights | thinking switch | context limit | `vote_cast` chunk | `chamber_deliberation` chunk | thinking budget: vote / chamber / positioning |")
cog.outl("|---|---|---|---|---|---|---|")
for (provider, model), p in sorted(PROFILES.items()):
    switch = p.thinking.field if p.thinking.key is None else f"{p.thinking.field}.{p.thinking.key}"
    context = "not sized against" if p.context_limit is None else f"{p.context_limit} (probed)" if p.probe_token_budget else str(p.context_limit)
    weights = p.weights if p.measured else f"{p.weights} (values inherited, not measured; probe only)"
    cog.outl(f"| `{model}` on {provider} | {weights} | `{switch}` | {context} | {p.vote_cast_chunk_size} | {p.chamber_chunk_size} | {p.vote_think_allowance} / {p.chamber_think_allowance} / {p.positioning_think_allowance} |")
]]] -->
Measured per served model (a row marked as inherited is not) -- generated from `api/domain/polity/model_profiles.py` (S2.3);
`scripts/check_generated_docs.sh` fails CI when this table and the code disagree.

| served model | weights | thinking switch | context limit | `vote_cast` chunk | `chamber_deliberation` chunk | thinking budget: vote / chamber / positioning |
|---|---|---|---|---|---|---|
| `qwen3:8b` on ollama | qwen3:8b (Ollama library GGUF) | `chat_template_kwargs.enable_thinking` | not sized against | 1 | 1 | 12000 / 8000 / 8000 |
| `gemma-4-12b` on vllm | google/gemma-4-12B-it-qat-w4a16-ct (values inherited, not measured; probe only) | `chat_template_kwargs.enable_thinking` | 16384 (probed) | 3 | 5 | 12000 / 8000 / 8000 |
| `granite-4.2-8b` on vllm | ibm-granite/granite-4.2-8b-nvfp4 (values inherited, not measured; probe only) | `chat_template_kwargs.enable_thinking` | 16384 (probed) | 3 | 5 | 12000 / 8000 / 8000 |
| `qwen3.8:27b` on vllm | Qwen/Qwen3.8-27B-FP8 (values inherited, not measured; probe only) | `chat_template_kwargs.enable_thinking` | 32768 (probed) | 3 | 5 | 12000 / 8000 / 8000 |
| `qwen3.8:27b-iq3_s` on vllm | Qwen3.8-27B-IQ3_S-3.23bpw.gguf (values inherited, not measured; probe only) | `chat_template_kwargs.enable_thinking` | 16384 (probed) | 3 | 5 | 12000 / 8000 / 8000 |
| `qwen3:8b` on vllm | Qwen/Qwen3-8B-AWQ | `chat_template_kwargs.enable_thinking` | 16384 (probed) | 3 | 5 | 12000 / 8000 / 8000 |
| `qwen3:8b-nvfp4a16` on vllm | ELVISIO/Qwen3-8B-NVFP4A16 (values inherited, not measured; probe only) | `chat_template_kwargs.enable_thinking` | 16384 (probed) | 3 | 5 | 12000 / 8000 / 8000 |
<!-- [[[end]]] -->

As of 2026-09-11 **no decision type can end a run on a bad batch**. Eight substitute their own §11.4
deterministic baseline — the arm the LLM path was built to be compared against — and flag it in the
journal as `payload.llm_fallback`. `coalition_decision` is the one that does not: it has no
per-decision fallback and instead aborts the negotiation (`coalition_failed`, `aborted_at_round`),
which is a real institutional outcome and *not* what "dt=9 did not run" means. That asymmetry is
deliberate and documented at the code; see §10.

### 4.2 What each one asks

**dt=1 `vote_cast`** — "Rank every candidate you find acceptable, best first, or vote blank." The
model is *given* precomputed weighted distances and the acceptability rule verbatim; it is not asked
to do the geometry. Above 6 candidates it must return only its top 5 (§3.6.1 truncation).

**dt=2 `candidacy_considered`** — "Do you run?" From `ambition_score` and `perceived_support`
(the fraction of citizens within tolerance of you). Sent as **TOON**, not JSON — the one place TOON
shipped, worth −6.9% tokens at identical accuracy.

**dt=4 `party_nomination_choice`** — "Which of your party's declared members becomes the nominee?"
Only for contested parties (≥2 declarants).

**dt=5 `campaign_positioning`** — "Adjust your displayed platform, or run sincere." Bounded: ≤3
dimensions, ≤0.3 each. This is the first decision where the model can change *who wins*.

**dt=6 `representative_response`** — "You are under pressure. Concede, defy, stay silent, or
counter-mobilise?" Plus the position shifts that go with it. Sees legitimacy, mandate deviation,
street pressure (lagged one tick, deliberately), lame-duck status and ticks left.

**dt=8 `reaction_to_event`** — "A scandal/economic shock just happened. How much does your awareness
rise?" Population-wide, one call per firing event.

**dt=9 `coalition_decision`** — "Join the formateur's coalition, or refuse?" Up to 3 negotiation
rounds; round ≥2 shows each party its own prior answer.

**dt=10 `pressure_action`** — "You are discontented. What do you do about it?" Within the
constitutional menu, which is an experimental variable: under the shipped `electoral_only` control
menu the only legal acts are **do nothing** or **wait for the election** (so a zero mobilisation
rate there is the configuration, not a failure); under the flagship's open menu all five acts —
including signing and launching petitions, and mobilising — are available.

**dt=11 `chamber_deliberation`** — "Hold your sincere position, or adjust it?" A drawn chamber
member, insulated from every pressure channel by design. Sees only how far they have already drifted
and how long they have left.

### 4.3 The shared pipeline

Every decision follows the same path:

```
build system prompt  (rules, motif table, expected-cid self-check)
build user prompt    (canonical JSON: sort_keys, compact separators, rounded floats)
  → client.complete_json(schema-constrained decoding)
  → decode_*_batch    (Pydantic: field constraints + cross-field validators)
  → validate_*        (context checks the static schema cannot express)
  → resolve           (positions/ballots/winners computed here, never by the model)
  → journal
```

Three things are worth knowing about this pipeline:

1. **The model never mutates state.** It returns a decision; the engine resolves it. A returned
   `winner_position` becomes a cid here, not there; shifts become a clamped position here.
2. **`validate_*` runs inside the retry loop** (since 2026-09-27, `_complete_and_decode_with_replay`'s
   docstring). An answer the engine rejects (an out-of-bounds shift, an out-of-menu act) is resampled
   like a malformed one before any fallback. It used to sit outside, because an identical retry at
   temperature 0 reproduces a judgment failure; retries now vary their sampling (§4.4), and 361 of 362
   failed chamber calls had been a shift bound, each costing its batch unretried (OBS-021).
3. **Motifs are closed enums, never free text**, banded by decision family (1xx vote, 2xx candidacy,
   3xx pressure/response, 4xx reaction, 5xx coalition, 6xx campaign, 7xx chamber). This is what lets
   "why did this happen" be queried rather than re-read.

### 4.4 Retry and fallback — the part that decides whether a run survives

Two independent mechanisms. Both now cover all nine types; until 2026-09-11 neither did.

**Retry sampling variation.** A retry at temperature 0 with the same seed is not a retry — it is the
same request a second and third time. Six of the nine types were in exactly that state: they had a
replay budget that could not possibly help, and it read like resilience. All nine now retry at
temperature 0.3 with a per-attempt seed offset — **on retries only, never the first attempt**, so a
run where nothing fails stays byte-identical and replayable.

How much this is worth, measured on the Stage 3 probe running while this was written (tick 15 of 32,
population 500):

| type | batches rejected | exhausted after varied retries | recovered |
|---|---|---|---|
| `vote_cast` | 115 | 7 | **93.9%** |
| `chamber_deliberation` | 38 | 0 | 100% |
| `representative_response` | 2 | 0 | 100% |

Those 155 rejections are on the three types that already varied sampling. Without variation, every
one of them would have been unrecoverable and gone straight to a fallback — or, before fallbacks
existed, killed the run. The other six types recorded **zero** rejections across those 15 ticks,
which is the honest shape of this: for them the change is insurance against a tail, not a fix for an
observed rate. The tail is real — all three fatal crashes below were on types that had never failed
until they did.

**Deterministic fallback.** When replays are exhausted, eight types substitute their §11.4 baseline
and continue. Granularity differs: `pressure_action` degrades one *citizen* (its chunk is 1),
`vote_cast`/`candidacy_considered`/`reaction_to_event` degrade one chunk, and the unchunked types
degrade their whole batch. `coalition_decision` aborts instead (see §4.1).

Three separate multi-hour runs were killed outright by a missing fallback:

| date | type | run | cause |
|---|---|---|---|
| 2026-09-08 | `chamber_deliberation` | Stage 1 smoke, pop 100 | a `finish_reason='length'` Mode-A loop exhausted every replay identically and propagated out of `run_simulation` |
| 2026-09-11 | `party_nomination_choice` | Stage 3, pop 500 | `winner_position=26` against a party holding 18 declared candidates → raw `IndexError` |
| 2026-09-11 | `representative_response` | Stage 3, pop 500 | two shifts on the same dimension, 2.5h in |

**A fallback is a degraded run, not a free save**, and there is a measured illustration. On
2026-09-10 the Stage 3 probe *survived* a `vote_cast` defect — the prompt told the model to rank
every acceptable candidate while the validator enforced top-5 — precisely because `vote_cast` had
had a fallback since 2026-09-06. It survived by falling back on **494 of 500 and 476 of 500 votes
across two election ticks**. Those two elections were, in substance, decided by the deterministic
baseline while the journal recorded them as an LLM run.

That is what every substituted decision costs. For `pressure_action` the substitute is precisely
the arm the §11.4 palier exists to measure *against*; for `reaction_to_event` it is a flat
population-wide delta that looks exactly like the content-blind collapse this project's diagnostics
hunt for. Hence provenance journaled separately as `payload.llm_fallback` on every LLM-path
decision: an analyst must subtract fallbacks before reading any motif or act distribution, or they
are measuring the engine's failures as the population's choices. `progress.json`'s `fallback_count`
is the run-level version, and a run with a high one should be investigated, not trusted.

---

## 5. The mechanics

### 5.1 Elections

**Presidential.** Incumbent vacated → candidacies (party nominees by ambition; plus the rare rupture
path) → campaign positioning → every citizen ranks candidates (the kernel's utility ballot; §4.0) with Blank spliced in at their
tolerance → `two_round` runoff.

**Blank is a real competitor.** It is an ordinary option in the field, so it can win the runoff, in
which case no president is elected (`election_no_winner`); with `snap_election_on_recall` (on in the three
run profiles) the election is held again on the next tick, nobody barred. Optionally (`blank_vote_competitive`,
off in `polity_config.yaml`, on in the flagship, exploration and scenario profiles) a blank share of first
choices above 50% invalidates the election and forces a rerun.

**Legislative.** Party-list: each citizen picks the nearest platform within tolerance, else blank.
D'Hondt over parties clearing 5%. Then coalition formation — deterministic (greedy by proximity
until majority) or LLM (up to 3 negotiation rounds).

### 5.2 Legitimacy and removal

```
L(t) = 0.9·L(t−1) + 0.1·m − écart(t)                     clamped to [0,1]
écart(t) = 0.5·petition_pressure + 0.5·street_pressure + 0.0·mandate_deviation
m = share of ballots that ranked the winner above Blank
```

With `passive_erosion_weight: 0.0` (shipped), **drift alone never erodes legitimacy** — only citizen
action does. That is a deliberate modelling choice ("purely actionnel"), not an oversight.

Removal has two triggers: legitimacy crossing the 0.2 floor, or losing a confidence vote. When both
fire in the same tick **the floor wins the attribution**, but the office is vacated exactly once
either way.

### 5.3 The awakening gate

```
threshold = base_threshold × f(context),    f ∈ [0.5, 1.5]
  visible mandate drift      → lowers the bar
  election proximity         → raises it ("wait for the ballot")
  event salience, neighbours → lower it   [both off by default]
consulted ⟺ self_gap > threshold
```

No RNG, no cap, holder excluded. It decides **who is asked**, never what they answer — the
separation §7bis.9d insists on, and the reason `pressure_action`'s prompt must never contain the
threshold rule itself.

### 5.4 Petitions

Launch (the launcher is auto-signed) → others sign → either the signature threshold (25% of the
population) triggers a confidence vote, or it expires after 4 ticks. Either ending starts a 4-tick
cooldown. At most one open petition per target.

A subtlety that matters when reading journals: **`pressure_action.act` is the act the citizen
decided, before live state is applied.** A LAUNCH that is not launchable is silently downgraded to a
signature. Only the adjacent `petition_launched` / `petition_signed` event says what actually
happened.

### 5.5 The sortition chamber

30 members drawn at random, 1-year terms, non-renewable **by construction** (`renewable: true` is
rejected at load). They face no election, no petition, no street pressure, no recall — which is
exactly the point: they are the control group for "does electoral pressure change behaviour?" Their
drift ceiling is deliberately identical to the officeholder's, so the comparison isolates insulation
rather than a different bound.

### 5.6 Exogenous events and the graph

Scandals arrive as a per-tick Bernoulli draw; economic shocks follow an AR(1) crossing a threshold.
Both feed `event_salience`, which decays 0.85/tick. The social graph (Watts-Strogatz) feeds
`neighbors_acting` — contagion. All off by default.

---

## 6. Parameters

26 config sections. Rather than repeat every default (they are in `polity_config.yaml` with good
French comments), here is what actually matters when advising.

### 6.1 The knobs that change results most

| Parameter | Shipped | Why it matters |
|---|---|---|
| `citizens.position_dist` | `factor_structure` | `uniform` makes Blank win 27.5% of elections. Published results predating 2026-08-25 used `uniform` and were never re-baselined |
| `candidacy.ambition_threshold` | `0.30` | At the old 0.7, 39/40 seeds produced **zero candidates**. Acceptance scripts still force `0.0` |
| `pressure_menu.*` | `electoral_only` | The 4-modality experimental variable. Under the control setting only acts 0 and 4 are legal |
| `legitimacy.passive_erosion_weight` | `0.0` | Whether drift alone can erode legitimacy |
| `awakening.modulation_amplitude` | `0.5` | `0.0` is the sensitivity-control arm (context stops mattering) |
| `llm.max_batch_size` | `25` | Ignored by 5 of 9 decisions, which use their own measured chunk size |
| `llm.max_batch_replays` | `0` (runner: `2`) | Any value >0 makes the run non-byte-reproducible |

### 6.2 Cross-field rules (design constraints encoded as guards)

The loader refuses incoherent combinations rather than running a silently dead experiment:

- `pressure_menu.petition_enabled` **must equal** `petition.enabled`; same for mobilisation/street.
- `petition.weight_in_ecart + street_pressure.weight_in_ecart == 1.0`.
- Either lever ⇒ `legitimacy.enabled` **and** `awakening.enabled` (a lever with nobody consulted, or
  with nothing to erode, is "a silently dead experiment").
- `events.enabled` ⇒ `awakening.enabled` **and** `context_modulation.event_salience`.
- `context_modulation.neighbors_acting` ⇒ `social_graph.enabled`. **The reverse is deliberately not
  required** — the graph feeding ctx without modulating the gate is a real experimental arm.
- `sortition_chamber.enabled` ⇒ `population_size >= seats`.
- `llm.temperature` must be exactly 0.0; `llm.model` must be pinned (no `:latest`).

### 6.3 Knobs that do nothing

(`institutions.blank_vote_enabled: false` is not one any more, but works in part: the Blank leaves the
presidential tally, the campaign poll and the simulated referendum and stakes ballots, and stays in the
model's vote prompt, in salience, in the indifference-abstention rule and in the legislative vote. The
comment in `polity_config.yaml` lists them.)

Worth knowing before tuning them: `assembly_mode`, `coalition_initiator`, `max_candidates_hard_cap` and
`memory_window_terms` (the config parses them; no run reads them), and the 4 score-based
`presidential_method` values (accepted by config, refused at run start). `sortition_chamber.veto_power` /
`veto_delay_ticks` (ADR-009) and `parties.birth_enabled` / `death_enabled` (ADR-018) used to be on this list:
they are read now.

Nine keys that used to sit in this list were removed on 2026-11-15 because no code read them
(`llm.cache_backend`, `cache_url`, `personas_count`, `parallel.runs_in_parallel`,
`metrics.compute_every_ticks`, `journal.snapshot_every_ticks`, `journal.log_non_events`,
`legitimacy.recall_cooldown_ticks`, `institutions.assembly_term_limit`). Two facts they hid: the
snapshot cadence is fixed by `run.ticks_per_year` (one census per simulated year), and there is no
response cache, no persona layer and no recall cooldown. A config that still carries them loads, and
they are ignored.

---

## 7. Determinism

The project treats byte-identical reproducibility as a hard requirement, and most odd-looking design
choices follow from it.

- **One seed** (`run.seed: 42`), consumed by several **independent** streams (population, rupture,
  events, sortition, graph) so enabling one mechanism never shifts another's draws.
- **Draw position is sacred.** Gated citizens are still drawn for, then discarded — skipping them
  would shift the stream.
- **temperature = 0**, enforced at config load. Two narrow exceptions exist for retries only, each
  with its own constant and rationale, never on a first attempt, and marked in the journal
  (`retry_sampling_varied`) so a varied-sampling answer is never mistaken for a deterministic one.
- **No intra-run concurrency.** Measured: 20/497 events diverged at 8 workers vs 1, *and* the
  failure rate itself rose 30%→39%. `run_chunks()` is built and tested but deliberately unreachable.
- **Temperature 0 is not sufficient on its own** — two byte-identical requests have produced
  different answers on real hardware. This is acknowledged in the code, not papered over.
- **Replays break reproducibility by design**, which is why the shipped default is 0 and the flagship
  accepts the trade explicitly.

---

## 8. What a run leaves behind

| File | What it is |
|---|---|
| `events.jsonl` | The journal. 9 fields per line, **no wall-clock timestamp** (it would break byte-identity). Ordering is `event_id`, flushed per write |
| `snapshots.jsonl` | Per-citizen census, once per simulated year. Positions/role/party — **not** legitimacy or pressure |
| `run_metadata.json` | What the run ran under (S0.4): commit and dirty paths, prompt-source hash, the vLLM version, image and weights revision it actually talked to, the model profile, run shape, overrides against the shipped YAML, start time, and one entry per resume |
| `config.json` | The full resolved config, overrides included |
| `checkpoint.json` | Per-tick resumable state (`TickState`, S3.4) incl. 3 RNG stream positions and a `config_hash` that refuses a mismatched resume |
| `progress.json` | Live status: tick, ETA, decisions by type, retries, fallbacks |
| `llm_calls.jsonl`, `llm_calls_summary.json` | LLM runs only (S0.5): one line per model call -- tokens, latency, finish reason, reasoning, content -- and the writer's totals. LLM events carry `llm_call_id`; `scripts/attribute_llm_time.py` reads it, and `--replay-calls-from` replays the run from it (S0.6) |
| `digest.json` / `digest.jsonl` | **Written on every ending** — completed, crashed or interrupted. Per-year counts of every event type, population impact, terms, outcome. One appended line per attempt |
| `viz_export.json`, `metrics.json`, `events.duckdb` | Post-run only, i.e. **only if the run finished cleanly** |
| `replays.log` | Every rejected batch, with the reason. Appended across resumed attempts |
| `TIMELINE.md` | The human-readable story, written from the digest by the `run-narrator` agent |

**Parquet export** (E4). `python scripts/export_polity_parquet.py <run_dir> <out_dir>`, from
`fast_api_voter/`, copies a finished run's `llm_calls.jsonl` and `llm_prompts.jsonl` to Parquet and
writes `manifest.json` (commit, profile, model, server image and command, prompt-source hash,
codebook versions, row counts, checksums). Use it to query many runs' calls at once, or to keep a
run's calls with what they ran under in about a tenth of the space. It never writes into the run.
The rows are verbatim, prompts and reasoning included, and replay still reads the JSONL.

```sql
-- calls across every export (filename tells the runs apart)
SELECT filename, decision_type, count(*), sum(completion_tokens)
FROM read_parquet('<exports>/*/llm_calls.parquet', filename = true, hive_partitioning = false) GROUP BY ALL;
-- the prompt behind each call of one export
WITH p AS (FROM '<export>/llm_prompts.parquet'),
     blobs AS (SELECT DISTINCT blob, text FROM p WHERE blob IS NOT NULL)
SELECT DISTINCT c.call_id, s.text AS system, u.text AS "user"
FROM p AS c JOIN blobs AS s ON s.blob = c.system JOIN blobs AS u ON u.blob = c."user";
```

<!-- [[[cog
import cog
from api.domain.polity.events import EVENT_TYPES
institutional = sorted(t for t, c in EVENT_TYPES.items() if c.INSTITUTIONAL)
decisions = sorted(t for t, c in EVENT_TYPES.items() if c.LLM_DECISION)
other = sorted(t for t, c in EVENT_TYPES.items() if not c.INSTITUTIONAL and not c.LLM_DECISION)
cog.outl(f"**{len(EVENT_TYPES)} event types** can be journaled -- generated from the registry in")
cog.outl("`api/domain/polity/events.py` (S3.3), checked by `scripts/check_generated_docs.sh`:")
cog.outl("")
for label, names in (("institutional", institutional), ("LLM decisions", decisions), ("other", other)):
    cog.outl(f"- {label} ({len(names)}): " + ", ".join(f"`{n}`" for n in names))
]]] -->
**68 event types** can be journaled -- generated from the registry in
`api/domain/polity/events.py` (S3.3), checked by `scripts/check_generated_docs.sh`:

- institutional (27): `amendment_proposed`, `amendment_resolved`, `bill_blocked`, `bill_enacted`, `bill_proposed`, `campaign_run`, `coalition_failed`, `coalition_formed`, `coalition_ruptured`, `confidence_vote_result`, `confidence_vote_triggered`, `constitution_amended`, `economic_shock_tick`, `elected`, `election_invalidated`, `election_no_winner`, `extra_legal_act`, `legislative_result`, `party_dissolved`, `party_founded`, `petition_expired`, `petition_launched`, `recalled`, `referendum_held`, `scandal_occurred`, `snap_election_triggered`, `society_ended`
- LLM decisions (15): `agent_turn`, `amendment_vote`, `campaign_positioning`, `candidacy_considered`, `chamber_deliberation`, `coalition_decision`, `forum_post`, `party_nomination_choice`, `press_chosen`, `press_news`, `pressure_action`, `reaction_to_event`, `representative_response`, `stakeholder_turn`, `vote_cast`
- other (26): `bill_reviewed`, `bill_voted`, `budget_proposed`, `budget_status`, `budget_voted`, `candidacy_declared`, `citizen_replaced`, `clamped_at_bound`, `emotions_updated`, `engagement_updated`, `legitimacy_updated`, `mandate_deviation_recorded`, `mandate_pledge_declared`, `nomination_lost`, `opinion_dynamics_step`, `party_repositioned`, `petition_signed`, `policy_status`, `president_repositioned`, `press_story`, `private_message`, `sortition_rotation`, `stakeholders_drawn`, `ties_rewired`, `vote_intention_poll`, `wake_check`
<!-- [[[end]]] -->

The digest reports a count for every one of them, per year, including zeros — so "this did not
happen" is distinguishable from "nobody looked".

---

## 9. What is actually trustworthy

The honest part. Stated per decision, from measurements in the code's own docstrings.

**Confirmed content-blind collapse — the model returns the same answer regardless of input:**

- **`representative_response` (dt=6)** — was the worst: P(stance=1) stayed within 0.000001 of 1.0
  across the entire range from "near-perfect legitimacy, zero pressure" to "collapsing legitimacy,
  deep drift, mass mobilisation", no gradient at all. **Partially fixed, 2026-09-11** (Track B1,
  `polity-decision-contracts.md` §3): the prompt now states `mandate_dev`/`street` on their real
  scale. P(stance=1) is no longer flat — at the exact zero-pressure pole the model now switches to
  SILENCE, P(stance=1) dropping to ~0.12. This breaks the flat collapse at the zero/non-zero
  boundary specifically; sensitivity to the *magnitude* of pressure once it's non-zero is still
  unestablished — do not read this as a fully solved gradient.
- **`coalition_decision` (dt=9)** — P(action=JOIN) 0.965–0.999 everywhere, including the
  decline-obvious pole. Still collapses on vLLM.
- **`pressure_action` (dt=10)** — P(act=4) ≥ 0.976 for every citizen tested. **Root-caused and fixed
  2026-09-10**: `self_gap` was sent with no scale reference at all, making the question unanswerable.
  Adding the citizen's own threshold restores 100% agreement — but **only at batch size 1**; at batch
  5 or 25 every variant collapses back. Shipped calibrated, at batch 1.

**Reliability (completion) problems, content verified to vary:**

- `campaign_positioning` — 25% failure rate at batch size 1 (truncation, misalignment). Not a
  content collapse; the decisions genuinely vary when a call completes.
- `chamber_deliberation` — 2.6% Mode-A reasoning loops; silently drops decisions above its chunk
  ceiling (24 of 30 dropped in one call).

**Measured against real ground truth:**

- `vote_cast` — 23/24 and 29/30 correct at chunk 3/5 on vLLM, in September: the most trustworthy decision then.
  Since: on the live prompts of the 8B, scored against the prompt's own rule, the first choice is wrong for 60% of
  voters at the 2,048-token thinking budget and 12% at 8,192 (OBS-054, verdict unresolved); the budget binds on 72-86%
  of vote calls at p500 (OBS-054, OBS-023). The ballot that counts is the kernel's, so this limits the audit, not who wins
  (§4.0). `fit-for-inference.md` keeps the current verdicts.
- `candidacy_considered` — 16/25 (64%) against the deterministic proxy, identical across JSON and
  TOON. Below the project's own ≥80% bar; single run.

**Resolved but not explained:** `reaction_to_event` SCANDAL collapsed on Ollama and does not
reproduce on vLLM. Measured, not root-caused. The ECONOMIC_SHOCK branch is untested for intensity.

**Effectively unmeasured:** `party_nomination_choice`.

**Downstream consequence:** metrics derived from dt=6 and dt=9 — `mandate_deviation`,
`mandate_deviation_unified`, `lame_duck_deviation_delta`, `cohabitation_rate`, `coalition_lifespans`
— are carried through the export labelled `unverified`, and should be read as such.

---

## 10. Known gaps worth a decision

Ordered by how much they would change things.

1. **A healthy run is indistinguishable from a hung one, and that cost a real run.** On 2026-09-11 I
   diagnosed the Stage 3 probe as wedged and killed it. **It was not wedged. It was working.** ~2h
   of compute discarded on a misread; only the checkpoint at tick 15 limited the loss to one tick.

   The evidence that looked damning, and the innocent explanation for every piece of it:

   | observation | what it actually means |
   |---|---|
   | 1.92 s of CPU in 1 h 59 min | correct and expected — the process is ~100% blocked on a GPU server; parsing a small JSON batch costs well under one 10 ms jiffy |
   | journal untouched for ~2 h | correct and expected — `cast_votes` decides the **entire population** before the caller journals anything. At pop 500 chunked at 3 that is ~167 sequential calls at ~3/min ≈ **1 hour of legitimate silence**, and tick 16 is an *election* tick (§5: 8–10× an ordinary one) |
   | an ESTABLISHED, idle socket opened 1 h 41 min earlier | **my worst inference.** httpx reuses one keep-alive connection for every request, so socket age says nothing whatever about request age |
   | `progress.json` ETA stale | correct and expected — it is written once per completed tick |

   The check I never ran, which settles it in ten seconds: **ask the server whether it is working.**
   `docker logs vllm-polity` showed `Running: 1 reqs` with 130–170 tok/s throughout, `nvidia-smi`
   showed 94% GPU, and the completion rate was a steady **84 requests in 30 minutes** with our
   process as the only client. There is no hang bug. There never was.

   **The real gap was observability, and it is now closed.** `progress.json` carries an
   **intra-tick heartbeat**: `ProgressTracker.record_llm_activity` fires on every completed LLM
   response (via `HeartbeatClient`, which wraps the client in `_llm_client_scope` so none of the
   nine decision types — nor a tenth — has to remember to report), writing `last_llm_response_at`,
   `llm_calls_completed` and `tick_in_progress` independently of tick boundaries.

   **Ask `scripts/check_run_liveness.py <run-dir>`, never your own judgement.** It reads the
   heartbeat, consults the inference server, and refuses to convict on client-side evidence alone:
   given exactly the picture that fooled me — a stale-looking client and a busy server — it returns
   ALIVE and says to suspect the heartbeat rather than the run. It also exits 2 ("cannot tell")
   rather than guessing on a pre-heartbeat run.

   The standing rule this leaves behind: **CPU time and socket age are not evidence** for this
   workload, and any "the run is stuck" claim that has not asked the server should be disbelieved —
   including your own.

   (One thing did work as designed: SIGTERM produced a correct `digest.json` — `outcome:
   interrupted`, 16/32 ticks, 4624 events, 0 malformed lines. The operator-kill path is sound. It
   just should not have been used here.)

2. ~~**Four decision types can still kill a multi-hour run.**~~ **Closed 2026-09-11.** All nine now
   degrade instead of dying, and all nine vary sampling on retry — §4.4. Two things the fix surfaced
   are worth keeping in view, though:
   - **`coalition_decision`'s degradation is not its baseline.** It aborts the negotiation
     (`coalition_failed`) rather than falling back to `form_coalition`, so a polity ends that tick
     with no government. That inherits v7 Lot 2's already-shipped round-≥2 semantics rather than
     inventing a second rule, but it *is* a modelling choice, and the alternative (give both rounds a
     `form_coalition` fallback) is a live option.
   - **Fallbacks are silent degradation unless someone reads `llm_fallback`.** *Partly closed.* The digest
     reports a fallback rate per decision type and flags any above 10% (`run_digest.llm_fallback_alerts`), and the
     sweep summary raises a red flag at the same rate (`run_digest.FALLBACK_ALERT_THRESHOLD`, which `sweep_statistics` imports). Still open: nothing
     stops a run, and while it runs `progress.json` shows only the counts (`fallback_count`, `fallback_by_type`), not a
     rate or an alert.
3. **`candidacy_considered` fails the C3 contract** — `ambition_score` is sent with no population
   reference, exactly the defect that caused `pressure_action`'s collapse. A real run shows **~40% of
   citizens declaring candidacy**, which is implausible against any real polity. The fix vehicle in
   `polity-decision-contracts.md` was built (`build_candidacy_system_prompt_toon_calibrated`), tried (negative), and
   never wired into a run.
4. **`coalition_decision` still collapses; its calibration vehicle was built and tried, not just
   written.** Track B2 (`polity-decision-contracts.md` §3) implemented the same kind of scale
   reference C3 asks for (mean inter-party distance) and measured **no improvement** on a 5-point
   probe (pole-to-pole difference actually slightly smaller than baseline) — C3 does not explain
   this collapse the way it explained `pressure_action`'s. `representative_response`'s own vehicle
   *was* built and shipped (partial fix, see above) — corrected here 2026-09-13, this bullet
   previously said neither had gone past the written stage, which was already stale by the time
   this document's own snapshot commit landed.
5. **A known metric design bug**: `mandate_deviation` weights only the top-5 priorities, so drift in
   any other dimension reads as exactly 0.0. Live-verified: a term drifted three dimensions to the
   clamp ceiling while the metric read 0.0 throughout. `unified_mandate_deviation` exists as the
   honest measurement but deliberately feeds nothing.
6. ~~**A ctx/journal divergence introduced by the dt=10 calibration fix.**~~ **Closed** (Track C3 fix,
   2026-09-11): the journaled ctx merges `pressure_shipped_signal_values(citizen)`, the same function the prompt
   uses, so `blank_threshold` is journaled (`run_polity_simulation.py`, the `pressure_ctx` line).
7. ~~**Only 3 of 9 types vary sampling on retry.**~~ **Closed 2026-09-11** — all nine do; see §4.4.
8. **Published results predate two calibration changes** (`position_dist`, `ambition_threshold`) and
   were never re-baselined.

---

## 11. Where things live

```
api/domain/polity/
  run_polity_simulation.py   the tick loop; the ONLY place that journals
  llm_behavior_engine.py     the 9 batch decisions: prompts, chunking, retries, fallbacks
  agents.py                  the agent tier: personas, memory, one turn per citizen (ADR-014)
  profiles.py                the run profiles: flagship, exploration, scenario (`PROFILES`)
  model_profiles.py          per-model settings (chunking, thinking budget)
  events.py                  the event registry the generated table in §8 reads
  institutional_clock.py     the amendable election and sortition clock (ADR-015)
  checkpoint.py / tick_state.py   resume state
  run_provenance.py          the stamp of what ran (commit, prompt hash, image)
  llm_call_log.py            every model call, logged
  llm_schemas.py             wire schemas + cross-field validators
  llm_client.py              vLLM/Ollama transports, decode_*_batch
  codebook.py                motif enums, CODEBOOK_VERSION
  simple_rules.py            the deterministic baseline
  accountability.py          awakening gate, self_gap, petitions, street pressure
  legitimacy.py              L(t), the recall floor
  indexer.py                 RunMetrics, terms
  run_digest.py              the per-ending digest
  config.py / polity_config.yaml
scripts/run_polity_flagship.py   the launcher: `--profile` picks a preset from `profiles.py` (default `flagship`)
```

Docs: `polity-simulation-design-v2.md` (intent, FR) · `polity-decision-contracts.md` (prompt
contract, FR) · `plan-flagship-30y-run.md` (the run tracker, EN) ·
`plan-llm-protocol-and-theory-program.md` (the research programme).
