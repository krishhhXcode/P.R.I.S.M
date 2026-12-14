"""Full-pilot planning tests: offline and no databases or provider calls."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from prism.m6_smoke import MODEL_A, MODEL_B
from prism.pilot_dry_run import build_dry_run, main


class PilotDryRunTests(unittest.TestCase):
    def test_exact_matrix_and_versions(self):
        plan, counts, issues = build_dry_run()
        self.assertEqual(plan.request_count, 144)
        self.assertEqual(counts, {MODEL_A: 72, MODEL_B: 72})
        self.assertEqual(len({(a.case_id, a.language, a.strategy, a.request.model) for a in plan.attempts}), 144)
        self.assertEqual({a.benchmark_version for a in plan.attempts}, {'1.0'})
        self.assertEqual({a.case_version for a in plan.attempts}, {'1.0'})
        self.assertEqual({a.template_version for a in plan.attempts}, {'1.0'})
        self.assertEqual({a.request.settings['max_completion_tokens'] for a in plan.attempts}, {256})
        self.assertEqual(len(issues), 3)

    def test_quota_assumptions_are_reported_not_verified(self):
        _, _, issues = build_dry_run(remaining_a=71, remaining_b=72, request_limit=143, per_model_limit=71)
        self.assertEqual(len(issues), 4)
        _, _, no_request_issues = build_dry_run(remaining_a=73, remaining_b=72, verification_model='a')
        self.assertEqual(no_request_issues, [])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--remaining-a', '73', '--remaining-b', '72', '--verification-model', 'a']), 0)
        self.assertIn('BLOCKED:', output.getvalue())
        self.assertIn('not verified', output.getvalue())
        self.assertIn('manifest-backed paced executor exists and was offline-tested', output.getvalue())
        self.assertIn('finish-reason verification and the 144-request pilot were completed', output.getvalue())
        self.assertIn('this dry-run command cannot execute requests', output.getvalue())
        self.assertIn('independently checked current free access', output.getvalue())
        self.assertIn('request and token quotas, plus explicit authorization', output.getvalue())
        self.assertIn('INR 0 budget remains binding', output.getvalue())
        self.assertNotIn('finish-reason live check, safe pacing', output.getvalue())

    def test_limits_and_verification_reserve_are_flagged(self):
        for key, value, text in (('request_limit', 143, 'below 144'), ('request_limit', 145, 'above 144'),
                                 ('per_model_limit', 71, 'below 72'), ('per_model_limit', 73, 'above 72')):
            with self.subTest(key=key, value=value):
                _, _, issues = build_dry_run(**{key: value}, remaining_a=73, remaining_b=72, verification_model='a')
                self.assertTrue(any(text in issue for issue in issues))
        _, _, issues = build_dry_run(daily_limit=71, per_model_limit=72, remaining_a=71, remaining_b=71, verification_model='a')
        self.assertTrue(any('exceeds supplied daily limit' in issue for issue in issues))
        _, _, issues = build_dry_run(remaining_a=72, remaining_b=72)
        self.assertTrue(any('verification model' in issue for issue in issues))
        _, _, issues = build_dry_run(remaining_a=72, remaining_b=72, verification_model='a')
        self.assertTrue(any('below 73' in issue for issue in issues))
        _, _, issues = build_dry_run(remaining_a=72, remaining_b=73, verification_model='b')
        self.assertEqual(issues, [])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            main(['--remaining-a', '72', '--remaining-b', '72'])
        self.assertIn('verification reserve: unknown model', output.getvalue())
        self.assertIn('Hypothetical additional finish-reason', output.getvalue())
        self.assertNotIn('cover the matrix and reserved verification call', output.getvalue())

    def test_invalid_pacing_and_limits_rejected(self):
        for kwargs in ({'interval_seconds': 6}, {'interval_seconds': float('nan')}, {'rpm': 0},
                       {'remaining_a': -1}, {'remaining_a': 101}, {'model_a': ' '},
                       {'model_a': 'same', 'model_b': ' same '}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                build_dry_run(**kwargs)

    def test_default_output_works_with_windows_cp1252_console(self):
        raw = io.BytesIO()
        with io.TextIOWrapper(raw, encoding='cp1252') as output:
            with contextlib.redirect_stdout(output):
                self.assertEqual(main([]), 0)
            output.flush()
            self.assertIn(b'INR 0 budget', raw.getvalue())

    def test_dry_run_does_not_open_database_or_invoke_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            with contextlib.redirect_stdout(io.StringIO()) as output, \
                 patch('sqlite3.connect', side_effect=AssertionError('database access')), \
                 patch('prism.groq_provider.GroqProvider.generate', side_effect=AssertionError('network call')):
                self.assertEqual(main([]), 0)
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertIn('Planned requests: 144', output.getvalue())
            self.assertIn('DRY RUN ONLY', output.getvalue())


if __name__ == '__main__':
    unittest.main()
