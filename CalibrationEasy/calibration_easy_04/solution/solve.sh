#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${APP_DIR:-/app}"
if [ ! -d "$OUT_DIR" ]; then OUT_DIR="$(pwd)"; fi
cp "$SCRIPT_DIR/reference.xlsx" "$OUT_DIR/output.xlsx"
