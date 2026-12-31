import io
import os
import subprocess
import tempfile
import unittest
import zipfile
import stat
from unittest.mock import MagicMock, Mock, patch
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
        # Keep the fallback offline: its own behaviour is covered separately.
        with patch.object(setup_assets, 'download_direct', side_effect=RuntimeError('quota')):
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

    @staticmethod
    def _served(payload, content_type='application/octet-stream'):
        response = MagicMock()
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        response.headers.get_content_type.return_value = content_type
        response.read = io.BytesIO(payload).read
        return response

    @patch('scripts.setup_assets.time.sleep')
    def test_direct_endpoint_serves_part_when_link_resolution_fails(self, sleep):
        # A download quota refuses link resolution before it refuses the file,
        # so the fallback has to deliver where gdown reports a permissions error.
        payload = b'PK\x03\x04' + bytes(range(256)) * 8
        part = {'name': 'expression-data.zip.chunk019', 'drive_id': 'example', 'bytes': len(payload)}
        refusing = Mock(side_effect=RuntimeError('Cannot retrieve the public link of the file'))
        with tempfile.TemporaryDirectory() as temp:
            pending = Path(temp) / 'expression-data.zip.chunk019.partial'
            with patch('scripts.setup_assets.urllib.request.urlopen',
                       return_value=self._served(payload)) as opened:
                download_part(refusing, part, pending)
            self.assertEqual(pending.read_bytes(), payload)
            self.assertEqual(refusing.call_count, 3)
            address = opened.call_args.args[0].full_url
            self.assertIn('id=example', address)
            self.assertIn('confirm=t', address)
            self.assertFalse(pending.with_name(pending.name + '.direct').exists())

    @patch('scripts.setup_assets.time.sleep')
    def test_direct_endpoint_rejects_an_interstitial_page(self, sleep):
        part = {'name': 'expression-data.zip.chunk019', 'drive_id': 'example', 'bytes': 12}
        refusing = Mock(side_effect=RuntimeError('Cannot retrieve the public link of the file'))
        with tempfile.TemporaryDirectory() as temp:
            pending = Path(temp) / 'expression-data.zip.chunk019.partial'
            with patch('scripts.setup_assets.urllib.request.urlopen',
                       return_value=self._served(b'<html>quota exceeded</html>', 'text/html')):
                with self.assertRaises(RuntimeError) as caught:
                    download_part(refusing, part, pending)
            message = str(caught.exception)
            self.assertIn('File endpoint response', message)
            self.assertIn('text/html', message)
            self.assertIn('quota is the usual cause', message)
            self.assertFalse(pending.exists())
