"""Offline dashboard tests with temporary, explicitly fake data."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from prism.dashboard_data import DashboardDataError, export_json, filter_records, list_batches, list_runs, load_records, summarize
from prism.evaluation import evaluate_run
from prism.runner import plan_experiment, run_experiment


FILTERS = {'model': None, 'language': None, 'strategy': None, 'case_id': None}


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'records.sqlite3'

    def create_records(self):
        plan = plan_experiment(case_ids=['extract-01'], languages=['en', 'hi'], strategies=['direct'],
                               provider='fake', model_ids=['a', 'b'], settings={})
        run_id = run_experiment(plan, self.path, request_limit=4)
        with closing(sqlite3.connect(self.path)) as db:
            ids = [row[0] for row in db.execute('SELECT id FROM attempts ORDER BY id')]
            db.execute('UPDATE attempts SET raw_response=? WHERE id=?', ('{"answer":"Cedar"}', ids[0]))
            db.execute("UPDATE attempts SET status='error', raw_response=NULL, simulated=NULL WHERE id=?", (ids[1],))
            db.execute("UPDATE attempts SET status='started', raw_response=NULL WHERE id=?", (ids[2],))
            db.commit()
        first = evaluate_run(self.path, run_id)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('UPDATE attempts SET raw_response=? WHERE id=?', ('{"answer":"wrong"}', ids[0]))
            db.commit()
        second = evaluate_run(self.path, run_id)
        return run_id, first[0]['batch_id'], second[0]['batch_id']

    def test_read_filter_summary_and_isolated_batch(self):
        run_id, first, second = self.create_records()
        self.assertEqual(list_runs(self.path)[0]['attempt_count'], 4)
        self.assertEqual({row['batch_id'] for row in list_batches(self.path, run_id)}, {first, second})
        rows = load_records(self.path, run_id, first)
        summary = summarize(rows)
        self.assertEqual((summary['attempts'], summary['scored'], summary['correct']), (4, 2, 1))
        self.assertEqual((summary['format_assessed'], summary['format_valid']), (2, 1))
        self.assertEqual((summary['provider_failures'], summary['unfinished'], summary['unscorable']), (1, 1, 0))
        self.assertEqual(summary['provenance_counts'], {'real': 0, 'simulated': 3, 'unknown': 1})
        self.assertEqual(summarize(load_records(self.path, run_id, second))['correct'], 0)
        selected = filter_records(rows, model='a', language='en', strategy='direct', case_id='extract-01')
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]['model'], 'a')
        self.assertEqual((selected[0]['usage_present'], selected[0]['input_tokens']), (0, None))
        with self.assertRaises(DashboardDataError):
            summarize(rows + load_records(self.path, run_id, second))

    def test_export_preserves_metadata_null_and_untrusted_text(self):
        run_id, batch, _ = self.create_records()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('UPDATE attempts SET raw_response=? WHERE id=1', ('<script>alert(1)</script>',))
            db.commit()
        rows = load_records(self.path, run_id, batch)
        exported = json.loads(export_json(rows, run_id=run_id, batch_id=batch, filters=FILTERS))['records']
        self.assertEqual(exported[0]['raw_response'], '<script>alert(1)</script>')
        for key in ('run_id', 'batch_id', 'model', 'case_id', 'benchmark_version', 'case_version',
                    'template_id', 'template_version', 'settings_json', 'prompt', 'scoring_rule',
                    'evaluated_at_utc', 'evaluation_status', 'simulated', 'input_tokens'):
            self.assertIn(key, exported[0])
        self.assertIsNone(exported[0]['input_tokens'])

    def test_missing_batch_and_unevaluated_attempts(self):
        run_id, batch, _ = self.create_records()
        with self.assertRaises(DashboardDataError):
            load_records(self.path, run_id, 'missing')
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('DELETE FROM evaluations WHERE batch_id=? AND attempt_id=2', (batch,))
            db.commit()
        rows = load_records(self.path, run_id, batch)
        self.assertEqual(rows[1]['evaluation_status'], 'not_evaluated')
        self.assertEqual(summarize(rows)['not_evaluated'], 1)
        self.assertEqual(summarize(rows)['provider_failures'], 1)

    def test_unscorable_and_missing_values_are_not_counted_as_scored(self):
        run_id, batch, _ = self.create_records()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE evaluations SET status='unscorable', correct=NULL, format_valid=NULL WHERE batch_id=? AND attempt_id=1", (batch,))
            db.execute('UPDATE attempts SET latency_ms=NULL, usage_present=NULL WHERE id=1')
            db.commit()
        rows = load_records(self.path, run_id, batch)
        stats = summarize(rows)
        self.assertEqual((stats['attempts'], stats['scored'], stats['correct'], stats['unscorable']), (4, 1, 0, 1))
        self.assertIsNone(rows[0]['latency_ms'])
        self.assertIsNone(rows[0]['usage_present'])
        self.assertIsNone(json.loads(export_json(rows, run_id=run_id, batch_id=batch, filters=FILTERS))['records'][0]['latency_ms'])

    def test_export_empty_selection_preserves_context_and_isolation(self):
        run_id, batch, other = self.create_records()
        filters = {'model': 'missing', 'language': None, 'strategy': 'direct', 'case_id': None}
        rows = filter_records(load_records(self.path, run_id, batch), **filters)
        exported = json.loads(export_json(rows, run_id=run_id, batch_id=batch, filters=filters))
        self.assertEqual(exported, {'run_id': run_id, 'batch_id': batch, 'purpose': None, 'filters': filters, 'records': []})
        with self.assertRaises(DashboardDataError):
            export_json(load_records(self.path, run_id, other), run_id=run_id, batch_id=batch, filters=FILTERS)

    def test_invalid_export_data_has_clear_error(self):
        run_id, batch, _ = self.create_records()
        rows = load_records(self.path, run_id, batch)
        for value in (float('nan'), float('inf'), object()):
            with self.subTest(value=type(value).__name__):
                altered = [dict(rows[0], latency_ms=value)]
                with self.assertRaisesRegex(DashboardDataError, 'non-finite or unsupported'):
                    export_json(altered, run_id=run_id, batch_id=batch, filters=FILTERS)

    def test_error_metadata_retained_without_raw_error(self):
        run_id, batch, _ = self.create_records()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE attempts SET error_code='authentication', error_message='Key rejected', raw_error=NULL WHERE id=2")
            db.commit()
        row = load_records(self.path, run_id, batch)[1]
        self.assertEqual((row['error_code'], row['error_message'], row['raw_error']),
                         ('authentication', 'Key rejected', None))

    def test_missing_empty_and_incompatible_databases(self):
        with self.assertRaises(DashboardDataError):
            list_runs(self.path)
        self.assertFalse(self.path.exists())
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('CREATE TABLE attempts (id INTEGER)')
            db.commit()
        with self.assertRaises(DashboardDataError):
            list_runs(self.path)
        empty = Path(self.temp.name) / 'empty.sqlite3'
        with closing(sqlite3.connect(empty)):
            pass
        with self.assertRaises(DashboardDataError):
            list_runs(empty)
        plan = plan_experiment(case_ids=['extract-01'], languages=['en'], strategies=['direct'],
                               provider='fake', model_ids=['a'], settings={})
        path = Path(self.temp.name) / 'no_evaluations.sqlite3'
        run_id = run_experiment(plan, path, request_limit=1)
        self.assertEqual(list_batches(path, run_id), [])
        with closing(sqlite3.connect(path)) as db:
            db.execute('CREATE TABLE evaluations (id INTEGER)')
            db.commit()
        with self.assertRaises(DashboardDataError):
            list_batches(path, run_id)


if __name__ == '__main__':
    unittest.main()
