"""Offline full-pilot executor tests; no real provider or time sleeps."""

import contextlib
import io
import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from prism.full_pilot import _outcome, create_manifest, execute, inspect_manifest, main, status
from prism.evaluation import evaluate_run
from prism.groq_provider import GroqProvider
from prism.providers import TokenUsage
from prism.pilot_dry_run import build_dry_run
from prism.providers import FakeProvider, ProviderError, ProviderRequest, ProviderResponse
from prism.runner import ExperimentPlan, PlannedAttempt


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []
    def monotonic(self):
        return self.now
    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def fake_plan():
    plan, _, _ = build_dry_run()
    return ExperimentPlan(tuple(PlannedAttempt(a.case_id, a.benchmark_version, a.case_version,
        a.template_id, a.template_version, a.language, a.strategy,
        ProviderRequest('fake', a.request.model, a.request.prompt, a.request.settings)) for a in plan.attempts))


class ExecutorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'pilot.sqlite3'
        self.plan = fake_plan()
        self.run_id = create_manifest(self.path, self.plan)
        self.clock = FakeClock()

    def run_executor(self, provider=None, **kwargs):
        options = dict(execute=True, total_cap=3, per_model_cap=2,
                       monotonic=self.clock.monotonic, sleep=self.clock.sleep)
        options.update(kwargs)
        return execute(self.path, provider or FakeProvider(), **options)

    def test_manifest_complete_unique_and_no_overwrite(self):
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM pilot_manifest').fetchone()[0], 144)
            self.assertEqual(db.execute('SELECT purpose FROM run_metadata').fetchone()[0], 'm6_full_pilot')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0], 0)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute('''INSERT INTO pilot_manifest (run_id,case_id,benchmark_version,case_version,
                    template_id,template_version,language,strategy,provider,model,settings_json,prompt)
                    SELECT run_id,case_id,benchmark_version,case_version,template_id,template_version,
                    language,strategy,provider,model,settings_json,prompt FROM pilot_manifest LIMIT 1''')
        with self.assertRaises(FileExistsError):
            create_manifest(self.path, self.plan)

    def test_caps_pacing_and_explicit_continuation(self):
        times = []
        class Observed:
            def generate(inner, request):
                times.append(self.clock.monotonic())
                with closing(sqlite3.connect(self.path)) as db:
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM pilot_manifest').fetchone()[0], 144)
                return FakeProvider('ok').generate(request)
        result = self.run_executor(Observed())
        self.assertEqual(result['attempted_total'], 3)
        self.assertEqual(times, [7.0, 14.0, 21.0])
        self.assertEqual(result['states'], {'planned': 141, 'success': 3})
        self.assertTrue(all(n <= 2 for n in result['attempts_per_model'].values()))
        with self.assertRaisesRegex(ValueError, 'continuation'):
            self.run_executor()
        result = self.run_executor(continuation=True, total_cap=4, per_model_cap=2)
        self.assertEqual(result['attempted_total'], 4)
        self.assertEqual(self.clock.sleeps[-1], 7.0)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(DISTINCT attempt_id) FROM pilot_manifest WHERE attempt_id IS NOT NULL').fetchone()[0], 4)

    def test_stop_on_error_keeps_raw_metadata_and_no_retries(self):
        calls = []
        class FailSecond:
            def generate(inner, request):
                calls.append(request)
                if len(calls) == 1:
                    return FakeProvider('first').generate(request)
                return FakeProvider(None, error=ProviderError('rate_limit', 'limited', 'raw')).generate(request)
        result = self.run_executor(FailSecond(), total_cap=10, per_model_cap=10)
        self.assertEqual((len(calls), result['attempted_total']), (2, 2))
        self.assertEqual(result['states'], {'planned': 142, 'success': 1, 'error': 1})
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute('SELECT status,raw_response,error_code,raw_error FROM attempts ORDER BY id').fetchall()
        self.assertEqual(rows, [('success','first',None,None), ('error',None,'rate_limit','raw')])

    def test_interrupt_is_ambiguous_and_not_resent(self):
        called = []
        class Interrupt:
            def generate(inner, request):
                called.append(request.model)
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_executor(Interrupt(), total_cap=2)
        self.assertEqual(status(self.path)['states'], {'planned': 143, 'started': 1})
        ambiguous = inspect_manifest(self.path)[0]
        self.assertIsNotNone(ambiguous['started_at_utc'])
        self.assertIsNone(ambiguous['completed_at_utc'])
        result = self.run_executor(continuation=True, total_cap=2)
        self.assertEqual(result['states'], {'planned': 142, 'started': 1, 'success': 1})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM pilot_manifest WHERE status='started'").fetchone()[0], 1)

    def test_lock_prevents_concurrent_executor(self):
        entered = threading.Event()
        release = threading.Event()
        failures = []
        class Blocking:
            def generate(inner, request):
                entered.set()
                if not release.wait(5):
                    raise TimeoutError()
                return FakeProvider().generate(request)
        def worker():
            try:
                self.run_executor(Blocking(), total_cap=1)
            except BaseException as exc:
                failures.append(exc)
        thread = threading.Thread(target=worker)
        thread.start()
        self.assertTrue(entered.wait(5))
        try:
            with self.assertRaisesRegex(RuntimeError, 'executor lock'):
                self.run_executor(total_cap=1)
        finally:
            release.set()
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(status(self.path)['attempted_total'], 1)

    def test_caps_confirmations_and_secret_free_exceptions(self):
        for options in ({'total_cap':145}, {'total_cap':0}, {'per_model_cap':73},
                        {'rpm':11}, {'interval':6}, {'execute':False}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.run_executor(**options)
        class SecretError:
            def generate(inner, request):
                raise RuntimeError('sensitive-private-value')
        with contextlib.redirect_stdout(io.StringIO()) as output:
            result = self.run_executor(SecretError(), total_cap=1)
        self.assertNotIn('sensitive-private-value', output.getvalue())
        self.assertNotIn('sensitive-private-value', repr(result))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT error_code,error_message,raw_error FROM attempts').fetchone(),
                             ('provider_exception','RuntimeError',None))

    def test_storage_failure_leaves_started_attempt_ambiguous(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER reject_success BEFORE UPDATE ON attempts
                WHEN NEW.status='success' BEGIN SELECT RAISE(ABORT, 'simulated storage error'); END""")
            db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.run_executor(total_cap=1)
        result = status(self.path)
        self.assertEqual(result['states'], {'planned': 143, 'started': 1})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT status FROM attempts').fetchone()[0], 'started')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM pilot_executor_lock').fetchone()[0], 0)

    def test_duplicate_plan_is_rejected_before_database_creation(self):
        duplicate = ExperimentPlan(self.plan.attempts[:-1] + (self.plan.attempts[0],))
        path = Path(self.tmp.name) / 'duplicate.sqlite3'
        with self.assertRaises(ValueError):
            create_manifest(path, duplicate)
        self.assertFalse(path.exists())

    def test_persistent_lease_refuses_concurrent_or_stale_executor(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("INSERT INTO pilot_executor_lock VALUES (1, 'held')")
            db.commit()
        with self.assertRaisesRegex(RuntimeError, 'lease exists'):
            self.run_executor(total_cap=1)
        self.assertEqual(status(self.path)['attempted_total'], 0)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT owner FROM pilot_executor_lock').fetchone()[0], 'held')

    def test_returned_reason_usage_and_evaluation_are_preserved(self):
        class Response:
            def generate(inner, request):
                return ProviderResponse(request, 'success', '{"answer":"Cedar"}', 12.0,
                    usage=TokenUsage(4, 256), simulated=True, finish_reason='length')
        result = self.run_executor(Response(), total_cap=1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT raw_response, finish_reason, input_tokens, output_tokens, latency_ms FROM attempts').fetchone(),
                             ('{"answer":"Cedar"}', 'length', 4, 256, 12.0))
        item = inspect_manifest(self.path)[0]
        self.assertIsNotNone(item['started_at_utc'])
        self.assertIsNotNone(item['completed_at_utc'])
        evaluated = evaluate_run(self.path, result['run_id'])
        self.assertEqual(len(evaluated), 1)
        self.assertTrue(evaluated[0]['correct'])
        self.assertEqual(evaluated[0]['simulated'], 1)

    def test_real_provider_attestations_are_required_before_calls(self):
        plan, _, _ = build_dry_run()
        database = Path(self.tmp.name) / 'groq.sqlite3'
        create_manifest(database, plan)
        with patch.object(GroqProvider, 'generate', side_effect=AssertionError('should not call')) as mocked:
            for checks in ({}, {'confirm_free': True, 'confirm_quota': True},
                           {'confirm_free': True, 'confirm_quota': True, 'confirm_finish': 'yes'}):
                with self.subTest(checks=checks), self.assertRaises(ValueError):
                    execute(database, GroqProvider(), execute=True, total_cap=1, per_model_cap=1,
                            monotonic=self.clock.monotonic, sleep=self.clock.sleep, **checks)
            self.assertEqual(mocked.call_count, 0)
        self.assertEqual(status(database)['attempted_total'], 0)

    def test_custom_model_cli_and_mocked_groq_real_provenance(self):
        database = Path(self.tmp.name) / 'custom.sqlite3'
        calls = []
        def transport(url, body, key):
            calls.append(json.loads(body)['model'])
            return 200, json.dumps({'choices': [{'message': {'content': 'raw'}, 'finish_reason': 'stop'}],
                                    'usage': {'prompt_tokens': 2, 'completion_tokens': 3}})
        factory = lambda: GroqProvider(transport=transport)
        args = ['--execute', '--database', str(database), '--model-a', ' custom-a ', '--model-b', 'custom-b',
                '--total-cap', '2', '--per-model-cap', '1', '--confirm-free', '--confirm-quota', '--confirm-finish-check']
        with contextlib.redirect_stdout(io.StringIO()) as output, patch('prism.groq_provider.os.environ.get', return_value='mock-key'):
            code = main(args, monotonic=self.clock.monotonic, sleep=self.clock.sleep, provider_factory=factory)
        self.assertEqual(code, 3)
        self.assertIn('Partial / cap reached', output.getvalue())
        self.assertIn('custom-a', output.getvalue())
        self.assertIn('custom-b', output.getvalue())
        self.assertNotIn('mock-key', output.getvalue())
        self.assertEqual(calls, ['custom-a', 'custom-b'])
        with closing(sqlite3.connect(database)) as db:
            self.assertEqual(db.execute('SELECT model, simulated, finish_reason FROM attempts ORDER BY id').fetchall(),
                             [('custom-a', 0, 'stop'), ('custom-b', 0, 'stop')])
        before = database.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()) as inspect_output:
            self.assertEqual(main(['--continue-run', '--database', str(database)]), 0)
        self.assertIn('custom-a', inspect_output.getvalue())
        self.assertIn('custom-b', inspect_output.getvalue())
        self.assertIn('attempts_per_model', inspect_output.getvalue())
        self.assertNotIn('openai/gpt-oss-20b', inspect_output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as mismatch:
            self.assertEqual(main(['--continue-run', '--database', str(database), '--model-a', 'wrong']), 2)
        self.assertIn('custom-a', mismatch.getvalue())
        self.assertIn('conflicts with the saved manifest', mismatch.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--continue-run', '--execute', '--database', str(database),
                '--model-b', 'wrong', '--total-cap', '4', '--per-model-cap', '2',
                '--confirm-free', '--confirm-quota', '--confirm-finish-check'],
                monotonic=self.clock.monotonic, sleep=self.clock.sleep, provider_factory=factory), 2)
        self.assertEqual(database.read_bytes(), before)
        self.assertEqual(len(calls), 2)

    def test_exception_latency_is_recorded_without_exception_text(self):
        class TimedFailure:
            def generate(inner, request):
                self.clock.now += 0.375
                raise RuntimeError('private exception content')
        result = self.run_executor(TimedFailure(), total_cap=1)
        self.assertEqual(result['states'], {'planned': 143, 'error': 1})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT latency_ms, error_message, raw_error FROM attempts').fetchone(),
                             (375.0, 'RuntimeError', None))

    def test_cli_failure_and_ambiguous_exit_behavior(self):
        database = Path(self.tmp.name) / 'failed.sqlite3'
        calls = []
        def transport(*args):
            calls.append(1)
            return 429, '{"error":"limited"}'
        args = ['--execute', '--database', str(database), '--total-cap', '3', '--per-model-cap', '2',
                '--confirm-free', '--confirm-quota', '--confirm-finish-check']
        with contextlib.redirect_stdout(io.StringIO()) as output, patch('prism.groq_provider.os.environ.get', return_value='mock-key'):
            code = main(args, monotonic=self.clock.monotonic, sleep=self.clock.sleep,
                        provider_factory=lambda: GroqProvider(transport=transport))
        self.assertEqual(code, 2)
        self.assertIn('Failed:', output.getvalue())
        self.assertEqual(len(calls), 1)
        class Interrupt:
            def generate(inner, request):
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_executor(Interrupt(), total_cap=1)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = main(['--continue-run', '--execute', '--database', str(self.path), '--total-cap', '1',
                         '--per-model-cap', '1', '--confirm-free', '--confirm-quota', '--confirm-finish-check'],
                        monotonic=self.clock.monotonic, sleep=self.clock.sleep, provider_factory=FakeProvider)
        self.assertEqual(code, 4)
        self.assertIn('Ambiguous:', output.getvalue())

    def test_custom_model_dry_run_does_not_create_database(self):
        database = Path(self.tmp.name) / 'dry.sqlite3'
        with contextlib.redirect_stdout(io.StringIO()) as output, patch('sqlite3.connect', side_effect=AssertionError('database used')):
            self.assertEqual(main(['--database', str(database), '--model-a', 'custom-a', '--model-b', 'custom-b']), 0)
        self.assertIn('custom-a', output.getvalue())
        self.assertIn('custom-b', output.getvalue())
        self.assertFalse(database.exists())

    def test_cli_validation_and_complete_classification(self):
        target = Path(self.tmp.name) / 'must-not-exist.sqlite3'
        for args in (['--model-a', ' '], ['--model-a', 'same', '--model-b', 'same'],
                     ['--execute', '--database', str(target)],
                     ['--execute', '--database', str(target), '--total-cap', '145', '--per-model-cap', '72',
                      '--confirm-free', '--confirm-quota', '--confirm-finish-check'],
                     ['--continue-run', '--database', str(target)]):
            with self.subTest(args=args), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(args), 2)
        self.assertFalse(target.exists())
        complete = {'states': {'success': 144}, 'planned_total': 144, 'attempted_total': 144,
                    'attempts_per_model': {'a': 72, 'b': 72}, 'planned_per_model': {'a': 72, 'b': 72}}
        self.assertEqual(_outcome(complete), 'complete')
        self.assertEqual(_outcome(complete | {'states': {'success': 143, 'planned': 1}}), 'partial_cap_reached')
        self.assertEqual(_outcome(complete | {'states': {'success': 143, 'error': 1}}), 'failed')
        self.assertEqual(_outcome(complete | {'states': {'success': 143, 'started': 1}}), 'ambiguous')

    def test_dry_run_has_no_database_or_provider_access(self):
        with contextlib.redirect_stdout(io.StringIO()) as output, \
             patch('sqlite3.connect', side_effect=AssertionError('database used')), \
             patch('prism.groq_provider.GroqProvider.generate', side_effect=AssertionError('network used')):
            self.assertEqual(main([]), 0)
        self.assertIn('Dry run only', output.getvalue())
        self.assertNotIn('sensitive-private-value', output.getvalue())


if __name__ == '__main__':
    unittest.main()
