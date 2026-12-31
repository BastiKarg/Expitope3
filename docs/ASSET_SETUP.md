# Install the data release

Run from the cloned repository root with Python 3.9 or newer:

```bash
python scripts/setup_assets.py
```

The installer downloads the public release from
[Google Drive release 2026-12-11](https://drive.google.com/drive/folders/18z9_uBZxcCwSH0KxeXJzPdfJ1gwUfqDr),
checks each part and assembled archive against the SHA-256 values in
`docs/asset-manifest.json`, then restores the original relative paths.
It installs its download dependency (`gdown==5.2.0`) in `.venv-assets` when needed.
On Linux, Python's `venv` support must be installed first.

A virtual environment created from a conda environment, or from an interpreter
whose `ensurepip` carries no bundled wheels, comes up without pip, so that
install cannot run. The installer then removes the unusable `.venv-assets` and
asks you to install the helper into the environment you are already using:

```bash
python -m pip install -r requirements-assets.txt
```

Rerun the installer afterwards; it imports `gdown` directly and skips the
private environment. Do not install `requirements.txt` for this purpose: it
pins the scientific runtime and is unrelated to downloading the release.

Allow **40 GB of free disk space** for all groups, including the download cache.
The release is approximately 6.3 GB compressed and 18.4 GB extracted.
Drive transfer quotas may temporarily interrupt downloads. Rerun the same command
to resume downloads; verified cache files are reused.

If a later group fails after earlier groups were installed, resume that group
alone, for example `python scripts/setup_assets.py --group expression-data`.
This avoids attempting to overwrite the already installed worker/reference data.
The installer retries failed transfers three times. A quota refuses shareable-link
resolution well before it refuses the file itself, and the download helper then
reports a permissions problem although the sharing setting is unchanged, so the
installer next requests the file endpoint directly. Only when that is also
refused does it report the chunk name and its browser download link. If a browser download succeeds, save it in
`.download-cache/<release-version>/` under the exact chunk name shown in the error (without the
Drive filename prefix or a `.partial` suffix), then rerun the selected group.
The normal SHA-256 verification still applies. If Drive refuses downloads in
the browser too, wait for the restriction to clear; retries cannot remove a
Drive quota restriction. Do not delete the download cache when retrying.

Each release has its own cache folder, so upgrading does not delete older
partial downloads. The 2026-12-11 release uses the standardized project paths;
see [migration instructions](NAMING_MIGRATION.md) to reuse data already installed
under the previous names. New archive bytes cannot reuse old release chunks.

## Groups

- `worker-data`: the current FASTA and matching default Pepsickle table in `database/`.
- `reference-data`: expression reference tables in `expression_databases/pipeline/` and
  `expression_databases/reference/`, the two used MLP checkpoints in `checkpoints/`,
  BLOSUM tables and the HLA list.
- `expression-data`: TCGA TPM and matched GTEx tissue TSVs, including sample
  annotations, in `expression_databases/samples/` for the expression explorer.

For example, download only the worker and reference data:

```bash
python scripts/setup_assets.py --group worker-data reference-data
```

Individual downloads are split into 90 MiB chunks to accommodate the upload
service. Do not unzip chunks separately; the installer assembles them.
The manifest lists every installed path and each download ID.

After installing `expression-data`, build the local gene-row indices for fast
TCGA/GTEx queries (these regenerable files are not included in the download):

```bash
python scripts/index_expression.py expression_databases/samples
```

See [expression data](EXPRESSION_DATA.md) for indexing details.

## Existing files and offline installation

The installer refuses to overwrite existing files by default. Back up your
local changes before intentionally replacing them:

```bash
python scripts/setup_assets.py --overwrite
```

If an extraction was interrupted, this option also permits completing the
installation over partially installed files. `--offline` installs from verified
archives or chunks already in `.download-cache`. After successful installation,
you may delete `.download-cache` to reclaim disk space; it is not used at runtime.

## Software and additional models

This command installs data, not R, WSL, CUDA, or Python pipeline dependencies.
Follow [RUNNING.md](RUNNING.md) for the Shiny dependency installer and Linux/WSL
worker setup. MHCflurry and ProtT5 model downloads remain part of the documented
worker/model setup. The current default-only Pepsickle configuration reuses
`pepsickle_default.tsv` for the alternative cleavage choices.

Rosetta distributions, AlphaFold parameters, old server copies, private result
runs, backups, raw counts and regenerable indices are not included. Install any
optional structure-prediction software and weights from their original providers
under their applicable terms. The core Shiny and epitope-search workflow does not
require those optional structure components.

These are research datasets and model artifacts, not a new license grant for
upstream data. Preserve their original attribution and applicable use terms.
