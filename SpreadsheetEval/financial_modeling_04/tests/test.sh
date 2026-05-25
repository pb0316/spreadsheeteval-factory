#!/usr/bin/env bash
set -euo pipefail
TASK_DIR="${TASK_DIR:-/app}"
if [ ! -d "$TASK_DIR" ]; then TASK_DIR="$(pwd)"; fi
CANDIDATE="${1:-$TASK_DIR/output.xlsx}"
LOG_DIR="${VERIFIER_LOG_DIR:-/logs/verifier}"
if ! mkdir -p "$LOG_DIR" 2>/dev/null; then LOG_DIR="$TASK_DIR/logs/verifier"; mkdir -p "$LOG_DIR"; fi
if python3 "$(dirname "$0")/verifier.py" --task-dir "$TASK_DIR" --candidate "$CANDIDATE"; then
  echo 1 > "$LOG_DIR/reward.txt"
else
  echo 0 > "$LOG_DIR/reward.txt"
fi
cat "$LOG_DIR/reward.txt"
