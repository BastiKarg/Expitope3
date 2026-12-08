"""Check precomputed cleavage coverage against FASTA order without loading the TSV."""
import argparse
import json
from pathlib import Path


def audit(fasta, table):
    lengths = []
    with open(fasta, encoding='utf-8') as stream:
        for line in stream:
            if line.startswith('>'):
                lengths.append(0)
            elif line.strip():
                lengths[-1] += len(line.strip())
    protein = position = rows = repeated_headers = 0
    with open(table, encoding='utf-8') as stream:
        if stream.readline().strip().split('\t') != ['position', 'cleav_prob', 'protein_id']:
            raise ValueError('Expected position, cleav_prob, protein_id columns')
        for line in stream:
            if line.strip() == "position\tcleav_prob\tprotein_id":
                repeated_headers += 1
                continue
            pos, probability, pid = line.split()
            pos, pid, probability = int(pos), int(pid), float(probability)
            if pid != protein:
                if protein and position != lengths[protein-1]:
                    raise ValueError(f'Protein {protein}: {position} positions, expected {lengths[protein-1]}')
                if pid != protein + 1 or pid > len(lengths):
                    raise ValueError(f'Unexpected protein ID {pid} after {protein}')
                protein, position = pid, 0
            if pos != position + 1 or not 0 <= probability <= 1:
                raise ValueError(f'Invalid position/probability at row {rows+1}')
            position, rows = pos, rows + 1
    if protein != len(lengths) or position != lengths[-1]:
        raise ValueError(f'Incomplete coverage: final protein {protein}/{len(lengths)}, position {position}')
    return dict(proteins=protein, residues=rows, repeated_headers=repeated_headers, fasta=str(fasta), table=str(table), bytes=Path(table).stat().st_size)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fasta')
    parser.add_argument('table')
    args = parser.parse_args()
    print(json.dumps(audit(args.fasta, args.table), indent=2))
