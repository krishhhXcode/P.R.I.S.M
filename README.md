# P.R.I.S.M. — Multilingual Prompt Intelligence Lab

P.R.I.S.M. is a planned local research platform for studying how instruction language and prompting strategy affect LLM performance on equivalent, objectively assessable tasks. The pilot is planned around 12 manually reviewed cases across three task categories, English, Hindi and Hinglish, direct and structured prompting, and two configurable models. It is exploratory, not a representative comparison of all LLMs.

## Current status

M0 establishes documentation, a local repository and a lightweight foundation check. No benchmark, model integration, experiment runner, evaluation engine or dashboard has been implemented as a production component. M3 runner and persistence are complete following the reported one-request real smoke test. M4 deterministic evaluation is complete following the reported review. M5 dashboard and export are complete for their stated criteria following the reported local check. M6 is complete for pilot execution and offline analysis after review corrections: findings are in `docs/pilot_findings.md` with aggregate tables in `docs/pilot_summary.json`. M1 cases and templates under `data/` are accepted for a small pilot following the reported review. M2 is complete for provider integration: Krish reported successful status-only connectivity tests for both candidate Groq models after the User-Agent fix. Fake outputs are not experimental results; future access and limits may change. The master architect reported a successful storage-and-evaluation check on a temporary copy of the smoke database; it is not a benchmark result.

## Local setup (Windows PowerShell)

