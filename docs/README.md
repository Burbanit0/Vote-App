# Documentation surfaces

Vote-App has several documentation surfaces, and they used to overlap badly
(Lot 0.1 of the [technical solidity plan](plan/vote-app/PLAN_SOLIDITE_TECHNIQUE.md)).
Each one has its own job and its own rhythm. Mixing them up, more than any lack
of discipline, is what made them drift.

| Surface | Job | Rhythm |
|---|---|---|
| [`docs/overview/`](overview/README.md) | **The map.** Architecture and functional diagrams, why each piece is built the way it is, open questions, and the [glossary](overview/glossary.md). For anyone new, researchers included. | When the architecture changes |
| [`docs/HISTORY.md`](HISTORY.md) | **How the project got here**, era by era: what was built, what was decided and why, what was reversed. Built from the journal. | When an era closes |
| [`docs/STATUS.md`](STATUS.md) | **Start here.** Where each part stands, the next 3 steps, the open questions. One page. | At the end of each plan phase, and whenever the next steps change |
| `docs/plan/` | Plans. The current one is [`PLAN_BEYOND_CI.md`](plan/PLAN_BEYOND_CI.md). Each plan's first lines say its status; [Plans](#plans) below lists them all. | Per plan |
| `docs/exploration/EXP-*.md` | One file per tool or method tried: the verdict (adopted, rejected or suspended), plus what it actually found and cost. | Per closed experiment (`/log-experiment`) |
| `docs/exploration/README.md` | Index of every verdict. | Each time an experiment closes |
| `docs/adr/` | Binding architecture decisions, with the alternatives that were rejected. Indexed in [`adr/README.md`](adr/README.md). | Rarely |
| `docs/spec/behaviors.md` | Polity's behaviour catalogue: each invariant, with the test that locks it (`@pytest.mark.behavior`). | With the code |
| `docs/spec/truncated-ballots.md` | What the two voting engines do today with a truncated ballot and with equal ranks, rule by rule, each cell checked by a test; the convention decided for them (D4, 2026-12-25) is at the end. | When a rule or the ballot handling changes |
| `docs/journal/commits.jsonl` | Generated machine trace of every commit, for archaeology. | Per commit, in the polity worktree only (`scripts/git_commit_capture.py`); enable it once per clone with `pre-commit install --hook-type post-commit` |
| `…/run/<run>/digest.json` + `digest.jsonl` | Machine trace of a simulation run: outcome (finished, crashed or interrupted), ticks reached, counts of every event type per year, population impact. Generated, never written by hand. | At **every** run end, crashes and interruptions included (`api/domain/polity/run_digest.py`) |
| `…/run/<run>/progress.json` | Live state of a running run: the completed tick **and the one in progress**, decisions by type, fallbacks, and an **LLM heartbeat** (`last_llm_response_at`). The only surface that answers "is this run alive?"; read it with `fast_api_voter/scripts/check_run_liveness.py`. | Per tick **and** on every LLM response (throttled to 5 s) |
| `…/run/<run>/TIMELINE.md` | The readable story of a run: what this simulated society went through, and what the population did. Written from the digest, never from raw logs. Stories meant for outside readers are copied to [`docs/runs/`](runs/README.md). | Per finished run (`/log-run` → `run-narrator` sub-agent) |
| `…/run/<run>/engine_atlas.html` | The polity engine, explained on one page: the modules and the order of a tick, every mechanic (what it reads, decides and writes, its knobs, its code), and that run replayed tick by tick. Built by `fast_api_voter/scripts/build_engine_atlas.py --run <run dir>` from `scripts/engine_atlas/content.json`; a test keeps its code references true. | When you build it, for any recorded run |
| `docs/claude-memory/` | A versioned snapshot of the coding agent's memory: pitfalls reloaded each session. The live memory sits outside the repo; this copy is resynced by hand and can lag. | When a lesson is worth keeping |
| `docs/plan/vote-app/CODE_AUDIT.md` | Dated health check of the code (2026-08-20 to 2026-09-13), with the commands to replay it. Kept as history. | — |
| [`docs/journal/JOURNAL_DE_BORD.md`](journal/JOURNAL_DE_BORD.md) | A narrative log per work session, in French: what moved, what blocked, what was decided and why, what comes next (older and reconstructed history in `docs/journal/archive/`). Retired 2026-10-08, reopened 2026-10-12 (PLAN_BEYOND_CI D7). | Per work session (`/log-session` → `journal-writer` sub-agent) |

## Which surface?

- **What's the state of things, and what's next?** → `docs/STATUS.md`.
- **A work session ended and its story is worth keeping** → `/log-session` →
  an entry in `docs/journal/JOURNAL_DE_BORD.md`, proposed before it is written.
- **I tried a tool or a method and want to keep the verdict** →
  `/log-experiment` → `docs/exploration/EXP-*.md`, indexed in
  `docs/exploration/README.md`.
- **A structural decision was taken, alternatives were rejected, and it must
  still make sense in a year** → an ADR in `docs/adr/`.
