import tempfile
import unittest
from pathlib import Path
from scripts.check_cleavage_table import audit


class CleavageAuditTests(unittest.TestCase):
    def test_complete_and_invalid_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            fasta, table = Path(directory)/'db.fa', Path(directory)/'scores.tsv'
            fasta.write_text('>one\nAC\n>two\nD\n')
            header = 'position\tcleav_prob\tprotein_id\n'
            good = '1\t0.2\t1\n2\t0.5\t1\n1\t1\t2\n'
            table.write_text(header + good)
            self.assertEqual(audit(fasta, table)['residues'], 3)
            table.write_text(header + good + header)
            self.assertEqual(audit(fasta, table)['repeated_headers'], 1)
            for broken in (good.rsplit('\n',2)[0]+'\n', good.replace('2\t0.5', '3\t0.5'), good.replace('0.2', 'nan')):
                table.write_text(header + broken)
                with self.assertRaises(ValueError):
                    audit(fasta, table)
