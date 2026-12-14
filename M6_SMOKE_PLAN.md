# M6 six-request smoke-test plan

Status: a six-request real pipeline smoke test has been reported; the full pilot was subsequently run and its offline analysis remains in review. This smoke test checks the pipeline; it is not a representative benchmark or evidence of model performance. The hard budget is ₹0.

## Exact planned matrix

`extract-01` is answerable structured extraction; `qa-03` is unanswerable document QA. Both use reviewed benchmark and prompt version 1.0. Each model appears in each language and all six language/strategy pairs appear once. This is a deliberately incomplete and unbalanced matrix: case, model and strategy are not fully crossed, so do not compare model accuracy or generalize from it. The full 144-request pilot is separate and is not authorized here.

| Request | Model | Case | Language | Strategy |
| --- | --- | --- | --- | --- |
| 1 | openai/gpt-oss-20b | extract-01 | en | direct |
| 2 | openai/gpt-oss-20b | qa-03 | hi | structured |
| 3 | openai/gpt-oss-20b | extract-01 | hinglish | direct |
| 4 | qwen/qwen3.8-27b | qa-03 | en | structured |
| 5 | qwen/qwen3.8-27b | extract-01 | hi | direct |
| 6 | qwen/qwen3.8-27b | qa-03 | hinglish | structured |

Each request sets `max_completion_tokens=256`; this is a maximum, not a prediction of usage. Input token requirements, model-specific settings support, live access and actual usage are not verified. Model IDs are configurable with `--model-a` and `--model-b`.

## Before any real execution

1. Obtain separate authorization for these six requests. Recheck the account billing page and verify the $0 Free plan is currently active, that neither billing nor paid access will be used, and that both model IDs are available on that free access. Do not enable billing or add payment details. Stop if free access cannot be verified.
2. Check current request and token quotas for both models and confirm enough free capacity for all six requests, including input and up to 256 completion tokens per request. The previous reported limits may have changed. Stop if remaining free quota or zero-cost eligibility is uncertain. The script cannot independently verify account status, quota or cost: its confirmation flags are the operator's attestations, not an enforcement mechanism or cost guarantee.
3. Ensure `GROQ_API_KEY` is already supplied securely in the process environment. Do not print it, put it in commands, files or logs, or include it in model settings. The adapter reads it only for real execution.
4. Verify the benchmark and prompt files are the intended reviewed versions and remain unchanged. Version labels are checked, but content hashes are not verified. Ensure the selected database path does not already exist.

## Plan and execute

From the repository root, display the plan without creating a database or making a request:

```powershell
.\.venv\Scripts\python.exe -m prism.m6_smoke --provider groq
```

Only after the checks and separate authorization above, an explicit execution would be:

```powershell
.\.venv\Scripts\python.exe -m prism.m6_smoke --provider groq --execute --request-limit 6 --confirm-free-plan --confirm-quota --database prism_m6_smoke.sqlite3
```

The two confirmations assert the checks above; omit them and the script stops before creating a database or making a call. `--execute` and an explicit request limit are required. The plan is printed before execution. The database is created exclusively and existing paths are never overwritten. A run-specific `m6_smoke_test` purpose is stored in a new `run_metadata` table and included in dashboard exports even if the database is renamed; older databases are not migrated and their purpose displays as unknown. The runner is sequential and stops after recording authentication, rate-limit or Cloudflare 1010 errors; it does not retry automatically or switch providers. Unexpected provider exceptions also stop the run. Do not assume all six attempts ran if execution stopped. The script evaluates the attempts that were actually recorded and prints the run ID, evaluation batch ID, status and error-code counts, missing-usage count and evaluation denominators. It prints neither credentials nor response text. A failure may leave a partially completed database; preserve it and inspect before any further action.

For a no-network rehearsal, use `--provider fake --execute --request-limit 6 --database <new-path>`; all results are simulated, not experimental data.

## Inspect and dashboard

Review the printed attempt status and error-code counts, the number of attempts with missing or unknown usage, and `total_attempts`, `scored_attempts`, `format_assessed_attempts`, `format_valid_attempts`, `correct_attempts` and status counts. Failures, unfinished attempts and unscorable or missing responses must remain visible; a denominator is the recorded attempts or assessed/scored subset, not the six planned requests if the run stopped early. The output never infers a cost. Future new databases retain the provider finish reason when supplied: `length` indicates an output limit, while a missing value is unknown. A successful adapter status or correct answer alone does not prove normal completion. Older databases lack the field and are read as unknown; the runner refuses new writes to those databases without a separate migration. Preserve the database locally and protect its prompts and responses.

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address localhost
```

In the local dashboard select the new database, then the printed run and evaluation batch. Inspect attempt status, error code/message, missing usage, simulation provenance and evaluation counts; export only if needed. Do not mix this smoke test with real pilot results. Review filters and denominators before drawing any conclusions.

## Reported smoke outcome

The saved run was labelled `m6_smoke_test`. All six attempts succeeded, all six responses were format-valid and evaluated correct, and usage was present for all six. The GPT OSS Hindi/structured QA response recorded 256 output tokens against its 256-token maximum; its answer was correct but its finish reason was not saved, so normal completion versus truncation is unknown. This unbalanced pipeline smoke test is not a model comparison or the full pilot; no cost is inferred.
