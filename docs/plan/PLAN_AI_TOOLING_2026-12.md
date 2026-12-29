# AI tooling, oracles and the LLM stack: one plan from the December 2026 research

> **status:** live — merged so far: A1 (#1184), A2 (#1200, #1203, #1204), A3 (#1186), B1 (#1183), B2 (#1215), B3 (#1182), D2 (#1181) and F1 (#1216). The rest waits for the owner's choice of the next track; whether D1 is still wanted is open since gate G2 failed. (Updated 2026-12-24.) Written 2026-12-11 on `polity` at `5f913b75`
> from six research documents in `~/Downloads` (listed in §1). Each track starts on the owner's go, and every GPU or
> rented step is asked for separately (`polity-state-2026-11.md`, rules for the period). (`docs/README.md` lists every plan.)

**What this is.** Six research documents of 2026-12-08 to 2026-12-11 propose about eighty ideas between them. This page
keeps the ones that fit this repository, drops the ones it already has, orders the rest, and says how each is
measured. It does not replace [`polity-state-2026-11.md`](polity/polity-state-2026-11.md) (Polity's own order) or
[`WORK_ORDERS_2026-11.md`](vote-app/WORK_ORDERS_2026-11.md) (the correctness and process work orders). Where they
disagree, they win and this page is to be fixed.

---

## 1. Sources, and what was left out

| Document (in `~/Downloads`) | What it is | Used for |
|---|---|---|
| `Using AI to Accelerate Vote-App and La Fourmilière…` (+ French twin, + a byte-identical `(1)` copy) | Agents, techniques, a 13-step plan, tool matrix | Tracks A, B, F |
| `Claude Code Skills, Plugins and Hooks for Vote-App…` | What to adopt, borrow or skip in the Claude Code ecosystem | Track B |
| `Reddit-Recommended GitHub Repos…` (+ French twin) | Repos by category; the Reddit signal is second-hand only | Tracks A, C, F |
| `Vote-App · Outils innovants pour le projet` | Inference, replay cache, Numba/Rust, OTel, ty, CI hardening, backlog | Tracks D, E, G |
| `plan-bench-llamacpp-vs-vllm` | A test plan for the LLM server and model (11 Dec) | Track D |
| `Vote-App · Plan de mise en place de la veille` | A seven-phase weekly radar (collector, triage, Notion) | Track H |

Not used: `PLAN_BEYOND_CI.md` (a 2026-10-09 draft of the file already in `docs/plan/`, which has moved on) and
`market-finance-labs/` (a finance course, unrelated). The French twins were not diffed line by line; the first
paragraphs match their English originals.

## 2. Rules this plan obeys

These are the owner's, already written elsewhere; the research documents do not know them.

1. **One variable at a time.** At most one new tool per evaluation cycle (also the research's own advice).
2. **No new Polity mechanism or ADR without a diversity measurement, and no arm-vs-control design** (`polity-state-2026-11.md`).
   The bench plan's server-against-server contrast (A2 vs B1) is an *infrastructure* comparison, not a mechanism control;
   say so in its report and ask before running it.
3. **Compute is the local 16 GB card plus about $50 of rented GPU for the whole period**, and Stage 3c already claims
   $15 to $25 of it. Track D shares that budget; it does not add to it.
4. **High-risk paths are held for the owner's `/reviewed <sha>`**: the engine, baselines, workflows, lockfiles. I never post it.
5. **Third-party skills, plugins and MCP servers are executable code.** The vetting procedure of §6 applies to every one.
6. **Each PR: `/code-review high`, then `/verify "<request>"`, before it is opened**, and a PR I open is queued within minutes.

## 3. What the repository already has (so the plan skips it)

Checked against `origin/polity` on 2026-12-11. The research documents were written for a project that looks similar but
is not this one, and propose several things that exist here.

| Idea in the documents | Already here |
|---|---|
| A durable **replay cache** for LLM calls (the largest item, effort L) | `llm_call_log.py` + `llm_replay.py`: every call is logged and a run replays byte-identical, 86 s at full scale (EXP-020). What is open is only whether the key is complete (§D2). |
| Hooks that protect gates (`guard.py`) | `.claude/hooks/`: `bash_guard`, `edit_guard`, `github_guard`, a block on the parity fixture, a Stop check on parity, with their own tests |
| A spec/lot reviewer subagent | `spec-checker`, run by `/verify`; plus `axiom-checker`, `parity-guardian`, `flake-hunter`, `ci-doctor`, `dep-triage`, `doc-drift` |
| `pref_voting` as an independent oracle | Ran once in Lot 4.2 over the 21 ordinal methods (3,000 profiles; two real bugs found and fixed, one oracle artefact), in a throwaway Python 3.11 venv. It is **not a dependency**: it needs `numba`, which does not install on the project's Python 3.14 (`PLAN_SOLIDITE_TECHNIQUE.md` §4.2) |
| `zizmor`, `permissions`, workflow lint | The required `Workflow lint` job (actionlint + zizmor); the `pull_request_target` block of 2026-12-02 was handled by a repository Actions policy set in GitHub settings, which no file in the repo records |
| Pin the vLLM image | vLLM v0.36.0 is pinned (v0.35.0 before it, #1154; ADR-041); by tag, not by digest, in five `fast_api_voter/docker-compose.llm*.yml` files (the `-h100` one stays on v0.31.0, on purpose) and `wire_grammars.json` |
| `SeedSequence` for seeds | Used in `run_polity_simulation.py` (named sub-streams per mechanism) |
| OpenTelemetry | `api/core/tracing.py`, tested; not on LLM calls specifically (§E) |
| DuckDB 2.0 | Already on `duckdb==2.0.1` in all three requirements files, so the research's 1.5 end-of-support item is moot |
| Mutation testing | `mutmut` (EXP-015) and Stryker on the frontend; the LLM triage loop is the new part |
| Model IDs from retired models | `git grep` finds no `claude-sonnet-4*` / `opus-4*` outside docs |

**Premises I could not find in this repo**, so the plan does not build on them: a "lot ledger", `/lot-start`, `/handoff`,
`/repro-check`, a `theory-curator`, `llm-stack-pins-2026-10.md`, `stop_gate`. They look like the sister project
("La Fourmilière") or a Notion blueprint. If any is wanted here, say so; it is a new feature, not an adoption.

---

## 4. Tracks

Effort: **S** under a day, **M** one to three days, **L** a week or more. "Measure" is what shows the item worked.

### Track A. Measure the agent before changing it (week 1)

The research's strongest point: nothing below can be judged without a baseline.

- **A1. Baseline of cost and rework (S).** `ccusage` pinned, run for two weeks beside normal work. Record tokens and
  cost per merged PR. *Measure:* a number per PR; this is the control for B and C. Read its source first (§6).
- **A2. A small home eval (M, 1 to 2 days).** 15 to 25 replayable tasks taken from merged PRs (a bug, a new rule, a doc
  fix, a CI break), each with an acceptance check the gates already provide (pytest, mypy, `fast-gate`, parity).
  Store them as a list of base commit + request + check, under `scripts/agent_eval/`. *Measure:* pass rate, tokens and
  review minutes per task on the current setup. Without this, B1 to B4 are opinions.
  **Built 2026-12-17; first measured the same day, below.**
  - *What exists:* `scripts/agent_eval/tasks.json` (17 tasks: 7 bugs, 4 CI or script breaks, 4 features, 2 rules) and
    `scripts/agent_eval/eval_tasks.py` (stdlib: `list`, `validate`, `prepare`, `check`, `report`). A task is a merged PR's
    first-parent commit (the base), a request, and the tests that PR added or changed (the check), which stay out of the agent's
    reach until `check` copies them in. `prepare` hands the agent a **snapshot with no history** (`git archive` of the base into a
    fresh one-commit repository, no remote), not a `git worktree`: a worktree shares the object store, so `git log --all` would give
    the agent the merge commit and the hidden tests. An agent that searches the disk can still find the real checkout; the
    snapshot removes the accident, not the intent. Chosen from 419 merges on `polity` since 2026-09-15 (#514 to #1198); 89 had a Python test
    and one to four source files; 40 of those were looked at (title and description) and the tests of about 25 were read.
  - *Replayable, proved on CPU:* `validate` gives each task three legs, in a throwaway worktree: the tests as they were at the base pass
    at the base (the environment works for that commit); the merge's tests **fail** at the base (not already solved); they **pass** at
    the merge (solvable); leg 1 accepts only a failing test or a collection error (not a timeout or "no tests collected"). All 17 pass all three. Twenty-six candidates were replayed in all and none failed a leg; of those, nine were left
    out for other reasons (six on reading, three not read), and one more (#947) was abandoned because its three heavy test files made the replay too slow.
  - *Dropped for fairness:* a hidden test must not need a name or a format that the request cannot give. Left out for that: #1090
    and #864 (new private names and a row schema), #1098 (a new class and its private fields), #911 and #779 (a tie rule and a
    signature format too subtle to state), #901 and #969 (an exact note text and output format), #972 and #792 (a statistic and a new
    script). #884, #861 and #1102 were not read. `validate` cannot see this: a scan of the identifiers the hidden tests add
    that are neither in the base tree nor in the request found only stdlib, mock and OpenTelemetry names.
  - *Not covered at first:* no doc-fix task (no merged doc PR has a gate that fails when the docs are wrong, which is this plan's own
    criterion), and no frontend task (its tests need `node_modules` per commit). Both got one task on 2026-12-27, below. Two tasks say in `check_limits` what their check does not
    see: #1088 changes both engines but only the backend half is checked, and #1042's bash tests run under this machine's `/bin/bash`.
  - *Caveat on the requests.* The PRs' own requests are the owner's chat answers and make no sense alone (eight PRs have none), so
    each task's request was **written for the eval**, with the solution in view, and the PR's own is kept beside it as `pr_request`.
    They are probably more precise than a real one, so read a pass rate as an upper bound on what the same agent does with the
    owner's wording. "Passes" also means only that the PR's own tests are green: review minutes (`check --review-minutes`) are
    recorded beside it because the plan counts them.
  - *The setup under test.* A snapshot of an old base carries that day's `CLAUDE.md`, `.claude/` and hooks, so a later change to the setup would
    never be measured. `prepare TASK DIR --setup origin/polity` replaces `CLAUDE.md`, `REVIEW.md`, `AGENTS.md` and `.claude/` by those of that ref (as a
    commit, so it is not counted as the agent's work); use it for every run, and name the ref in `--label`. The `scripts/` that the hooks call stay
    at the base commit's version, so a new hook that needs a new script can fail inside the eval for that reason.
  - *Reading a pass.* A run passes when the hidden tests do. `check` also lists the pytest configuration and `conftest.py` files that the agent
    changed (`config_touched`, shown beside the pass count in `report`) and does not reset them, since a correct solution may edit them.
    The workspaces must live under a path that contains `Vote-App` (the scratchpad does; `~/Documents/Projet_Dev/Vote-App-eval/` would), or A1's
    `collect` never reads their transcripts and `report` shows those runs as "session not in the ledger", not as free.
  - *How to measure:* `eval_tasks.py run TASK [TASK ...] --label L --setup origin/polity --out DIR --yes [--repeat N]` does, for each task, `prepare`, an unattended
    `claude -p` (rules below), `check` and `--record`, and prints one line per run; `report DIR/runs.jsonl --ledger ~/.local/share/vote-app/agent-usage.jsonl`
    gives the pass rate per label and kind, with tokens and cost from the A1 ledger. Run `A1 collect` first. Without `--yes`, `run` only prints how many runs it would start and at most how much they could cost. A run in which no agent ran (not logged in, allowance used up, a refused flag) is marked `invalid`, left out of the pass rate, counted in its own column and makes `run` exit 1; a timeout (the whole process group is killed) or the agent's own turn or budget limit counts as a failed task. `run` is **not a sandbox**: the agent has the caller's whole environment (an `ANTHROPIC_API_KEY` in it may bill that key, and `run` warns) and shell commands that can read the real checkout and its answers; workspaces are kept for review and removed by hand.
    A full pass is 17 agent runs; it counts against the owner's claude.ai allowance (the dollar figures are API list prices, not an invoice).
  - *First measurement, 2026-12-17 (owner's go): 31 runs, $14.78 API-equivalent.* **baseline-1:** all 17 tasks once, with the requests as first written and allowlist v1 (below). 14 pass.
    #749 and #1042 could not be done: the repo's edit guard refuses `scripts/check_ci_health.py` and `scripts/fast-gate.sh` and an unattended run has nobody to approve (count them as
    "blocked by the guard", not as failures); #938 failed on an ambiguous sentence of its request. $8.42, 62 min of agent time, median 776k tokens and $0.36 per run (bug $0.36, ci $0.26,
    feature $0.60, rule $0.72). **baseline-2:** six tasks (#931, #776, #785, #943, #849, #938) twice each, with allowlist v2: 10 of 12 pass, $5.12, 42 min. **baseline-2b:** #938 and #943 once more
    with their final wording: both pass ($0.97 and $0.27).
  - *What the repeats showed.* Pass or fail was the same on every repeat of 4 of the 6 tasks. The two that moved were flaws in my requests, not luck of the agent:
    #938 ("a method that would elect them elects no one", copied from the PR, read literally) and #943 (the hidden test wants `0.0%` for an empty share; the request did not say, one baseline-1 run passed by
    guessing it). `validate` cannot see this kind of flaw, and a scan of asserted literals found only #943's; repeating a run is what finds it. **Which wording produced which result:** baseline-1 and the
    two baseline-2 runs of #943 used the original #943 request; the two baseline-2 runs of #938 used its second wording (with an "elects the next candidate" clause that a code review then judged wrong for
    every rule but plurality, and a citation of ADR-029, which does not exist at that task's base); baseline-2b is the first and only run of the final wording of both. One run each is thin, and the final
    #938 request still says nothing of "without a sitting president", which the hidden test covers: the agent handled it in every run that passed, so it is a risk, not an observed failure.
  - *Noise.* Cost per run on a passing task moved by 5 to 40% between runs (#931: $0.36, $0.30, $0.30; #938: $0.99, $1.09, $1.24, $0.97; #849: $0.43, then $0.27 twice, with the allowlist changed between them,
    so the cause cannot be separated); wall time varies far more, so use tokens and cost, not seconds. Treat a cost difference under about 40% as noise unless it repeats on several tasks; a task that flips
    from pass to fail, repeated, is the clearer signal. `num_turns` in Claude's JSON is not reliable (1 to 3 on runs that took minutes): do not use it.
  - *Run rules (use the same ones to compare).* Claude Code 2.1.325, the owner's default model and effort (Sonnet 5.5, high, Opus 5.5 advisor), `claude -p <request> --output-format json --max-budget-usd 3
    --permission-mode acceptEdits --strict-mcp-config`, stdin from `/dev/null`, `prepare --setup origin/polity`, the backend's venv first on `PATH`, one task at a time. **Allowlist v1** (baseline-1):
    `Bash(python|pytest|mypy|ruff|git status|git diff|git log|ls|grep|rg|cat|sed|head|tail:*)`. **Allowlist v2** (baseline-2 and 2b): `Bash(cd|python|python3|pytest|mypy|ruff|git|ls|grep|rg|cat|sed|awk|head|tail|wc|sort|diff:*)`.
    v1 left out `cd` and `python3`, which caused about 4 permission denials per run against 1 with v2, at the same mean cost on the six tasks ($0.43). No run came near the $3 cap (the highest is $1.24).
    The rules are the defaults of `eval_tasks.py run` (its `ALLOWLIST` is v2; `--allow` replaces it); the 31 runs above were made with an equivalent scratch driver, and `run` builds the same `claude` command line.
    `run` is tested with a fake `claude`, and was run once against the real one: a smoke test on #785 (2026-12-17, label "smoke run-command sonnet-5-5/high, setup=origin/polity@38cf4221, allowlist v2, CC 2.1.325",
    session c0ffc16d-d33c-4e2b-9cf6-b0ae122aa143; `stamp` reads claude-sonnet-5-5, effort high, advisor claude-opus-5-5, Claude Code 2.1.325, the same as the baselines). Its hidden tests passed, in 43 s, for $0.36 reported cost.
    The real binary accepted the command line, its JSON reply held every field `run` reads (`session_id`, `total_cost_usd`, `is_error`, `subtype`, `permission_denials`), and the A1 ledger found the session.
    It has its own label and is **not** in the 31 baseline runs or their $14.78. Only the successful path has been seen against the real binary: not a timeout, a non-zero exit, a refused flag, or an agent
    limit (`error_max_budget_usd`), so how `invalid_reason` sorts those on a real reply is unobserved. One known limit: a timeout counts as a task the agent did not finish, even if the agent never started
    (a hang on a login prompt looks the same); read a timed-out run's `.claude.err` and change size before trusting it.
  - *Not measured:* review minutes (the owner's time), the diffs' quality beyond the hidden tests (only #748 was read), and variance on the other 11 tasks.
  - *Two harder tasks, added 2026-12-27* (19 tasks now), because nearly every task above passes, so the eval may not tell B1 to B4 apart.
    **"Harder" is a prediction from their shape: no agent has run on either.** Both pass the three legs of `validate`.
    - `pr1083-lock-order-parity` (parity): two ranked rules on both engines, a new lot key that must hash the same in Python and TypeScript, and
      `engineParity.json` to regenerate. No earlier task needs the client engine judged or a generated file rebuilt (#1088 checks the backend half only).
      The check runs the PR's backend tests, then its vitest files (`check.vitest`) with this checkout's packages; the parity test reads the agent's
      own fixture, so a stale one fails. Applying the merge's source without the fixture, or one engine only, fails the check.
    - `pr958-docs-drift` (documentation): the request names two documents and not the facts, so the agent has to find what is wrong by reading the code.
      The PR shipped no test, so the check was written for the eval (`scripts/agent_eval/checks/`, `check.local`). It judges five facts that can be
      read off the code at the base: the README's routes and their count, its number of write-ups, what `ruff check` gates, the e2e projects, and the
      pinned vLLM version. It cannot judge wording, a false sentence added elsewhere, drift the PR did not fix, or the PR's edits to files that
      `--setup` replaces (`CLAUDE.md`, `.claude/`). Today's `CLAUDE.md` and `.claude/`, handed over by `--setup`, state two of
      the five (the `static` project and that ruff gates `NPY002`), so the task is easier than its five facts suggest.
    - *Packages:* a frontend check needs `npm ci` in `voter-app/` of the checkout `run` is started from. An old base runs with today's packages:
      `validate` caught that #1083's change to the axioms test no longer imports under `fast-check` 5, so that file is left out.
    - *Run rules:* `run` now also gives the agent `PYTHONHASHSEED=0`, which `gen_engine_parity.py` demands.
  - *Review minutes:* `check --review-minutes` existed, but `run` writes `review_minutes: null` and nothing could fill it (a second `check --record`
    would count the run twice). Now, after reading a run's diff: `eval_tasks.py review DIR/runs.jsonl TASK MINUTES --label L [--rep N]` (`--when` tells apart records of `check`); `report` shows the
    median and how many runs have a time. The minutes are the reviewer's own measurement: **none is recorded yet.**
  - *Still unmeasured:* whether the two new tasks are harder, and whether they tell two setups apart; review minutes; what a run of them costs.
- **A3. Hygiene (S).** Record model ID, effort level and engine version on every AI-generated artifact and experiment
  (a retired model silently breaks reproducibility: Sonnet 4.5 went on 2026-11-30). Check `claude -p` and the Stop hook
  on the current Claude Code (2.1.346 here). *Measure:* run provenance already stamps vLLM and prompt hash; add the Claude
  model for agent-written artifacts only if the owner wants it (one line in the PR template is the lazy version).
  **Done 2026-12-14, on Claude Code 2.1.347** (installed beside the running 2.1.325; the 2.1.346 above is the other machine):
  - *Recording:* `usage_baseline.py stamp` prints the model, effort, advisor and Claude Code version of a session from its
    transcript (`--branch B` takes every session of the directory and keeps the lines recorded on branch B, so a PR written
    over several sessions is stamped with each), and the PR template has a `Written by:` line for it. Agent-written notes under `docs/` (journal, EXP,
    TIMELINE) are not stamped: that is the owner's call, not made here.
  - *`claude -p`:* works. A probe (Haiku 5.5, low effort, a throwaway directory) cost $0.003. Without `< /dev/null` it waits 3 s
    and prints a "no stdin data" warning first, which breaks parsing JSON when stderr is merged: every unattended run
    (Track H included) must redirect stdin as well as use `--strict-mcp-config`.
  - *Hooks in `-p` mode:* SessionStart and Stop both fire. The Stop payload carries `stop_hook_active`, `model` and
    `effort` (an object, `{"level": ...}`; the transcripts' `effort` is a plain string); the SessionStart payload carries no model. `stop_engine_parity.py` was fed a real 2.1.347 Stop payload: it
    allows a clean stop, blocks once on an engine change with no fixture change, and lets a repeat through when
    `stop_hook_active` is true. The 31 tests under `.claude/hooks/tests` pass.
  - *Models:* no Claude model ID outside docs except the price table of A1. All ten project agents pin the alias
    `model: sonnet`, which floats to the current Sonnet (5.5 now), so a reviewer's model changes without a commit.
    Pinning a full ID would make a retirement fail loudly instead; not done.

### Track B. Harness: fill the gaps, install little (weeks 1 to 3)

The repo's harness is ahead of the documents' blueprint. The gaps are narrow.

- **B1. `REVIEW.md` for `/code-review` (S).** The list of things a reviewer must check here: parity, ratchets, i18n keys
  mirrored, seeds, high-risk paths. Cheapest item with a direct effect on every PR. *Measure:* findings per review that are real, from the PR notes.
- **B2. Fast lane after each edit (S).** A `PostToolUse` hook running `mypy` and the touched test file, non-blocking (the
  research's step 6; `bash_guard` already blocks, nothing runs checks). *Measure:* red CI runs per PR (`ci-status` counts).
  *Status (merged 2026-12-18, #1215):* `.claude/hooks/fast_lane.py`, registered under
  `PostToolUse` for `Edit|Write|MultiEdit`. For a touched `fast_api_voter/api/**.py` it runs `mypy` on that file (showing the errors
  reported in it and counting those in the files it imports) and the tests paired with it, `api/tests/test_<name>.py` or
  `test_<folder>_<name>.py` (`fast-gate.sh` knows only the first, so it misses `test_polity_config.py`); for a touched test file,
  that file with `-o addopts=""`. It prints only on a failure, as `additionalContext`, and never blocks. It stays silent, not
  green, when no interpreter at `mypy.ini`'s `python_version` with the backend dependencies is found (`FAST_LANE_PYTHON` names the
  only one tried), or the whole run exceeds `FAST_LANE_TIMEOUT` (90 s; the hook's own timeout is 120 s). A test file edited
  mid-refactor can fail for the half not yet written. `FAST_LANE=0` turns it off. **Not measured:**
  on the laptop of the plan's author (Python 3.13, `mypy.ini` asks for 3.14) it never runs, so the real mypy and pytest path was
  exercised by relaxing the version check, not as installed; *red CI runs per PR* needs weeks of use.
- **B3. A Semgrep rule against unseeded randomness (S).** `.semgrep/` exists: add `random.`/`np.random.` without a seed
  in `api/domain/polity/` and the engine. *Measure:* zero hits on `polity`, then it guards.
- **B4. A minimal third-party set, one at a time (M).** In this order, each judged on the A2 eval before the next:
  `security-guidance` (official; add a threat-model file: ballot secrecy, input validation), `pr-review-toolkit` (installed as a user-level plugin in
  the owner's sessions, not declared in this repo's `.claude/`: pin it in project settings if it stays), `systematic-debugging` and `verification-before-completion` copied as single skill folders
  at a pinned commit, Trail of Bits `property-based-testing` for Hypothesis. `hookify` only if B2 shows warn-level
  rules are missing. *Measure:* eval pass rate, tokens, and `/context` description budget after each install.
- **B5. Read and borrow, do not install:** the whole of `superpowers`, `wshobson/agents`, K-Dense, Trail of Bits
  `claude-code-config` and `supply-chain-risk-auditor`. Mine them for deny-lists and prompts.
- **Skip:** `ralph-loop` (conflicts with review-before-apply), `cc-safe-setup` (an `npx github:` hook surface),
  `document-skills`, the 300k-star "everything" repos, `Sequential Thinking` MCP.
- **B6. Code navigation A/B (S each, optional).** LSP plugin first, Serena second (GPL-3.0: check it suits an MIT repo
  before using it as more than a tool). Keep only what wins on the eval. The savings figures are vendor-run.
- **B7. A second reviewer on PRs (S).** CodeRabbit is free on public repos. Count true positives against noise for four
  weeks and keep it only if precision is acceptable. *Caveat:* a bot's comment is not `/reviewed`, and I will not treat it as one.

### Track C. Correctness oracles for the engine (weeks 3 to 8; high-risk)

The documents rank this the highest scientific value, and it fits the repo's own plan (Phase 3 of `WORK_ORDERS_2026-11.md`).

- **C1. Repeat the Lot 4.2 comparison, then decide what stays (M).** `pref_voting` cannot be a lockfile dependency while
  it needs `numba` and the project is on Python 3.14, so the comparison stays a script run in a scratch venv (as in Lot 4.2),
  not a CI test. First check whether a numba-free or 3.14-compatible release now exists (one command, no repo change). If
  it does, rerun on the methods added since Lot 4.2 and on the 28 parity-locked methods with the same 3,000-profile
  protocol; if not, say so here and stop. A disagreement ends as a fixed bug or a `THEORY.md` entry naming the definitional
  difference. **Apportionment is not in scope:** `STATUS.md` records that "the apportionment comparison is by design" and
  #945 added property tests, so an `apportionment` library with another quota convention would disagree exactly where the
  repo chose differently. Reopen only if the owner wants a convention review. `abcvoting` is for committee voting, which
  the app does not offer: skip. *Measure:* disagreements found and how each resolved.
- **C2. Mutation triage on `simulation_score_utils.py` (M, 2 to 3 days).** Survivors go to a classifier subagent, then to
  the owner's sign-off, then to a killing test for "killable" survivors only. The research's own caveat applies: the best
  model wrote correct property tests for only 21% of properties, so the human gate stays. Log each classification.
  *Measure:* mutation-score change, share of classifications the owner overturns, tests accepted.
- **C3. Axiom properties and a small-n exhaustive oracle (L).** From the cited axioms, and a 3 to 4 candidate
  satisfy/violate matrix per method. `test_voting_criteria_matrix.py` and the `axiom-checker` agent are the base; this
  fills partial rows. Fan out per method with a workflow only for the audit, then review sequentially.
- **C4. Bootstrap intervals for Monte Carlo tallies (M).** Report a confidence interval and the election count needed for a
  target precision wherever the scorecard shows a rate.

Every engine change here re-runs `gen_engine_parity.py` and the parity test (CLAUDE.md), and is held for `/reviewed`.

### Track D. The LLM stack for Polity (weeks 4 to 10; GPU, shared with Stage 3)

`plan-bench-llamacpp-vs-vllm.md` is a careful plan, but three of its premises are out of date after the scenario work.
It must be revised before it is run.

1. **The crowd is decided by rule in the scenario profile.** Its corpus is 25-citizen cohorts of vote, candidacy,
   nomination and coalition decisions. The model now plays only the leaders (nominees, presidents, forum speakers).
   *Revision:* build the frozen corpus from **leader decisions** and the Stage 3a family (ground-truth cases for agent
   turns), not from citizen cohorts. Throughput at "1,000 personas" is not the question until the crowd is back on the model.
2. **The baseline moved.** The bench's A0 is `Qwen3-8B-AWQ` on a pinned vLLM; the repo now pins v0.36.0 with grammars sent
   by the client (ADR-041). *Revision:* A0 is whatever `polity` pins on the day the corpus is frozen.
3. **It overlaps Stage 3c.** The rented 27B-vs-8B session and the standing probe (3d) are the same decision seen from
   two sides. *Revision:* one session, one report, one budget line.

Steps, in order:

- **D1. Revise the bench plan (S).** Apply the three revisions, decide its open points (§10 of the plan), and move it into `docs/plan/polity/` as a dated plan. No GPU.
- **D2. Replay-key audit (S, CPU).** Check that the key of `llm_replay.py` covers model revision, server and image,
  sampler and seed, prompt hash and grammar. The research asks for a "strict mode with a complete key"; the repo may
  already have it. *Measure:* a test that changes each field and expects a miss.
- **D3. Profile one run with `py-spy` (S, CPU).** Publish the split between model calls, aggregation and I/O. This is the
  evidence that decides whether Numba or Rust (Track G) is worth a line.
- **D4. The 1-hour gate for a new engine, then the bench phases 1 to 3 on the leader corpus (M, GPU).** Concurrency,
  enforced structured output, byte determinism, on A0 first. Local GPU only after asking; never while another session may use it.
- **D5. Qwen4-35B-A3B in shadow (M, GPU).** Only after D4 shows the harness works. Schema conformity, non-French
  characters in French answers, vote distribution. vLLM 16 GB cannot hold it; the llama.cpp arm is the only one.
- **D6. SGLang vs vLLM (M, GPU).** Lower priority than the research ranks it: Polity's blocking constraint is the compact-JSON
  behaviour, which ADR-041 already works around. Run it only if D4 leaves a throughput or determinism question open.
- **D7. Basalt, Strata: not before D4's gate.** Young engines whose README documents neither concurrency, structured
  output nor determinism. Out of scope unless a model the repo uses is confirmed served.
- **Decision rules** are the bench plan's §7, proposals the owner adjusts. A change of server or model also changes the
  calibrations (they do not transfer), so "replace" needs a clear win, not a tie.

### Track E. Observability and experiment records (weeks 6 to 10)

- **E1. LLM spans with `experiment_id`, `cache_hit` and fallback type (M).** `tracing.py` exists; wire the polity LLM
  client into it. *Measure:* one run's calls reconstructed from traces match the call log (the log stays the authority).
- **E2. A viewer (M, optional).** Phoenix or Langfuse self-hosted. The repo already has the atlas (`engine_atlas`) and
  the explorer; add a viewer only if E1 shows they do not answer a question you actually ask.
- **E3. Inspect AI for pre-registered LLM evals (M, optional).** Fits Stage 3a's case family. Adopt only if the bank
  needs more than the current scripts after 3a is built. Not before.
- **E4. Parquet export with a version manifest (S to M).** DuckDB is in `compaction.py` and `indexer.py` and already on
  2.0.1, so the research's migration item is done. What remains is an export of the cache and traces with a manifest of
  versions. *Measure:* the golden journal byte-identical.
  *Status (2026-12-28):* done. `scripts/export_polity_parquet.py` writes the call log (the replay cache) and the prompt
  sidecar as Parquet with `manifest.json`; usage in `polity-llm-reference.md` §8. It only reads runs, so the golden journal
  is unchanged. The journal is not exported (`compaction.py` already puts it in `events.duckdb`), and a run records no
  library versions, so the manifest has the exporter's only.

### Track F. Research and citations (weeks 3 to 6)

- **F1. A citation check in CI (M).** Every key cited in `THEORY.md` and the preprint resolves in
  `docs/research/bibliography.bib` and `docs/preprint/references.bib`. A pinned verifier script run by the check, a
  report read by the owner; no tool edits a `.bib` file. *Measure:* zero unresolved keys on `polity`.
  *Status (merged 2026-12-18, #1216):* `scripts/check_citations.py` (offline, stdlib, reads and
  never writes) and `.github/workflows/citation-check.yml` (not a required check; runs on the files it reads). THEORY.md cites by
  prose (`Arrow (1951)`), not by key, so "every key cited in THEORY.md" became: every reference listed in its section 11 has an
  entry in `bibliography.bib` (surname and year), plus every `\cite` key of the preprint resolves in `references.bib`, plus no duplicate
  key. First run on `polity`: **2 unresolved** (Geanakoplos 2005 and McKelvey 1976 were in section 11 and not in the `.bib`); the
  PR adds those two entries, transcribed from section 11, as its own commit: drop it if you would rather write them yourself.
  It also lists, for the owner to read and never failing the job, 25 prose mentions that section 11 does not list (some are not
  citations: `Brexit`, `GPU`), 25 `.bib` entries that section 11 does not list, and the 7 section 11 bullets with no year (organisations) that it
  does not check. It does not check that a DOI or a title is real.
- **F2. Zotero and DBLP via MCP (S, optional).** Only if the owner already uses Zotero.
- **F3. Persona calibration against public surveys (M, Stage 4 material).** Calibrate and publish the gaps. This is
  Polity science, so it needs the owner's go and a diversity measurement first.
- **Not now:** NotebookLM, Undermind, Consensus, Elicit (free-tier conveniences; no repo change).

### Track G. Performance (conditional)

- **G1. Numba or Rust only if D3 shows aggregation above about 10% of a run.** The research says Rust only if Numba
  leaves a 3x gain. The Polity profile today is dominated by model calls, so the likely outcome is "no". **Numba is a blocker here, not an option:** Lot 4.2 found it does not install on the project's Python 3.14; check its current release first, and read G1 as "Rust/PyO3 or nothing" until then.
- **G2. Pyodide against Rust WASM for the browser demo (M).** The static site runs the engine under Pyodide 314.0.8
  already. Revisit only if the bundle or start-up time becomes a user complaint.

### Track H. The weekly radar ("veille") (three weeks, separate repository)

The French plan is complete and its own text recommends **a separate `vote-app-radar` repository**, so it does not enter this
repo's `.mcp.json` or gates. It is the only track with no dependency on Vote-App's code.

- Phases 0 to 6 as written: frozen list of about 25 repos, a deterministic collector into DuckDB with no LLM, deduplication and
  a quarantined triage session with no tools, read-only MCP for exploration only, a self-hosted Miniflux, arXiv and
  Semantic Scholar, and a weekly orchestration that drafts into Notion from verified JSON only.
- **Non-negotiable:** every unattended `claude -p` run uses `--strict-mcp-config --mcp-config <dedicated file>`, because
  project MCP servers load without a prompt in `-p`; a session that reads third-party text has no Notion token and no write access.
- Needs three owner decisions (§5): where it lives, what schedules it, and whether it may write to Notion unattended.
- Reddit and X are out (no new Reddit API access since 2026-10-31; X bills per post read). A 10-minute manual read of
  r/LocalLLaMA per week, labelled "community, unverified".
- **Overlap to avoid:** this repo already has a Tech Radar in Notion and `docs/plan/polity/tech-radar.md` (a log a scheduled session appends to); the collector
  should feed them, not replace them.

### Track I. CI and supply chain (lowest priority: Phase 6 "process diet")

CI work is frozen to maintenance in `STATUS.md`, and the owner's current priority for process is `PLAN_GLOBAL_2026-11.md` Phase 6, the **process diet** (fewer observer workflows, a narrower hold list, less CI volume). Everything in this track adds surface, so it waits for Phase 6 and is sized against it: an SBOM or `ty` is added only where it replaces something. B2, B7 and E1 to E3 carry the same condition.

- **I1. Pin the vLLM image by digest, at the next bump (S).** Not done with the v0.36.0 pin, so it moves to the one after. v0.36.0 is pinned by tag in `docker-compose.llm.yml`, `-4b`, `-gemma4`, `-granite` and `-nvfp4` (`-h100` is on v0.31.0 and follows its own pod template), in `wire_grammars.json` and in `scripts/check_llm_stack_versions.py`; some carry "identical server build" comments, so a digest goes in all of them together, through `scripts/vllm_bump_protocol.sh`, not as a one-file edit. Not a Wave 0 item.
- **I2. `pip-audit` and hash-pinning for the vLLM wheel in the image build (S).** Only if the image build is repo-owned.
- **I3. SBOM (CycloneDX) and build attestations on releases (M).** `cyclonedx` appears only in the lock; nothing emits one. Add to the `release` skill.
- **I4. `ty` non-blocking next to mypy strict (S).** No `ty` in the lock; trial in a branch, report the delta, never gate on it. *Measure:* issues `ty` finds that mypy does not, over a month.
- **Already done or not needed:** `zizmor` and `permissions` (the `pull_request_target` policy is in GitHub settings; not re-verified). `actions.lock` is a research idea whose repo meaning was not checked: read first.

### Track J. Horizon (parked, with the reason)

Concordia, TinyTroupe, Mesa-LLM, OASIS (a rewrite of the Polity agent layer, which contradicts "finish what exists");
A2A (aimed at cross-vendor agents, not a solo repo); Lean or SAT axiom proofs (a longer-term differentiator; SAT oracle
only after C3); spec-driven development with OpenSpec on D'Hondt (a pilot for one feature, after A2 can measure it);
fine-tuning (Polity v8, no such version here); an OpenCode/Ollama fallback agent (only if the A1 baseline shows limit pressure).

---

### Ideas from the sources that this plan drops or folds in

Listed so that "a whole plan" does not hide a silent trim. Each is a one-line decision the owner can reverse.

| Idea (source) | Decision |
|---|---|
| AGENTS.md canonical + nested context files + four own skills (add-voting-method, classify-survivors, pre-register-experiment, theory-sync) | **Dropped for now.** `CLAUDE.md` plus five `voter-*`/`release` skills already carry the context; a restructure is judged by the A2 eval, then decided. Re-open if A2 shows rule violations that context would have prevented. |
| Test every Pydantic `pattern=` against xgrammar's regex syntax; lm-format-enforcer and removed-flags check for vLLM 0.35.0 | **Folded into D4** (output-contract phase) as a CPU check; 0.35.0 is already pinned and ADR-041 sends grammars from the client. |
| Batch-invariance replay (same batch twice, with and without it) | **Folded into D4** (determinism at concurrency 1 and 8). Needs the GPU. |
| `ccstatusline`, Repomix, `claude-code-setup` audit, the mutation-feedback slash command (mutagent) | **Dropped:** conveniences, not gaps; C2 is the mutation loop. Read `claude-code-setup` once, read-only, if B4 starts. |
| Codex or OpenCode as a second agent | **Parked** (Track J). |
| marimo, MLflow, promptfoo, DeepEval | **Parked** behind E3: the Stage 3a case family decides whether any eval framework is needed. |
| `dcg` / `git-guardrails` deny-pattern lists | **Folded into B5** (borrow patterns for `bash_guard.py`). |
| `mesa-skills` ODD write-up of the simulator | **Parked:** documentation of Polity; a candidate for Stage 5 only. |
| The radar's "watch" list (vLLM 0.35.1, Qwen4 in pip vLLM, SGLang determinism fixes, Haiku 4.5 deprecation) | **Left to Track H** once it runs; today the repo's own `tech-radar.md` log tracks them. |
| Budget guidance (Claude Pro vs Max) | **Dropped:** the owner's choice; the A1 baseline is what would show whether limits bind. |

## 5. Order of work

Weeks are from the owner's go; they are an order, not a measured duration. No track runs while a Polity stage needs the same GPU.

| Wave | Weeks | Items | Needs |
|---|---|---|---|
| 0 | 1 | A1, A3, B1, B3, D1, D2 | nothing (all small; D1 and D2 are CPU and docs) |
| 1 | 1 to 3 | A2 (the eval), B2, F1; then B4 one tool at a time | A2 must exist before B4 |
| 2 | 3 to 6 | C1 (script only), E4, and C2 **after** the three Phase 3 correctness items of `WORK_ORDERS_2026-11.md` (truncated-ballot convention, shared pairwise-defeat, one electorate) have merged | the owner's review on each engine PR; C2 touches `simulation_score_utils.py` and the parity fixture, so it must not run beside those items |
| 3 | 4 to 8 | D3, D4 | the GPU, asked for; after Stage 2's gate G2 |
| 4 | 6 to 10 | C3, C4, D5, E1; D6 and E2 if still wanted | D4 passed |
| 5 | 8 to 12 | I1 (with the next vLLM bump), I3, I4, G1 if D3 says so, B2, B7 verdict, E1 to E3 | Phase 6 process diet done; CI freeze lifted |
| any | 3 weeks | Track H, on its own schedule | the §6 decisions |

## 6. Vetting procedure for anything third-party

Taken from the research and the Snyk and Koi findings it cites (1,467 of 3,984 skills with a flaw; a clean history did
not protect postmark-mcp). For every skill, plugin, hook or MCP server:

1. Read `SKILL.md`, every script, any `hooks/` and `.mcp.json`. Look for network calls, `curl | sh`, `eval`, base64,
   broad `allowed-tools`, instructions to ignore the user.
2. Pin a tag or commit; never `@latest`; no auto-update outside the official marketplace.
3. Copy one skill folder rather than adding a marketplace. Try it in a throwaway worktree with no credentials.
4. Check `/context` for description-budget warnings; re-run `.claude/hooks/tests` after anything that ships hooks.
5. Install at project scope so it is versioned; record the pin and the licence in the PR.

## 7. Decisions needed from the owner

1. **Go on Wave 0 and 1?** They are small and CPU-only.
2. **Track H: where does it live** (separate repo, recommended), **what runs it** (local cron, GitHub Actions, or a Claude
   scheduled task: each needs secrets for an unattended run), and **may it write to Notion unattended?**
3. **Track D:** run the revised bench inside Stage 3, or after it? Is a server comparison acceptable under "no arm-vs-control"?
4. **Third-party installs (B4):** one at a time on the eval, or none until A2 exists? (Recommended: the latter.)
5. **La Fourmilière items** (lot ledger, `/repro-check`, theory-curator): wanted in this repo, or a different project?
6. **A reviewer bot (B7):** acceptable on the public repo?

## Not verified

- No research claim was re-checked against its source: prices, dates, versions, star counts and benchmark figures are the
  documents' own, many second-hand (the Reddit report says it could not open one Reddit thread).
- The "already here" column of §3 comes from a `git grep` of `origin/polity` and names; I did not run the hooks, the replay or
  the tracing. `ty`, `numba`, `sglang`, `phoenix`, `langfuse`, `ccusage`, `context7` have no hit outside docs and lockfiles.
- The Actions policy, Claude Code 2.1.346, the Sonnet 4.5 retirement date and the "cost per merged PR" idea come from my session or the research, not from a file in the repo.
- Licences of `ccusage`, `Context7`, `pref_voting`, `apportionment`, `llama-swap` and others were not checked.
- DuckDB's end-of-support date, the Claude Code release notes, and the vLLM 0.35.0 release notes are quoted from the radar documents.
- The six documents contain a number of Vote-App facts (`llm-stack-pins`, lots, `/repro-check`) that do not match this repository; I
  did not look in Notion or the sister project for them.
