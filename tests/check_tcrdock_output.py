"""Validate the one-complex restoration run: python tests/check_tcrdock_output.py OUTPUT_DIR."""
import csv
from pathlib import Path
import sys

import numpy as np


def check(folder):
    with (folder / "prediction_final.tsv").open() as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    assert len(rows) == 1, "Expected the single-target smoke test"
    row = rows[0]
    length = len(row["target_chainseq"].replace("/", ""))
    prefix = folder / f"prediction_{row['targetid']}_model_1_model_2_ptm"
    plddt = np.load(f"{prefix}_plddt.npy", allow_pickle=False)
    pae = np.load(f"{prefix}_predicted_aligned_error.npy", allow_pickle=False)
    ptm = np.load(f"{prefix}_ptm.npy", allow_pickle=False)
    assert plddt.shape == (length,)
    assert pae.shape == (length, length)
    assert np.isfinite(plddt).all() and ((plddt >= 0) & (plddt <= 100)).all()
    assert np.isfinite(pae).all() and (pae >= 0).all()
    assert ptm.size == 1 and np.isfinite(ptm).all() and 0 <= float(ptm) <= 1
    assert np.isclose(float(row["model_2_ptm_plddt"]), plddt.mean())
    assert np.isclose(float(row["model_2_ptm_pae"]), pae.mean())
    atoms = [line for line in Path(f"{prefix}.pdb").read_text().splitlines()
             if line.startswith("ATOM  ")]
    assert atoms, "No predicted atoms"
    assert sum(line[12:16].strip() == "CA" for line in atoms) == length
    coordinates = np.array([[float(line[start:start + 8]) for start in (30, 38, 46)]
                            for line in atoms])
    assert np.isfinite(coordinates).all()
    print(f"PASS: {length} residues, {len(atoms)} atoms, "
          f"mean pLDDT={plddt.mean():.3f}, mean PAE={pae.mean():.3f}, pTM={float(ptm):.3f}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
