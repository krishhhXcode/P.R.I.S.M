# P.R.I.S.M. — Multilingual Prompt Intelligence Lab

P.R.I.S.M. is a planned local research platform for studying how instruction language and prompting strategy affect LLM performance on equivalent, objectively assessable tasks. The pilot is planned around 12 manually reviewed cases across three task categories, English, Hindi and Hinglish, direct and structured prompting, and two configurable models. It is exploratory, not a representative comparison of all LLMs.

## Current status

M0 establishes documentation, a local repository and a lightweight foundation check. No benchmark, model integration, experiment runner, evaluation engine or dashboard has been implemented as a production component. M3 runner and persistence are complete following the reported one-request real smoke test. M4 deterministic evaluation is implemented offline and remains in progress pending review. M1 cases and templates under `data/` are accepted for a small pilot following the reported review. M2 is complete for provider integration: Krish reported successful status-only connectivity tests for both candidate Groq models after the User-Agent fix. Fake outputs are not experimental results; future access and limits may change. A later end-to-end storage-and-evaluation smoke test remains pending.

## Local setup (Windows PowerShell)

Prerequisites: Python 3 with `venv` and Git. The foundation was checked using Python 3.14.0 and Git 2.45.1 on Windows. No third-party packages are required for the current check.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The same command runs the offline M1 validation, M2 mocked provider tests, M3 runner and persistence tests, and M4 evaluation tests. See `data/benchmark/README.md` and `data/prompts/README.md` for the pilot formats and review checklist.

Using the virtual environment's Python directly avoids requiring activation. `requirements.txt` currently contains no installable dependencies. Future milestones will specify and verify dependencies as needed. `.env.example` names the Groq key variable; it contains no credential and is not loaded automatically.

## Offline provider foundation

`prism.providers` defines validated request, response, usage and error records, a `Provider` protocol, and `FakeProvider`. Requests carry the prompt, configurable provider and model identifiers, and scalar settings; responses retain the request, raw text, latency, optional usage and error details. The fake returns configured, explicitly simulated text and latency, without making network calls. Its output is for development only and is not an experimental result. A Groq chat-completions adapter is implemented using the Python standard library and offline mock tests; Krish reported a manual status-only connectivity test for each candidate model.

## Groq adapter status

`prism.groq_provider.GroqProvider` reads `GROQ_API_KEY` from the process environment and accepts a `ProviderRequest` with provider `groq` and a caller-supplied model ID. Supported scalar settings are `temperature`, `top_p`, `max_completion_tokens`, and `seed`; individual model support is unverified. Do not put a key in source, command history, test fixtures, or tracked files. The `.env` files are ignored but are not automatically loaded. No additional Python dependency is needed. If a response or error contains the exact API key, that substring is redacted before it enters a response record; otherwise returned model text is preserved.

The budget is ₹0. Krish reported the $0 Free plan as current and a successful status-only connectivity test for each candidate model. The response text, usage, actual costs and timings were not captured; no benchmark was run. M2 is complete for its stated criteria, and durable experiment history belongs to M3. This setup does not itself authorize future live calls or smoke tests. No payment setup or paid fallback is included. The adapter has no automatic retries. `temperature=0` is converted by Groq to a very small positive value according to its compatibility documentation.

## Offline runner and local records

The Python interface plans a selected matrix before execution. Inspect `plan.request_count` and choose an explicit limit. The example below runs one fake request and stores a simulated record; the model identifier is a local test label, not a real model.

```python
from prism.runner import plan_experiment, run_experiment, inspect_attempts

plan = plan_experiment(case_ids=["extract-01"], languages=["en"],
                       strategies=["direct"], provider="fake",
                       model_ids=["local-test"], settings={})
print("Planned requests:", plan.request_count)
run_id = run_experiment(plan, "local.sqlite3", request_limit=1)
print(inspect_attempts("local.sqlite3", run_id))
```

The fake provider is the default only for `fake` plans. A real provider must be explicitly supplied; this example makes no network calls. Attempts are committed individually, including provider-returned errors. Authentication, rate-limit and Cloudflare 1010 errors stop the run after the error is saved; other returned errors do not stop it. An unexpected provider exception records its type without exception text and stops the run. There are no automatic retries. A started or interrupted attempt, or an exception without a valid provider response, has `simulated` set to null (unknown). A valid returned response retains its explicit flag: 1 for simulated and 0 for real. Missing usage is stored as null. These rules apply to newly recorded attempts; databases created by earlier runner drafts are not automatically migrated. SQLite files are ignored by Git; records may contain prompts and responses, so protect local files. No retries, dashboard or export are implemented. A later end-to-end storage-and-evaluation smoke test requires separate authorization, and the ₹0 budget remains binding.

Each saved attempt identifies its benchmark schema version, case ID and case version. Its expected answer is not stored in SQLite: resolving it requires the matching versioned benchmark file to remain available and unchanged. The runner does not snapshot or hash that file.

## Offline evaluation

`prism.evaluation.evaluate_run(database, run_id)` evaluates every recorded attempt against the matching version-labelled benchmark and appends records to an `evaluations` table; raw attempts are unchanged. Each call appends a uniquely identified batch. Retrieve it with `read_evaluation_batch(database, batch_id)`. `summarize_evaluations(results)` accepts in-memory results or SQLite rows, reports total attempts, counts by status, scored and format-assessed denominators, valid-format count and correct count, and rejects mixed or unidentified batches. An existing draft `evaluations` table without a batch ID is refused without modification; no migration is provided. Preserve those rows and migrate them explicitly before using this evaluator. Fake outcomes retain their simulated flag and are not experimental results.

The `json_answer_exact_v1` rule accepts only a complete JSON object with one string-valued `answer` key exactly matching the expected answer. Invalid JSON, duplicate keys and invalid structure are format-invalid and scored incorrect; a valid-format wrong answer is distinct. Provider failures, unfinished attempts, missing responses and unscorable version mismatches are not scored and remain visible. Benchmark and case version labels must match, but the file is not hashed or snapshotted: the correct versioned file must remain available and unchanged.

Krish reported a one-request M3 smoke test: `extract-01`, English/direct, `openai/gpt-oss-20b`, saved in `prism_smoke.sqlite3` with `simulated=0`. The response `{"answer":"Cedar"}` matched by manual inspection. This was not automated evaluation or a benchmark; no costs or other metrics are asserted.
