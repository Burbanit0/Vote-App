# Review rules for Vote-App

Read by `/code-review` (from the default branch, so a change here takes effect after the next release sync). The
project's own rules are in `CLAUDE.md`; this file lists what a reviewer should check on a diff here and the things
the gates will not catch. A finding should name the line, the rule it breaks and a concrete failing input, test or
command. CI already runs formatters, linters, mypy, the tests and the coverage gates: do not restate what they would
report unless the diff weakens the gate itself.

## 1. The two voting engines must agree

- A change to a rule in `voter-app/src/lib/playgroundVoting.ts`, `fast_api_voter/api/engine/utils/simulation_ranked_utils.py`
  or `simulation_score_utils.py` needs the parity fixture regenerated (`PYTHONHASHSEED=0 python fast_api_voter/scripts/gen_engine_parity.py`)
  and `playgroundVoting.parity.test.ts` passing. Flag a one-sided change with no fixture change.
- `voter-app/src/lib/__fixtures__/engineParity.json` is generated: any hand edit is a finding, even to quiet a failing test.
- `KNOWN_DIVERGENT` must stay empty. A new entry, or a method dropped from the parity list, is a finding.
- A new voting method needs its row in `test_voting_criteria_matrix.py`. Ask for the satisfy/violate classification to
  be backed by a test, not a guess.

## 2. Reproducibility of the simulations

- Every draw comes from a stream seeded from the run's seed (`np.random.default_rng(seed)`, `SeedSequence([seed, k])`,
  `random.Random(<seeded string>)`). Flag `random.<fn>()`, legacy `np.random.<fn>()`, or a seedless generator in
  `api/domain/polity/` or `api/engine/`, and a generator created inside a function that should have been passed one.
- Iteration order that feeds an RNG (sets, dicts built from hashes) must be deterministic: parity and golden journals depend on `PYTHONHASHSEED=0`.
- A new Polity mechanism or ADR needs a diversity measurement behind it, and no arm-vs-control design (see `docs/plan/polity/polity-state-2026-11.md`).

## 3. Tests and gates must not get weaker

- Fewer tests in a changed test file, or an added `skip`, `only`, `xfail` or a loosened tolerance, is a finding unless the PR explains it.
- A regenerated oracle (parity fixture, golden journal or manifest, OpenAPI contract, snapshot, baseline) is reviewed as a behaviour
  change: ask what moved and why (`scripts/oracle_diff_report.py` prints it).
- A quality or mutation ratchet baseline moved with `--update` is legitimate only when the debt shrank in the same PR. Moving it
  up to make a check pass is a finding.
- Changed lines and branches need 100% coverage (diff-cover). `-o addopts=""` is for local quick runs only, never evidence of coverage.
- New backend code is typed (mypy strict) and goes route → worker → engine; a worker that imports `api.routes` breaks the layering contract.
- Frontend tests anchor on `data-testid`, never on CSS classes or translated strings. A new route goes in `voter-app/src/routes.ts`, which the e2e suite reads.

## 4. Product conventions

- i18n: `playground.fr.ts` is the source of truth; `playground.en.ts` mirrors it key for key. Tests run in English.
- A new frontend consumer of the playground state uses the narrowest context hook. Putting a high-frequency value in a low-frequency context, or a slow value in `instrumentCtx`, re-renders the whole playground.
- The bundle stays inside the 1 MB brotli budget (`size-limit`).

## 5. Workflows, dependencies and process

- GitHub Actions are pinned by commit SHA, with the narrowest `permissions`. A new `pull_request_target` trigger, PR code checked out under it
  (`human-review.yml` is the one deliberate use), a secret exposed to a fork, or an unpinned third-party action is a finding. A change under `.github/workflows/` or `.claude/hooks/` must pass `Workflow lint`.
- A new dependency, skill, plugin, hook or MCP server is executable code: it needs a pinned version or commit, its licence, and a note
  on what it reads and where it sends data.
- Paths held for the owner's review (`.mergify.yml`) are never approved, labelled or merged by an agent. A PR that edits a hook,
  a CI workflow or the review gate itself deserves a closer read than its size suggests.
- A PR description states what was not verified. "Nothing" is acceptable only when true: flag a claim of coverage or of a passing gate that the diff or the PR evidence does not support.

## Not worth a finding

Style the formatters own, French comments or strings in code, a failure that also occurs on the base branch (`test_polity_explorer_hardening` file-vanishes is one), and speculative performance remarks with no measurement.
