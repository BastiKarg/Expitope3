# Reading Expitope results

- Affinity: predicted binding affinity (nM); lower values indicate stronger binding.
- Binding / Prediction: model-derived categories, not experimental measurements.
- Presentation scores: higher values indicate greater predicted presentation;
  they do not establish clinical efficacy or safety.
- BLOSUM: alignment similarity under the selected substitution matrix; higher
  means more similar. It is not a binding probability. The log2 display uses
  log2(value + 1); the original exported values are retained.
- Tissue expression: use the units of the source database. TCGA/GTEx explorer
  tables are TPM. Protein-abundance databases such as PAX are not TPM.
- Descriptive tissue comparison: the x-axis is log2((expression1 + 1) /
  (expression2 + 1)); the y-axis is the average of the two log-transformed
  values. Only shared peptide/gene records are compared. Missing values are
  not replaced with measured zeroes. The +1 pseudocount affects low values.
  Compare databases only when their measurements and normalization are
  compatible. This is NOT a differential-expression significance test:
  rounded copies of one value are not independent biological replicates.
- Reference distribution: a labelled PAX4-to-PAX5 fallback changes the
  background reference only; it does not recompute historical result scores.
- GTEx groups pool anatomically related samples. They are not matched normal
  samples for TCGA patients, and multiple samples can come from one donor.

New jobs include manifest.json with inputs, worker Git revision, dirty-tree
indicator and asset filenames/sizes/modification times. Asset metadata is not
a content checksum or proof that databases are identical. Historical jobs
without a manifest cannot have their original provenance reconstructed.

job.json and worker.log record processing outcomes. A running job after an
unexpected worker shutdown requires investigation; it is not automatically
retried. Retrying from Shiny creates a new job ID and preserves earlier output.