Prerequisites: Python 3 with `venv` and Git. Offline unit tests require only the standard library. The dashboard requires Streamlit 1.59.1, which was installed in the project virtual environment. A prior headless app test used the system installation on Python 3.14.0 and Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address localhost
```

The unittest command runs offline benchmark, provider, runner, evaluator, dashboard and pilot-analysis tests. See `data/benchmark/README.md` and `data/prompts/README.md` for the pilot formats and review checklist.

Using the virtual environment's Python directly avoids requiring activation. `requirements.txt` pins Streamlit for the dashboard; Streamlit 1.59.1 was installed in the project virtual environment. `.env.example` names the Groq key variable; it contains no credential and is not loaded automatically.

## Offline provider foundation

`prism.providers` defines validated request, response, usage and error records, a `Provider` protocol, and `FakeProvider`. Requests carry the prompt, configurable provider and model identifiers, and scalar settings; responses retain the request, raw text, latency, optional usage and error details. The fake returns configured, explicitly simulated text and latency, without making network calls. Its output is for development only and is not an experimental result. A Groq chat-completions adapter is implemented using the Python standard library and offline mock tests; Krish reported a manual status-only connectivity test for each candidate model.

## Groq adapter status

`prism.groq_provider.GroqProvider` reads `GROQ_API_KEY` from the process environment and accepts a `ProviderRequest` with provider `groq` and a caller-supplied model ID. Supported scalar settings are `temperature`, `top_p`, `max_completion_tokens`, and `seed`; individual model support is unverified. Do not put a key in source, command history, test fixtures, or tracked files. The `.env` files are ignored but are not automatically loaded. The Groq adapter needs no additional Python dependency. If a response or error contains the exact API key, that substring is redacted before it enters a response record; otherwise returned model text is preserved.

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

The fake provider is the default only for `fake` plans. A real provider must be explicitly supplied; this example makes no network calls. Attempts are committed individually, including provider-returned errors. Authentication, rate-limit and Cloudflare 1010 errors stop the run after the error is saved; other returned errors do not stop it. An unexpected provider exception records its type without exception text and stops the run. There are no automatic retries. A started or interrupted attempt, or an exception without a valid provider response, has `simulated` set to null (unknown). A valid returned response retains its explicit flag: 1 for simulated and 0 for real. Missing usage is stored as null. These rules apply to newly recorded attempts; databases created by earlier runner drafts are not automatically migrated. SQLite files are ignored by Git; records may contain prompts and responses, so protect local files. No automatic retries are implemented. A later end-to-end storage-and-evaluation smoke test requires separate authorization, and the ₹0 budget remains binding.

Each saved attempt identifies its benchmark schema version, case ID and case version. Its expected answer is not stored in SQLite: resolving it requires the matching versioned benchmark file to remain available and unchanged. The runner does not snapshot or hash that file.

## Offline evaluation

`prism.evaluation.evaluate_run(database, run_id)` evaluates every recorded attempt against the matching version-labelled benchmark and appends records to an `evaluations` table; raw attempts are unchanged. Each call appends a uniquely identified batch. Retrieve it with `read_evaluation_batch(database, batch_id)`. `summarize_evaluations(results)` accepts in-memory results or SQLite rows, reports total attempts, counts by status, scored and format-assessed denominators, valid-format count and correct count, and rejects mixed or unidentified batches. An existing draft `evaluations` table without a batch ID is refused without modification; no migration is provided. Preserve those rows and migrate them explicitly before using this evaluator. Fake outcomes retain their simulated flag and are not experimental results.

The `json_answer_exact_v1` rule accepts only a complete JSON object with one string-valued `answer` key exactly matching the expected answer. Invalid JSON, duplicate keys and invalid structure are format-invalid and scored incorrect; a valid-format wrong answer is distinct. Provider failures, unfinished attempts, missing responses and unscorable version mismatches are not scored and remain visible. Benchmark and case version labels must match, but the file is not hashed or snapshotted: the correct versioned file must remain available and unchanged.

Krish reported a one-request M3 smoke test: `extract-01`, English/direct, `openai/gpt-oss-20b`, saved in `prism_smoke.sqlite3` with `simulated=0`. The response `{"answer":"Cedar"}` matched by manual inspection. This was not automated evaluation or a benchmark; no costs or other metrics are asserted.

## Local dashboard and export

Run the Streamlit command above, enter the path of an existing SQLite database, then select a run and one evaluation batch. Filter or compare by model, language, strategy and case. Counts use the filtered attempts and show scored and format-assessed denominators; provenance and missing values are explicit. The dashboard reads only and does not run or evaluate experiments. Downloaded JSON includes the selected run ID, evaluation batch ID, run purpose when recorded, and active filters even when no rows match, plus selected attempt and evaluation fields including prompts, responses and configuration; protect these files. Non-finite or unsupported export values produce an error instead of a fabricated value. No cost is calculated.

A batch reflects the stored evaluations while attempt fields are read from the current database; modifying attempts after evaluation can make the two inconsistent. Version labels are checked during evaluation but no benchmark content hash is verified. Legacy evaluation schemas without batch identifiers are not migrated. M5 is complete for the stated criteria. The 44-test offline suite passed during master review, and an earlier system-Python headless Streamlit check passed.

The master architect reported that the 36-test offline suite passed and a temporary copy of the one-case real smoke database produced a correct, format-valid `json_answer_exact_v1` result for `{"answer":"Cedar"}`. SQLite readback summarized one correct of one scored attempt with `simulated=0`. The original database was unchanged; no API call was made. This was not a full benchmark or a representative accuracy result.

Krish opened the local dashboard and downloaded JSON from a copy of the one-case smoke-test database. The master architect inspected the download and reported run and batch context, filters, and one real `extract-01` record marked format-valid and correct. The original smoke database was unchanged; no API call occurred during this check. This one case is not a full benchmark or evidence of general model performance.

For the M6 six-request smoke plan and its mandatory free-access, quota, authorization and request-limit checks, see `M6_SMOKE_PLAN.md`. The plan is not a balanced comparison and is not the 144-request pilot.

New M6 smoke-test databases record `m6_smoke_test` as a run purpose and include it in dashboard exports; older databases are not migrated and their purpose remains unknown. Future provider responses retain available finish reasons in new databases; `length` indicates an output limit and a missing reason remains unknown. Older databases remain readable with unknown finish reasons but cannot receive new attempts without a separate migration. Successful status or a correct answer alone does not establish normal completion.

The reported unbalanced `m6_smoke_test` saved six successful attempts, all six format-valid and correct, with usage present for all. One GPT OSS Hindi/structured QA response used 256 output tokens at its 256-token maximum; its finish reason was not saved, so normal completion versus truncation is unknown. This is not a model comparison or the full pilot, and no cost is inferred.

For the 144-request dry run, offline-tested manifest executor, pacing and continuation workflow, see `M6_FULL_PILOT_PLAN.md`. A separate one-request finish-reason verification has been reported successful for `openai/gpt-oss-20b`; its saved record has `finish_reason=stop`, 180 input tokens, 82 output tokens and `simulated=0`. This was not part of the full pilot, and no cost is inferred. The full pilot and its offline analysis are complete for M6 after review corrections. Any further live work requires current free-plan and remaining-quota checks and separate authorization. The ₹0 budget remains binding.

The selected saved pilot has 144 provider-success attempts and 144 scored evaluations, with 135 exact matches and 136 valid formats. See `docs/pilot_findings.md` for denominators, observations and limitations; these results do not establish a universal model ranking.
