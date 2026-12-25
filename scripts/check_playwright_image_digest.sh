#!/usr/bin/env bash
# scripts/check_playwright_image_digest.sh [workflow] — does the registry still serve, for
# the pinned Playwright tag, the digest e2e.yml pins?
#
# Docker pulls by the digest, so a tag Microsoft re-pushes changes nothing until the pin
# moves. e2e.yml's sync job asks the registry only when a change moves the pin, so a re-push
# shows on a release sync and not before. playwright-image-watch.yml runs this daily.
#
# Exit 0: they match. Exit 1: they differ, or the answer could not be read.
set -euo pipefail

file=${1:-.github/workflows/e2e.yml}
image=$(grep -m1 -oP '^\s+image:\s*(?:&\S+\s+)?\Kmcr\.microsoft\.com/playwright:\S+' "$file" || true)
if ! [[ $image =~ ^mcr\.microsoft\.com/playwright:([^@]+)@(sha256:[0-9a-f]{64})$ ]]; then
  echo "::error::No Playwright image pinned by tag and digest in $file (found '$image')."
  exit 1
fi
tag=${BASH_REMATCH[1]}
digest=${BASH_REMATCH[2]}

served=$(curl -fsSI --retry 3 --retry-all-errors --max-time 30 \
  -H 'Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json' \
  "https://mcr.microsoft.com/v2/playwright/manifests/$tag" \
  | tr -d '\r' | awk -F': ' 'tolower($1) == "docker-content-digest" { print $2 }' || true)
if [ -z "$served" ]; then
  echo "::error::Could not read the digest of mcr.microsoft.com/playwright:$tag from the registry."
  exit 1
fi
if [ "$served" != "$digest" ]; then
  echo "::error::mcr.microsoft.com/playwright:$tag was re-pushed: it serves $served, $file pins $digest. Move the pin, then regenerate the visual baselines in that image (voter-app/scripts/test-visual-docker.sh --update-snapshots)."
  exit 1
fi
echo "OK: the registry serves the pinned digest for mcr.microsoft.com/playwright:$tag ($digest)"
