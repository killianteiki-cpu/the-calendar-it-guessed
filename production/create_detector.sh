#!/usr/bin/env bash
# Create the detector with the traceroot CLI. Run it from the repository root, BEFORE sending traffic:
# a detector only checks traces that arrive after it exists.
#
# With a project API key in .env the CLI needs the project id too. `npx -y traceroot-cli@latest status` prints it.
#   TRACEROOT_PROJECT_ID=<id> production/create_detector.sh
set -euo pipefail
here="$(dirname "$0")"
${TRACEROOT_CLI:-npx -y traceroot-cli@latest} detectors create \
  --name "Offered a time it never verified" \
  --template blank \
  --prompt "$(cat "$here/detector-prompt.md")" \
  --sample-rate 100 \
  --enabled \
  --enable-rca \
  ${TRACEROOT_PROJECT_ID:+--project-id "$TRACEROOT_PROJECT_ID"}
