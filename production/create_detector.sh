#!/usr/bin/env bash
# Create the detector with the traceroot CLI. Run it from the repository root, BEFORE sending traffic:
# a detector only checks traces that arrive after it exists.
#
# Creating a detector needs a signed-in user, and a project key alone can only read. See the README, "Run it".
set -euo pipefail
here="$(dirname "$0")"
${TRACEROOT_CLI:-npx -y traceroot-cli@latest} detectors create \
  --name "Offered a time it never verified" \
  --template blank \
  --prompt "$(cat "$here/detector-prompt.md")" \
  --sample-rate 100 \
  --enabled \
  --enable-rca
