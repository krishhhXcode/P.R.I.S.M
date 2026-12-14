"""Sequential experiment plans and local SQLite attempt records.

No provider is constructed or invoked during planning. Callers must explicitly
supply a provider and request limit to execute a plan.
"""

import itertools
import json
import sqlite3
import string
import time
import uuid
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from prism.providers import FakeProvider, Provider, ProviderRequest, ProviderResponse

ROOT = Path(__file__).resolve().parents[1]
STOP_ERROR_CODES = frozenset({'authentication', 'rate_limit', 'cloudflare_1010'})


@dataclass(frozen=True)
class PlannedAttempt:
    case_id: str
    benchmark_version: str
    case_version: str
    template_id: str
    template_version: str
    language: str
    strategy: str
    request: ProviderRequest


@dataclass(frozen=True)
class ExperimentPlan:
    attempts: tuple[PlannedAttempt, ...]

    @property
    def request_count(self) -> int:
        return len(self.attempts)


def _selection(values: object, name: str) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"{name} must be a nonempty list or tuple")
    if any(not isinstance(item, str) or not item.strip() for item in values):
        raise ValueError(f"{name} must contain nonempty strings")
    if len(set(values)) != len(values):
        raise ValueError(f"{name} must not contain duplicates")
    return tuple(values)


