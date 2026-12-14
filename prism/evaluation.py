"""Offline exact-answer evaluation of saved attempts; raw records are unchanged."""

import json
import sqlite3
import uuid
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from prism.runner import ROOT

SCORING_RULE = 'json_answer_exact_v1'


class _DuplicateKey(ValueError):
    pass


def _object_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKey(key)
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError('non-JSON constant')


def _strict_json(text):
    return json.loads(text, object_pairs_hook=_object_without_duplicates, parse_constant=_invalid_constant)


def _load_benchmark(path):
    try:
        benchmark = _strict_json(Path(path).read_text(encoding='utf-8'))
        if not isinstance(benchmark, dict) or not isinstance(benchmark.get('schema_version'), str) or not benchmark['schema_version'].strip():
            return None
        items = benchmark.get('cases')
        if not isinstance(items, list):
            return None
        cases = {}
        for case in items:
            if not isinstance(case, dict) or not isinstance(case.get('id'), str) or case['id'] in cases:
                return None
            cases[case['id']] = case
        return benchmark['schema_version'], cases
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        return None


def _evaluate(attempt, benchmark):
    """Return status, format validity and correctness (None means not assessed)."""
    if attempt['status'] == 'error':
        return 'provider_failure', None, None
    if attempt['status'] != 'success':
        return 'unfinished', None, None
    raw = attempt['raw_response']
    if raw is None:
        return 'missing_response', None, None
    if benchmark is None or benchmark[0] != attempt['benchmark_version']:
        return 'unscorable', None, None
    case = benchmark[1].get(attempt['case_id'])
    if (case is None or not isinstance(case.get('version'), str)
            or not case['version'].strip() or case['version'] != attempt['case_version']
            or case.get('scoring') != SCORING_RULE
            or not isinstance(case.get('expected_answer'), str)
            or not case['expected_answer'].strip()):
        return 'unscorable', None, None
    try:
        obj = _strict_json(raw)
    except _DuplicateKey:
        return 'duplicate_keys', False, False
    except (ValueError, TypeError, RecursionError):
        return 'invalid_json', False, False
    if not isinstance(obj, dict) or set(obj) != {'answer'} or not isinstance(obj['answer'], str):
        return 'invalid_structure', False, False
    if obj['answer'] == case['expected_answer']:
        return 'correct', True, True
    return 'wrong_answer', True, False


_SCHEMA = '''CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY, batch_id TEXT NOT NULL, attempt_id INTEGER NOT NULL REFERENCES attempts(id),
    run_id TEXT NOT NULL, scoring_rule TEXT NOT NULL, evaluated_at_utc TEXT NOT NULL,
    status TEXT NOT NULL, format_valid INTEGER, correct INTEGER,
    simulated INTEGER
)'''


_REQUIRED_COLUMNS = {'id', 'batch_id', 'attempt_id', 'run_id', 'scoring_rule', 'evaluated_at_utc',
                     'status', 'format_valid', 'correct', 'simulated'}


def _check_schema(db):
    table = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evaluations'").fetchone()
    if table:
        columns = {row[1] for row in db.execute('PRAGMA table_info(evaluations)')}
        if not _REQUIRED_COLUMNS.issubset(columns):
            raise RuntimeError('incompatible evaluations schema; existing rows are preserved; migration is required')
    return bool(table)


def evaluate_run(database: str | Path, run_id: str, *,
                 benchmark_path: str | Path = ROOT / 'data/benchmark/cases.v1.json') -> list[dict]:
    """Evaluate all recorded run attempts and append results in the same database.

    Missing/unreadable or mismatched benchmark files yield unscorable results.
    Repeated calls append distinct batches. No API access or attempt changes occur.
    A legacy evaluations table without batch IDs is refused without modification.
    """
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError('run_id is required')
    benchmark = _load_benchmark(benchmark_path)
    uri = Path(database).resolve().as_uri() + '?mode=rw'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        attempts = db.execute('SELECT * FROM attempts WHERE run_id=? ORDER BY id', (run_id,)).fetchall()
        if not attempts:
            raise ValueError('run has no recorded attempts')
        if not _check_schema(db):
            db.execute(_SCHEMA)
        batch_id = uuid.uuid4().hex
        results = []
        for attempt in attempts:
            status, valid, correct = _evaluate(attempt, benchmark)
            now = datetime.now(timezone.utc).isoformat()
            cursor = db.execute('''INSERT INTO evaluations
                (batch_id, attempt_id, run_id, scoring_rule, evaluated_at_utc, status, format_valid, correct, simulated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (batch_id, attempt['id'], run_id, SCORING_RULE, now, status, valid, correct, attempt['simulated']))
            results.append({'id': cursor.lastrowid, 'batch_id': batch_id, 'attempt_id': attempt['id'], 'run_id': run_id,
                            'scoring_rule': SCORING_RULE, 'evaluated_at_utc': now, 'status': status,
                            'format_valid': valid, 'correct': correct, 'simulated': attempt['simulated']})
        db.commit()
        return results


def read_evaluation_batch(database: str | Path, batch_id: str) -> list[dict]:
    """Retrieve one saved batch read-only; reject absent batches or legacy schemas."""
    if not isinstance(batch_id, str) or not batch_id.strip():
        raise ValueError('batch_id is required')
    uri = Path(database).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        if not _check_schema(db):
            raise ValueError('no evaluations table')
        results = [dict(row) for row in db.execute(
            'SELECT * FROM evaluations WHERE batch_id=? ORDER BY id', (batch_id,))]
        if not results:
            raise ValueError('evaluation batch not found')
        return results


def _flag(value):
    if value is None:
        return None
    if type(value) in (bool, int) and value in (0, 1):
        return bool(value)
    raise ValueError('evaluation flags must be boolean, 0, 1 or null')


def summarize_evaluations(results) -> dict:
    """Summarize exactly one batch, accepting in-memory or SQLite rows."""
    rows = [dict(row) for row in results]
    if rows:
        batches = [row.get('batch_id') for row in rows]
        if any(not isinstance(batch, str) or not batch.strip() for batch in batches) or len(set(batches)) != 1:
            raise ValueError('results must belong to one identified evaluation batch')
    correct = [_flag(row.get('correct')) for row in rows]
    valid = [_flag(row.get('format_valid')) for row in rows]
    return {'total_attempts': len(rows),
            'status_counts': dict(Counter(row['status'] for row in rows)),
            'scored_attempts': sum(value is not None for value in correct),
            'format_assessed_attempts': sum(value is not None for value in valid),
            'format_valid_attempts': sum(value is True for value in valid),
            'correct_attempts': sum(value is True for value in correct)}
