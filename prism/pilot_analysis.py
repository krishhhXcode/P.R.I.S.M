"""Read-only analysis of one saved pilot run and one evaluation batch."""

import argparse
import itertools
import json
import math
import sqlite3
import statistics
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from prism.evaluation import SCORING_RULE, _evaluate, _load_benchmark, _strict_json
from prism.runner import ROOT

LANGUAGES = ('en', 'hi', 'hinglish')
STRATEGIES = ('direct', 'structured')


def _flag(value):
    return value in (1, True) if value is not None else False


def numeric_summary(rows, field):
    values = [row[field] for row in rows if isinstance(row.get(field), (int, float))
              and not isinstance(row.get(field), bool) and math.isfinite(row[field])]
    missing = sum(row.get(field) is None for row in rows)
    return {'available': len(values), 'missing': missing, 'invalid': len(rows) - len(values) - missing,
            'sum': sum(values) if values else None, 'mean': statistics.mean(values) if values else None,
            'median': statistics.median(values) if values else None,
            'min': min(values) if values else None, 'max': max(values) if values else None}


def _json_parse_valid(raw):
    if not isinstance(raw, str):
        return None
    try:
        _strict_json(raw)
        return True
    except (ValueError, TypeError, RecursionError):
        return False


def summarize(rows):
    parses = [_json_parse_valid(row.get('raw_response')) if row.get('status') == 'success' else None
              for row in rows]
    status_counts = Counter(row.get('evaluation_status') or 'missing_evaluation' for row in rows)
    return {'attempts': len(rows), 'provider_success': sum(row.get('status') == 'success' for row in rows),
            'provider_failures': sum(row.get('status') == 'error' for row in rows),
            'usage_reported': sum(row.get('usage_present') == 1 for row in rows),
            'usage_missing_or_unknown': sum(row.get('usage_present') != 1 for row in rows),
            'evaluated': sum(row.get('evaluation_status') not in (None, 'duplicate_evaluation') for row in rows),
            'scored': sum(row.get('correct') in (0, 1) and row.get('correct') is not None for row in rows),
            'correct': sum(_flag(row.get('correct')) for row in rows),
            'format_assessed': sum(row.get('format_valid') in (0, 1) and row.get('format_valid') is not None for row in rows),
            'format_valid': sum(_flag(row.get('format_valid')) for row in rows),
            'strict_json_parse_assessed': sum(value is not None for value in parses),
            'strict_json_parse_valid': sum(value is True for value in parses),
            'strict_json_parse_invalid': sum(value is False for value in parses),
            'empty_response': sum(row.get('raw_response') == '' for row in rows),
            'missing_response': sum(row.get('raw_response') is None for row in rows),
            'unscorable': status_counts['unscorable'], 'missing_evaluation': status_counts['missing_evaluation'],
            'evaluation_status': dict(sorted(status_counts.items())),
            'finish_reasons': dict(sorted(Counter(row.get('finish_reason') or 'unknown' for row in rows).items())),
            'input_tokens': numeric_summary(rows, 'input_tokens'), 'output_tokens': numeric_summary(rows, 'output_tokens'),
            'latency_ms': numeric_summary(rows, 'latency_ms')}


def group_summaries(rows, fields):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row.get(name) or 'unknown' for name in fields)].append(row)
    return [{**dict(zip(fields, key)), **summarize(group)} for key, group in sorted(groups.items())]


