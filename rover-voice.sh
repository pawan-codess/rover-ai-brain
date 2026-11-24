#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python=.venv/bin/python
if [[ ! -x "$python" ]]; then
    printf '%s\n' 'Run python3.11 install.py first to create .venv.' >&2
    exit 1
fi
exec "$python" -m tools.voice_launcher "$@"
