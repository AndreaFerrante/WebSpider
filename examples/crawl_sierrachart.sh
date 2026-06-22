#!/usr/bin/env bash
#
# Crawl sierrachart.com politely, 3 levels deep, into sierra.jsonl.
# Assumes the package is installed (e.g. `uv sync`, then `uv run bash examples/...`
# or activate the venv first).
#
set -euo pipefail

spider https://www.sierrachart.com/ \
    --out sierra.jsonl \
    --concurrency 8 \
    --max-depth 3 \
    --delay 0.5 \
    --verbose
