import os
import subprocess
import tempfile
import unittest
import zipfile
import stat
from unittest.mock import Mock, patch
from pathlib import Path
from scripts import setup_assets
from scripts.setup_assets import install_archive, checked_target, download_part

class AssetSetupTests(unittest.TestCase):
    @patch('scripts.setup_assets.time.sleep')
    def test_download_retry_and_recovery_message(self, sleep):
        part = {'name': 'expression-data.zip.chunk020', 'drive_id': 'example'}
        pending = Path('cache/expression-data.zip.chunk020.partial')
        download = Mock(side_effect=[ConnectionError('interrupted'), str(pending)])
        download_part(download, part, pending)
        self.assertEqual(download.call_count, 2)
        self.assertTrue(download.call_args.kwargs['resume'])
        failing = Mock(side_effect=ConnectionError('unavailable'))
        with self.assertRaisesRegex(RuntimeError, '--group expression-data'):
            download_part(failing, part, pending)
        self.assertEqual(failing.call_count, 3)

    def test_extract_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); archive=root/'test.zip'
            with zipfile.ZipFile(archive,'w') as stream: stream.writestr('database/example.tsv','a\tb\n1\t2\n')
            install_archive(archive,root,['database/example.tsv'])
            self.assertEqual((root/'database/example.tsv').read_text(),'a\tb\n1\t2\n')
            with self.assertRaises(FileExistsError): install_archive(archive,root,['database/example.tsv'])
            with self.assertRaises(ValueError): install_archive(archive,root,['other.tsv'])
            for name in ('../escape','/absolute','C:/escape','..\\escape'):
                with self.assertRaises(ValueError): checked_target(root,name)

    def test_rejects_archive_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / 'link.zip'
            entry = zipfile.ZipInfo('link')
            entry.create_system = 3
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(archive, 'w') as stream:
                stream.writestr(entry, '../outside')
            with self.assertRaises(ValueError):
                install_archive(archive, root, ['link'])
            self.assertFalse((root / 'link').exists())

    def test_bootstrap_reports_missing_pip_and_clears_environment(self):
        # A private environment without pip must not be left behind: the path
        # check in bootstrap_gdown would reuse it and fail on every later run.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            interpreter = root / '.venv-assets' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            interpreter.parent.mkdir(parents=True)
            interpreter.write_text('stub')
            failure = subprocess.CalledProcessError(1, ['python', '-m', 'pip'], stderr='No module named pip')
            with patch.object(setup_assets, 'ROOT', root), \
                 patch.object(setup_assets.subprocess, 'check_call', side_effect=failure):
                with self.assertRaises(SystemExit) as caught:
                    setup_assets.bootstrap_gdown()
            message = str(caught.exception)
            self.assertIn('requirements-assets.txt', message)
            self.assertIn('ensurepip', message)
            self.assertNotIn('requirements.txt -', message)
            self.assertFalse((root / '.venv-assets').exists())
