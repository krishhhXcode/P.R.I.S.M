"""Offline M6 plan and fake execution checks; no credentials or network."""

import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from prism.dashboard_data import export_json, list_batches, list_runs, load_records
from prism.groq_provider import GroqProvider
from prism.m6_smoke import MODEL_A, MODEL_B, build_plan, main
from prism.providers import ProviderError, ProviderResponse


class SmokePlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'm6_fake.sqlite3'

    def test_plan_covers_languages_strategies_models_and_cases(self):
        plan = build_plan()
        self.assertEqual(plan.request_count, 6)
        self.assertEqual({a.request.model for a in plan.attempts}, {MODEL_A, MODEL_B})
        self.assertEqual({a.case_id for a in plan.attempts}, {'extract-01', 'qa-03'})
        self.assertEqual({(a.language, a.strategy) for a in plan.attempts},
                         {(lang, strategy) for lang in ('en', 'hi', 'hinglish')
                          for strategy in ('direct', 'structured')})
        for model in (MODEL_A, MODEL_B):
            self.assertEqual({a.language for a in plan.attempts if a.request.model == model}, {'en', 'hi', 'hinglish'})
        self.assertEqual({a.request.provider for a in plan.attempts}, {'fake'})
        self.assertEqual({a.request.settings['max_completion_tokens'] for a in plan.attempts}, {256})

    def test_plan_only_and_real_gate_do_not_create_database_or_contact_provider(self):
        with contextlib.redirect_stdout(io.StringIO()), patch('prism.groq_provider.GroqProvider.generate', side_effect=AssertionError('unexpected call')):
            self.assertEqual(main(['--provider', 'groq', '--database', str(self.database)]), 0)
            self.assertFalse(self.database.exists())
            self.assertEqual(main(['--provider', 'groq', '--execute', '--request-limit', '6', '--database', str(self.database)]), 2)
            self.assertFalse(self.database.exists())
            self.assertEqual(main(['--execute', '--request-limit', '5', '--database', str(self.database)]), 2)
            self.assertFalse(self.database.exists())

    def test_fake_execution_is_simulated_and_existing_database_is_preserved(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(['--execute', '--request-limit', '6', '--database', str(self.database)]), 0)
        self.assertIn('planned requests: 6', output.getvalue())
        self.assertIn('256 (maximum, not predicted usage)', output.getvalue())
        self.assertIn('Finish reasons are not retained', output.getvalue())
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*), MIN(simulated), MAX(simulated) FROM attempts').fetchone(), (6, 1, 1))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM evaluations').fetchone()[0], 6)
            self.assertEqual(db.execute('SELECT purpose FROM run_metadata').fetchone()[0], 'm6_smoke_test')
        before = self.database.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--execute', '--request-limit', '6', '--database', str(self.database)]), 2)
        self.assertEqual(self.database.read_bytes(), before)

    def test_mocked_groq_stops_after_block_and_preserves_attempts(self):
        for code in ('authentication', 'rate_limit', 'cloudflare_1010'):
            with self.subTest(code=code):
                calls = []
                def generate(provider, request):
                    calls.append(request)
                    if len(calls) == 1:
                        return ProviderResponse(request, 'success', '{"answer":"Cedar"}', 0.0)
                    return ProviderResponse(request, 'error', None, 0.0,
                                            error=ProviderError(code, 'mock error'))
                database = Path(self.temp.name) / (code + '.sqlite3')
                output = io.StringIO()
                with contextlib.redirect_stdout(output), patch.object(GroqProvider, 'generate', autospec=True, side_effect=generate):
                    result = main(['--provider', 'groq', '--execute', '--request-limit', '6',
                                   '--confirm-free-plan', '--confirm-quota', '--database', str(database)])
                self.assertEqual(result, 2)
                self.assertEqual(len(calls), 2)
                with closing(sqlite3.connect(database)) as db:
                    self.assertEqual(db.execute('SELECT status, error_code FROM attempts ORDER BY id').fetchall(),
                                     [('success', None), ('error', code)])
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM evaluations').fetchone()[0], 2)
                self.assertIn('incomplete or failed', output.getvalue())

    def test_purpose_survives_rename_and_dashboard_export(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--execute', '--request-limit', '6', '--database', str(self.database)]), 0)
        renamed = Path(self.temp.name) / 'renamed.sqlite3'
        self.database.rename(renamed)
        run_id = list_runs(renamed)[0]['run_id']
        batch = list_batches(renamed, run_id)[0]['batch_id']
        rows = load_records(renamed, run_id, batch)
        self.assertTrue(all(row['run_purpose'] == 'm6_smoke_test' for row in rows))
        filters = {'model': None, 'language': None, 'strategy': None, 'case_id': None}
        data = json.loads(export_json(rows, run_id=run_id, batch_id=batch, filters=filters, purpose='m6_smoke_test'))
        self.assertEqual(data['purpose'], 'm6_smoke_test')
        empty = json.loads(export_json([], run_id=run_id, batch_id=batch, filters=filters, purpose='m6_smoke_test'))
        self.assertEqual((empty['purpose'], empty['records']), ('m6_smoke_test', []))

    def test_existing_database_is_not_migrated_to_add_purpose(self):
        from prism.runner import run_experiment
        with closing(sqlite3.connect(self.database)) as db:
            db.execute('CREATE TABLE old_records (value TEXT)')
            db.execute("INSERT INTO old_records VALUES ('preserve')")
            db.commit()
        before = self.database.read_bytes()
        with self.assertRaisesRegex(ValueError, 'new, empty database'):
            run_experiment(build_plan(), self.database, request_limit=6, purpose='m6_smoke_test')
        self.assertEqual(self.database.read_bytes(), before)

    def test_finish_reason_is_not_retained_and_must_not_be_assumed_complete(self):
        body = json.dumps({'choices': [{'message': {'content': 'partial'}, 'finish_reason': 'length'}]})
        provider = GroqProvider(transport=lambda *_: (200, body))
        with patch('prism.groq_provider.os.environ.get', return_value='fake-key'):
            result = provider.generate(build_plan(provider='groq').attempts[0].request)
        self.assertEqual(result.status, 'success')
        self.assertEqual(result.raw_response, 'partial')
        self.assertFalse(hasattr(result, 'finish_reason'))

    def test_groq_execution_requires_both_attestations(self):
        with contextlib.redirect_stdout(io.StringIO()), patch.object(GroqProvider, 'generate', side_effect=AssertionError('unexpected call')):
            for flags in ([], ['--confirm-free-plan'], ['--confirm-quota']):
                self.assertEqual(main(['--provider', 'groq', '--execute', '--request-limit', '6',
                                       '--database', str(self.database), *flags]), 2)
                self.assertFalse(self.database.exists())

    def test_equal_models_rejected(self):
        for a, b in (('same', 'same'), (' same ', 'same'), (' ', 'valid'), ('valid', '\t')):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                build_plan(model_a=a, model_b=b)
        plan = build_plan(model_a=' model-a ', model_b=' model-b ')
        self.assertEqual({item.request.model for item in plan.attempts}, {'model-a', 'model-b'})


if __name__ == '__main__':
    unittest.main()
