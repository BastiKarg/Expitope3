# Running the interface and computation worker

There are two independent processes. The Shiny interface writes complete job
files into `running/`. The persistent Python worker reads them, performs the
prediction, writes `results/<project>/` and updates `recent_finish/last_finish`.
Rosetta/TCRdock is a separate optional pipeline and is not needed for Expitope
predictions or viewing existing results.

Current status (2026-12-11): the default-cleavage database search passed an
end-to-end test on 2026-12-08. The dated environment notes below document earlier
restoration stages. Their old variant-table mismatch does not apply to the
current matching default table. The renamed layout is described in
[NAMING_MIGRATION.md](NAMING_MIGRATION.md).

## View existing results (Windows)

Install R separately, then run these commands from the repository root:

```powershell
Rscript scripts/install_shiny_dependencies.R
Rscript scripts/run_shiny.R
```

Open http://127.0.0.1:3838. Select a finished run and a result file. A Python
worker, CUDA and Rosetta are not required to inspect existing output.
Rscript must be on PATH, or use its full installed path. RStudio can also run
`shiny::runApp('.')`. RStudio Server is not required to serve the interface.

On Linux the installer builds every package from source, which takes hours and
needs a complete toolchain. The Posit package manager serves prebuilt packages for
RHEL-compatible systems; on Rocky or RHEL 8 that turns the run into minutes:

```bash
EXPITOPE_R_REPO=https://packagemanager.posit.co/cran/__linux__/centos8/latest \
  Rscript scripts/install_shiny_dependencies.R
```

Set only the repository. R knows the package type `binary` on Windows and macOS
only; on Linux the service hands out its prebuilt packages through the ordinary
source path, so `EXPITOPE_R_PKG_TYPE` must stay unset there.

`centos8` is the name Posit gives the RHEL 8 binary interface, which Rocky 8
shares; replace it with the path for the distribution in use. Nothing is
installed outside `.r-library`. Deactivate any
conda environment first: its `make` and its own R shadow the system ones, and
mixing the two toolchains makes configure fail with `C++ compiler cannot create
executables`.

## Run new predictions (Linux/WSL)

Use the same checkout and shared data directories as the Windows UI, e.g.
`C:\Users\cakes\Documents\chatty` maps to
`/mnt/c/Users/cakes/Documents/chatty` in WSL. Use Python 3.9 or 3.10 in Linux, then:

```bash
bash scripts/setup_worker.sh
bash scripts/run_worker.sh
```

Supply the database, precomputed cleavage tables, checkpoints and model caches
listed in the root README before starting. The installer installs Python
packages and fetches the MHCflurry presentation models, because
`Class1PresentationPredictor.load()` fails without them; it does not provision
research data or silently download all remaining model weights.

Where an environment already provides the Python packages, for example a conda
environment that predates this checkout, `scripts/run_worker.sh` accepts it
directly through `VENV_DIR` and `scripts/setup_worker.sh` can be skipped. Fetch
the presentation models once in that case, exporting `MHCFLURRY_DATA_DIR` first
if they are to be shared with the Shiny service account:

```bash
mhcflurry-downloads fetch models_class1_presentation
mhcflurry-downloads path models_class1_presentation
```

The second command prints the directory and exits non-zero while the download is
missing, which makes it a cheap check before starting the worker.

Keep the worker terminal running while submitting from Shiny. Its startup loads
models and can take time before it consumes jobs.

To keep it running beyond one login, start it detached:

```bash
bash scripts/run_worker_screen.sh
```

The session is named `expitope3-worker`, overridable through `EXPITOPE_SCREEN`,
and output goes to a timestamped file under `logs/`. Because main.py holds no
lock and claiming a job file is not atomic, the script refuses to start while a
session of that name exists; it cannot see a session owned by another account,
so run one worker per queue and keep it under one account. A screen session does
not survive a reboot: use a systemd unit with `Restart=always` for a permanent
deployment.

For this first deployment, use the default `running/`, `results/` and
`recent_finish/` directories in the shared checkout. UI environment overrides
alone do not reconfigure the existing Python worker's hard-coded paths.
Do not start multiple workers on the same queue: job claiming is not atomic.

The Python requirements are reconstructed historical versions, not a verified
GPU environment lock. CUDA, TensorFlow/PyTorch coexistence and one full reference
prediction must be validated on the target Linux host before calling the full
installation reproducible. The launcher has been exercised under WSL; the
environment was installed directly, rather than through the setup wrapper.

### Local WSL CPU validation environment

Ubuntu 22.04 / WSL2 is installed locally. The isolated environment is
`/opt/expitope3-venv` (Python 3.10, historical dependencies, PyTorch 1.13.1 CPU).
Its model caches belong to the WSL root account, used for this initial test.
GPU passthrough is detected, but GPU model inference is not validated.

Update 2026-11-03: ProtT5 GPU inference has now been tested separately (see below).
The full worker remains in the validated CPU environment.

On 2026-10-27, a Shiny-generated queue file for the synthetic custom sequence
`MKTIIALSYIFCLVFADYKDDDDK` and peptide `ALSYIFCLV` completed with real cleavage,
MHCflurry, TAP, ProtT5 and classifier computations on CPU. Output is local under
`results/wsl_smoke_20261027/Mutation_epitope_search_scores_mlp.tsv`; the job moved
to `recent_finish/last_finish`. This validates the custom-sequence queue route,
not the database-wide search/expression workflow or scientific accuracy.

To process exactly one existing job without consuming the rest of the queue:

