#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"

printf '\n  GHOSTFIELD · local spatial memory\n  Installing into %s\n\n' "$ROOT"
"$PYTHON" -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11+ is required'; print(sys.version)"
[ -d .venv ] || "$PYTHON" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m ghostfield init
printf '\nInstallation complete. Run: ./Launch-Ghostfield.sh demo\n'
