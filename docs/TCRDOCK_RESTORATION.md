# Historical TCRdock restoration

The isolated CPU reference test passes. This is not yet the Shiny structure
worker or a validated GPU installation. Rosetta is not required for this stage.

The local historical checkout is `kanu/TCRdock`, with recorded main revision
`758ffb7e1d784a05b488f2720dc20ff534f64365` and additional server modifications.
Its embedded AlphaFold code must be used instead of the separate AlphaFold
checkout. `docs/tcrdock-legacy.patch` records the small restoration changes to
the server scripts: remove unused PyTorch device setup, an undefined `false`
in verbose mode, and a ten-second import delay. These changes are already
applied locally. For another copy of the same server snapshot, review and
apply the patch with `patch --binary -p1` from its TCRdock directory (the
copied Windows source and patch use CRLF line endings).

## Setup on Linux / WSL

Use Python 3.10 and a dedicated environment. From the Expitope repository root:

```bash
TCRDOCK_VENV_DIR=/opt/expitope3-tcrdock bash scripts/setup_tcrdock_cpu.sh
```

The requirements pin a compatible CPU test stack; they do not reproduce every
package in the old server environment. The old Haiku 0.0.9 cannot create the
model with JAX 0.4.23 (`jax.xla` was removed); this test uses Haiku 0.0.10.
Do not install these requirements into the main Expitope worker environment.

Required local assets, distributed separately:

- The historical TCRdock checkout, including `tcrdock/db`, `tcrdock/tcrdist`,
  embedded `alphafold`, and BLAST executables.
- `kanu/alphafold_download_dir/params/params_model_2_ptm.npz`.

The copied parameter file has 373,103,340 bytes and SHA-256
`23645d9a82c4af2ed54cd48a7b3c1c2575dc6aa9fe931adb4d7203ca5f0dc398`.
All 338 arrays load without pickle, contain finite numeric values, and pass
ZIP CRC validation. This is a local integrity record, not an upstream
authenticity checksum.

## One-complex test

From the repository root in WSL, choose a new output directory for every test:

```bash
root=$PWD
out="$root/.cleanup-backup/tcrdock-smoke-20261112"
py=/opt/expitope3-tcrdock/bin/python
cd "$root/kanu/TCRdock"
"$py" setup_for_alphafold.py \
  --targets_tsvfile examples/benchmark/single_target.tsv \
  --output_dir "$out" --num_runs 1 --benchmark
JAX_PLATFORMS=cpu OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 \
TF_NUM_INTEROP_THREADS=2 "$py" -u run_prediction.py \
  --targets "$out/targets.tsv" --outfile_prefix "$out/prediction" \
  --model_names model_2_ptm \
  --data_dir "$root/kanu/alphafold_download_dir" --verbose
```

The test target is 5bs0, human HLA-A*01:01 / ESDPIVAQY, with the TCR sequences
in the provided example. `--benchmark` excludes nearby templates. A successful
run should produce a predicted PDB, confidence arrays, and `prediction_final.tsv`.
Model confidence is not proof of experimental correctness.

Validate the completed output from the Expitope repository root:

```bash
/opt/expitope3-tcrdock/bin/python tests/check_tcrdock_output.py \
  .cleanup-backup/tcrdock-smoke-20261112
```

## Checks performed on 2026-11-12

- All PDB paths referenced by 828 pMHC, 825 TCR, and 220 ternary template rows exist.
- Environment dependency check passes.
- Example preparation with one run and benchmark exclusions succeeds.
- Parameters load and CPU inference starts for 410 residues.
- Full inference completes with exit code zero in 540.74 seconds (model stage).
- Output validation passes: 410 residues, 3,223 atoms, finite coordinates,
  410 pLDDT values, a 410-by-410 PAE matrix, and consistent TSV summaries.
- Mean pLDDT: 91.470; mean PAE: 7.418 Angstrom; pTM: 0.759.
- Setup script passes `bash -n`; the patch passes a reverse dry-run against
  the locally repaired files. Exact installed packages are recorded locally
  in `.cleanup-backup/tcrdock-environment-20261112.txt`.

This establishes functional execution, not agreement with a historical
prediction or experimental structure. The runtime is CPU-only, includes the
first-call compilation, and is not a GPU performance estimate.

GPU migration, Rosetta refinement, mutation/alanine scans, and Shiny job
submission remain separate validation steps. Do not enable the historical
shell-command queue consumer based on this test.
