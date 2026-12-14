# M6 full-pilot preparation

**Status: the full pilot has been executed and its offline analysis completed for M6 after review corrections; a separate one-request live finish-reason verification was reported successful.** The steps below document the preflight for any future live execution; they do not authorize a repeat. The hard budget is ₹0; no paid fallback, billing enablement or payment details are authorized.

## Matrix and offline dry run

The intended single repetition is all 12 reviewed cases × English, Hindi and Hinglish × direct and structured × two configurable models: **144 planned requests, 72 per model**, before any retry. Benchmark schema version and case versions are `1.0`; the six template IDs and versions are read from `data/prompts/templates.v1.json` (currently version `1.0`). The dry run lists every case, language, strategy, model and template ID, and the exact versions and request settings. `max_completion_tokens=256` is a maximum, not predicted usage. Models and settings require review before execution.

```powershell
.\.venv\Scripts\python.exe -m prism.pilot_dry_run
```

The command is offline, creates no database, does not access keys, and has **no execution option**. It uses the latest user-reported assumptions of 10 requests/minute and 100 requests/day per model; limits and available quota may change. To explore supplied remaining request counts without treating them as verified:

```powershell
.\.venv\Scripts\python.exe -m prism.pilot_dry_run --rpm 10 --daily-limit 100 --interval-seconds 7 --request-limit 144 --per-model-limit 72 --remaining-a 73 --remaining-b 72 --verification-model a
```

All flags are planning inputs, not proof of available access or quota. The original finish-reason check is complete. The supplied remaining counts model a future hypothetical plan that also reserves a separate additional finish-reason check: `--verification-model a` reserves one extra request for model A, so the example requires 73 remaining for A and 72 for B. This conservative hypothetical reserve does not mean another check is required. With no verification model selected, the reserve is explicitly unknown and the dry run does not claim request quota suffices. Total limits below or above 144, per-model limits below or above 72, and per-model limits exceeding the supplied daily limit are flagged. Invalid or insufficient limits are reported; even when request counts appear sufficient, the tool remains blocked from executing. It cannot verify the account, token limits, other concurrent usage, current pricing or ₹0 eligibility. The version labels do not verify file contents: matching benchmark and template files must be preserved unchanged. The current implementation does not snapshot or hash content.

## Required preflight before any live execution

1. Obtain separate explicit authorization for the intended live work. Verify the Groq account is on the current free plan, both model IDs are enabled on that free access, and that no payment or paid service will be used. Stop if free eligibility, billing status or the ₹0 budget cannot be assured.
2. Independently inspect **current** per-model and account-wide limits and remaining request and token quotas, reset times, and any other consumers. The latest user-provided request limits were 10/minute and 100/day per model, plus token limits, not a guarantee of current availability. The full matrix requires 72 remaining requests per model, plus one additional request for the selected verification model if the check has not yet happened in the same quota window; input tokens and actual output usage are unknown. Reserve capacity for that separate verification call and any other usage. If a fresh quota snapshot is taken after the check, account for the call already consumed rather than counting it twice. If capacity or cost is uncertain, stop rather than running or assuming a reset. Do not add payment details.
3. Verify the selected benchmark and template versions, model IDs, settings and the Free-plan limits at the time of execution. Preserve the matching files unchanged; version labels are not content-hash verification. Keep the API key in the environment and out of output, files, logs and settings.
4. A separate one-request live finish-reason verification has been reported successful for `openai/gpt-oss-20b`: the saved SQLite record contains `finish_reason=stop`, 180 input tokens, 82 output tokens and `simulated=0`. It was not part of the full pilot, and no cost is inferred. Account for this request if it falls in the applicable quota window and recheck current free access and remaining request/token quota before any separately authorized pilot. `length` and missing reasons remain distinct; a missing reason cannot prove normal completion. The dry-run tool reports the documented completion without inspecting this record.

## Offline executor and operator workflow

`prism.full_pilot` defaults to a credential-free dry run. It makes no database and no calls without `--execute`. The more detailed `prism.pilot_dry_run` lists the matrix and quota assumptions and cannot execute requests. The manifest-backed paced executor was offline-tested; confirm all current preflight conditions and obtain separate authorization before any future real run. Use `--model-a` and `--model-b` to choose distinct nonblank model IDs for a new manifest; both dry-run and execution output display the selected IDs. Omitted options use the candidate IDs.

