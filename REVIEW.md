# Review rules for Vote-App

Read by `/code-review` from the remote's default branch (`develop`), so a change here applies to reviews after the next
`polity` to `develop` sync, not before. The project's own rules are in `CLAUDE.md`. This file lists what a reviewer should
hold a diff to that the gates do not catch, and the ways a diff can weaken a gate. CI already fails on type, lint, format,
test, coverage, bundle-size and translation-key errors: report one only when the diff changes the check that would
have caught it. A finding names the line, the rule it breaks and a concrete failing input, test or command.

## 1. The two voting engines must agree

- A change to a rule in `voter-app/src/lib/playgroundVoting.ts`, `fast_api_voter/api/engine/utils/simulation_ranked_utils.py`
  or `simulation_score_utils.py` needs evidence that parity still holds: the fixture regenerated with
  `PYTHONHASHSEED=0 python fast_api_voter/scripts/gen_engine_parity.py` and `playgroundVoting.parity.test.ts` passing. A
  behaviour-preserving edit can leave the fixture byte-identical, so an unchanged fixture is fine if the PR shows it was
  regenerated. A change that alters winners on one side and not the other is the finding.
- `voter-app/src/lib/__fixtures__/engineParity.json` is generated: any hand edit is a finding, even to quiet a failing test.
- `KNOWN_DIVERGENT` must stay empty. A new entry, or a method dropped from the parity list, is a finding.
- A new voting method needs its row in `test_voting_criteria_matrix.py`; a satisfy/violate classification must be backed
  by a test, not a guess.

## 2. Reproducibility of the simulations

- Every draw comes from a stream seeded from the run's seed (`np.random.default_rng(seed)`, `SeedSequence([seed, k])`,
  `random.Random(<seeded string>)`). Flag, in `api/domain/polity/` or `api/engine/`: `random.<fn>()` calls, a generator built
  with no seed, with `None` or from an entropy source, and a draw from a generator that is neither passed in nor seeded
  from the run. A generator whose state is overwritten straight after (`checkpoint.restore_rng`) is not one.
- Iteration order that feeds an RNG (sets, dicts keyed by hashes) must be deterministic. The parity fixture is generated with `PYTHONHASHSEED=0` (the generator refuses to run without it); the Polity golden journals were checked identical across hash seeds, so a change that makes them depend on it is a regression.
- A new Polity mechanism needs a diversity measurement behind it, and runs are compared to each other, never to a control
  arm (the rule of the current Polity state page under `docs/plan/polity/`).

## 3. Tests and gates must not get weaker

- Fewer tests in a changed test file, an added `skip`, `only` or `xfail`, or a loosened tolerance is a finding unless the PR explains it.
- A regenerated oracle (parity fixture, golden journal or manifest, OpenAPI contract, snapshot, baseline) is a behaviour
  change: ask what moved and why (`scripts/oracle_diff_report.py` prints it).
- A ratchet baseline moved the wrong way is a finding: the quality-ratchet counts (`scripts/check_quality_ratchet.sh`) must only
  go down, the mutation score (`scripts/check_mutation_score.sh`) only up. `--update` is legitimate when the debt shrank or the
  score rose in the same PR, never to make a check pass.
- `-o addopts=""` skips the coverage gate: it is for a quick local run, never evidence that a change is covered.
- `api.domain` importing `api.routes`, or `api.engine` importing `api.domain` or `api.routes`, breaks the import-linter layering contract (routes, then domain, then engine).
- Frontend tests anchor on `data-testid`, never on CSS classes or translated strings. A new route goes in `voter-app/src/routes.ts`, which the e2e suite reads.
- `playground.fr.ts` is the source of truth and `playground.en.ts` mirrors it key for key (`tsc` enforces it). Flag a cast or `any` that
  gets round that typing, and a key whose English text is left in French.
- A new frontend consumer of the playground state uses the narrowest context hook; a slow-changing value in `instrumentCtx` re-renders the instrument on every drag.

## 4. Workflows, dependencies and process

- GitHub Actions are pinned by commit SHA, with the narrowest `permissions`. A new `pull_request_target`, `workflow_run` or
  `issue_comment` trigger, a privileged job that checks out or consumes artifacts of PR code, a secret exposed to a fork, or
  an unpinned third-party action is a finding. Existing privileged entry points (`human-review.yml`, `mutation-diff-comment.yml`,
  `branch-red-alert.yml`, `ci-dashboard.yml`) get a closer read when edited. A change under `.github/workflows/` or `.claude/hooks/` must pass `Workflow lint`.
- A new dependency, skill, plugin, hook or MCP server is executable code: it needs a pinned version or commit, its licence, and a
  note on what it reads and where it sends data.
- High-risk paths are held for the owner's review (the list is `.mergify.yml`'s, kept in step by `scripts/check_mergify_protected_paths.py`):
  the voting engine on both sides, workflows, `.claude/` hooks and settings, gate scripts and the configs that set thresholds, scanner
  allowlists, regenerated oracles, and the baselines and snoozes that grandfather findings. They are never approved, labelled or merged
  by an agent. A PR that edits a hook, a CI workflow or the review gate itself deserves a closer read than its size suggests.
- A PR description states what was not verified. "Nothing" is acceptable only when true: flag a claim of coverage or of a
  passing gate that the diff or the PR's evidence does not support.

## Not worth a finding

Style the formatters own, French comments or strings in code, a failure that also occurs on the base branch (the red-on-base
check shows it), and speculative performance remarks with no measurement.
