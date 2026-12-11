"""Rename an existing data installation without downloading or overwriting files.

Stop Shiny and the worker first. Run from any directory after updating the code.
"""
from pathlib import Path

RENAMES = [
    ('database5', 'database'),
    ('Datenbanken_Ordner_v5', 'expression_databases/pipeline'),
    ('Datenbanken_Ordner_shiny', 'expression_databases/reference'),
    ('tcga_read_counts', 'expression_databases/samples'),
    ('best_models', 'checkpoints'),
    ('database/Expitope3_final_clean_database_singlev3.fa_new_clean', 'database/Expitope3_seq_database.fasta'),
    ('checkpoints/best_val_f1.2_9547_113.ckpt', 'checkpoints/classifier_default.ckpt'),
    ('checkpoints/atlas_best_val_f1.2_08846_47.ckpt', 'checkpoints/classifier_atlas.ckpt'),
    ('hla_list_hla_only_resorted2', 'hla_alleles.txt'),
    ('ensg_list', 'gene_ids.txt'),
    ('ensg_genename.tsv', 'gene_names.tsv'),
]


def migrate(root):
    root = Path(root).resolve()
    for old, new in RENAMES:
        source, target = root / old, root / new
        if not source.exists():
            continue
        if root not in source.resolve().parents or root not in target.resolve().parents:
            raise ValueError('Refusing to move a path outside the project')
        if target.exists():
            raise FileExistsError(f'Both {old} and {new} exist; reconcile them before retrying. Nothing is overwritten.')
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
        print(f'{old} -> {new}')


if __name__ == '__main__':
    migrate(Path(__file__).resolve().parents[1])
