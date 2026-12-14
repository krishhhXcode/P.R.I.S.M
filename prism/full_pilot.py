"""Explicitly gated, sequential full-pilot executor. Never runs on import."""

import argparse
import json
import math
import os
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from prism.m6_smoke import MODEL_A, MODEL_B
from prism.pilot_dry_run import build_dry_run
from prism.providers import ProviderRequest, ProviderResponse
from prism.runner import _SCHEMA

_MANIFEST = '''CREATE TABLE pilot_manifest (
    item_id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, case_id TEXT NOT NULL,
    benchmark_version TEXT NOT NULL, case_version TEXT NOT NULL, template_id TEXT NOT NULL,
    template_version TEXT NOT NULL, language TEXT NOT NULL, strategy TEXT NOT NULL,
    provider TEXT NOT NULL, model TEXT NOT NULL, settings_json TEXT NOT NULL, prompt TEXT NOT NULL,
    repetition INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'planned'
        CHECK(status IN ('planned','started','success','error')),
    started_at_utc TEXT, completed_at_utc TEXT, attempt_id INTEGER UNIQUE REFERENCES attempts(id),
    UNIQUE(run_id, case_id, language, strategy, provider, model, repetition)
)'''


def _utc():
    return datetime.now(timezone.utc).isoformat()


def _check_plan(plan):
    if len(plan.attempts) != 144:
        raise ValueError('the manifest must have exactly 144 items')
    keys = {(a.case_id, a.language, a.strategy, a.request.provider, a.request.model) for a in plan.attempts}
    cases = {a.case_id for a in plan.attempts}
    models = {a.request.model for a in plan.attempts}
    providers = {a.request.provider for a in plan.attempts}
    if (len(keys) != 144 or len(cases) != 12 or len(models) != 2 or len(providers) != 1
            or providers - {'fake', 'groq'} or
            keys != {(c, l, s, p, m) for c in cases for l in ('en', 'hi', 'hinglish')
                     for s in ('direct', 'structured') for p in providers for m in models}):
        raise ValueError('invalid or duplicate full-pilot matrix')


