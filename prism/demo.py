"""Create a small simulated dashboard database, entirely offline."""

import argparse
from pathlib import Path

from prism.evaluation import evaluate_run
from prism.providers import FakeProvider
from prism.runner import plan_experiment, run_experiment


def create_demo(database):
    """Create a new database; never append to or overwrite an existing file."""
    path = Path(database)
    plan = plan_experiment(case_ids=['extract-01', 'extract-02'],
                           languages=['en', 'hi', 'hinglish'],
                           strategies=['direct', 'structured'], provider='fake',
                           model_ids=['simulated-demo'], settings={})
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents accidental changes to an existing database.
    with path.open('xb'):
        pass
    run_id = run_experiment(plan, path, request_limit=plan.request_count,
                            provider=FakeProvider('{"answer":"Cedar"}'),
                            purpose='SIMULATED DEMO - NOT EXPERIMENTAL RESULTS')
    results = evaluate_run(path, run_id)
    return run_id, results[0]['batch_id']


def main(argv=None):
    parser = argparse.ArgumentParser(description='Create a new offline simulated dashboard demo.')
    parser.add_argument('--database', default='results/simulated_demo.sqlite3',
                        help='New database path; existing files are never overwritten.')
    args = parser.parse_args(argv)
    try:
        run_id, batch_id = create_demo(args.database)
    except FileExistsError:
        parser.error('database already exists; choose a new path (no files were overwritten)')
    print('SIMULATED DEMO ONLY: fake provider responses are not experimental results.')
    print(f'Database: {args.database}\nRun: {run_id}\nEvaluation batch: {batch_id}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
