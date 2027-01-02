# ci-local — GitHub CI mirror (run before every PR)

A faithful local reproduction of the GitHub Actions pipeline, so failures surface
here instead of on the PR. It mirrors the gating jobs:

| Local target | Mirrors workflow | Environment |
|---|---|---|
| `frontend` | `.github/workflows/frontend-ci-cd-pipeline.yml` | **Ubuntu 24.04** (= `ubuntu-latest`), **Node 24** |
| `backend`  | `.github/workflows/backend-ci-cd-pipeline.yml`  | **Python 3.14** |
| `e2e`      | `.github/workflows/e2e.yml`                     | **Python 3.14** + **Node 24** + Playwright (chromium + firefox + webkit + mobile) |
| `audit`    | `.github/workflows/audit.yml`                   | **Python 3.14** + Semgrep / Gitleaks / Trivy |

Targets: `all` (default) = frontend + backend + e2e + audit (**run before each push**) ·
`code` = frontend + backend only (quick iteration, skips the ~6 min e2e) · plus the
individual names.

`e2e` runs both sides in one container, like the workflow does on one runner: it
boots uvicorn on `:4434` as a fixture (Assemblée mode and two Laboratoire fiches
call it), then Playwright starts the vite server itself. It has been gating on
every PR since #170 — before that it ran only at release, which is how the suite
managed to rot against a UI that had moved on for two months.

## Why Docker and not just `npm`/`pytest` on Windows

The frontend coverage bug that kept reaching CI was **Linux-only**: it depended on a
case-sensitive filesystem and the Linux module-fetch path. Running tests natively on
Windows — or even bind-mounting the Windows checkout into a Linux container — hid it.
This harness **copies the source into a native Linux filesystem** and runs `npm ci`
from the committed lockfile, exactly like the runner. That is the whole point.

## Usage

From anywhere in the repo (Docker must be running; on Windows use git-bash or WSL):

```bash
ci-local/run-ci.sh                     # both jobs
ci-local/run-ci.sh frontend
ci-local/run-ci.sh --no-cache
```

Exit code is non-zero if any job fails, and a `PASS/FAIL` summary is printed. The CI
checks run as the container's `CMD`, so `docker run` failing == the PR failing.

## What each job runs (in order)

