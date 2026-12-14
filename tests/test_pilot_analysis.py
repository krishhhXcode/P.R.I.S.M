"""Focused checks for offline analysis, discrepancies and denominators."""

import itertools
import io
import os
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from prism.evaluation import evaluate_run
from prism.full_pilot import create_manifest, execute
from prism.pilot_analysis import _observation, _protected_output, analyze, group_summaries, main, summarize, validate_matrix
from prism.providers import FakeProvider, ProviderRequest
from prism.runner import ExperimentPlan, PlannedAttempt
from prism.pilot_dry_run import build_dry_run


class AnalysisTests(unittest.TestCase):
    def test_observation_searches_answer_value_not_json_key(self):
        row = {'evaluation_status': 'wrong_answer', 'raw_response': '{"answer":"other"}'}
        self.assertEqual(_observation(row, 'answer'), 'other non-correct evaluated response')
        row['raw_response'] = '{"answer":"At 09:00"}'
        self.assertEqual(_observation(row, '09:00'),
                         'valid JSON answer contains expected text within a longer or different string')

    def test_output_protects_database_benchmark_and_prompt_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            benchmark = root / 'data/benchmark/cases.v1.json'
            templates = root / 'data/prompts/templates.v1.json'
            database = root / 'pilot.sqlite3'
            for path in (benchmark, templates, database):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('original', encoding='utf-8')
            with patch('prism.pilot_analysis.ROOT', root):
                for path in (database, benchmark, templates):
                    self.assertTrue(_protected_output(path, database))
                    with patch('prism.pilot_analysis.analyze') as analyze_mock, redirect_stderr(io.StringIO()):
                        with self.assertRaises(SystemExit):
                            main(['--database', str(database), '--run-id', 'r', '--batch-id', 'b', '--output', str(path)])
                        analyze_mock.assert_not_called()
                    self.assertEqual(path.read_text(encoding='utf-8'), 'original')
                self.assertFalse(_protected_output(root / 'summary.json', database))
                alias = root / 'alias.json'
                try:
                    os.link(templates, alias)
                except OSError:
                    pass  # Hard links are unavailable on some filesystems.
                else:
                    self.assertTrue(_protected_output(alias, database))

    def test_grouping_and_missing_denominators(self):
        rows = [dict(model='a', language='en', status='success', evaluation_status='correct', correct=1,
                     format_valid=1, finish_reason='stop', input_tokens=4, output_tokens=None,
                     latency_ms=10.0, raw_response='ok', usage_present=1),
                dict(model='a', language='hi', status='error', evaluation_status='provider_failure', correct=None,
                     format_valid=None, finish_reason=None, input_tokens=None, output_tokens=None,
                     latency_ms=None, raw_response=None, usage_present=None),
                dict(model='b', language='en', status='success', evaluation_status=None, correct=None,
                     format_valid=None, finish_reason='length', input_tokens=6, output_tokens=3,
                     latency_ms=20.0, raw_response='partial', usage_present=1)]
        result = summarize(rows)
        self.assertEqual((result['attempts'], result['evaluated'], result['scored'], result['correct']), (3, 2, 1, 1))
        self.assertEqual((result['provider_failures'], result['missing_evaluation'], result['missing_response']), (1, 1, 1))
        self.assertEqual((result['strict_json_parse_assessed'], result['strict_json_parse_valid'], result['strict_json_parse_invalid']), (2, 0, 2))
        self.assertEqual((result['usage_reported'], result['usage_missing_or_unknown']), (2, 1))
        self.assertEqual((result['input_tokens']['available'], result['input_tokens']['missing']), (2, 1))
        self.assertEqual((result['output_tokens']['available'], result['output_tokens']['missing']), (1, 2))
        groups = group_summaries(rows, ('model', 'language'))
        self.assertEqual(len(groups), 3)
        self.assertEqual(sum(item['attempts'] for item in groups), 3)
        self.assertEqual(sum(item['correct'] for item in groups), 1)

    def test_json_parse_validity_is_distinct_from_answer_format(self):
        row = dict(status='success', raw_response='{"answer":"Cedar","extra":1}', evaluation_status='invalid_structure',
                   correct=0, format_valid=0, usage_present=None, input_tokens=None, output_tokens=None, latency_ms=None)
        result = summarize([row])
        self.assertEqual((result['strict_json_parse_valid'], result['format_valid'], result['correct']), (1, 0, 0))

    def test_duplicate_and_missing_records_are_reported(self):
        cases = {f'c{i}': {'version': '1.0'} for i in range(12)}
        fields = dict(provider='fake', benchmark_version='1.0', case_version='1.0', template_id='t',
                      template_version='1.0', settings_json='{}', prompt='p', status='success')
        manifest = []
        attempts = []
        evaluations = []
        for index, (case, lang, strategy, model) in enumerate(itertools.product(cases, ('en', 'hi', 'hinglish'), ('direct', 'structured'), ('a', 'b')), 1):
            item = dict(fields, case_id=case, language=lang, strategy=strategy, model=model)
            manifest.append(dict(item, attempt_id=index, repetition=1))
            attempts.append(dict(item, id=index))
            evaluations.append({'attempt_id': index})
        self.assertEqual(validate_matrix(manifest, attempts, evaluations, ('1.0', cases)), [])
        altered_manifest = [dict(item) for item in manifest]
        altered_manifest[0]['repetition'] = 2
        self.assertTrue(any('repetition other than 1' in issue for issue in validate_matrix(altered_manifest, attempts, evaluations, ('1.0', cases))))
        bad_attempts = attempts[:-1] + [attempts[0]]
        bad_evaluations = evaluations[:-1] + [evaluations[0]]
        issues = validate_matrix(manifest, bad_attempts, bad_evaluations, ('1.0', cases))
        self.assertTrue(any('attempts:' in issue and 'duplicate rows=1' in issue for issue in issues))
        self.assertTrue(any('evaluations:' in issue and 'duplicate rows=1' in issue for issue in issues))

    def test_partial_run_is_read_only_and_discrepancies_are_visible(self):
        plan, _, _ = build_dry_run()
        fake = ExperimentPlan(tuple(PlannedAttempt(a.case_id, a.benchmark_version, a.case_version,
            a.template_id, a.template_version, a.language, a.strategy,
            ProviderRequest('fake', a.request.model, a.request.prompt, a.request.settings)) for a in plan.attempts))
        class Clock:
            now = 0.0
            def monotonic(self): return self.now
            def sleep(self, seconds): self.now += seconds
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'sample.sqlite3'
            run_id = create_manifest(db, fake)
            clock = Clock()
            execute(db, FakeProvider('private response'), execute=True, total_cap=1, per_model_cap=1,
                    monotonic=clock.monotonic, sleep=clock.sleep)
            evaluation = evaluate_run(db, run_id)
            before = db.read_bytes()
            report = analyze(db, run_id, evaluation[0]['batch_id'])
            self.assertEqual(db.read_bytes(), before)
            self.assertEqual((report['validation']['planned_manifest_rows'], report['overall']['attempts']), (144, 1))
            self.assertTrue(report['validation']['discrepancies'])
            self.assertNotIn('private response', str(report))


if __name__ == '__main__':
    unittest.main()
