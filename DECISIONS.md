# Decisions

## 2026-12-14 — Local Python foundation

Use a simple local Python architecture, with SQLite and the stated MVP libraries as needed. This fits a small controlled pilot without a server or deployment infrastructure. M0 uses the standard-library unittest runner, so its check requires no third-party installation.

## 2026-12-14 — Provider, models and pricing deferred

Provider selection, model identifiers and pricing are not verified. Keep them configurable and defer selection and cost claims until evidence and an implementation task are available.

## 2026-12-14 — Pilot scope and experimental integrity

Plan for 12 manually reviewed cases in three categories, three instruction languages, two prompt strategies and two configurable models. The categories were subsequently selected and the cases accepted for the small pilot, as recorded below. Keep prompt engineering in scope; learned soft prompt tuning is a separate future extension. Preserve failures, missing usage and cost, raw records and reproducible scoring.

## 2026-12-14 — M1 categories and draft format

Use structured information extraction, classification and document-based question answering, including answerable and unanswerable cases. Store draft cases and prompt templates as versioned UTF-8 JSON with a common JSON answer contract; human review is required before use. The M1–M8 sequence follows the corrected roadmap. Hinglish is a code-mixed condition.

## 2026-12-14 — Fixed English source in M1 draft

Keep each case source in English across instruction-language and strategy conditions to isolate instruction variation while holding source text constant. Conclusions are limited to instruction-language variation over English source content and do not establish performance on translated sources. Hinglish is code-mixed and variable; subsequent review is recorded below.

## 2026-12-14 — Pilot review and offline provider foundation

Accept the reviewed cases and templates as version 1.0 for the limited pilot, based on the reported reviews recorded in `data/benchmark/REVIEW.md`, without claiming professional translation validation. Use a common validated provider contract and an explicitly fake offline implementation for development. Defer selection and verification of real providers and models.

## 2026-12-14 — Offline Groq adapter

Implement the Groq chat-completions API with the standard library and configurable model identifiers. Two candidate models may use one adapter. Account billing, live access and a separately authorized small smoke test remain unverified. The budget is ₹0; no automatic retry or paid fallback is enabled.

## 2026-12-14 — Reported Groq connectivity and M2 completion

Record Krish’s reported $0 Free plan and one status-only successful connectivity test per candidate model following the User-Agent fix. Earlier requests encountered Cloudflare 1010. The tests did not capture response text, usage, actual costs or timings and are not benchmark evidence. M2 meets its provider and response-record criteria; durable experiment history belongs to M3. The ₹0 budget remains binding, and provider limits may change.

## 2026-12-14 — Sequential local M3 runner

Plan and validate a selected matrix before execution, require an explicit request limit, and commit each SQLite attempt independently. Default to the fake provider only for fake plans; real provider injection is explicit. Record unexpected provider exception types without their text and stop that run. No automatic retries or parallelism are introduced. M3 remains in progress pending a separately authorized small real smoke test within the ₹0 budget.

## 2026-12-14 — M3 stopping and provenance rules

Stop after recording authentication, rate-limit or Cloudflare 1010 errors; continue after other returned errors. Before a validated provider response, including an interrupted or exceptional attempt, simulation provenance is unknown. Returned responses retain their explicit simulated flag. Expected answers are resolved from the matching unchanged versioned benchmark file rather than stored in SQLite; there is no snapshot or hash.

## 2026-12-14 — M3 smoke report and M4 evaluation records

Accept the reported one-request runner/persistence smoke test for M3; it is not a benchmark or automated evaluation. Store M4 evaluations separately from attempts, retain explicit unscorable and failure states, and report format validity independently from answer correctness. Match benchmark and case version labels without claiming content-hash verification. M4 remains in progress pending review and a later end-to-end smoke test.

## 2026-12-14 — Evaluation batches and draft compatibility

Assign each evaluation call a unique batch ID and reject summaries mixing batches. Refuse legacy evaluation tables without batch IDs without changing their schema or rows; migration requires a separate explicit task. Boolean and SQLite integer flags share the same summary semantics, with unknowns excluded from assessed denominators.

## 2026-12-14 — M4 review and local M5 dashboard

Mark M4 complete for the stated evaluator criteria based on the reported 36-test suite and successful temporary-copy smoke evaluation, without claiming benchmark accuracy. Use a read-only local Streamlit dashboard selecting a single evaluation batch, with JSON export preserving missing values and provenance. M5 remains in review; benchmark content-hash and legacy-schema limitations persist.

## 2026-12-14 — M5 verification and completion

Mark M5 complete for its stated dashboard and export criteria following the reported project-venv installation, 44-test master review, local dashboard check and inspection of a one-case export. The check made no API call and did not change the original smoke database. One case is not evidence of general model performance. Benchmark content hashes remain unverified and the dashboard does not calculate cost.

## 2026-12-14 — M6 smoke-test preparation

Prepare six selected requests covering two models, three languages, both strategies, an answerable extraction and an unanswerable QA case. This incomplete matrix is for pipeline verification only. Require an explicit request limit, new database, and operator attestations of current free access and sufficient quota for any separately authorized real execution. The ₹0 budget remains binding; no automatic quota or billing verification is claimed.

## 2026-12-14 — M6 purpose and completion limits

Store the smoke purpose per run in a metadata table created only in a new empty database; do not migrate prior databases, whose purpose remains unknown. Include the purpose in dashboard exports. Use a 256-token completion maximum per request, not a usage prediction. Existing provider and attempt records do not retain finish reasons; do not infer normal completion or absence of truncation from success status.

## 2026-12-14 — Finish-reason recording

Record provider finish reasons for future responses in new attempt tables and expose them in dashboard exports; unknown remains null. Read older databases without inventing reasons and refuse new attempts in their legacy schema until a separately reviewed migration. The six-request smoke result is an unbalanced pipeline check, not a full-pilot comparison.

## 2026-12-14 — Full-pilot dry run only

Prepare a 144-request matrix, with 72 requests per model, but do not use the current runner for the full pilot: enforced pacing, a durable planned-item manifest and safe continuation remain unimplemented. Operator-supplied quota assumptions are not verified and never authorize execution. A separate finish-reason live check, free access and quota verification, and explicit authorization are required.

## 2026-12-14 — Verification quota reserve and missing Groq content

Flag initial pilot caps outside exactly 144 total and 72 per model, or above the supplied per-model daily limit. Treat the separately authorized verification call as an extra request for a named model; if its model is unknown, quota sufficiency remains unknown. Preserve valid usage and finish reason when non-text response content is an error. These are offline preparation rules, not authorization or verified quota.

## 2026-12-14 — Full-pilot executor foundation

Add a sequential executor that commits the complete unique manifest, requires explicit caps and free/quota/finish-check attestations, enforces global monotonic pacing, stops on errors and skips all previously started items on explicit continuation. There is no retry feature. Concurrent sessions are guarded by a lock file and durable database lease; stale locks require manual review. The executor is offline-tested and the full pilot remains unexecuted.

## 2026-12-14 — Offline pilot analysis

Analyze the existing pilot run and one saved evaluation batch read-only; preserve attempts and evaluations, report denominators and discrepancies, and keep raw prompts and responses out of the generated aggregate files. Version labels do not verify historical file hashes. M6 remains in review pending independent checking.
