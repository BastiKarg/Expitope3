import json
import tempfile
import unittest
from pathlib import Path

from job_status import track_job


class JobStatusTests(unittest.TestCase):
    def test_failure_does_not_prevent_next_job_and_inputs_survive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            queue = root / "running"
            queue.mkdir()
            for job_id in ("failed", "success"):
                path = queue / (job_id + ".job")
                path.write_text(f"ALSYIFCLV HLA-A*02:01 0 {job_id} 1 1 normal_seq")
                with track_job(path, root=root) as fields:
                    self.assertEqual(fields[3], job_id)
                    self.assertEqual(json.loads((root / 'results' / job_id / 'job.json').read_text())['status'], 'running')
                    print("test diagnostic")
                    if job_id == "failed":
                        raise ValueError("controlled failure")
            for job_id, expected in (("failed", "failed"), ("success", "completed")):
                result = root / 'results' / job_id
                self.assertEqual(json.loads((result / 'job.json').read_text())['status'], expected)
                self.assertIn('test diagnostic', (result / 'worker.log').read_text())
                self.assertTrue((result / 'input.job').exists())
            self.assertFalse(list(queue.iterdir()))
            self.assertIn('controlled failure', (root / 'results/failed/worker.log').read_text())

    def test_single_job_failure_is_raised(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'bad.job'
            path.write_text('bad input')
            with self.assertRaises(ValueError):
                with track_job(path, root=root, raise_errors=True) as fields:
                    self.assertEqual(fields, [])
                    raise ValueError('invalid job')


if __name__ == '__main__':
    unittest.main()
