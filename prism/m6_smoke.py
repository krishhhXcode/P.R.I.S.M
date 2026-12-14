"""Prepare an explicitly gated six-request M6 connectivity smoke test."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

from prism.evaluation import evaluate_run, summarize_evaluations
from prism.runner import ExperimentPlan, inspect_attempts, plan_experiment, run_experiment

MODEL_A = 'openai/gpt-oss-20b'
MODEL_B = 'qwen/qwen3.8-27b'
# Each model appears in all three languages; each language/strategy pair appears once.
MATRIX = (
    ('a', 'extract-01', 'en', 'direct'),
    ('a', 'qa-03', 'hi', 'structured'),
    ('a', 'extract-01', 'hinglish', 'direct'),
    ('b', 'qa-03', 'en', 'structured'),
    ('b', 'extract-01', 'hi', 'direct'),
    ('b', 'qa-03', 'hinglish', 'structured'),
)


def build_plan(provider='fake', model_a=MODEL_A, model_b=MODEL_B):
    if not isinstance(model_a, str) or not isinstance(model_b, str) or not model_a.strip() or not model_b.strip():
        raise ValueError('model identifiers must be nonempty')
    model_a, model_b = model_a.strip(), model_b.strip()
    if model_a == model_b:
        raise ValueError('the two model identifiers must differ after trimming')
    models = {'a': model_a, 'b': model_b}
    attempts = []
    for model, case, language, strategy in MATRIX:
        subplan = plan_experiment(case_ids=[case], languages=[language], strategies=[strategy],
                                  provider=provider, model_ids=[models[model]],
                                  settings={'max_completion_tokens': 256})
        attempts.extend(subplan.attempts)
    return ExperimentPlan(tuple(attempts))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Plan a six-request M6 smoke test; defaults to planning only.')
    parser.add_argument('--provider', choices=('fake', 'groq'), default='fake')
    parser.add_argument('--model-a', default=MODEL_A)
    parser.add_argument('--model-b', default=MODEL_B)
    parser.add_argument('--database', default='prism_m6_smoke.sqlite3')
    parser.add_argument('--execute', action='store_true', help='Explicitly execute the displayed plan.')
    parser.add_argument('--request-limit', type=int, help='Explicit maximum number of requests.')
    parser.add_argument('--confirm-free-plan', action='store_true', help='Attest that current account access is free and no billing is enabled.')
    parser.add_argument('--confirm-quota', action='store_true', help='Attest current free quota is sufficient for the whole plan.')
    args = parser.parse_args(argv)
    try:
        plan = build_plan(args.provider, args.model_a, args.model_b)
    except ValueError as exc:
        parser.error(str(exc))
    print('M6 smoke test only; not the full benchmark or evidence of model performance.')
    print(f'Provider: {args.provider}; planned requests: {plan.request_count}; max completion tokens per request: 256 (maximum, not predicted usage)')
    for index, attempt in enumerate(plan.attempts, 1):
        print(f'{index}. {attempt.request.model} | {attempt.case_id} | {attempt.language} | {attempt.strategy}')
    print('Plan uses two cases; it is not a balanced comparison. No costs are calculated.', flush=True)
    if not args.execute:
        print('Plan only; no database was created and no requests were made.')
        return 0
    if args.request_limit is None or args.request_limit < plan.request_count:
        print('Stopped: an explicit request limit at least equal to the planned count is required.')
        return 2
    if args.provider == 'groq' and not (args.confirm_free_plan and args.confirm_quota):
        print('Stopped: current free access and sufficient free quota must both be verified and confirmed.')
        return 2
    path = Path(args.database)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except FileExistsError:
        print('Stopped: the selected database already exists; choose a new path.')
        return 2
    except OSError as exc:
        print(f'Stopped: could not create the new database ({type(exc).__name__}).')
        return 2
    if args.provider == 'groq':
        from prism.groq_provider import GroqProvider
        provider = GroqProvider()
    else:
        provider = None  # runner defaults to FakeProvider for fake plans only
    run_id = run_experiment(plan, path, request_limit=args.request_limit, provider=provider, purpose='m6_smoke_test')
    records = inspect_attempts(path, run_id)
    results = evaluate_run(path, run_id)
    print(f'Database: {path}; run ID: {run_id}; evaluation batch: {results[0]["batch_id"]}')
    print('Attempt statuses:', json.dumps(dict(Counter(row['status'] for row in records)), sort_keys=True))
    print('Error codes:', json.dumps(dict(Counter(row['error_code'] for row in records if row['error_code'])), sort_keys=True))
    print('Usage missing or unknown:', sum(row['usage_present'] != 1 for row in records), '/', len(records))
    print('Evaluation counts:', json.dumps(summarize_evaluations(results), sort_keys=True))
    print('Finish reasons (null means unknown; length indicates an output limit):',
          json.dumps(dict(Counter(row['finish_reason'] or 'unknown' for row in records)), sort_keys=True))
    print('Inspect the saved run and selected evaluation batch in the local dashboard. No cost was inferred.')
    if len(records) != plan.request_count or any(row['status'] != 'success' for row in records):
        print('Smoke test incomplete or failed; inspect saved attempts before any further action.')
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
