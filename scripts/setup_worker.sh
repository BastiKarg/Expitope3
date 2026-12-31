#!/usr/bin/env bash
# Run in Linux/WSL from any directory. Models/data are provisioned separately.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python_bin=${PYTHON_BIN:-python3}
venv_dir=${VENV_DIR:-.venv}
"$python_bin" -c 'import sys; assert sys.version_info[:2] in ((3,9), (3,10)), "Use Python 3.9 or 3.10"'
"$python_bin" -m venv "$venv_dir"
if [[ ${EXPITOPE_CPU_ONLY:-0} == 1 ]]; then
    "$venv_dir/bin/python" -m pip install 'torch==1.13.1+cpu' --index-url https://download.pytorch.org/whl/cpu
fi
"$venv_dir/bin/python" -m pip install -r requirements.txt
# main.py calls Class1PresentationPredictor.load(), which needs weights that pip
# does not supply. They are fetched into MHCFLURRY_DATA_DIR when that is set,
# otherwise under the invoking account's home directory: export it beforehand to
# share one copy between the worker and the Shiny service account. "path" exits
# non-zero only when the download is missing, which keeps a rerun cheap.
if ! "$venv_dir/bin/mhcflurry-downloads" path models_class1_presentation >/dev/null 2>&1; then
    "$venv_dir/bin/mhcflurry-downloads" fetch models_class1_presentation
fi
printf '\nDependencies installed. Supply the assets listed in README.md before starting the worker.\n'