```bash
cd /mnt/c/Users/cakes/Documents/chatty
CUDA_VISIBLE_DEVICES=-1 VENV_DIR=/opt/expitope3-venv \
  bash scripts/run_worker.sh --job running/YOUR_JOB.job
```

Run this in the same WSL account/environment used to install the models.
`--once` instead processes one queued job and exits. Without either option,
the worker remains active. A successful job is moved to `recent_finish/last_finish`.

The current FASTA is `database/Expitope3_seq_database.fasta`.
Missing/empty NN cleavage variants 4 and 5 explicitly fall back to the default
table, as requested by the dataset owner. Tables are loaded only when selected.
Historical alternative cleavage tables end at protein ID 329469 and do not match
the 315451-entry FASTA. The current default table matches and is used for every
cleavage choice by default. Keep this compatibility mode enabled until matching
alternatives are supplied. Equal ID counts alone do not prove correct ordering.
Custom-sequence jobs compute cleavage directly.

### Isolated ProtT5 GPU check (2026-11-03)

The separate `/opt/expitope3-gpu-test` environment uses Python 3.10,
PyTorch 2.7.1+cu128, transformers 4.29.2, sentencepiece 0.1.99 and numpy 1.24.3.
It reuses the same root-account model cache. PyTorch's
[2.7 release](https://pytorch.org/blog/pytorch-2-7/) introduced Blackwell support
with CUDA 12.8. The historical CPU environment is unchanged.

Reproduce from the repository root under the same WSL account:

```bash
CUDA_VISIBLE_DEVICES=-1 /opt/expitope3-venv/bin/python scripts/check_embedding_device.py \
  --device cpu --output .cleanup-backup/embedding-cpu.npz
/opt/expitope3-gpu-test/bin/python scripts/check_embedding_device.py \
  --device cuda --reference .cleanup-backup/embedding-cpu.npz \
  --output .cleanup-backup/embedding-gpu.npz
```

The script calls the actual application embedding helper on six peptides,
checks all 1024 components per peptide, and reports the median of three warmed
inference runs. Model loading and device transfer are excluded. The observed
CPU time was 5.008 s (PyTorch 1.13.1, four CPU threads); the RTX 5070 Ti Laptop
GPU took 0.147 s (PyTorch 2.7.1). Peak allocated GPU memory was 4.84 GB.
Maximum absolute difference was 2.65e-7; all components passed comparison
at rtol=1e-3, atol=1e-4. TF32 was disabled. These numbers compare the two tested
environments, not GPU versus CPU under one identical software version.

This validates the ProtT5 stage only. The isolated GPU environment does not
contain the full worker dependencies. TensorFlow/MHCflurry coexistence, classifier
loading and a complete GPU queue run must be tested before changing the normal
worker environment. The FASTA/cleavage-table matching requirement still applies.

### Validated GPU-assisted queue worker (2026-11-03)

The subsequent complete custom-sequence queue test passed using two environments.
Pepsickle 0.2.2 requires exactly PyTorch 1.13.1, so installing all dependencies
alongside CUDA PyTorch 2.7.1 is not supported. Instead, the historical worker
starts a persistent encoder subprocess in the isolated GPU environment. Only
protein sequences and embedding vectors cross its local stdin/stdout pipes;
no network service is opened. TensorFlow/MHCflurry and the classifier stay on
CPU. ProtT5 uses the GPU. The model remains loaded across requests and the
subprocess is terminated when the worker exits normally. Encoder failures are
reported to the worker, rather than silently falling back to CPU.

Provision the additional environment (Linux/WSL; NVIDIA driver must support
CUDA 12.8 and the GPU):

```bash
GPU_VENV_DIR=/opt/expitope3-gpu-test bash scripts/setup_embedding_gpu.sh
```

Start one existing custom-sequence job from the repository root:

```bash
EXPITOPE_EMBEDDING_PYTHON=/opt/expitope3-gpu-test/bin/python \
VENV_DIR=/opt/expitope3-venv \
OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=2 \
bash scripts/run_worker.sh --job running/YOUR_JOB.job
```

Use the WSL account containing the model caches (root for this local setup).
Do not set `CUDA_VISIBLE_DEVICES=-1` for this mode; the encoder inherits it.
Omit `--job` to keep the worker running for queued requests, once the necessary
data for those requests have been supplied. Without `EXPITOPE_EMBEDDING_PYTHON`,
the existing in-process embedding behavior is unchanged.

The Shiny-generated test job `wsl_gpu_smoke_20261103` used the same synthetic
peptide/protein and HLA as the prior CPU test. It completed the actual queue
route, created `results/wsl_gpu_smoke_20261103/Mutation_epitope_search_scores_mlp.tsv`,
and moved the job to `recent_finish/last_finish`. All 28 exported columns matched
the earlier CPU result, including the predicted class. The encoder process
exited after the one-job run. Both environments passed `pip check`; the three
protocol tests and seven core regressions passed. This is a functional test,
not scientific validation of predictions or a full database-wide search test.
The later 2026-12-08 test validated the database-wide route with the matching
default cleavage table.

## GitHub distribution

Publish source, setup/launch scripts, tests and installation instructions.
Distribute large research assets separately with versions, checksums and
provenance. Keep private/user demo results out of Git unless explicitly selected
and suitable for redistribution. A small redistributable example dataset would
allow a documented demo mode without installing prediction models.

For an eventual server deployment, run Shiny and the Python worker as separate
managed services with a shared data volume and logs. Add containers or service
units after the Linux environment has passed the full prediction test; an
untested container would not resolve the current dependency uncertainty.
