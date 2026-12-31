# Expitope3

Python research pipeline for searching protein sequences for potential epitope
cross-reactivity and combining cleavage, MHC presentation, TAP transport,
ProtT5 embeddings, neural-network classification, and tissue expression scores.

This repository contains the Python backend reachable from `main.py`
and the restored Shiny interface (`app.R`, with modules in `R/`). See
[setup and launch instructions](docs/RUNNING.md) and
[restoration status](docs/SHINY_RESTORATION.md). Databases, trained checkpoints,
generated results and historical source copies are distributed separately.

For university server access and operation, see [server operations](docs/SERVER_OPERATIONS.md).

Updating an existing installation? Follow the
[path migration instructions](docs/NAMING_MIGRATION.md) before restarting the app
or worker. Existing data can be renamed in place without downloading it again.

From the repository root, `Rscript scripts/run_shiny.R` launches the interface.
The Data Visualisation tab includes the restored reference-expression histogram
and optimized beeswarm. The histogram uses the matching file in
`expression_databases/reference/`; it reports joined reference/match rows, so multiple
epitope matches for a gene can contribute multiple counts. Its 99 bins include
the maximum expression value and safely handle constant expression. Hover text
lists up to 54 matching entries per bin. New structure jobs remain unavailable
pending restoration of the optional Linux TCRdock/Rosetta worker.

## Pipeline

`main.py` runs a persistent file-queue worker. It loads the reference
proteome, cleavage tables, MHCflurry predictor, ProtT5 encoder, and MLP checkpoints
once, then processes jobs placed in `running/`.

Supported branches include whole-epitope searches, fixed amino-acid positions,
indel/multigap searches, k-mer searches, and matching against a custom protein
sequence. The code retains the original scoring formulas and output schemas.

## Environment

The historical deployment used **Linux and Python 3.9**. The multiprocessing
workers rely on inherited globals and the `fork` start method. Native Windows
and macOS default `spawn` execution are not supported by this implementation.
Use a Linux environment, for example WSL2 on Windows.

```bash
python3.9 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

`requirements.txt` reconstructs the direct runtime dependencies from the supplied
environment exports; it is not a tested lockfile. Those exports disagree on
some versions, including PyTorch Lightning. GPU/CUDA compatibility must be
validated in the deployment environment. No dependency upgrades were attempted
as part of the source cleanup.

## Required assets

After cloning, run `python scripts/setup_assets.py` from the repository root to
download the public data release into the correct subfolders. See
[data installation](docs/ASSET_SETUP.md) for disk requirements, selective downloads,
and the separate software/model installation steps.

Run from the repository root. Supply these assets separately, keeping the
reference-protein order consistent with the precomputed cleavage tables:

- `database/Expitope3_seq_database.fasta`
- `database/pepsickle_default.tsv`
- Optional matching variants: `database/pepsickle_gbm_C.tsv`, `pepsickle_gbm_I.tsv`,
  `pepsickle_nn_C.tsv`, and `pepsickle_nn_I.tsv`
- `checkpoints/classifier_default.ckpt`
- `checkpoints/classifier_atlas.ckpt`
- Tissue expression tables in `expression_databases/pipeline/`
- MHCflurry presentation models in its configured model cache, fetched with
  `mhcflurry-downloads fetch models_class1_presentation` (`scripts/setup_worker.sh`
  does this for you; set `MHCFLURRY_DATA_DIR` first to place them outside the
  invoking account's home directory)
- The Hugging Face model `Rostlab/prot_t5_xl_half_uniref50-enc`

The small tissue-weight lookup `tissue_weights.tsv` is
included. Runtime datasets and the two used classifier checkpoints are distributed
through the checksummed Drive release described in [ASSET_SETUP.md](docs/ASSET_SETUP.md).
ProtT5 downloads its weights on first use unless already cached.

## Running jobs

```bash
python main.py
```

The worker creates `running/` and `recent_finish/` if needed. In another shell,
write one whitespace-delimited line to a file, then move the complete file into
the queue:

```bash
printf '%s\n' 'SLLMWITQC HLA-A*02:01 0 example 1 1 normal_seq' > example.job
mv example.job running/
```

Fields, in order:

1. Peptide sequence. Mixed case marks uppercase positions as fixed (one-based).
   Entirely uppercase or lowercase peptides have no fixed positions.
2. HLA allele, such as `HLA-A*02:01`.
3. Maximum mismatches.
4. Output directory name beneath `results/`.
5. Cleavage model: `1` default, `2` GBM constitutive, `3` GBM immunoproteasome,
   `4` neural constitutive, or `5` neural immunoproteasome.
6. MLP model: `1` default, `2` atlas, or `3` (currently the same checkpoint as `1`).
7. Search mode: `normal_seq`, `indel`, `multigap`, or an integer k-mer length.
8. Optional custom protein sequence.

Queue files contain a single line without a separate header. The worker splits
the line into fields. It selects the newest queued file first and
moves each completed job to `recent_finish/last_finish`, replacing that marker.
Use trusted local job files: input validation and multi-user queue isolation are
not implemented.

Outputs are written below `results/<output-name>/`, including epitope score
tables, expression tables, log sums, and tissue/ICR summaries where applicable.
The custom-sequence path writes its own score and benchmark-format exports.

## Verification and limitations

```bash
python -m unittest discover -s tests -v
```

The lightweight tests run without downloading models. They exercise fixed
positions, sequence matching helpers, TAP/Q-score arithmetic, syntax, and
unresolved global-name detection. Full protein-search/ML inference and numerical
equivalence of complete outputs have **not** been validated in this cleanup
environment.

Known inherited limitations remain: hard-coded database offsets in the normal
search path, global multiprocessing state, queue waits without propagated worker
exceptions, inconsistent no-hit handling in the custom-sequence path, and positional
lists for score storage. These require separate behavioral changes and validation
against real reference outputs. See [cleanup notes](docs/cleanup.md).

## Licensing

No project license has been selected. Public visibility alone does not grant an
open-source license. Third-party data, models, and dependencies retain their own
terms.


## Current restoration status

See [UX changes and validation](docs/UX_UPDATE.md) and
[historical TCRdock restoration](docs/TCRDOCK_RESTORATION.md).
The Windows Shiny interface and Linux/WSL prediction worker are separate processes;
restart both after updating. New jobs keep status, input, logs and provenance.
The optional structure-submission workflow is still disabled.

All cleavage choices temporarily use the default model/table, including custom
sequence jobs. This is a compatibility setting, not equivalent to distinct
constitutive/immunoproteasomal models. Requested choices remain in the input;
`manifest.json` records `cleavage_default_only`, and the worker log records the
actual choice. Existing variant files are left untouched. After supplying and
validating matching variant tables, set `EXPITOPE_PEPSICKLE_DEFAULT_ONLY=0` when
starting the worker to enable them. Missing/empty tables still fall back to default.

Validate a table against the ordered FASTA before running database-wide jobs:

```bash
python scripts/check_cleavage_table.py \
  database/Expitope3_seq_database.fasta \
  database/pepsickle_default.tsv
```

This checks complete residue coverage, sequential IDs/positions and probabilities.
A report with nonzero `repeated_headers` requires cleaning before pandas loads it.
Matching lengths/order do not prove which sequences generated the probabilities;
retain the generation command and FASTA checksum with the dataset.
