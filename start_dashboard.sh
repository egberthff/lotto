#!/usr/bin/env sh
cd "$(dirname "$0")"
[ -x .venv/bin/python ] && .venv/bin/python -c "import omniscience" 2>/dev/null || ./setup.sh
exec .venv/bin/python -m omniscience ui
