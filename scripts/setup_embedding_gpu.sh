#!/usr/bin/env bash
# Separate environment: Pepsickle's torch pin must not be upgraded in the worker.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python_bin=${PYTHON_BIN:-python3}
venv_dir=${GPU_VENV_DIR:-.venv-embedding-gpu}
"$python_bin" -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install 'torch==2.7.1' --index-url https://download.pytorch.org/whl/cu128
"$venv_dir/bin/python" -m pip install -r requirements-embedding-gpu.txt
"$venv_dir/bin/python" -m pip check
