# UX and plot update (2026-11-24)

The app and normal Python worker now share queued/running/completed/failed job
states. Each UI submission receives a unique run ID; the project label is kept
in manifest.json. Inputs and Python diagnostic output are preserved. Completed
jobs offer Open results; failed jobs offer Restore inputs for retry. Restart
both Shiny and the Python worker to use this workflow. Run only one queue worker.
An abrupt process shutdown can leave a running state; automatic crash recovery
and public multi-user access are not part of this update.

Data Visualisation now chooses valid score files and the GTEx v8 expression
summary by default. The distribution prefers the original PAX_v4 reference,
falling back to PAX_v5 only when necessary and when the exact tissue exists.
The UI identifies this fallback; historical scores are never recalculated.
Tissue aliases are not guessed. See SCORE_GUIDE.md for interpretation.

The old volcano calculation used rounded copies of one expression value as
replicates. It has been replaced by a descriptive MA-style comparison with
log2(expression + 1) ratios, without significance claims. Rows absent from one
source are excluded rather than interpreted as zero. Comparisons require
compatible units and gene identifiers.

ICR occupies its full 800-pixel height, keeping BLOSUM controls below it.
All five plot outputs are allowed to calculate while their tab is hidden,
provided their inputs are selected. This is preloading, not parallel R execution.
Tables use a bounded session cache invalidated by size/mtime; BLOSUM aligns
unique peptides once and maps scores back. Its log2 option now uses log2(x+1).

Download loaded figures + settings creates a ZIP containing interactive HTML,
local dependencies, per-figure settings, and SCORE_GUIDE.md. Unzip the whole
archive before opening a figure. New runs record inputs, worker revision and
asset size/mtime metadata; these are not content hashes. Historical runs are
explicitly marked as lacking original provenance.

Validation: Shiny runtime, selection, empty-tissue, expression, UX and five-plot
regression tests passed. The five-figure ZIP was generated and its contents
checked. Nine lightweight Python tests passed. The synthetic custom-sequence
job ux_smoke_20261124 completed through the actual WSL worker and produced a
score file with the identical SHA-256 to the previous smoke-test baseline.
This does not validate the currently mismatched full-database cleavage assets,
Rosetta, or public-server deployment.

A local reader microbenchmark on the demo PAX result measured 0.110 seconds
for the initial read and 0.0016 seconds per cached read (100 repeated reads,
identical returned tables). This measures file access, not total browser latency.
Browser verification confirmed plots 1, 3, 4 and 5 had rendered SVG content
while Run Expitope remained the active tab. Beeswarm correctly showed the
select-a-tissue hint until tissues were selected. Browser geometry confirmed
that the 800-pixel ICR plot ends above the BLOSUM controls.

## BLOSUM interaction optimization (2026-11-27)

BLOSUM alignment now uses a single paired batch for unique peptides, preserving
query/subject direction and the existing matrix and gap penalties. On the demo
score file (10,268 rows, 1,034 unique peptides), the original loop took 8.27 s
and the batch took 0.01 s in one local run; every score matched exactly. This
measures alignment only, not total page latency.

BLOSUM selection now uses stable row keys, shared with beeswarm and tissue
comparison. Selection updates the table/export without rebuilding the plot;
this also fixes coordinate matching on log-scaled axes. The overwritten,
unused ranking calculation was removed; the effective ranking is unchanged.

Checks: tests/test_alignment_batch.R compares all demo scores;
tests/test_visualisation.R checks plot rendering, figure ZIP export, and
BLOSUM selection/export on a log scale without a plot rerender.

## Cleavage data update (2026-12-08)

The supplied default table covers all 315,451 proteins and 158,502,679 residues
in FASTA order, with sequential positions and finite probabilities in [0,1].
Two exact repeated headers were removed; the original was preserved locally.
The cleaned table is 2,682,800,078 bytes. Data remains excluded from GitHub.
All five requested cleavage models temporarily use the default; original
variant files are preserved. See README.md for disabling compatibility mode.
The full-database zero-mismatch smoke test for SLLMWITQC / HLA-A*02:01
completed through the WSL worker, including cleavage, GPU embeddings, MLP
scores and all 17 expression/ICR/LOG datasets. It requested model 5 and the
log confirmed effective model 1. This validates the default compatibility
route, not distinct Pepsickle variants or every indel/k-mer branch.

This test exposed extensionless EX/ICR/LOG files from the Python writer.
The writer now consistently emits .tsv names for Shiny discovery; the local
smoke-test files were renamed accordingly. The new result's distribution,
ICR and BLOSUM plots passed Shiny testServer checks. tests/test_output_files.py
checks the naming and table round-trip for all three writers.
