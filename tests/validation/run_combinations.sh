#!/usr/bin/env bash
# Runs validate.py and saves the full output to a timestamped report file.
# Usage: bash tests/validation/run_combinations.sh

set -e
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT="tests/validation/validation_report_${TIMESTAMP}.txt"
uv run python tests/validation/validate.py | tee "$OUTPUT"
echo "Report saved to $OUTPUT"
