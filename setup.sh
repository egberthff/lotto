#!/usr/bin/env sh
# OMNISCIENCE setup for Linux/macOS (Windows: double-click "Setup OMNISCIENCE.bat").
set -e
cd "$(dirname "$0")"
PY=""
for c in python3.12 python3.13 python3.11 python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.10+ not found. Install Python 3.12 and run again."; exit 1; }
if [ -x .venv/bin/python ] && .venv/bin/python -c "import omniscience" 2>/dev/null; then echo "Environment OK"; else rm -rf .venv; "$PY" -m venv .venv; fi
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements-lock.txt || .venv/bin/python -m pip install --quiet -r requirements.txt
.venv/bin/python -m pip install --quiet --no-deps -e .
.venv/bin/python -m omniscience status >/dev/null && echo "Setup complete. Start the dashboard with ./start_dashboard.sh"
