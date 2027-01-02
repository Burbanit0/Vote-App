# CLAUDE.md

Guidance for Claude Code working in this repo. README.md covers the product and
local setup; this file covers the things an agent needs that aren't obvious from
the code.

## Shared todo list (every session)

The owner's todo list is the shared Claude Doc **"Vote-App and Polity todo"**. Every session
working in this repo keeps it up to date: it is how parallel sessions coordinate. Find it by that
title (`list_artifacts` with `query`) and read and edit it with the Claude Docs tools, not a web
fetch. Its link is not written here, because this repo is public.

- **Before starting work**, read the doc. An item that names a branch or an open PR for what is
  left is taken.
- **When you start**, add your branch to the item's line, or add a line if the work has none.
- **When a PR opens, merges or closes**, or the owner decides something, update the line then.
  Take your branch off a line you drop or whose PR closed unmerged. Tick a code item once it is
  merged, a decision or a manual task once it is done.
- **Change only the lines your work touches.** Other sessions write to it too: if a write is
  refused because the text moved, read it again first.
- If you cannot reach the doc, say so in your reply and list what should change.
- **The agent team** (`claude --agent project-manager`, `.claude/agents/`): the manager reads and
  writes the doc, and its executors report to it instead of writing.

## Layout

- `voter-app/` — frontend: React 19 + TS + Vite + Tailwind v4 + shadcn (hand-written
  primitives in `src/components/ui/`). Run frontend commands from this directory.
- `fast_api_voter/` — backend: FastAPI (strangler-fig migration off Flask, now
  complete). The authoritative voting engine lives here.
- Polity — an agent-based simulator of a political society (a rule engine, with a language model
  for some decisions): `fast_api_voter/api/domain/polity/`, and the `/polity` pages in
  `voter-app/`. It runs its elections on the voting engine, so a rule change can change its
  results. Start from `docs/plan/polity/polity-state-2026-11.md`;
  `docs/STATUS.md` says what is next. **Model runs use the owner's GPU: ask before starting one,
  or before stopping or restarting a model server.**

## Gate commands

Frontend (run in `voter-app/`):

```bash
npx tsc --noEmit            # types (also the first half of `npm run build`)
npx vitest run             # unit tests
npm run lint               # eslint . --ext .js,.jsx,.ts,.tsx  (0 errors is gating)
npx prettier --config .prettierrc --write <files>
npm run build              # tsc --noEmit && vite build && size-limit (1 MB brotli budget)
npm run test:e2e           # Playwright, chromium + firefox + webkit + mobile + static (needs Python)
```

**The e2e suite is a required gate** (`.github/workflows/e2e.yml`), not just at release.
It runs on every PR that touches `voter-app/**`, `e2e.yml` itself, the `/admin/atlas` page's files
(`fast_api_voter/scripts/engine_atlas/` and `fast_api_voter/scripts/build_engine_atlas.py`), or the backend's
runtime code (`fast_api_voter/**` minus `scripts/`, `api/tests/` and `*.md`), in two shards; the required
"Playwright E2E" is the aggregator job that merges their reports. It needs the backend on `:4434` (`RATELIMIT_ENABLED=false uvicorn api.main:app --port 4434` in
`fast_api_voter/`; with the rate limit on, a full local run goes over 120 requests a minute and gets 429) — Assemblée mode and two Laboratoire fiches hit it; Playwright
starts the frontend itself. Start it with `POLITY_RUN_ROOTS` unset, so `/api/v2/polity`
serves exactly the committed fixture run (`fast_api_voter/polity_fixtures/`).
The `static` project's setup (`tests/e2e/static.setup.ts`) builds the static site and runs
the backend's routers under CPython: `PYTHON` (default `python3`) must have its packages.

Two rules keep it from rotting the way it did before (5 specs frozen against a
UI that had moved on for two months):

- **Routes are data.** `voter-app/src/routes.ts` holds the surfaces and the
  legacy redirects; `App.tsx` renders from it and `tests/e2e/routes.ts` reads it.
  Add a route there and the suite covers it; a surface with no test anchor fails
  the run.
- **Anchor on `data-testid`, never on CSS classes or translated strings.** The
  old suite matched `.card`/`.badge` and French labels; both moved. Tests run in
  `fr-FR` (the Playwright config pins the locale) but assert on testids.

Backend (run in `fast_api_voter/`):

```bash
python -m pytest <paths> -o addopts="" -q   # -o addopts="" disables the coverage
                                            # gate from pyproject for a quick run
mypy api/                                    # strict, must stay clean
```