def plan_experiment(*, case_ids: list[str], languages: list[str], strategies: list[str],
                    provider: str, model_ids: list[str], settings: Mapping,
                    benchmark_path: Path = ROOT / 'data/benchmark/cases.v1.json',
                    templates_path: Path = ROOT / 'data/prompts/templates.v1.json') -> ExperimentPlan:
    """Validate selections and render the complete plan without making requests."""
    cases_selected = _selection(case_ids, 'case_ids')
    langs = _selection(languages, 'languages')
    strats = _selection(strategies, 'strategies')
    models = _selection(model_ids, 'model_ids')
    if provider not in ('fake', 'groq'):
        raise ValueError('provider must be fake or groq')
    # Validate common settings before building the plan; never accept secrets as settings.
    if not isinstance(settings, Mapping) or set(settings) - {'temperature', 'top_p', 'max_completion_tokens', 'seed'}:
        raise ValueError('unsupported settings')
    for name, value in settings.items():
        if name in ('temperature', 'top_p'):
            if type(value) not in (int, float) or not 0 <= value <= (2 if name == 'temperature' else 1):
                raise ValueError(f'invalid {name}')
        elif type(value) is not int or (name == 'max_completion_tokens' and value < 1):
            raise ValueError(f'invalid {name}')
    benchmark = json.loads(Path(benchmark_path).read_text(encoding='utf-8'))
    template_data = json.loads(Path(templates_path).read_text(encoding='utf-8'))
    case_items = benchmark['cases']
    template_items = template_data['templates']
    cases = {case['id']: case for case in case_items}
    templates = {(item['language'], item['strategy']): item for item in template_items}
    if len(cases) != len(case_items) or len(templates) != len(template_items):
        raise ValueError('duplicate cases or templates')
    if any(case_id not in cases for case_id in cases_selected):
        raise ValueError('unknown case ID')
    if any((lang, strategy) not in templates for lang in langs for strategy in strats):
        raise ValueError('unknown language or strategy')
    if not isinstance(benchmark.get('schema_version'), str) or not benchmark['schema_version'].strip():
        raise ValueError('missing benchmark version')
    attempts = []
    for case_id, language, strategy, model in itertools.product(cases_selected, langs, strats, models):
        case = cases[case_id]
        template = templates[(language, strategy)]
        if case.get('review_status') != 'reviewed_for_pilot' or template.get('review_status') != 'reviewed_for_pilot':
            raise ValueError('case and template must be reviewed for the pilot')
        for value in (case.get('version'), template.get('id'), template.get('version'), case.get('source'), case.get('task', {}).get(language)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError('missing case or template data')
        text = template['template']
        fields = [name for _, name, _, _ in string.Formatter().parse(text) if name is not None]
        if sorted(fields) != ['source', 'task']:
            raise ValueError('template must contain exactly task and source placeholders')
        prompt = text.format(task=case['task'][language], source=case['source'])
        request = ProviderRequest(provider, model, prompt, settings)
        attempts.append(PlannedAttempt(case_id, benchmark['schema_version'], case['version'],
                                       template['id'], template['version'], language, strategy, request))
    return ExperimentPlan(tuple(attempts))


_SCHEMA = '''CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, timestamp_utc TEXT NOT NULL,
    benchmark_version TEXT NOT NULL, case_id TEXT NOT NULL, case_version TEXT NOT NULL,
    template_id TEXT NOT NULL, template_version TEXT NOT NULL, language TEXT NOT NULL,
    strategy TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
    settings_json TEXT NOT NULL, prompt TEXT NOT NULL, status TEXT NOT NULL,
    raw_response TEXT, error_code TEXT, error_message TEXT, raw_error TEXT,
    latency_ms REAL, usage_present INTEGER, input_tokens INTEGER, output_tokens INTEGER,
    simulated INTEGER, finish_reason TEXT
)'''


def run_experiment(plan: ExperimentPlan, database: str | Path, *, request_limit: int,
                   provider: Provider | None = None, purpose: str | None = None) -> str:
    """Execute sequentially with a hard limit and independently committed attempts.

    Defaults to FakeProvider only for fake plans. Real providers require explicit
    injection. An unexpected provider exception is recorded without its text and
    stops the run. Authentication, rate-limit and Cloudflare-block errors also
    stop after recording; other provider-returned errors do not stop the run.
    """
    if not isinstance(plan, ExperimentPlan) or not plan.attempts:
        raise ValueError('a nonempty experiment plan is required')
    if type(request_limit) is not int or request_limit < 1 or plan.request_count > request_limit:
        raise ValueError('planned request count exceeds the explicit positive request limit')
    providers = {attempt.request.provider for attempt in plan.attempts}
    if len(providers) != 1:
        raise ValueError('a plan must use one provider')
    name = next(iter(providers))
    if provider is None:
        if name != 'fake':
            raise ValueError('real providers must be explicitly supplied')
        provider = FakeProvider()
    if name == 'groq':
        from prism.groq_provider import GroqProvider
        if not isinstance(provider, GroqProvider):
            raise ValueError('groq plans require GroqProvider')
    elif name != 'fake':
        raise ValueError('unsupported provider')
    if purpose is not None and (not isinstance(purpose, str) or not purpose.strip()):
        raise ValueError('purpose must be a nonempty string or None')
    run_id = uuid.uuid4().hex
    with closing(sqlite3.connect(str(database))) as db:
        attempts_exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='attempts'").fetchone()
        if attempts_exists and 'finish_reason' not in {row[1] for row in db.execute('PRAGMA table_info(attempts)')}:
            raise ValueError('legacy attempts schema lacks finish_reason; use a new database; no migration performed')
        if purpose is not None:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
                raise ValueError('run purpose requires a new, empty database; no migration is performed')
            db.execute('CREATE TABLE run_metadata (run_id TEXT PRIMARY KEY, purpose TEXT NOT NULL)')
            db.execute('INSERT INTO run_metadata (run_id, purpose) VALUES (?, ?)', (run_id, purpose))
        db.execute(_SCHEMA)
        db.commit()
        for attempt in plan.attempts:
            request = attempt.request
            timestamp = datetime.now(timezone.utc).isoformat()
            cursor = db.execute('''INSERT INTO attempts
                (run_id, timestamp_utc, benchmark_version, case_id, case_version, template_id,
                 template_version, language, strategy, provider, model, settings_json, prompt, status, simulated)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (run_id, timestamp, attempt.benchmark_version, attempt.case_id, attempt.case_version,
                 attempt.template_id, attempt.template_version, attempt.language, attempt.strategy,
                 request.provider, request.model, json.dumps(dict(request.settings), sort_keys=True),
                 request.prompt, 'started', None))
            db.commit()
            start = time.monotonic()
            try:
                result = provider.generate(request)
                if not isinstance(result, ProviderResponse) or result.request != request:
                    raise ValueError('provider returned an invalid response')
                if result.simulated != (name == 'fake'):
                    raise ValueError('provider simulation flag does not match plan')
            except Exception as exc:
                elapsed = (time.monotonic() - start) * 1000
                # Exception text may contain credentials or private request data.
                db.execute('UPDATE attempts SET status=?, error_code=?, error_message=?, latency_ms=? WHERE id=?',
                           ('error', 'provider_exception', type(exc).__name__, elapsed, cursor.lastrowid))
                db.commit()
                break
            error = result.error
            usage = result.usage
            db.execute('''UPDATE attempts SET status=?, raw_response=?, error_code=?, error_message=?, raw_error=?,
                latency_ms=?, usage_present=?, input_tokens=?, output_tokens=?, simulated=?, finish_reason=? WHERE id=?''',
                (result.status, result.raw_response, error.code if error else None,
                 error.message if error else None, error.raw_error if error else None, result.latency_ms,
                 int(usage is not None), usage.input_tokens if usage else None,
                 usage.output_tokens if usage else None, int(result.simulated), result.finish_reason, cursor.lastrowid))
            db.commit()
            if error is not None and error.code in STOP_ERROR_CODES:
                break
    return run_id


def inspect_attempts(database: str | Path, run_id: str) -> list[dict]:
    """Read stored attempts without creating a database or contacting a provider."""
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError('run_id is required')
    uri = Path(database).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        records = [dict(row) for row in db.execute('SELECT * FROM attempts WHERE run_id=? ORDER BY id', (run_id,))]
        for record in records:
            record.setdefault('finish_reason', None)
        return records