```powershell
.\.venv\Scripts\python.exe -m prism.full_pilot
```

Only after separate authorization and the preflight above, the initial command would be:

```powershell
.\.venv\Scripts\python.exe -m prism.full_pilot --execute --database prism_m6_full_pilot.sqlite3 --total-cap 144 --per-model-cap 72 --rpm 10 --interval-seconds 7 --confirm-free --confirm-quota --confirm-finish-check
```

The confirmation flags are **operator attestations**, not automated checks or a cost guarantee. They assert that current free access and request/token quota have been independently verified, and that the separately authorized finish-reason check has been completed. If any of these cannot be confirmed within the ₹0 budget, stop. Quota must include the verification call, earlier activity, concurrent users and model/account token limits. Configured caps count attempted calls, including failed and interrupted attempts; they are not quota verification. Caps may be set lower, never above 144 total or 72 per model. There is no retry functionality or paid fallback.

The executor exclusively creates the new database and commits a uniquely constrained 144-item manifest and `m6_full_pilot` purpose before any call. Each item includes versions, model, settings and rendered prompt. It commits a `started` claim and attempt before calling the provider, then records response or error, usage, latency, finish reason and completion time when available. Any provider or unexpected error stops the session; storage failures stop execution. Missing values remain unknown. Each invocation waits a full interval before its first request and uses a monotonic clock thereafter. The default 7-second global interval is stricter than the last reported 10/minute/model for this process alone; it cannot guarantee compliance with current quotas, other clients, token limits or provider windows. Choose stricter verified limits as necessary.

Unexpected provider exceptions record nonnegative elapsed latency when measurable; exception text is withheld. A normal interruption leaves a previously started item as `started` (ambiguous): it may have reached the provider. No automatic resend occurs. Continuation is a separate deliberate action after inspecting state and rechecking access, quota and authorization:

```powershell
.\.venv\Scripts\python.exe -m prism.full_pilot --execute --continue-run --database prism_m6_full_pilot.sqlite3 --total-cap 144 --per-model-cap 72 --rpm 10 --interval-seconds 7 --confirm-free --confirm-quota --confirm-finish-check
```

On continuation, the CLI displays the saved manifest model IDs in their original A/B order, planned counts, attempt counts and state; it does not construct a new default plan. Model overrides are optional, but any supplied `--model-a` or `--model-b` must match the corresponding saved ID. Continuation skips every previously started item, including failed and ambiguous items, and counts them against the caps. It never retries. A per-item retry mechanism is not implemented. Execution reports `complete` only when all 144 items succeeded, `partial / cap reached` when planned items remain, `failed` when an error is recorded, and `ambiguous` when a started outcome is unresolved. Execution exit codes are 0 for complete, 3 for partial, 2 for failure or validation error, and 4 for ambiguous; ambiguous takes precedence if both ambiguous and failed items exist. A successful dry inspection returns 0 without claiming the pilot is complete. `status(path)` reports planned/status counts and total/per-model attempts; `inspect_manifest(path)` returns each item's state and timestamps for local inspection. The existing evaluator can evaluate recorded attempts and the dashboard can inspect their evaluation batch, but planned items without attempts appear only in the manifest.

An exclusive lock file and a persistent SQLite executor lease prevent concurrent sessions. A hard process crash can leave either lock behind; the executor will refuse automatic recovery. Before any manual lock/lease removal, an operator must establish that no executor is active, preserve the database, inspect ambiguous attempts and obtain appropriate authorization. No automatic stale-lock clearing is implemented. A failed initialization can leave a new file without a complete manifest; preserve and inspect it rather than overwriting it.

## Evaluation and inspection after an authorized run

Evaluate recorded attempts with the version-matched benchmark and a specific evaluation batch. Keep planned, attempted, successful, failed, unfinished, ambiguous, format-assessed and scored denominators distinct; missing responses or version mismatches are not silently excluded. Inspect `finish_reason`, especially `length` and null, alongside raw text and usage; correctness or adapter success alone does not prove normal completion. Dashboard inspection and JSON export must use the intended run and one batch. Do not calculate cost unless recorded usage and verified applicable pricing support it; the current dashboard does not calculate cost. Report latency and missing usage without inventing values. The pilot is small, uses English source text and is not evidence of universal model superiority.