def create_manifest(path, plan):
    """Exclusively create a new database and durably persist the entire manifest."""
    _check_plan(plan)
    target = Path(path)
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    run_id = uuid.uuid4().hex
    with closing(sqlite3.connect(str(target))) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        db.execute(_SCHEMA)
        db.execute('CREATE TABLE run_metadata (run_id TEXT PRIMARY KEY, purpose TEXT NOT NULL)')
        db.execute('INSERT INTO run_metadata VALUES (?, ?)', (run_id, 'm6_full_pilot'))
        db.execute(_MANIFEST)
        db.execute('CREATE TABLE pilot_executor_lock (lock_id INTEGER PRIMARY KEY CHECK(lock_id=1), owner TEXT NOT NULL)')
        db.executemany('''INSERT INTO pilot_manifest
            (run_id, case_id, benchmark_version, case_version, template_id, template_version,
             language, strategy, provider, model, settings_json, prompt)
             VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
            [(run_id, a.case_id, a.benchmark_version, a.case_version, a.template_id,
              a.template_version, a.language, a.strategy, a.request.provider, a.request.model,
              json.dumps(dict(a.request.settings), sort_keys=True), a.request.prompt) for a in plan.attempts])
        db.commit()
    return run_id


@contextmanager
def _exclusive(path):
    """An atomic lock file is intentionally not auto-cleared after a crash."""
    lock = Path(str(Path(path).resolve()) + '.executor.lock')
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise RuntimeError('executor lock exists; no concurrent or automatic stale-lock recovery') from exc
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink()


def _limits(total_cap, per_model_cap, rpm, interval):
    if type(total_cap) is not int or not 1 <= total_cap <= 144:
        raise ValueError('total cap must be 1..144')
    if type(per_model_cap) is not int or not 1 <= per_model_cap <= 72:
        raise ValueError('per-model cap must be 1..72')
    if type(rpm) is not int or not 1 <= rpm <= 10:
        raise ValueError('requests per minute must be 1..10')
    if type(interval) not in (int, float) or not math.isfinite(interval) or interval <= 60 / rpm:
        raise ValueError('global interval must be strictly greater than 60 / rpm')


def _validate_db(db):
    if db.execute("SELECT COUNT(*) FROM run_metadata WHERE purpose='m6_full_pilot'").fetchone()[0] != 1:
        raise ValueError('not a full-pilot database')
    run_id = db.execute("SELECT run_id FROM run_metadata WHERE purpose='m6_full_pilot'").fetchone()[0]
    if db.execute('SELECT COUNT(*) FROM pilot_manifest WHERE run_id=?', (run_id,)).fetchone()[0] != 144:
        raise ValueError('incomplete or incompatible pilot manifest')
    return run_id


def status(path):
    """Read counts; started means ambiguous after an interruption."""
    uri = Path(path).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        run_id = _validate_db(db)
        states = dict(db.execute('SELECT status, COUNT(*) FROM pilot_manifest WHERE run_id=? GROUP BY status', (run_id,)))
        model_rows = db.execute('SELECT model, COUNT(*) FROM pilot_manifest WHERE run_id=? GROUP BY model ORDER BY MIN(item_id)', (run_id,)).fetchall()
        if len(model_rows) != 2 or any(count != 72 for _, count in model_rows):
            raise ValueError('incompatible model counts in pilot manifest')
        planned_per_model = dict(model_rows)
        per_model = {model: 0 for model, _ in model_rows}
        per_model.update(dict(db.execute('''SELECT model, COUNT(*) FROM pilot_manifest
            WHERE run_id=? AND attempt_id IS NOT NULL GROUP BY model''', (run_id,))))
        return {'run_id': run_id, 'planned_total': 144, 'models': [model for model, _ in model_rows],
                'planned_per_model': planned_per_model, 'states': states, 'attempts_per_model': per_model,
                'attempted_total': sum(per_model.values())}


def inspect_manifest(path):
    """Read all planned items and their durable states without modifying the database."""
    uri = Path(path).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        run_id = _validate_db(db)
        return [dict(row) for row in db.execute(
            'SELECT * FROM pilot_manifest WHERE run_id=? ORDER BY item_id', (run_id,))]


def execute(path, provider, *, execute=False, continuation=False, total_cap, per_model_cap,
            rpm=10, interval=7.0, confirm_free=False, confirm_quota=False, confirm_finish=False,
            monotonic=time.monotonic, sleep=time.sleep):
    """Run only unstarted manifest entries, stop on any failure, never retry.

    An exclusive lock is held for the entire session. A crash can leave a lock
    and a started item; neither is automatically cleared or resent.
    """
    if execute is not True:
        raise ValueError('explicit execution is required')
    _limits(total_cap, per_model_cap, rpm, interval)
    with _exclusive(path):
        uri = Path(path).resolve().as_uri() + '?mode=rw'
        with closing(sqlite3.connect(uri, uri=True, timeout=0)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.row_factory = sqlite3.Row
            run_id = _validate_db(db)
            names = {r[0] for r in db.execute('SELECT DISTINCT provider FROM pilot_manifest WHERE run_id=?', (run_id,))}
            if names not in ({'fake'}, {'groq'}):
                raise ValueError('unsupported or mixed providers in manifest')
            name = next(iter(names))
            if name == 'groq':
                from prism.groq_provider import GroqProvider
                if not isinstance(provider, GroqProvider) or not (confirm_free is True and confirm_quota is True and confirm_finish is True):
                    raise ValueError('real execution requires the Groq adapter and all operator attestations')
            if not callable(getattr(provider, 'generate', None)):
                raise ValueError('a provider must be explicitly supplied')
            owner = uuid.uuid4().hex
            db.execute('BEGIN IMMEDIATE')
            try:
                db.execute('INSERT INTO pilot_executor_lock (lock_id, owner) VALUES (1, ?)', (owner,))
                db.commit()
            except sqlite3.IntegrityError as exc:
                db.rollback()
                raise RuntimeError('persistent executor lease exists; no automatic stale-lease recovery') from exc
            try:
                attempted = db.execute('SELECT COUNT(*) FROM pilot_manifest WHERE run_id=? AND attempt_id IS NOT NULL', (run_id,)).fetchone()[0]
                if attempted and not continuation:
                    raise ValueError('explicit continuation is required for a previously started run')
                # Re-establish a full spacing interval on every invocation; no burst on restart.
                last_start = monotonic()
                while True:
                    attempted = db.execute('SELECT COUNT(*) FROM pilot_manifest WHERE run_id=? AND attempt_id IS NOT NULL', (run_id,)).fetchone()[0]
                    if attempted >= total_cap:
                        break
                    items = db.execute("SELECT * FROM pilot_manifest WHERE run_id=? AND status='planned' ORDER BY item_id", (run_id,)).fetchall()
                    row = next((r for r in items if db.execute('SELECT COUNT(*) FROM pilot_manifest WHERE run_id=? AND model=? AND attempt_id IS NOT NULL', (run_id, r['model'])).fetchone()[0] < per_model_cap), None)
                    if row is None:
                        break
                    wait = interval - (monotonic() - last_start)
                    while wait > 0:
                        sleep(wait)
                        wait = interval - (monotonic() - last_start)
                    request = ProviderRequest(row['provider'], row['model'], row['prompt'], json.loads(row['settings_json']))
                    db.execute('BEGIN IMMEDIATE')
                    started_at = _utc()
                    claimed = db.execute("UPDATE pilot_manifest SET status='started', started_at_utc=? WHERE item_id=? AND status='planned'", (started_at, row['item_id']))
                    if claimed.rowcount != 1:
                        db.rollback()
                        raise RuntimeError('manifest item could not be claimed')
                    cursor = db.execute('''INSERT INTO attempts
                        (run_id,timestamp_utc,benchmark_version,case_id,case_version,template_id,template_version,
                         language,strategy,provider,model,settings_json,prompt,status,simulated)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                        (run_id,started_at,row['benchmark_version'],row['case_id'],row['case_version'],row['template_id'],
                         row['template_version'],row['language'],row['strategy'],row['provider'],row['model'],
                         row['settings_json'],row['prompt'],'started',None))
                    db.execute('UPDATE pilot_manifest SET attempt_id=? WHERE item_id=?', (cursor.lastrowid, row['item_id']))
                    db.commit()
                    last_start = monotonic()
                    try:
                        result = provider.generate(request)
                        if not isinstance(result, ProviderResponse) or result.request != request or result.simulated != (name == 'fake'):
                            raise ValueError('invalid provider response')
                    except Exception as exc:
                        try:
                            seconds = monotonic() - last_start
                            latency = max(0.0, seconds * 1000) if math.isfinite(seconds) else None
                        except Exception:
                            latency = None
                        db.execute('BEGIN IMMEDIATE')
                        db.execute('UPDATE attempts SET status=?, error_code=?, error_message=?, latency_ms=? WHERE id=?',
                                   ('error', 'provider_exception', type(exc).__name__, latency, cursor.lastrowid))
                        db.execute("UPDATE pilot_manifest SET status='error', completed_at_utc=? WHERE item_id=?", (_utc(), row['item_id']))
                        db.commit()
                        break
                    error, usage = result.error, result.usage
                    db.execute('BEGIN IMMEDIATE')
                    db.execute('''UPDATE attempts SET status=?,raw_response=?,error_code=?,error_message=?,raw_error=?,
                        latency_ms=?,usage_present=?,input_tokens=?,output_tokens=?,simulated=?,finish_reason=? WHERE id=?''',
                        (result.status,result.raw_response,error.code if error else None,error.message if error else None,
                         error.raw_error if error else None,result.latency_ms,int(usage is not None),
                         usage.input_tokens if usage else None,usage.output_tokens if usage else None,
                         int(result.simulated),result.finish_reason,cursor.lastrowid))
                    db.execute('UPDATE pilot_manifest SET status=?, completed_at_utc=? WHERE item_id=?', (result.status, _utc(), row['item_id']))
                    db.commit()
                    if result.status != 'success':
                        break
            finally:
                if db.in_transaction:
                    db.rollback()
                db.execute('DELETE FROM pilot_executor_lock WHERE lock_id=1 AND owner=?', (owner,))
                db.commit()
    return status(path)


