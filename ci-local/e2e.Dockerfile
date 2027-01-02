# Local reproduction of the GitHub "E2E Tests" job (.github/workflows/e2e.yml).
#
# That job became a gate on every PR (it used to run only at release, which is how
# the suite drifted for two months). ci-local mirrors the gating jobs, so it
# mirrors this one too.
#
# Fidelity choices:
#  - python:3.14 == actions/setup-python '3.14' (same base as backend.Dockerfile),
#    plus Node from the official image at .nvmrc's version. One image, because the
#    workflow runs backend + frontend + browsers on ONE runner.
#  - `npx playwright install --with-deps chromium firefox webkit` -- what CI ran until
#    2026-10-07 (Lot 7, PLAN_SOLIDITE_TECHNIQUE.md added webkit). CI's shards now run
#    in the pinned mcr.microsoft.com/playwright image instead (e2e.yml); the browser
#    builds still match, both following the lockfile's @playwright/test, but the OS
#    libraries and fonts around them are bookworm here and noble there.
#  - The backend here is a FIXTURE (Assemblée mode and two Laboratoire fiches call
#    /api/v2/*); Backend CI is the job that actually tests it.
#  - CI=true → Playwright retries once, forbids test.only, and starts its own vite
#    server (reuseExistingServer is off under CI).
#
# CI checks run as CMD, so `docker run` exits non-zero exactly when the PR would fail.
FROM python:3.14-slim-bookworm@sha256:3fe1a0b6c2d6b2ebb572906cdabeca75aeb558c0c17db5ffefbcf8094871c32b

# uv (Lot 1, PLAN_SOLIDITE_TECHNIQUE.md) — matches e2e.yml, which uses
# astral-sh/setup-uv instead of pip.
COPY --from=ghcr.io/astral-sh/uv:0.13.17@sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9 /uv /usr/local/bin/uv

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CI=true

# Node, copied from its official image (pinned by digest) instead of NodeSource's
# `curl | bash`. Same version as .nvmrc; Dependabot does not read this file.
COPY --from=node:24.24.0-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 /usr/local/bin/node /usr/local/bin/node
COPY --from=node:24.24.0-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 /usr/local/lib/node_modules /usr/local/lib/node_modules

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates git \
 && ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && node --version && npm --version && python --version \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Backend deps — cached unless the lock changes. The compiled lock, like e2e.yml.
COPY fast_api_voter/requirements.lock.txt fast_api_voter/
RUN uv pip install --system --require-hashes -r fast_api_voter/requirements.lock.txt

# Frontend deps — cached unless the lockfile changes.
WORKDIR /app/voter-app
COPY voter-app/package.json voter-app/package-lock.json ./
RUN npm ci

# Browsers — cached with the lockfile layer (they track @playwright/test).
RUN npx playwright install --with-deps chromium firefox webkit

# Source layers — bust on any source change.
WORKDIR /app
COPY fast_api_voter/ fast_api_voter/
COPY voter-app/ voter-app/

# config.py accepts APP_ENV or FLASK_ENV.
ENV FLASK_ENV=testing

# Same sequence as the workflow: boot the backend, wait for /api/v2/health, run
# the suite (Playwright brings up the frontend itself). No rate limit here: one
# address and more workers than CI's 2 go over 120 requests a minute (429).
CMD ["bash","-euo","pipefail","-c","\
echo '=== Start FastAPI backend (:4434) ==='; \
(cd /app/fast_api_voter && RATELIMIT_ENABLED=false uvicorn api.main:app --host 0.0.0.0 --port 4434 &) ; \
for _ in $(seq 30); do curl -sf http://localhost:4434/api/v2/health >/dev/null && ready=1 && break; sleep 1; done; \
[ -n \"${ready:-}\" ] || { echo 'Backend did not start in time' >&2; exit 1; }; \
echo 'Backend is ready'; \
echo '=== Playwright E2E (chromium + firefox + webkit) ==='; \
cd /app/voter-app && npm run test:e2e; \
echo '=== Flaky check (a retry-only pass is a broken test) ==='; \
node scripts/check-flaky.mjs; \
echo '=== E2E: PASS ==='"]