def validate_matrix(manifest, attempts, evaluations, benchmark, templates=None):
    issues = []
    cases = benchmark[1]
    models = {row['model'] for row in manifest}
    expected = set(itertools.product(cases, LANGUAGES, STRATEGIES, models)) if len(models) == 2 else set()
    def key(row):
        return (row['case_id'], row['language'], row['strategy'], row['model'])
    manifest_counts = Counter(key(row) for row in manifest)
    attempt_counts = Counter(key(row) for row in attempts)
    if len(cases) != 12 or len(models) != 2:
        issues.append('Expected 12 benchmark cases and two models in the manifest.')
    if any(row.get('repetition') != 1 for row in manifest):
        issues.append('Manifest contains a repetition other than 1.')
    for label, counts in (('manifest', manifest_counts), ('attempts', attempt_counts)):
        missing = len(expected - set(counts))
        extra = len(set(counts) - expected)
        duplicate = sum(count - 1 for count in counts.values() if count > 1)
        if missing or extra or duplicate or len(counts) != 144:
            issues.append(f'{label}: missing combinations={missing}, extra={extra}, duplicate rows={duplicate}, unique={len(counts)}.')
    attempt_ids = {row['id'] for row in attempts}
    eval_counts = Counter(row['attempt_id'] for row in evaluations)
    missing_ids = attempt_ids - set(eval_counts)
    orphan_ids = set(eval_counts) - attempt_ids
    duplicate = sum(count - 1 for count in eval_counts.values() if count > 1)
    if missing_ids or orphan_ids or duplicate:
        issues.append(f'evaluations: missing={len(missing_ids)}, orphan={len(orphan_ids)}, duplicate rows={duplicate}.')
    for label, rows in (('manifest', manifest), ('attempts', attempts)):
        mismatches = sum(row['benchmark_version'] != benchmark[0] or row['case_id'] not in cases
                         or row['case_version'] != cases.get(row['case_id'], {}).get('version') for row in rows)
        if mismatches:
            issues.append(f'{label}: {mismatches} benchmark/case version mismatches.')
    manifest_ids = {row['attempt_id'] for row in manifest if row['attempt_id'] is not None}
    if manifest_ids != attempt_ids:
        issues.append(f'manifest/attempt links differ: missing attempts={len(manifest_ids - attempt_ids)}, unlinked attempts={len(attempt_ids - manifest_ids)}.')
    attempts_by_id = {row['id']: row for row in attempts}
    fields = ('case_id', 'language', 'strategy', 'provider', 'model', 'benchmark_version',
              'case_version', 'template_id', 'template_version', 'settings_json', 'prompt')
    mismatch = sum(any(item[field] != attempts_by_id[item['attempt_id']][field] for field in fields)
                   or item['status'] != attempts_by_id[item['attempt_id']]['status']
                   for item in manifest if item['attempt_id'] in attempts_by_id)
    if mismatch:
        issues.append(f'manifest/attempt linked records disagree: {mismatch}.')
    if templates is not None:
        mismatches = sum((row['language'], row['strategy'], row['template_id'], row['template_version']) not in templates
                         for row in attempts)
        if mismatches:
            issues.append(f'attempts: {mismatches} template identity/version mismatches.')
    return issues


def _observation(row, expected):
    raw = row.get('raw_response')
    if raw is None:
        return 'missing response'
    if raw == '':
        return 'empty response'
    if row.get('evaluation_status') == 'invalid_json':
        return 'nonempty invalid JSON fragment or text'
    if row.get('evaluation_status') == 'wrong_answer' and expected:
        try:
            parsed = _strict_json(raw)
        except (ValueError, TypeError, RecursionError):
            parsed = None
        answer = parsed.get('answer') if isinstance(parsed, dict) else None
        if isinstance(answer, str) and expected in answer:
            return 'valid JSON answer contains expected text within a longer or different string'
    if row.get('evaluation_status') != 'correct':
        return 'other non-correct evaluated response'
    return 'exact match despite length finish reason'


