#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
venv=${TCRDOCK_VENV_DIR:-"$root/.venv-tcrdock"}
python=${PYTHON:-python3.10}
"$python" -m venv "$venv"
"$venv/bin/python" -m pip install -r "$root/requirements-tcrdock-cpu.txt"
"$venv/bin/python" -m pip check
