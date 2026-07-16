#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
[ -x .venv/bin/python ] || { echo "Run ./Install-Ghostfield.sh first." >&2; exit 1; }
MODE="${1:-demo}"
ARG="${2:-0}"
PORT="${GHOSTFIELD_PORT:-8765}"

case "$MODE" in
  demo)   exec .venv/bin/python -m ghostfield demo --home .ghostfield-demo --port "$PORT" ;;
  camera) exec .venv/bin/python -m ghostfield serve --home .ghostfield --camera "$ARG" --port "$PORT" ;;
  video)  exec .venv/bin/python -m ghostfield serve --home .ghostfield --video "$ARG" --port "$PORT" ;;
  *) echo "Usage: $0 [demo|camera INDEX|video PATH]" >&2; exit 2 ;;
esac