def _outcome(result):
    states = result['states']
    if states.get('started', 0):
        return 'ambiguous'
    if states.get('error', 0):
        return 'failed'
    if states.get('planned', 0):
        return 'partial_cap_reached'
    if (states.get('success', 0) == result['planned_total']
            and result['attempted_total'] == result['planned_total']
            and result['attempts_per_model'] == result['planned_per_model']):
        return 'complete'
    return 'ambiguous'


def main(argv=None, *, monotonic=time.monotonic, sleep=time.sleep, provider_factory=None):
    parser = argparse.ArgumentParser(description='Full pilot: dry run by default; live execution requires explicit attestations.')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--continue-run', action='store_true')
    parser.add_argument('--database')
    parser.add_argument('--model-a')
    parser.add_argument('--model-b')
    parser.add_argument('--total-cap', type=int)
    parser.add_argument('--per-model-cap', type=int)
    parser.add_argument('--rpm', type=int, default=10)
    parser.add_argument('--interval-seconds', type=float, default=7.0)
    parser.add_argument('--confirm-free', action='store_true')
    parser.add_argument('--confirm-quota', action='store_true')
    parser.add_argument('--confirm-finish-check', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.continue_run:
            if not args.database or not Path(args.database).is_file():
                raise ValueError('continuation requires an existing full-pilot database')
            existing = status(args.database)
            print('Existing full-pilot manifest and current state:')
            print(json.dumps(existing, sort_keys=True), flush=True)
            print('Current outcome:', _outcome(existing))
            for supplied, saved in zip((args.model_a, args.model_b), existing['models']):
                if supplied is not None and (not supplied.strip() or supplied.strip() != saved):
                    print('Stopped: model override conflicts with the saved manifest.')
                    return 2
            plan = None
        else:
            plan, counts, _ = build_dry_run(
                model_a=args.model_a if args.model_a is not None else MODEL_A,
                model_b=args.model_b if args.model_b is not None else MODEL_B)
            print('Full-pilot plan: 144 requests, 72 per model. INR 0 budget. Model access and quota are not verified.')
            print(json.dumps(counts, sort_keys=True), flush=True)
        if not args.execute:
            print('Dry run only; no database creation or provider access.')
            return 0
        if not (args.database and args.confirm_free and args.confirm_quota and args.confirm_finish_check):
            raise ValueError('execution requires a database and free-plan, quota and finish-check attestations')
        _limits(args.total_cap, args.per_model_cap, args.rpm, args.interval_seconds)
        path = Path(args.database)
        if not args.continue_run:
            create_manifest(path, plan)
        if provider_factory is None:
            from prism.groq_provider import GroqProvider
            provider_factory = GroqProvider
        result = execute(path, provider_factory(), execute=True, continuation=args.continue_run,
                         total_cap=args.total_cap, per_model_cap=args.per_model_cap,
                         rpm=args.rpm, interval=args.interval_seconds, confirm_free=True,
                         confirm_quota=True, confirm_finish=True, monotonic=monotonic, sleep=sleep)
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        print('Stopped:', type(exc).__name__, '(details withheld; inspect local records safely)')
        return 2
    outcome = _outcome(result)
    print('Counts:', json.dumps(result, sort_keys=True))
    messages = {
        'complete': 'Complete: all 144 manifest items succeeded.',
        'partial_cap_reached': 'Partial / cap reached: planned items remain; this is not a complete pilot.',
        'failed': 'Failed: at least one attempt returned an error; inspect records before continuation.',
        'ambiguous': 'Ambiguous: a previously started item has no resolved outcome; inspect before continuation.',
    }
    print(messages[outcome])
    return {'complete': 0, 'partial_cap_reached': 3, 'failed': 2, 'ambiguous': 4}[outcome]


if __name__ == '__main__':
    raise SystemExit(main())
