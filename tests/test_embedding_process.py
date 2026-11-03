"""Protocol checks without requiring a GPU or downloading models."""
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import embedding


class FakeProcess:
    def __init__(self, responses):
        self.stdin = io.StringIO()
        self.stdout = io.StringIO(''.join(json.dumps(r) + '\n' for r in responses))
        self.code = None

    def poll(self):
        return self.code

    def terminate(self):
        self.code = 0

    def wait(self, timeout=None):
        return self.code


class EncoderProtocolTests(unittest.TestCase):
    def test_roundtrip_and_shutdown(self):
        process = FakeProcess([{'ready': 'cuda'}, {'embedding': [0.25] * 1024}])
        with patch.object(embedding.subprocess, 'Popen', return_value=process):
            model = embedding.GPUEncoderProcess('/python')
            result = embedding.get_embeddings_local(model, None, 'ALSYIFCLV', False, True, False)
            self.assertEqual(result['protein_embs']['id'].shape, (1024,))
            self.assertEqual(json.loads(process.stdin.getvalue()), {'sequence': 'ALSYIFCLV'})
            model.close()
            self.assertEqual(process.poll(), 0)

    def test_startup_failure_is_not_silent_cpu_fallback(self):
        process = FakeProcess([{'error': 'CUDA unavailable'}])
        with patch.object(embedding.subprocess, 'Popen', return_value=process):
            with self.assertRaisesRegex(RuntimeError, 'CUDA unavailable'):
                embedding.GPUEncoderProcess('/python')
        self.assertEqual(process.poll(), 0)

    def test_invalid_embedding_rejected(self):
        process = FakeProcess([{'ready': 'cuda'}, {'embedding': [1, 2]}])
        with patch.object(embedding.subprocess, 'Popen', return_value=process):
            model = embedding.GPUEncoderProcess('/python')
            with self.assertRaisesRegex(RuntimeError, 'Invalid GPU embedding'):
                model.embed('ALSYIFCLV')
            model.close()


if __name__ == '__main__':
    unittest.main()
