"""Finish-reason behavior with mock providers and temporary databases."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from prism.dashboard_data import export_json, list_batches, load_records
from prism.evaluation import evaluate_run
from prism.groq_provider import GroqProvider
from prism.runner import _SCHEMA, inspect_attempts, plan_experiment, run_experiment


class FinishReasonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'attempts.sqlite3'

    def plan(self, provider='groq', count=3):
        return plan_experiment(case_ids=['extract-01'], languages=['en'], strategies=['direct'],
                               provider=provider, model_ids=[f'model-{i}' for i in range(count)], settings={})

    def test_finish_reason_round_trip_and_missing_usage(self):
        reasons = iter(['stop', 'length', None])
        def transport(*args):
            reason = next(reasons)
            choice = {'message': {'content': '{"answer":"Cedar"}'}}
            if reason is not None:
                choice['finish_reason'] = reason
            return 200, json.dumps({'choices': [choice], 'usage': {'prompt_tokens': 4, 'completion_tokens': 2}})
        with patch('prism.groq_provider.os.environ.get', return_value='fake-key'):
            run_id = run_experiment(self.plan(), self.database, request_limit=3,
                                    provider=GroqProvider(transport=transport))
        attempts = inspect_attempts(self.database, run_id)
        self.assertEqual([row['finish_reason'] for row in attempts], ['stop', 'length', None])
        self.assertEqual([row['raw_response'] for row in attempts], ['{"answer":"Cedar"}'] * 3)
        self.assertEqual([row['output_tokens'] for row in attempts], [2, 2, 2])
        evaluate_run(self.database, run_id)
        batch = list_batches(self.database, run_id)[0]['batch_id']
        rows = load_records(self.database, run_id, batch)
        self.assertEqual([row['finish_reason'] for row in rows], ['stop', 'length', None])
        filters = {'model': None, 'language': None, 'strategy': None, 'case_id': None}
        export = json.loads(export_json(rows, run_id=run_id, batch_id=batch, filters=filters))
        self.assertEqual([row['finish_reason'] for row in export['records']], ['stop', 'length', None])
        self.assertTrue(all(row['correct'] == 1 for row in rows))

    def test_missing_finish_reason_and_usage_remain_unknown(self):
        body = json.dumps({'choices': [{'message': {'content': 'partial'}}]})
        with patch('prism.groq_provider.os.environ.get', return_value='fake-key'):
            result = GroqProvider(transport=lambda *_: (200, body)).generate(self.plan(count=1).attempts[0].request)
        self.assertEqual(result.raw_response, 'partial')
        self.assertIsNone(result.finish_reason)
        self.assertIsNone(result.usage)

    def test_old_database_is_readable_but_refuses_new_writes(self):
        old_schema = _SCHEMA.replace('simulated INTEGER, finish_reason TEXT', 'simulated INTEGER')
        with closing(sqlite3.connect(self.database)) as db:
            db.execute(old_schema)
            db.execute('''INSERT INTO attempts (run_id, timestamp_utc, benchmark_version, case_id, case_version,
                template_id, template_version, language, strategy, provider, model, settings_json, prompt, status,
                raw_response, simulated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                ('legacy', '2026-01-01', '1.0', 'extract-01', '1.0', 'en-direct-v1', '1.0',
                 'en', 'direct', 'fake', 'old-model', '{}', 'prompt', 'success', '{"answer":"Cedar"}', 1))
            db.commit()
        evaluate_run(self.database, 'legacy')
        batch = list_batches(self.database, 'legacy')[0]['batch_id']
        before = self.database.read_bytes()
        self.assertIsNone(inspect_attempts(self.database, 'legacy')[0]['finish_reason'])
        self.assertIsNone(load_records(self.database, 'legacy', batch)[0]['finish_reason'])
        with self.assertRaisesRegex(ValueError, 'legacy attempts schema'):
            run_experiment(self.plan(provider='fake', count=1), self.database, request_limit=1)
        self.assertEqual(self.database.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
