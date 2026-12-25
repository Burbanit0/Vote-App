# Local reproduction of the GitHub "Frontend CI" job (.github/workflows/frontend-ci-cd-pipeline.yml).
#
# Fidelity choices that matter:
#  - ubuntu:24.04 == GitHub `ubuntu-latest` (same distro, case-SENSITIVE filesystem).
#  - Node from the official image at .nvmrc's version (== actions/setup-node).
#  - Source is COPYed in (native ext4), NOT bind-mounted from the Windows host —
#    a Windows bind-mount masked the `@/` coverage-resolve bug we were chasing.
#  - `npm ci` from the committed lockfile (== the CI install step).
#  - CI=true (the workflow sets it on the test step).
#
# Build = environment + install (cached). The CI checks run as CMD, so `docker run`
# exits non-zero exactly when the PR would fail.
FROM ubuntu:24.04@sha256:73b999393d07f2bf65a40373778a44dc9a6d54ad7718d29247d8ff9413c4d6a8

ENV DEBIAN_FRONTEND=noninteractive CI=true
# Node, copied from its official image (pinned by digest) instead of NodeSource's
# `curl | bash`. Same version as .nvmrc; Dependabot does not read this file.
COPY --from=node:24.22.1-bookworm-slim@sha256:be8204d4bd327363357f532187b752ff62759c31bedf98e9e18fc08c9cbd605c /usr/local/bin/node /usr/local/bin/node
COPY --from=node:24.22.1-bookworm-slim@sha256:be8204d4bd327363357f532187b752ff62759c31bedf98e9e18fc08c9cbd605c /usr/local/lib/node_modules /usr/local/lib/node_modules

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates git \
 && ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && node --version && npm --version \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app/voter-app

# Install layer — cached unless the lockfile changes.
COPY voter-app/package.json voter-app/package-lock.json ./
RUN npm ci

# Source layer — busts on any source change (so each run reflects current code).
COPY voter-app/ ./
# The npm audit gate's dated exceptions (read by scripts/check-npm-audit.mjs).
COPY .github/npm-audit-allowlist.json /app/.github/npm-audit-allowlist.json

# Mirror the workflow steps in order. All steps are GATING (matches GitHub CI).
CMD ["bash","-euo","pipefail","-c","\
echo '=== Lint (gating — 0 errors) ===';   npm run lint; \
echo '=== Architecture boundaries (dependency-cruiser) ===';   npm run depcruise; \
echo '=== npm audit gate (high blocks) ==='; npm run audit:gate; \
echo '=== CI script self-tests ===';         npm run test:scripts; \
echo '=== License compliance (gating) ==='; SELF=\"$(node -p \"require('./package.json').name\")@$(node -p \"require('./package.json').version\")\"; npx license-checker-rseidelsohn --production --onlyAllow \"MIT;ISC;Apache-2.0;BSD-2-Clause;BSD-3-Clause;BlueOak-1.0.0;MPL-2.0;CC0-1.0;MIT-0;Python-2.0;Unlicense;0BSD;(MIT OR CC0-1.0);MIT AND ISC\" --excludePackages \"$SELF\"; \
echo '=== Tests + coverage ===';           npm run test:coverage; \
echo '=== Build ===';                       npm run build; \
echo '=== Frontend CI: PASS ==='"]