`scripts/fast-gate.sh <base>` runs the relevant subset of all of the above on a branch's
changed files (the push guard runs it before every `git push`). A `SKIPPED` section is not a
pass: it means the tool could not run here (missing deps, or a `python3`/`python` older than
`mypy.ini`'s `python_version`), and CI is then the only check, so say so under **Not verified**.
`fast-gate.sh` does not run the quality ratchet (dead code, duplication, complexity, unused
dependencies, sonarjs, strict mypy over `fast_api_voter/scripts/`), which the required
`Code Quality` check enforces. From the repo root, `./scripts/check_quality_ratchet.sh --measure`
runs it, and `--lower` lowers the baseline when you removed debt. Both need Python 3.14 with
`fast_api_voter/requirements-dev.lock.txt` and `voter-app/node_modules`; merge `polity` first.

A PR touching `.github/workflows/` or `.claude/hooks/` must also pass the required
`Workflow lint` (actionlint + `zizmor --offline` + `python3 -m unittest discover -s
.claude/hooks/tests`).

A test that checks an invariant of `docs/spec/behaviors.md` carries
`@pytest.mark.behavior("<ID>")`; `api/tests/test_behavior_catalogue.py` keeps the catalogue
and the markers in step. Finished experiment scripts live in `fast_api_voter/scripts/archive/`
(see its README): not imported, type-checked or import-smoked.

`-o addopts=""` only skips coverage for the quick local run — full coverage is
still enforced by `ci-local/` and GitHub CI, so never use this flag to judge
whether a change is actually covered.

CI mirror: `ci-local/` is a Dockerised harness that mirrors GitHub CI — run it
before opening PRs when in doubt.

## The dual voting engine — keep it in sync

There are **two** implementations of the voting rules, and a test locks them
together. Do not let them drift.

- Client (live, fast, spatial): `voter-app/src/lib/playgroundVoting.ts`.
  `ruleWinnerFromRanks(ranks, m, rule, scores?)` is the dispatch entry. Voter
  utility = `-distance + valence` (valence optional, 0 by default).
- Backend (authoritative, tested): `fast_api_voter/api/engine/utils/
  simulation_ranked_utils.py` + `simulation_score_utils.py`.
- Parity harness: `fast_api_voter/scripts/gen_engine_parity.py` generates golden
  winners → `voter-app/src/lib/__fixtures__/engineParity.json`; asserted by
  `playgroundVoting.parity.test.ts`. 28 methods are locked identical: 21 ordinal,
  score/STAR/cumulative/maximin/nash over a shared score matrix, approval, and
  majority judgment. `KNOWN_DIVERGENT` (an exact mismatch list per rule, not a
  count) is empty and should stay that way. Approval is locked **at the tally
  only**: both sides get the same 0/1 ballot, because each engine derives
  approvals from utility its own way (client ≥ 0.5; backend above the voter's
  mean, or approve-top-2 in most backend callers), and those still disagree.
  `random_ballot` stays excluded (a lottery).

**If you change a rule on either side**: re-run `PYTHONHASHSEED=0 python
fast_api_voter/scripts/gen_engine_parity.py` (it refuses to run without the seed
pinned, so the fixture stays reproducible), then run the parity test. A change that breaks parity is a
bug until proven otherwise (the harness has caught real bugs on both sides).

`engineParity.json` is a **generated artifact** — never hand-edit it (not even to
silence a failing parity test); always regenerate it via `gen_engine_parity.py`.
This is enforced, not just written down: `.claude/settings.json`'s `PreToolUse`
hook blocks any Edit/Write/MultiEdit targeting the file, and a `PostToolUse`
hook reminds to regenerate parity whenever either side of the engine changes.

`truncatedBallots.json` (same folder) is a second generated fixture: the **backend's** answers
on short ballots and equal ranks. After a backend rule change, run `PYTHONHASHSEED=0 python
fast_api_voter/scripts/gen_truncated_ballots.py`. The client's side is computed in
`truncatedBallots.test.ts`, which also checks the tables of `docs/spec/truncated-ballots.md`, so
run it after a client change too. Never hand-edit the fixture either: no hook blocks that, and
`test_truncated_ballots_fixture.py`, which would catch it, does not run in CI for a PR that only
touches `voter-app/`.

**Which electorate the backend reads** (D5 of `docs/plan/vote-app/WORK_ORDERS_2026-11.md`: one
sampler, the client's, and no second fixture). `/profile-simulate` (on the spatial sources),
`/assembly`, `/issue-voting` and `/structural-fairness` read the request's `voters`: the
Playground's own points, after its turnout (`voter-app/src/services/shownVoters.ts`). They still
sample their own for a request without `voters`. `/assembly-scorecard` and a composed
electorate's paradox rate draw many electorates and always use the backend's sampler, as does
every other endpoint. The parliament stories' figures are checked by posting the browser's own
request, `fast_api_voter/api/tests/story_parliament_request.json`, written by
`shownVoters.test.ts`: after a change to `sampleVoters` or to those stories, run
`npx vitest run shownVoters -u`, then the backend's `test_story_parliament_figures.py`.

## Playground architecture

The playground is a single "instrument" with a 5-moment rail (Électorat → Méthode →
Stratégie → Campagne → Bilan) and a Dirigeant↔Assemblée toggle. All state and
derivations live in `PlaygroundController.tsx`, exposed through **contexts split by
concern** so a consumer re-renders only when a slice it actually reads changes:

- `useStoreCtx()` — config/playground bindings and pure reads of them (`mode`, `dims`,
  `electorate`…). Changes only on a settings edit.
- `useJourneyCtx()` — active moment, rule under examination, map lens. Discrete clicks.
- `useInstrumentCtx()` — live spatial data (voters, candidates, drag/shake). The
  **high-frequency** one: every candidate drag frame recomputes it.
- `useScorecardCtx()` — async diagnostics + the Monte-Carlo scorecard/values dial.
- `useMethodSelection()` — `enabledRules`/`setEnabledRules`/`lensItems` (the first
  slice split out, for MethodMoment's rapid-fire rule checkboxes).

`usePlaygroundCtx()` is a composed view over the first four — fine for a consumer that
genuinely reads (nearly) every slice (`InstrumentPanel`, `StrategyMoment`,
`BilanMoment`), but it re-renders on **any** slice changing. **For a new consumer, use the
narrowest hook(s) it needs**, and put a new field in the context matching how often it
changes — a low-frequency value placed in `instrumentCtx` drags its readers along on every
drag. `PlaygroundController.render.test.tsx` asserts the isolation directly. Analytical
panels (sincerity, equilibrium, robustness, real-election backtest, valence) are pure
libs in `src/lib/` with a thin component each.

## i18n

- Namespace `playground` (`src/i18n/locales/playground.fr.ts` is the source of truth
  and the type; `playground.en.ts` must mirror it key-for-key — tsc enforces this).
- **Tests run in English** (jsdom). Assert EN strings, not FR.

## Definition of done

A change is done when it does **what was asked**, not when it compiles and CI is green.
Before opening a PR:

- Run `/code-review high` once and handle its findings (see Workflow below).
- Run `/verify "<the original request, verbatim>"`. It runs `scripts/fast-gate.sh`, then
  the `spec-checker` agent, which sees only the request and the diff, never your summary.
  A `FAIL` (something asked is missing) means no PR yet.
- Fill the PR template's `## Request` (verbatim), `## Acceptance criteria` and
  `## Evidence` (commands actually run and their output) sections.
- The **Not verified** line is mandatory: say what you did not check and why. "nothing" only
  when true. An unverified claim stated as done is worse than a gap stated plainly.

## Workflow (mandated)

- **`polity` is the working branch** (since the 2026-09-27 convergence, #671/#674/#675,
  `develop` and `polity` were identical). One branch per step, **from `polity`**,
  named for what it does: `feat/*`, `fix/*`, `refactor/*`, `ci/*`, `chore/*`. Never
  commit features directly to `polity` or `develop`; never rewrite their pushed
  history.
- Open a PR per step against `polity`. Mergify merges it with a merge commit. `develop` only receives
  release syncs (`chore/sync-polity-into-develop-<date>`, a real merge commit), and
  `develop → main` is the release (see the `release` skill).
- Repo is public (MIT). Commit author email is the `noreply` form for new commits.
- **Run `/code-review high` on the branch *before opening* any PR**, once (the
  owner's call, 2026-10-07: one `high` pass everywhere, the voting engine included,
  in place of `max` on engine PRs only). Each finding is a claim, not an order:
  check it against the code (and a test, when it says something breaks) before
  changing anything, fix the real ones, and say in the PR which you left and why.
  It matters most on the voting engine (`simulation_ranked_utils.py`,
  `simulation_score_utils.py`, `playgroundVoting.ts`) and other high-blast-radius
  surfaces (auth-adjacent config, CI/CD workflows, the parity/axiom test harnesses).
  Release syncs (`chore/sync-polity-into-develop-*`, develop → main) are exempt:
  every PR they carry was reviewed on its own, and their check is the tree
  comparison against the source branch. Run it before opening, not "before merging":
  the Mergify queue (on `polity` and `develop`) merges a queued PR as soon as its required checks are
  green, often within minutes of opening the PR, so a review gated on merge time can be (and has
  been) raced and skipped entirely. It runs locally on the branch's diff and needs
  no PR or GitHub remote, so there's no reason to wait for one. Standard CI gates
  catch regressions in what's already tested, not a logic error in new code (a
  subtly-wrong rule, a workflow condition, a hook) that a human reviewer would
  have caught.
- A green PR that does not move is waiting for a queue request (the box in Mergify's comment).
  Ticking it is the owner's, like merging.
- PRs touching the high-risk paths listed in
  `.mergify.yml`, or that weaken the test suite (fewer tests in the changed test
  files, or an added skip/only/xfail: `scripts/check_test_integrity.py`, which
  `scripts/fast-gate.sh` also reports before a push), are held until the owner comments `/reviewed <sha>`
  (`human-review.yml` binds that approval to the commit and releases the required
  `High-risk review gate` status). A regenerated test oracle (parity fixture, golden,
  OpenAPI contract, baselines, snapshots) passes its own check by design, so
  `scripts/oracle_diff_report.py` spells out what it changed (winners by rule, moved values)
  in the gate's run summary and in fast-gate: say it in the PR too. **Never post
  `/reviewed`, add a `reviewed` label, set a `human-review` or `High-risk review gate` status, or merge a PR
  yourself** — that approval is the owner's alone.
