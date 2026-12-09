#!/usr/bin/env bash
# Create the detector with the traceroot CLI. Needs a signed-in user (traceroot login).
set -euo pipefail
cd "$(dirname "$0")"
traceroot detectors create \
  --name "Offered a time it never verified" \
  --template blank \
  --prompt "$(cat detector-prompt.md)" \
  --sample-rate 100 \
  --enabled \
  --enable-rca
