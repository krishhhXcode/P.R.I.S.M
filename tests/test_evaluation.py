"""Offline tests for strict scoring and traceable evaluation records."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from prism.evaluation import SCORING_RULE, evaluate_run, read_evaluation_batch, summarize_evaluations
from prism.runner import ROOT, inspect_attempts, plan_experiment, run_experiment


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'test.sqlite3'

    def make_run(self, count):
        plan = plan_experiment(case_ids=['extract-01'], languages=['en'], strategies=['direct'],
                               provider='fake', model_ids=[f'model-{i}' for i in range(count)], settings={})
        return run_experiment(plan, self.db, request_limit=count)

    def update_attempts(self, run_id, samples):
        with closing(sqlite3.connect(self.db)) as db:
            ids = [row[0] for row in db.execute('SELECT id FROM attempts WHERE run_id=? ORDER BY id', (run_id,))]
            for attempt_id, (status, raw) in zip(ids, samples):
                db.execute('UPDATE attempts SET status=?, raw_response=? WHERE id=?', (status, raw, attempt_id))
            db.commit()

    def test_response_outcomes_and_denominators(self):
        samples = [('success', '{"answer":"Cedar"}'),
                   ('success', '{"answer":"Other"}'),
                   ('success', 'not json'),
                   ('success', '{"answer":"Cedar","extra":1}'),
                   ('success', '{"answer":"Cedar","answer":"Cedar"}'),
                   ('success', '{"answer":42}'),
                   ('success', '["Cedar"]'),
                   ('success', '{"answer":"cedar"}'),
                   ('success', '{"answer":"Cedar "}'),
                   ('success', None), ('error', None), ('started', None),
                   ('success', '{"answer":"Cedar"} trailing')]
        run_id = self.make_run(len(samples))
        self.update_attempts(run_id, samples)
        original = inspect_attempts(self.db, run_id)
        results = evaluate_run(self.db, run_id)
        self.assertEqual([r['status'] for r in results],
                         ['correct', 'wrong_answer', 'invalid_json', 'invalid_structure',
                          'duplicate_keys', 'invalid_structure', 'invalid_structure',
                          'wrong_answer', 'wrong_answer', 'missing_response', 'provider_failure',
                          'unfinished', 'invalid_json'])
        self.assertEqual((results[0]['format_valid'], results[0]['correct']), (True, True))
        self.assertEqual((results[1]['format_valid'], results[1]['correct']), (True, False))
        self.assertEqual((results[2]['format_valid'], results[2]['correct']), (False, False))
        self.assertEqual((results[9]['format_valid'], results[9]['correct']), (None, None))
        self.assertEqual(summarize_evaluations(results), {
            'total_attempts': 13, 'status_counts': {'correct': 1, 'wrong_answer': 3,
            'invalid_json': 2, 'invalid_structure': 3, 'duplicate_keys': 1,
            'missing_response': 1, 'provider_failure': 1, 'unfinished': 1},
            'scored_attempts': 10, 'format_assessed_attempts': 10,
            'format_valid_attempts': 4, 'correct_attempts': 1})
        self.assertEqual(inspect_attempts(self.db, run_id), original)
        with closing(sqlite3.connect(self.db)) as db:
            stored = db.execute('SELECT attempt_id, scoring_rule, status, simulated FROM evaluations ORDER BY id').fetchall()
        self.assertEqual(len(stored), len(samples))
        self.assertEqual(stored[0], (original[0]['id'], SCORING_RULE, 'correct', 1))

    def test_benchmark_and_case_version_mismatches_are_unscorable(self):
        run_id = self.make_run(1)
        self.update_attempts(run_id, [('success', '{"answer":"Cedar"}')])
        data = json.loads((ROOT / 'data/benchmark/cases.v1.json').read_text(encoding='utf-8'))
        path = Path(self.temp.name) / 'benchmark.json'
        variants = []
        altered = json.loads(json.dumps(data)); altered['schema_version'] = 'different'; variants.append(altered)
        altered = json.loads(json.dumps(data)); altered['cases'][0]['version'] = 'different'; variants.append(altered)
        altered = json.loads(json.dumps(data)); altered['cases'][0]['scoring'] = 'unknown'; variants.append(altered)
        altered = json.loads(json.dumps(data)); altered['cases'] = []; variants.append(altered)
        altered = json.loads(json.dumps(data)); altered['schema_version'] = ' '; variants.append(altered)
        altered = json.loads(json.dumps(data)); altered['cases'][0]['version'] = ' '; variants.append(altered)
        altered = json.loads(json.dumps(data)); altered['cases'][0]['expected_answer'] = '  '; variants.append(altered)
        for variant in variants:
            with self.subTest(variant=variant):
                path.write_text(json.dumps(variant), encoding='utf-8')
                result = evaluate_run(self.db, run_id, benchmark_path=path)[0]
                self.assertEqual((result['status'], result['correct'], result['format_valid']),
                                 ('unscorable', None, None))
        missing = evaluate_run(self.db, run_id, benchmark_path=Path(self.temp.name) / 'missing.json')[0]
        self.assertEqual(missing['status'], 'unscorable')
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM evaluations').fetchone()[0], 8)

    def test_blank_versions_cannot_match_blank_attempt_labels(self):
        run_id = self.make_run(1)
        self.update_attempts(run_id, [('success', '{"answer":"Cedar"}')])
        data = json.loads((ROOT / 'data/benchmark/cases.v1.json').read_text(encoding='utf-8'))
        path = Path(self.temp.name) / 'blank.json'
        for field in ('benchmark', 'case'):
            with self.subTest(field=field), closing(sqlite3.connect(self.db)) as db:
                copy = json.loads(json.dumps(data))
                if field == 'benchmark':
                    copy['schema_version'] = ' '
                    db.execute("UPDATE attempts SET benchmark_version=' ', case_version='1.0'")
                else:
                    copy['cases'][0]['version'] = ' '
                    db.execute("UPDATE attempts SET benchmark_version='1.0', case_version=' '")
                db.commit()
                path.write_text(json.dumps(copy), encoding='utf-8')
                self.assertEqual(evaluate_run(self.db, run_id, benchmark_path=path)[0]['status'], 'unscorable')

    def test_strict_json_rejects_nested_duplicate_keys_and_non_json_constants(self):
        run_id = self.make_run(2)
        self.update_attempts(run_id, [('success', '{"answer":"Cedar","x":{"a":1,"a":2}}'),
                                      ('success', '{"answer":"Cedar","x":NaN}')])
        self.assertEqual([r['status'] for r in evaluate_run(self.db, run_id)],
                         ['duplicate_keys', 'invalid_json'])

    def test_batches_readback_and_summary_are_separate(self):
        run_id = self.make_run(3)
        self.update_attempts(run_id, [('success', '{"answer":"Cedar"}'),
                                      ('success', '{"answer":"wrong"}'), ('started', None)])
        with closing(sqlite3.connect(self.db)) as db:
            ids = [row[0] for row in db.execute('SELECT id FROM attempts ORDER BY id')]
            db.execute('UPDATE attempts SET simulated=0 WHERE id=?', (ids[0],))
            db.execute('UPDATE attempts SET simulated=NULL WHERE id=?', (ids[2],))
            db.commit()
        before = inspect_attempts(self.db, run_id)
        first = evaluate_run(self.db, run_id)
        second = evaluate_run(self.db, run_id)
        self.assertNotEqual(first[0]['batch_id'], second[0]['batch_id'])
        self.assertEqual(len({row['batch_id'] for row in first}), 1)
        first_saved = read_evaluation_batch(self.db, first[0]['batch_id'])
        second_saved = read_evaluation_batch(self.db, second[0]['batch_id'])
        self.assertEqual([row['simulated'] for row in first_saved], [0, 1, None])
        self.assertEqual(summarize_evaluations(first), summarize_evaluations(first_saved))
        self.assertEqual(summarize_evaluations(first_saved)['correct_attempts'], 1)
        self.assertEqual(summarize_evaluations(first_saved)['scored_attempts'], 2)
        with self.assertRaises(ValueError):
            summarize_evaluations(first_saved + second_saved)
        self.assertEqual(inspect_attempts(self.db, run_id), before)
        with closing(sqlite3.connect(self.db)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute('SELECT * FROM evaluations WHERE batch_id=? ORDER BY id',
                              (first[0]['batch_id'],)).fetchall()
            self.assertEqual(summarize_evaluations(rows), summarize_evaluations(first))
        missing = [{'batch_id': 'x', 'status': 'unfinished'},
                   {'batch_id': 'x', 'status': 'correct', 'correct': 1, 'format_valid': 1},
                   {'batch_id': 'x', 'status': 'wrong_answer', 'correct': 0, 'format_valid': True}]
        summary = summarize_evaluations(missing)
        self.assertEqual((summary['total_attempts'], summary['scored_attempts'], summary['correct_attempts']), (3, 2, 1))
        self.assertEqual((summary['format_assessed_attempts'], summary['format_valid_attempts']), (2, 2))
        with self.assertRaises(ValueError):
            summarize_evaluations([{'status': 'correct', 'correct': 1}])

    def test_legacy_schema_is_refused_without_changing_rows(self):
        run_id = self.make_run(1)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute('''CREATE TABLE evaluations (
                id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES attempts(id),
                run_id TEXT NOT NULL, scoring_rule TEXT NOT NULL, evaluated_at_utc TEXT NOT NULL,
                status TEXT NOT NULL, format_valid INTEGER, correct INTEGER, simulated INTEGER)''')
            db.execute("INSERT INTO evaluations (attempt_id, run_id, scoring_rule, evaluated_at_utc, status) VALUES (1, ?, 'old', 'old', 'legacy')", (run_id,))
            db.commit()
            before = db.execute('SELECT * FROM evaluations').fetchall()
            columns_before = [r[1] for r in db.execute('PRAGMA table_info(evaluations)')]
        with self.assertRaisesRegex(RuntimeError, 'migration is required'):
            evaluate_run(self.db, run_id)
        with self.assertRaisesRegex(RuntimeError, 'migration is required'):
            read_evaluation_batch(self.db, 'any')
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT * FROM evaluations').fetchall(), before)
            self.assertEqual([r[1] for r in db.execute('PRAGMA table_info(evaluations)')], columns_before)

    def test_not_found_exact_answer_is_correct(self):
        plan = plan_experiment(case_ids=['qa-03'], languages=['en'], strategies=['direct'],
                               provider='fake', model_ids=['local'], settings={})
        run_id = run_experiment(plan, self.db, request_limit=1)
        self.update_attempts(run_id, [('success', '{"answer":"NOT_FOUND"}')])
        result = evaluate_run(self.db, run_id)[0]
        self.assertEqual((result['status'], result['format_valid'], result['correct']), ('correct', True, True))
        self.assertEqual(read_evaluation_batch(self.db, result['batch_id'])[0]['simulated'], 1)

    def test_unknown_database_or_run_is_not_created_or_scored(self):
        with self.assertRaises(sqlite3.OperationalError):
            evaluate_run(self.db, 'unknown')
        self.assertFalse(self.db.exists())
        self.make_run(1)
        with self.assertRaises(ValueError):
            evaluate_run(self.db, 'unknown')


if __name__ == '__main__':
    unittest.main()
