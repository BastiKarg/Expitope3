# Project naming migration

The maintained code and runtime data now use descriptive English names.
External identifiers (including `Rostlab/prot_t5_xl_half_uniref50-enc`), dataset
version identifiers such as `PAX_v5`, historical results, backups and bundled
third-party software are unchanged. Prediction formulas and model weights are
unchanged. MLP options 1 and 3 still use the same default checkpoint.

Main changes:

- `main_final.py` becomes `main.py`.
- `database5/` becomes `database/`; the FASTA becomes `Expitope3_seq_database.fasta`.
- `Datenbanken_Ordner_v5/` becomes `expression_databases/pipeline/`.
- `Datenbanken_Ordner_shiny/` becomes `expression_databases/reference/`.
- `tcga_read_counts/` becomes `expression_databases/samples/` (TPM data).
- `best_models/` becomes `checkpoints/`. The two used weights are named
  `classifier_default.ckpt` and `classifier_atlas.ckpt`.
- `hla_list_hla_only_resorted2` becomes `hla_alleles.txt`.
- Optional gene metadata use `gene_ids.txt` and `gene_names.tsv`.
- Python modules use snake_case, e.g. `sequence_search.py`, `mhc_prediction.py`,
  `expression_processing.py`, `expression_scores.py`, `output_files.py`,
  `cleavage_prediction.py`, `tap_scores.py`, `epitope.py`, and `model/mlp.py`.
- Lookup tables use `.tsv`; app graphics use stable names such as
  `expitope3_logo.png`, `scoring.png`, and `workflow.png`.

## Existing installations

Stop Shiny and the worker before updating. For a Git checkout:

```bash
git pull
python scripts/migrate_asset_paths.py
```

The migration moves existing data in place; it does not download, delete or
overwrite data. If both old and new locations exist, it stops so you can
reconcile them. It can be rerun after resolving a conflict. For ZIP-based
installations, extract the new source into a separate checkout and move the
old data directories there before running the migration script. Keep the old
checkout as a backup until the new one has been tested.

If the old download stopped in `expression-data`, migrate the already installed
worker/reference data, then run `python scripts/setup_assets.py --group expression-data`
in the new checkout. This downloads only the missing group using the new release.
Retain the old cache until you no longer need to resume the old release.

Update any custom service commands that mention `main_final.py`, and any
environment variables pointing to the old data paths. The documented
`scripts/run_worker.sh` launcher uses the new entry point automatically.
The private online app must be updated separately; it is not distributed on GitHub.

For fresh installations, use `python scripts/setup_assets.py`. The new release
archives contain the new paths directly. Previous releases remain available
for installations pinned to the old source; do not mix source and data layouts.

## Validation

The renamed layout passed the Python regression tests, desktop Shiny tests,
private online-app tests and an actual WSL database prediction on 2026-12-11.
All 47 resulting TSV tables match the earlier database test in content: 46 are
byte-identical and the score table differs only in row order. The new worker
data archive was also installed from public Drive into an empty test directory.
These checks do not replace scientific validation of the scoring models.