- **A simulation run just finished (or died) and I want to know what
  happened** → `/log-run` → `TIMELINE.md` next to the run's `events.jsonl`,
  written from its `digest.json`.
- **How does the simulation engine work, mechanic by mechanic?** → build the
  engine atlas for any run: `python scripts/build_engine_atlas.py --run <run dir>`
  (from `fast_api_voter/`), then open `<run dir>/engine_atlas.html`. To follow
  runs live and compare two: `python scripts/build_engine_atlas.py --serve <runs root>`
  (a picker over every run under the root, re-read as it is written, A against B).
- **How healthy is the code overall?** → today's numbers are the CI ratchets
  (`.github/quality-baseline.json`); `docs/plan/vote-app/CODE_AUDIT.md` is the dated
  baseline they started from.

## Plans

Every plan's first lines say its status: **live** (being executed or maintained),
**reference** (consulted, not executed), **done**, **superseded** (by another plan), or
**history** (a record, not a plan to follow).

| Live | Reference |
|---|---|
| [`PLAN_BEYOND_CI.md`](plan/PLAN_BEYOND_CI.md), the current plan | [`polity/polity-simulation-design-v2.md`](plan/polity/polity-simulation-design-v2.md), the authority on intent |
| [`polity/polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md), **where Polity stands** and the plan to February 2027: read it first | [`polity/polity-llm-reference.md`](plan/polity/polity-llm-reference.md), what the simulator does today |
| | [`polity/polity-decision-contracts.md`](plan/polity/polity-decision-contracts.md) |
| [`vote-app/PLAN_SOLIDITE_TECHNIQUE.md`](plan/vote-app/PLAN_SOLIDITE_TECHNIQUE.md) | [`polity/observations.md`](plan/polity/observations.md), the OBS log |
| [`vote-app/PLAN_SURFACE_EXTERIEURE.md`](plan/vote-app/PLAN_SURFACE_EXTERIEURE.md) | [`polity/fit-for-inference.md`](plan/polity/fit-for-inference.md) |
| [`vote-app/LISTING_ORDER_TIES.md`](plan/vote-app/LISTING_ORDER_TIES.md) | [`polity/polity-run-explorer.md`](plan/polity/polity-run-explorer.md), [`polity/tech-radar.md`](plan/polity/tech-radar.md) |
| [`vote-app/PLAN_GLOBAL_2026-11.md`](plan/vote-app/PLAN_GLOBAL_2026-11.md), the audit's plan for the app (Polity excluded), and [`vote-app/WORK_ORDERS_2026-11.md`](plan/vote-app/WORK_ORDERS_2026-11.md), what is left of it as work orders for one session at a time | |
| [`vote-app/PREDICT_THEN_REVEAL.md`](plan/vote-app/PREDICT_THEN_REVEAL.md), the design note for guessing the winner before it shows (written 2026-12-31; agreed the same day) | |
| [`polity/plan-rented-gpu-runs.md`](plan/polity/plan-rented-gpu-runs.md), the rented-GPU runbook and first 27B probes | |
| [`polity/plan-scenarios-v1.md`](plan/polity/plan-scenarios-v1.md), from a world to an instrument: trajectories, archetypes, the divergence test | |
| [`polity/plan-press-and-places.md`](plan/polity/plan-press-and-places.md), build order for a press and places to talk (ADR-046; the press is built and off) | |
| [`polity/press-journalist-run.md`](plan/polity/press-journalist-run.md), preregistration of the model journalist in a run (ADR-046 step 5c (b); written 2026-12-24, nothing run) | |
| [`polity/press-news-attention.md`](plan/polity/press-news-attention.md), proposal: readers judge a news story from their own views, and move a little on its topic (built off by default and tested 2026-12-25: no effect passes at the approved sizes) | |
| [`polity/press-diversity-plan.md`](plan/polity/press-diversity-plan.md), plan: how varied the journalist's stories are, and whether the press makes societies alike (done 2026-12-26: not more alike; variety passes at the very edge of its limit, petitions stay rare) | |
| [`polity/press-petitions-plan.md`](plan/polity/press-petitions-plan.md), plan: getting petitions told more often by giving the journalist the facts it lacks (written 2026-12-26; nothing built or run, and it recommends waiting: 7 of 16 petitions are already told) | |
| [`polity/realism-targets.md`](plan/polity/realism-targets.md), what a realistic run should read, fixed before tuning (written 2026-12-24) | |
| [`polity/coalition-rules-tests.md`](plan/polity/coalition-rules-tests.md), two tests of the coalition and re-election rules (run 2026-12-27: the coalition rules are on for rule runs, the re-election settings stay off) | |
| [`polity/features-0.4.0.md`](plan/polity/features-0.4.0.md), the Polity features for 0.4.0: five kept by the owner on 2026-12-27 | |
| [`polity/blank-vote.md`](plan/polity/blank-vote.md), the blank vote with consequences: the count of blanks today, the studies and the expected effects, with the questions the owner must answer (written 2026-12-27; the first step is built, tested and on in the scenario profile's rule runs) | |
| [`polity/orient-issues-test.md`](plan/polity/orient-issues-test.md), the seeds test of the hand-oriented issues (ADR-055): arms, seeds and verdict rules fixed before the first run, and the results (run 2026-12-30: nothing worse, better, higher or lower on the deciding runs, four readings cannot tell; on in the scenario profile's rule runs since that day) | |
| [`polity/budget.md`](plan/polity/budget.md), the budget: what exists, the studies, the designs and the questions the owner must answer (written 2026-12-28; the money, the yearly vote and the reaction to a cut are built, and on in the scenario profile's rule runs since 2026-12-31) | |
| [`polity/budget-test.md`](plan/polity/budget-test.md), the seeds test of the budget (ADR-053): settings, seeds, guards, which setting would be proposed and the results (run 2026-12-31: all six settings pass, `half-weak` is proposed by the agreed order; the owner then turned it on, with the president's block) | |
| [`polity/coalitions-and-close-wins.md`](plan/polity/coalitions-and-close-wins.md), two readings with no target: how long coalitions last, and whether a narrow winner's party holds the presidency more often than a narrow loser's (read 2027-01-02 on the recorded budget-test runs) | |
| [`polity/blame-filter-test.md`](plan/polity/blame-filter-test.md), the seeds test of the blame filter (ADR-059): arms, seeds, guards and which strength would be proposed (approved and run 2027-01-02: 0.33 passes and is proposed; still off) | |
| [`polity/survey-citizens.md`](plan/polity/survey-citizens.md), citizens from survey data: what ANES and the French election studies offer, what their terms allow, which settings they could fill and three designs, with the decisions for the owner (written 2026-12-30; design A was chosen that day, is built (ADR-055) and is on in the scenario profile's rule runs; design B is open) | |
| [`polity/rule-ai-settings.md`](plan/polity/rule-ai-settings.md), the settings that differ between a rule run and a model run in the scenario profile, for the owner to judge (written 2026-12-29; no setting changed) | |
| [`polity/first-comparison.md`](plan/polity/first-comparison.md), the plan of the first comparison of rule runs with AI runs: sizes, readings and verdict rules fixed before the first run (written 2026-12-30; nothing run, waits for the owner's go) | |
| [`polity/failure-signs.md`](plan/polity/failure-signs.md), the four failure signs: measures, sources and the pass test (run 2026-12-26: the three measurable signs fail; press freedom later) | |
| [`polity/plan-test-readiness.md`](plan/polity/plan-test-readiness.md), what the architecture must settle before the experiments | |
| [`PLAN_AI_TOOLING_2026-12.md`](plan/PLAN_AI_TOOLING_2026-12.md), AI tooling, correctness oracles and the LLM stack, from six research documents of December 2026 | |

- **Done (16):** `vote-app/` PLAN, PLAN_A_VOUS_DE_JOUER, PLAN_CI_STRUCTURAL_GAPS,
  PLAN_METHODES_HISTOIRES_ATLAS, PLAN_REMEDIATION_CI_CD, PLAN_UX_ACCESSIBILITE,
  prompt-mutation-testing; `polity/` DEMARRAGE-polity-v0, dev-plan-v0-worktree,
  plan-calibration-ambition, plan-coalition-negotiation-v7,
  plan-distribution-positions-seeds, plan-full-run, plan-llm-decision-audit-sampling,
  plan-rupture-candidacy-threshold, plan-vllm-switch-readiness.
- **Superseded (3):** `polity/plan-flagship-30y-run.md` (by plan-full-run);
  `polity/plan-polity-agency-roadmap.md` and `polity/plan-polity-build-order.md` (by
  plan-scenarios-v1 and polity-state-2026-11).
- **History (10):** `vote-app/` CODE_AUDIT, RETROSPECTIVE, cihardeningplanv2;
  `polity/` audit-precision-plan, plan-adversarial-framing-collapse,
  plan-decision-quality-validation, plan-llm-protocol-and-theory-program,
  plan-pressure-action-remediation, plan-pressure-action-resolution,
  synthese-programme-llm-2026-09-10.

A "done" plan can still name what it left open; its status line says so
(plan-full-run, plan-distribution-positions-seeds, PLAN_CI_STRUCTURAL_GAPS).

Finished plans stay where they are (moving them would break their links); their status
line says what they are.

## Language

New docs are written in English (decided 2026-10-08, `PLAN_BEYOND_CI.md` D3).
A living doc moves to English when it is next rewritten; a small fix keeps the
doc's current language rather than mixing two in one paragraph. Finished plans stay in the
language they were written in. THEORY.md and GUIDE_UTILISATEUR.md are
user-facing French reference and stay French for now.

## What this file is not

It is not one more log. It tells nothing by itself; it points to the right
surface. If it has to change every session, that means a new surface was added
and belongs here, not that this file should turn narrative.
