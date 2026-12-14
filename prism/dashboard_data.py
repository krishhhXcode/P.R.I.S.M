"""Read-only dashboard queries, filtering, summary and JSON export."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path


class DashboardDataError(ValueError):
    """The database or requested dashboard selection is unavailable or incompatible."""


def _open(path):
    p = Path(path)
    if not p.is_file():
        raise DashboardDataError('Database file does not exist.')
    try:
        db = sqlite3.connect(p.resolve().as_uri() + '?mode=ro', uri=True)
        db.row_factory = sqlite3.Row
        return db
    except sqlite3.Error as exc:
        raise DashboardDataError('Could not open the database read-only.') from exc


def _validate(db, table, required, *, optional=False):
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    if not exists:
        if optional:
            return False
        raise DashboardDataError(f'Missing {table} table.')
    columns = {row['name'] for row in db.execute(f'PRAGMA table_info({table})')}
    if not required.issubset(columns):
        raise DashboardDataError(f'Incompatible {table} schema; no migration is performed.')
    return True


_ATTEMPT_COLUMNS = {'id', 'run_id', 'timestamp_utc', 'benchmark_version', 'case_id', 'case_version',
                    'template_id', 'template_version', 'language', 'strategy', 'provider', 'model',
                    'settings_json', 'prompt', 'status', 'raw_response', 'error_code', 'error_message',
                    'raw_error', 'latency_ms', 'usage_present', 'input_tokens', 'output_tokens', 'simulated'}
_EVALUATION_COLUMNS = {'id', 'batch_id', 'attempt_id', 'run_id', 'scoring_rule', 'evaluated_at_utc',
                       'status', 'format_valid', 'correct', 'simulated'}


def list_runs(path):
    try:
        with closing(_open(path)) as db:
            _validate(db, 'attempts', _ATTEMPT_COLUMNS)
            return [dict(row) for row in db.execute('''SELECT run_id, COUNT(*) AS attempt_count,
                MIN(timestamp_utc) AS first_attempt_utc FROM attempts GROUP BY run_id ORDER BY first_attempt_utc DESC''')]
    except sqlite3.Error as exc:
        raise DashboardDataError('Database could not be read; check its format and schema.') from exc


def list_batches(path, run_id):
    try:
        with closing(_open(path)) as db:
            _validate(db, 'attempts', _ATTEMPT_COLUMNS)
            if not _validate(db, 'evaluations', _EVALUATION_COLUMNS, optional=True):
                return []
            return [dict(row) for row in db.execute('''SELECT batch_id, MIN(evaluated_at_utc) AS evaluated_at_utc,
                COUNT(*) AS evaluation_count FROM evaluations WHERE run_id=? GROUP BY batch_id ORDER BY evaluated_at_utc DESC''', (run_id,))]
    except sqlite3.Error as exc:
        raise DashboardDataError('Database could not be read; check its format and schema.') from exc


def load_records(path, run_id, batch_id):
    if not run_id or not batch_id:
        raise DashboardDataError('Select a run and an evaluation batch.')
    try:
        with closing(_open(path)) as db:
            _validate(db, 'attempts', _ATTEMPT_COLUMNS)
            if not _validate(db, 'evaluations', _EVALUATION_COLUMNS, optional=True):
                raise DashboardDataError('No evaluation batches are available.')
            duplicates = db.execute('''SELECT attempt_id FROM evaluations WHERE run_id=? AND batch_id=?
                GROUP BY attempt_id HAVING COUNT(*) > 1 LIMIT 1''', (run_id, batch_id)).fetchone()
            if duplicates:
                raise DashboardDataError('Incompatible batch: an attempt has multiple evaluations.')
            invalid = db.execute('''SELECT 1 FROM evaluations e LEFT JOIN attempts a ON a.id=e.attempt_id
                WHERE e.run_id=? AND e.batch_id=? AND (a.id IS NULL OR a.run_id != e.run_id) LIMIT 1''', (run_id, batch_id)).fetchone()
            if invalid:
                raise DashboardDataError('Incompatible batch: evaluation does not match its run.')
            if not db.execute('SELECT 1 FROM evaluations WHERE run_id=? AND batch_id=? LIMIT 1', (run_id, batch_id)).fetchone():
                raise DashboardDataError('The selected evaluation batch was not found for this run.')
            rows = db.execute('''SELECT a.*, e.id AS evaluation_id, e.batch_id, e.scoring_rule,
                e.evaluated_at_utc, e.status AS evaluation_status, e.format_valid, e.correct,
                e.simulated AS evaluation_simulated FROM attempts a LEFT JOIN evaluations e
                ON e.attempt_id=a.id AND e.run_id=a.run_id AND e.batch_id=?
                WHERE a.run_id=? ORDER BY a.id''', (batch_id, run_id)).fetchall()
            has_metadata = _validate(db, 'run_metadata', {'run_id', 'purpose'}, optional=True)
            metadata = db.execute('SELECT purpose FROM run_metadata WHERE run_id=?', (run_id,)).fetchone() if has_metadata else None
            purpose = metadata['purpose'] if metadata else None
            records = []
            for row in rows:
                record = dict(row)
                record.setdefault('finish_reason', None)
                record['run_purpose'] = purpose
                if record['evaluation_id'] is None:
                    record['batch_id'] = batch_id
                    record['evaluation_status'] = 'not_evaluated'
                records.append(record)
            return records
    except sqlite3.Error as exc:
        raise DashboardDataError('Database could not be read; check its format and schema.') from exc


def filter_records(records, *, model=None, language=None, strategy=None, case_id=None):
    selected = {'model': model, 'language': language, 'strategy': strategy, 'case_id': case_id}
    return [row for row in records if all(value is None or row.get(key) == value for key, value in selected.items())]


def _flag(value):
    if value is None:
        return None
    if type(value) in (bool, int) and value in (0, 1):
        return bool(value)
    raise DashboardDataError('Incompatible evaluation flag in database.')


def summarize(records):
    batches = {row.get('batch_id') for row in records}
    if len(batches) > 1 or (records and (None in batches or '' in batches)):
        raise DashboardDataError('Records must belong to one evaluation batch.')
    valid = [_flag(row.get('format_valid')) for row in records]
    correct = [_flag(row.get('correct')) for row in records]
    statuses = Counter(row.get('evaluation_status') or 'not_evaluated' for row in records)
    provenance = Counter({label: sum(row.get('simulated') == value and type(row.get('simulated')) in (bool, int)
                                     for row in records)
                          for label, value in (('real', 0), ('simulated', 1))})
    provenance['unknown'] = len(records) - provenance['real'] - provenance['simulated']
    return {'attempts': len(records), 'scored': sum(x is not None for x in correct),
            'correct': sum(x is True for x in correct), 'format_assessed': sum(x is not None for x in valid),
            'format_valid': sum(x is True for x in valid),
            'provider_failures': sum(row.get('status') == 'error' for row in records),
            'unfinished': sum(row.get('status') not in ('success', 'error') for row in records),
            'unscorable': statuses['unscorable'],
            'not_evaluated': statuses['not_evaluated'], 'status_counts': dict(statuses),
            'provenance_counts': dict(provenance)}


def export_json(records, *, run_id, batch_id, filters, purpose=None):
    """Export selected fields and explicit selection context, even for zero rows."""
    if not isinstance(run_id, str) or not run_id.strip() or not isinstance(batch_id, str) or not batch_id.strip():
        raise DashboardDataError('Export requires a valid run and evaluation batch.')
    if purpose is not None and (not isinstance(purpose, str) or not purpose.strip()):
        raise DashboardDataError('Export purpose must be a nonempty string or null.')
    names = {'model', 'language', 'strategy', 'case_id'}
    if not isinstance(filters, dict) or set(filters) != names or any(
            value is not None and not isinstance(value, str) for value in filters.values()):
        raise DashboardDataError('Export requires valid active filters.')
    summarize(records)
    if any(row.get('run_id') != run_id or row.get('batch_id') != batch_id
           or row.get('run_purpose') != purpose for row in records):
        raise DashboardDataError('Export records do not match the selected run and batch.')
    try:
        return json.dumps({'run_id': run_id, 'batch_id': batch_id, 'purpose': purpose, 'filters': filters,
                           'records': records}, ensure_ascii=False, indent=2, allow_nan=False)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise DashboardDataError('Cannot export records: data contains non-finite or unsupported values.') from exc