**Frontend** — `npm run lint` (gating — 0 errors) → `npm run audit:gate`
(gating on high/critical, minus dated allowlist entries) → `npm run test:scripts`
(the gate's own tests) → `npm run test:coverage` → `npm run build`. All four
steps are blocking, matching the workflow (lint lost its `continue-on-error` once
it reached 0 errors).

**Backend** — installs from `requirements-dev.lock.txt` (the compiled lockfile,
not `requirements.txt`/`requirements-dev.txt` resolved live — PLAN_CI_STRUCTURAL_
GAPS.md item 2.C), preceded by a non-blocking `check_python_lockfile_freshness.sh`
run that warns if the lockfile has drifted from those source files → `ruff check
fast_api_voter` (gating; replaces flake8 as of Lot 1,
scoped to pyflakes `F` only — rule selection lives in `fast_api_voter/
pyproject.toml`'s `[tool.ruff]`) → `lint-imports` (gating; enforces the
`routes → domain → engine` layering the `voter-api` skill documents — Lot 2,
`[tool.importlinter]` in the same `pyproject.toml`) →
`bandit -r fast_api_voter/api -ll --skip B104,B311`
(gating on medium+ severity — the `-ll` flag itself excludes low-severity findings,
of which there are currently ~2,892, from failing the build; no `--exit-zero`) →
`pip-audit --requirement fast_api_voter/requirements.lock.txt --no-deps --disable-pip`
(gating, as in the GitHub workflow) → `mypy api/` (gating) →
`pytest api/tests --cov=api --cov-fail-under=85` (gating; the GitHub workflow and
pre-commit hook both gate at 90% — see Fidelity caveats).

**Audit** (strict) — `Semgrep` SAST → `Trivy` deps/containers/misconfig → `Gitleaks`
secrets. **All three GATE**: any Semgrep finding, Trivy HIGH/CRITICAL, or secret fails
the run. The repo was triaged to strict-clean first; triaged false positives live in
`.gitleaksignore` + `.trivyignore.yaml` (path-scoped), so only NEW problems break it.
First build is slower (it installs the three scanners); cached afterwards.

## Pinned bases

The `FROM` and `COPY --from=` lines carry an image digest, and the gitleaks and trivy tarballs a
SHA-256 (`audit.Dockerfile`), so a re-pushed tag or release cannot change what the mirror runs.
Dependabot's docker ecosystem only reads files named `Dockerfile`, so **these pins are bumped by
hand**: resolve the new digest with `docker buildx imagetools inspect <image>:<tag>`, and a tarball's
hash from the release's `checksums.txt`. Node comes from the `node:<.nvmrc>-bookworm-slim` image,
so a change to `.nvmrc` is a change to these `COPY` lines too. Python installs use
`--require-hashes` against the backend lockfiles and, for the CI tools, `.github/requirements/`.

## Performance

First build downloads the base images and runs `npm ci` / `pip install` (a few
minutes). Both are cached in their own layer, so later runs only re-copy source and
re-run the checks. Use `-NoCache` to force a clean install (e.g. after a lockfile
change you want to validate from scratch).

## Tracked-content guard

GitHub checks out only git-**tracked** files; the images COPY the working tree. A
source file on disk that git doesn't track (untracked or gitignored) is absent on
CI → "passes locally, fails on PR". Both runners run a preflight that **fails loudly**
if any `.ts/.tsx/.js/.jsx/.py` under `voter-app/src` or `fast_api_voter/api` is
untracked/ignored. (This caught nothing in the end only because it was *added after*
the `src/lib/utils.ts` gitignore bug it was designed to prevent — commit before you
validate, or it can't help.)

## Beyond the 4 mirrored jobs — `act`

The 4 targets above are hand-written Dockerfiles; they don't cover every
workflow (`openapi-contract.yml`, `mutation-testing.yml`, `branch-policy.yml`,
`dependency-review.yml`, `release.yml`, `scorecard.yml`). For those,
[`act`](https://github.com/nektos/act) runs the *actual* workflow YAML locally
via Docker — no separate Dockerfile to keep in sync.

Install (no sudo needed — puts the binary in `~/.local/bin`):

```bash
curl --proto '=https' --tlsv1.2 -sSf https://raw.githubusercontent.com/nektos/act/master/install.sh | bash -s -- -b ~/.local/bin
```

The repo's `.actrc` already points `act` at a full-featured runner image
(`catthehacker/ubuntu:act-latest` — act's own default is a minimal image
missing tools most workflows need). Usage:

```bash
act --list                                    # every job act can see, and which trigger reaches it
act push -W .github/workflows/mutation-testing.yml -j mutmut
act pull_request -W .github/workflows/openapi-contract.yml -j drift-check -e ci-local/act-pr-event.json
```

`-e ci-local/act-pr-event.json` supplies a minimal `pull_request` event
payload — act's own default event has no `pull_request.number`, which every
`changes` job (`dorny/paths-filter`) needs to run at all, and which the new
`diff-cover` steps (Lot 1) read via `github.base_ref`. Swap in a real, existing
PR number before running a job whose `paths-filter` step needs an accurate
file list: `paths-filter` queries the GitHub API for that PR's changed files
rather than diffing locally, so a fake number just returns zero files.

**Known limitations** (why this isn't a 5th Dockerfile target):

- Actions that call the GitHub API (`paths-filter`'s file list, anything
  needing `secrets.GITHUB_TOKEN` for real) need a real, reachable PR/repo — a
  local-only simulation can't fully replace pushing to an actual PR.
- Repo secrets aren't available locally unless passed explicitly (`act -s NAME=...`
  or a gitignored `.secrets` file). The Codecov upload uses OIDC, not a secret,
  and does not run under `act`.
- CodeQL and OpenSSF Scorecard are GitHub-native and don't run under `act` at
  all.

Still useful for exactly the kind of failure that reaches CI but not this
mirror: a workflow-YAML-level bug (wrong step order, a bad `if:` condition, a
`run:` block that doesn't survive quoting) that no Dockerfile reproduces
because it isn't *testing the app* — it's testing the workflow itself.

## Fidelity caveats

- Backend base is Debian-slim (for the exact 3.14.x interpreter); the runner is
  Ubuntu. Irrelevant for pure-Python + manylinux wheels.
- E2E downloads ~400 MB of browsers on the first build (cached with the lockfile
  layer afterwards) and takes ~6 min to run — hence `code` for quick iteration.
  Its Python 3.14 backend is a fixture, not the job under test.
- Networked steps (`npm audit`, `pip-audit`) need internet, same as CI.
- Backend coverage gate: this mirror runs `--cov-fail-under=85`; the actual
  GitHub workflow (and the repo's own pre-commit hook) gate at 90%. Measured
  coverage is currently ~91%, comfortably above both, but a change that drops
  coverage into the 85–90% band would pass here and fail on the PR.
- Backend mypy: this mirror runs `mypy api/` only; the GitHub workflow also
  type-checks `scripts/llm_test_harness` and runs that harness's own tests
  (75% coverage floor). Neither runs here.
- `audit.yml` now has more jobs than this `audit` target reproduces: this
  mirror covers Semgrep, Gitleaks and the filesystem Trivy scan only. It does
  **not** run the `image-scan` job (Trivy image scan + SBOM on the production
  Dockerfiles — schedule/`push`-to-`develop` only, non-gating for now), the
  `code-quality` job (vulture/deptry/knip/jscpd/radon/sonarjs behind a
  ratchet — see `.github/quality-baseline.json`), or CodeQL (GitHub-native,
  not runnable locally).

**Drift found and fixed (PLAN_REMEDIATION_CI_CD.md §2.6)**: three gating
steps had been added to the real workflows without ever being mirrored
here — license compliance (`backend.Dockerfile`/`frontend.Dockerfile`),
the webkit browser (`e2e.Dockerfile`), and the project's own custom
Semgrep rules (`audit-ci.sh`'s `--config=.semgrep/vote-app-rules.yml`).
All three now match. Since 2026-10-07 CI's e2e shards run in the pinned
`mcr.microsoft.com/playwright` image, while `e2e.Dockerfile` still installs the
same browser builds on bookworm: browsers match, OS libraries and fonts do not.
`e2e.Dockerfile` also starts its backend with `RATELIMIT_ENABLED=false`, which CI
does not: a change that makes a CI shard send over 120 requests a minute passes here.
If a future PR adds a new gating step to any of the
four mirrored workflows, mirror it here in the same PR — this caveat list
is the whole point of this file, and it's only honest if it stays current.
