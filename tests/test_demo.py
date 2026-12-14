"""Offline checks for the simulated dashboard demo."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from prism.dashboard_data import list_batches, list_runs, load_records, summarize
from prism.demo import create_demo


class DemoTests(unittest.TestCase):
    def test_demo_is_simulated_evaluated_and_loads_in_dashboard(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {}, clear=True):
            path = Path(directory) / 'demo.sqlite3'
            run_id, batch_id = create_demo(path)
            self.assertEqual(len(list_runs(path)), 1)
            self.assertEqual(list_batches(path, run_id)[0]['batch_id'], batch_id)
            rows = load_records(path, run_id, batch_id)
            self.assertEqual(len(rows), 12)
            self.assertTrue(all(row['simulated'] == 1 and row['provider'] == 'fake' for row in rows))
            self.assertTrue(all(row['run_purpose'] == 'SIMULATED DEMO - NOT EXPERIMENTAL RESULTS' for row in rows))
            self.assertEqual({row['language'] for row in rows}, {'en', 'hi', 'hinglish'})
            self.assertEqual({row['strategy'] for row in rows}, {'direct', 'structured'})
            summary = summarize(rows)
            self.assertEqual((summary['scored'], summary['correct']), (12, 6))
            self.assertEqual(summary['provenance_counts']['simulated'], 12)

    def test_existing_database_is_not_changed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'existing.sqlite3'
            path.write_bytes(b'existing data')
            with self.assertRaises(FileExistsError):
                create_demo(path)
            self.assertEqual(path.read_bytes(), b'existing data')


if __name__ == '__main__':
    unittest.main()
