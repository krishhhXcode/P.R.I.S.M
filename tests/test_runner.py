"""Offline tests for planning, fake execution and SQLite persistence."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from prism.groq_provider import GroqProvider
from prism.providers import FakeProvider, ProviderError, TokenUsage
from prism.runner import ROOT, inspect_attempts, plan_experiment, run_experiment


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'attempts.sqlite3'
        self.kwargs = dict(case_ids=['extract-01'], languages=['en'], strategies=['direct'],
                           provider='fake', model_ids=['model-a'], settings={'temperature': 0.0})

    def plan(self, **overrides):
        return plan_experiment(**(self.kwargs | overrides))

    def test_matrix_count_and_rendering_without_answer_insertion(self):
        benchmark = json.loads((ROOT / 'data/benchmark/cases.v1.json').read_text(encoding='utf-8'))
        for case in benchmark['cases']:
            case['expected_answer'] = 'EXPECTED_SENTINEL_' + case['id']
        path = Path(self.temp.name) / 'cases.json'
        path.write_text(json.dumps(benchmark, ensure_ascii=False), encoding='utf-8')
        templates = json.loads((ROOT / 'data/prompts/templates.v1.json').read_text(encoding='utf-8'))
        cases = {case['id']: case for case in benchmark['cases']}
        wrappers = {(item['language'], item['strategy']): item for item in templates['templates']}
        plan = self.plan(case_ids=['extract-01', 'extract-02'], languages=['en', 'hi', 'hinglish'],
                         strategies=['direct', 'structured'], model_ids=['model-a', 'model-b'],
                         benchmark_path=path)
        self.assertEqual(plan.request_count, 24)
        for attempt in plan.attempts:
            with self.subTest(case=attempt.case_id, language=attempt.language,
                              strategy=attempt.strategy, model=attempt.request.model):
                case = cases[attempt.case_id]
                wrapper = wrappers[(attempt.language, attempt.strategy)]
                self.assertEqual(attempt.request.prompt, wrapper['template'].format(
                    task=case['task'][attempt.language], source=case['source']))
                for item in benchmark['cases']:
                    self.assertNotIn(item['expected_answer'], attempt.request.prompt)
                self.assertEqual((attempt.case_version, attempt.template_version), ('1.0', '1.0'))
        self.assertFalse(self.database.exists())

    def test_selection_and_limit_are_validated_before_execution(self):
        for overrides in ({'case_ids': ['unknown']}, {'languages': ['unknown']},
                          {'strategies': ['unknown']}, {'model_ids': []},
                          {'model_ids': ['a', 'a']}, {'settings': {'secret': 'x'}},
                          {'provider': 'unknown'}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.plan(**overrides)
        plan = self.plan(model_ids=['a', 'b'])
        with self.assertRaises(ValueError):
            run_experiment(plan, self.database, request_limit=1)
        self.assertFalse(self.database.exists())
        with self.assertRaises(ValueError):
            run_experiment(self.plan(provider='groq'), self.database, request_limit=1)
        self.assertFalse(self.database.exists())

    def test_success_and_missing_usage_are_persisted_as_simulated(self):
        plan = self.plan()
        run_id = run_experiment(plan, self.database, request_limit=1)
        rows = inspect_attempts(self.database, run_id)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row['status'], row['simulated'], row['raw_response']), ('success', 1, 'FAKE RESPONSE'))
        self.assertEqual((row['usage_present'], row['input_tokens'], row['output_tokens']), (0, None, None))
        self.assertEqual((row['case_id'], row['language'], row['strategy'], row['provider'], row['model']),
                         ('extract-01', 'en', 'direct', 'fake', 'model-a'))
        self.assertEqual(row['prompt'], plan.attempts[0].request.prompt)
        self.assertEqual(json.loads(row['settings_json']), {'temperature': 0.0})
        self.assertTrue(row['timestamp_utc'])
        self.assertEqual((row['benchmark_version'], row['case_version'], row['template_version']), ('1.0', '1.0', '1.0'))

    def test_provider_error_and_optional_usage_are_persisted(self):
        error = ProviderError('fake_error', 'simulated failure', 'raw error detail')
        fake = FakeProvider(None, error=error, usage=TokenUsage(input_tokens=5))
        run_id = run_experiment(self.plan(), self.database, request_limit=1, provider=fake)
        row = inspect_attempts(self.database, run_id)[0]
        self.assertEqual((row['status'], row['raw_response'], row['error_code'], row['raw_error']),
                         ('error', None, 'fake_error', 'raw error detail'))
        self.assertEqual((row['simulated'], row['usage_present'], row['input_tokens'], row['output_tokens']),
                         (1, 1, 5, None))

    def test_groq_stops_after_auth_rate_limit_or_cloudflare_error(self):
        responses = [(401, '{"error":"unauthorized"}', 'authentication'),
                     (429, '{"error":"limited"}', 'rate_limit'),
                     (403, '<title>Cloudflare</title> Error 1010', 'cloudflare_1010')]
        success = json.dumps({'choices': [{'message': {'content': 'previous'}}]})
        for status, body, code in responses:
            with self.subTest(code=code):
                calls = []
                def transport(*args):
                    calls.append(1)
                    return (200, success) if len(calls) == 1 else (status, body)
                database = Path(self.temp.name) / (code + '.sqlite3')
                plan = self.plan(provider='groq', model_ids=['a', 'b', 'c'])
                with patch.dict('os.environ', {'GROQ_API_KEY': 'mock-key'}):
                    run_id = run_experiment(plan, database, request_limit=3,
                                            provider=GroqProvider(transport=transport))
                rows = inspect_attempts(database, run_id)
                self.assertEqual(len(calls), 2)
                self.assertEqual([row['status'] for row in rows], ['success', 'error'])
                self.assertEqual(rows[0]['raw_response'], 'previous')
                self.assertEqual(rows[1]['error_code'], code)
                self.assertEqual(rows[1]['raw_error'], body)
                self.assertEqual([row['simulated'] for row in rows], [0, 0])

    def test_interrupted_attempt_has_unknown_provenance(self):
        class Interrupt:
            def generate(self, request):
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            run_experiment(self.plan(), self.database, request_limit=1, provider=Interrupt())
        with closing(sqlite3.connect(self.database)) as db:
            status, simulated = db.execute('SELECT status, simulated FROM attempts').fetchone()
        self.assertEqual(status, 'started')
        self.assertIsNone(simulated)

    def test_saved_case_and_version_resolve_expected_answer_externally(self):
        run_id = run_experiment(self.plan(), self.database, request_limit=1)
        row = inspect_attempts(self.database, run_id)[0]
        benchmark = json.loads((ROOT / 'data/benchmark/cases.v1.json').read_text(encoding='utf-8'))
        self.assertEqual(row['benchmark_version'], benchmark['schema_version'])
        case = next(item for item in benchmark['cases'] if item['id'] == row['case_id'])
        self.assertEqual(row['case_version'], case['version'])
        self.assertEqual(case['expected_answer'], 'Cedar')
        self.assertNotIn('expected_answer', row)

    def test_prior_success_survives_later_provider_exception(self):
        class FailSecond:
            def __init__(self):
                self.calls = 0
            def generate(self, request):
                self.calls += 1
                if self.calls == 2:
                    raise RuntimeError('private detail must not be persisted')
                return FakeProvider('first').generate(request)
        provider = FailSecond()
        run_id = run_experiment(self.plan(model_ids=['a', 'b', 'c']), self.database,
                                request_limit=3, provider=provider)
        rows = inspect_attempts(self.database, run_id)
        self.assertEqual([row['status'] for row in rows], ['success', 'error'])
        self.assertEqual(rows[0]['raw_response'], 'first')
        self.assertEqual(rows[1]['error_code'], 'provider_exception')
        self.assertEqual(rows[1]['error_message'], 'RuntimeError')
        self.assertEqual(rows[0]['simulated'], 1)
        self.assertIsNone(rows[1]['simulated'])
        self.assertIsNone(rows[1]['raw_error'])
        self.assertEqual(provider.calls, 2)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM attempts').fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
