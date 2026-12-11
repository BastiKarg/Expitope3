import tempfile
import unittest
from pathlib import Path
from scripts.migrate_asset_paths import migrate


class MigrationTests(unittest.TestCase):
    def test_move_idempotence_and_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old = root / 'database5'
            old.mkdir()
            (old / 'Expitope3_final_clean_database_singlev3.fa_new_clean').write_text('>test\nACDE\n')
            migrate(root)
            target = root / 'database/Expitope3_seq_database.fasta'
            self.assertEqual(target.read_text(), '>test\nACDE\n')
            migrate(root)
            old.mkdir()
            (old / 'keep.txt').write_text('keep')
            with self.assertRaises(FileExistsError):
                migrate(root)
            self.assertTrue((old / 'keep.txt').exists())
            self.assertTrue(target.exists())
