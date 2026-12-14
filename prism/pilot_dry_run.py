"""Credential-free full-pilot dry run; deliberately cannot execute a plan."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path

from prism.m6_smoke import MODEL_A, MODEL_B
from prism.runner import ROOT, plan_experiment


def build_dry_run(*, model_a=MODEL_A, model_b=MODEL_B, rpm=10, daily_limit=100,
                  interval_seconds=7.0, request_limit=144, per_model_limit=72,
                  remaining_a=None, remaining_b=None, verification_model=None):
    if not isinstance(model_a, str) or not isinstance(model_b, str) or not model_a.strip() or not model_b.strip():
        raise ValueError('model IDs must be nonempty strings')
    model_a, model_b = model_a.strip(), model_b.strip()
    if model_a == model_b:
        raise ValueError('model IDs must differ')
    for name, value in (('rpm', rpm), ('daily_limit', daily_limit), ('request_limit', request_limit),
                        ('per_model_limit', per_model_limit)):
        if type(value) is not int or value < 1:
            raise ValueError(f'{name} must be a positive integer')
    if type(interval_seconds) not in (int, float) or not math.isfinite(interval_seconds) or interval_seconds <= 60 / rpm:
        raise ValueError('global interval must be strictly greater than 60 / rpm')
    for value in (remaining_a, remaining_b):
        if value is not None and (type(value) is not int or value < 0 or value > daily_limit):
            raise ValueError('remaining request quota must be between zero and the daily limit')
    if verification_model not in (None, 'a', 'b'):
        raise ValueError('verification model must be a, b or unknown')
    benchmark = json.loads((ROOT / 'data/benchmark/cases.v1.json').read_text(encoding='utf-8'))
    cases = benchmark['cases']
    if len(cases) != 12 or len({case['id'] for case in cases}) != 12:
        raise ValueError('reviewed pilot must contain 12 unique cases')
    plan = plan_experiment(case_ids=[case['id'] for case in cases], languages=['en', 'hi', 'hinglish'],
                           strategies=['direct', 'structured'], provider='groq',
                           model_ids=[model_a, model_b], settings={'max_completion_tokens': 256})
    counts = Counter(attempt.request.model for attempt in plan.attempts)
    if plan.request_count != 144 or set(counts.values()) != {72}:
        raise ValueError('unexpected pilot matrix')
    issues = []
    if request_limit != plan.request_count:
        direction = 'below' if request_limit < plan.request_count else 'above'
        issues.append(f'total request limit is {direction} 144')
    if per_model_limit != 72:
        direction = 'below' if per_model_limit < 72 else 'above'
        issues.append(f'per-model request limit is {direction} 72')
    if per_model_limit > daily_limit:
        issues.append('per-model request limit exceeds supplied daily limit')
    if daily_limit < 72:
        issues.append('daily limit is below 72 per model')
    if verification_model is None:
        issues.append('hypothetical additional finish-reason verification model and one-request reserve are unknown')
    for key, label, remaining in (('a', model_a, remaining_a), ('b', model_b, remaining_b)):
        required = 72 + int(verification_model == key)
        if remaining is None:
            issues.append(f'remaining daily requests unknown for {label}')
        elif remaining < required:
            issues.append(f'remaining daily requests below {required} for {label} including verification reserve')
    return plan, dict(counts), issues


def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline full-pilot dry run only; no execution option exists.')
    parser.add_argument('--model-a', default=MODEL_A)
    parser.add_argument('--model-b', default=MODEL_B)
    parser.add_argument('--rpm', type=int, default=10, help='Assumed maximum requests per minute per model.')
    parser.add_argument('--daily-limit', type=int, default=100, help='Assumed maximum requests per day per model.')
    parser.add_argument('--interval-seconds', type=float, default=7.0, help='Proposed global spacing; this command cannot execute.')
    parser.add_argument('--request-limit', type=int, default=144)
    parser.add_argument('--per-model-limit', type=int, default=72)
    parser.add_argument('--remaining-a', type=int)
    parser.add_argument('--remaining-b', type=int)
    parser.add_argument('--verification-model', choices=('a', 'b'), help='Model for a hypothetical additional one-request finish-reason check in quota planning.')
    args = parser.parse_args(argv)
    try:
        plan, counts, issues = build_dry_run(model_a=args.model_a, model_b=args.model_b, rpm=args.rpm,
            daily_limit=args.daily_limit, interval_seconds=args.interval_seconds, request_limit=args.request_limit,
            per_model_limit=args.per_model_limit, remaining_a=args.remaining_a, remaining_b=args.remaining_b,
            verification_model=args.verification_model)
    except ValueError as exc:
        parser.error(str(exc))
    print('DRY RUN ONLY: no database, credentials, requests, scheduling or execution.')
    print(f'Planned requests: {plan.request_count}; per model: {json.dumps(counts, sort_keys=True)}')
    print(f'Assumptions (not verified): {args.rpm} requests/minute/model, {args.daily_limit} requests/day/model; proposed global interval {args.interval_seconds:g}s.')
    print(f'Proposed total limit: {args.request_limit}; per-model limit: {args.per_model_limit}; max completion tokens per request: 256.')
    print('Benchmark versions:', ', '.join(sorted({a.benchmark_version for a in plan.attempts})))
    print('Case versions:', ', '.join(sorted({a.case_version for a in plan.attempts})))
    print('Template versions:', ', '.join(sorted({a.template_version for a in plan.attempts})))
    print('Version labels do not verify file contents; no hashes are recorded.')
    for n, attempt in enumerate(plan.attempts, 1):
        print(f'{n:03d}. {attempt.case_id} v{attempt.case_version} | {attempt.language} | {attempt.strategy} | {attempt.request.model} | {attempt.template_id} v{attempt.template_version} | benchmark v{attempt.benchmark_version}')
    if args.verification_model is None:
        print('Hypothetical additional finish-reason verification reserve: unknown model; the one-request reserve cannot be allocated.')
    else:
        selected = args.model_a.strip() if args.verification_model == 'a' else args.model_b.strip()
        print(f'Hypothetical additional finish-reason verification reserve: one request for {selected}.')
    print('Quota observations:', '; '.join(issues) if issues else 'supplied remaining request counts cover the matrix and reserved verification call, subject to independent verification and concurrent use.')
    print('STATUS: a manifest-backed paced executor exists and was offline-tested. The one-request finish-reason verification and the 144-request pilot were completed.')
    print('BLOCKED: this dry-run command cannot execute requests. Any future live run requires independently checked current free access and request and token quotas, plus explicit authorization. INR 0 budget remains binding.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
