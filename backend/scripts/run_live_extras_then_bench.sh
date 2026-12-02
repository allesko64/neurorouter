#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/Scripts/activate
export PYTHONUNBUFFERED=1

LOG="bench/recorded/logs/live_extras_$(date +%Y%m%d_%H%M%S).log"
mkdir -p bench/recorded/logs

echo "logging to $LOG"
python -m bench.record_extras --mode live --split all --concurrency 1 --derive-verifiers 2>&1 | tee -a "$LOG"
echo "LIVE_EXTRAS_DONE" | tee -a "$LOG"
python -m bench.phase11 --n 200 --threshold 0.55 2>&1 | tee -a "$LOG"
echo "PHASE11_DONE" | tee -a "$LOG"
