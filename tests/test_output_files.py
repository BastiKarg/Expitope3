"""Run with the worker environment: python -m unittest tests.test_output_files."""
import tempfile
import unittest
from pathlib import Path
import pandas as pd
import output_files as output


class OutputFilesTests(unittest.TestCase):
    def test_shiny_compatible_names(self):
        with tempfile.TemporaryDirectory() as folder:
            table = pd.DataFrame({'id': ['g1'], 'liver': [2.0]})
            for write in (output.write_Expression_to_file, output.write_LogSums_to_file, output.write_TissueSums_to_file):
                write([('PAX_v5', table)], 'TEST', 'id', folder)
            paths = list(Path(folder).glob('*.tsv'))
            self.assertEqual(len(paths), 3)
            for path in paths:
                pd.testing.assert_frame_equal(pd.read_csv(path, sep='\t'), table)
            self.assertEqual(output.table_name('PAX_v5.tsv'), 'PAX_v5.tsv')