def analyze(database, run_id, batch_id, benchmark_path=ROOT / 'data/benchmark/cases.v1.json'):
    benchmark = _load_benchmark(benchmark_path)
    if benchmark is None:
        raise ValueError('Benchmark is missing or invalid; analysis cannot establish the matrix.')
    uri = Path(database).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')  # Consistent read snapshot; no writes.
        purpose_row = db.execute('SELECT purpose FROM run_metadata WHERE run_id=?', (run_id,)).fetchone()
        manifest = [dict(row) for row in db.execute('SELECT * FROM pilot_manifest WHERE run_id=? ORDER BY item_id', (run_id,))]
        attempts = [dict(row) for row in db.execute('SELECT * FROM attempts WHERE run_id=? ORDER BY id', (run_id,))]
        evaluations = [dict(row) for row in db.execute('SELECT * FROM evaluations WHERE run_id=? AND batch_id=? ORDER BY id', (run_id, batch_id))]
        if not manifest and not attempts:
            raise ValueError('Selected run was not found.')
        if not evaluations:
            raise ValueError('Selected evaluation batch was not found for this run.')
        template_data = json.loads((ROOT / 'data/prompts/templates.v1.json').read_text(encoding='utf-8'))
        templates = {(item['language'], item['strategy'], item['id'], item['version']) for item in template_data['templates']}
        issues = validate_matrix(manifest, attempts, evaluations, benchmark, templates)
        if not purpose_row or purpose_row['purpose'] != 'm6_full_pilot':
            issues.append('Run is not labelled m6_full_pilot.')
        eval_by_attempt = defaultdict(list)
        for evaluation in evaluations:
            eval_by_attempt[evaluation['attempt_id']].append(evaluation)
        rows = []
        observations = []
        for attempt in attempts:
            matching = eval_by_attempt[attempt['id']]
            evaluation = matching[0] if len(matching) == 1 else None
            row = dict(attempt)
            row['category'] = benchmark[1].get(row['case_id'], {}).get('category', 'unknown')
            row['evaluation_status'] = evaluation['status'] if evaluation else ('duplicate_evaluation' if len(matching) > 1 else None)
            row['format_valid'] = evaluation['format_valid'] if evaluation else None
            row['correct'] = evaluation['correct'] if evaluation else None
            if evaluation:
                expected_result = _evaluate(attempt, benchmark)
                actual = (evaluation['status'], evaluation['format_valid'], evaluation['correct'])
                if (evaluation['scoring_rule'] != SCORING_RULE or actual != expected_result
                        or evaluation['simulated'] != attempt['simulated']):
                    issues.append(f"Attempt {attempt['id']}: saved evaluation differs from current rule or scoring version.")
            rows.append(row)
            if row['evaluation_status'] != 'correct' or row['finish_reason'] == 'length':
                case = benchmark[1].get(row['case_id'], {})
                observations.append({'attempt_id': row['id'], 'model': row['model'], 'case_id': row['case_id'],
                    'language': row['language'], 'strategy': row['strategy'], 'evaluation_status': row['evaluation_status'],
                    'finish_reason': row['finish_reason'], 'observation': _observation(row, case.get('expected_answer'))})
        dimensions = [('model',), ('language',), ('strategy',), ('category',), ('model', 'language'), ('model', 'strategy')]
        return {'run_id': run_id, 'batch_id': batch_id, 'purpose': purpose_row['purpose'] if purpose_row else None,
                'configuration': {'benchmark_schema_version': benchmark[0],
                    'case_versions': sorted({r['case_version'] for r in attempts}),
                    'template_versions': sorted({r['template_version'] for r in attempts}),
                    'template_ids': sorted({r['template_id'] for r in attempts}),
                    'models': sorted({r['model'] for r in attempts}),
                    'settings': sorted({r['settings_json'] for r in attempts}),
                    'scoring_rules': sorted({r['scoring_rule'] for r in evaluations}),
                    'provider': sorted({r['provider'] for r in attempts}),
                    'simulated_counts': dict(sorted(Counter(str(r['simulated']) for r in attempts).items())),
                    'first_attempt_utc': min((r['timestamp_utc'] for r in attempts), default=None),
                    'last_attempt_utc': max((r['timestamp_utc'] for r in attempts), default=None)},
                'validation': {'planned_manifest_rows': len(manifest), 'attempt_rows': len(attempts),
                    'evaluation_rows': len(evaluations), 'unique_manifest_combinations': len({(r['case_id'],r['language'],r['strategy'],r['model']) for r in manifest}),
                    'unique_attempt_combinations': len({(r['case_id'],r['language'],r['strategy'],r['model']) for r in attempts}),
                    'manifest_status': dict(sorted(Counter(r['status'] for r in manifest).items())), 'discrepancies': issues},
                'overall': summarize(rows),
                'tables': {'_by_'.join(fields): group_summaries(rows, fields) for fields in dimensions},
                'flagged_observations': observations,
                'limitations': ['Version labels are checked, but historical benchmark content hashes were not recorded.',
                    'No cost is calculated. Raw prompts and responses are excluded from this summary.']}


def _protected_output(target, database):
    """Protect inputs, including existing hard links to their files."""
    target = Path(target).resolve()
    folders = (ROOT / 'data/benchmark', ROOT / 'data/prompts')
    if any(target == folder.resolve() or folder.resolve() in target.parents for folder in folders):
        return True
    inputs = [Path(database)]
    for folder in folders:
        inputs.extend(path for path in folder.rglob('*') if path.is_file())
    for path in inputs:
        if target == path.resolve():
            return True
        if target.exists() and path.exists():
            try:
                if target.samefile(path):
                    return True
            except OSError:
                pass
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline read-only pilot analysis of one run and evaluation batch.')
    parser.add_argument('--database', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--batch-id', required=True)
    parser.add_argument('--output', required=True, help='Write a non-raw aggregate JSON summary to this file.')
    args = parser.parse_args(argv)
    target = Path(args.output).resolve()
    if _protected_output(target, args.database):
        parser.error('output must not overwrite the source database, benchmark or prompt files')
    result = analyze(args.database, args.run_id, args.batch_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f"Saved aggregate summary. Attempts={result['overall']['attempts']}, scored={result['overall']['scored']}, correct={result['overall']['correct']}, discrepancies={len(result['validation']['discrepancies'])}.")
    return 2 if result['validation']['discrepancies'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
