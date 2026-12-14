# Pilot protocol

This protocol describes the pilot design and its limits. A one-request runner check, a temporary-copy evaluator check, a six-request pipeline smoke test and the 144-request pilot have been recorded. Offline pilot analysis is complete for M6 following review corrections; see `docs/pilot_findings.md`.

## Matrix and review

The planned full matrix is 12 cases × 3 instruction languages (English, Hindi, Hinglish) × 2 strategies (direct, structured) × 2 configurable models = 144 planned requests per complete single repetition, before retries. The pilot allocates four cases each to structured information extraction, classification, and document-based question answering, including answerable and unanswerable QA. The cases and templates are accepted for the small pilot following the reported reviews documented in `data/benchmark/REVIEW.md`; this is not professional translation validation. Groq is the selected provider for the pilot; Krish reported a $0 Free plan and successful status-only connectivity tests for the two candidate models. Usage, actual costs, timings and response text from those earlier connectivity tests were not captured; the full pilot was executed later. Limits and access may change. Repetitions and experiment retry rules are not yet decided. Maintain versioned cases and templates, and review substantive changes for equivalent task content, difficulty and consistent expected answers before use.

## Controls and execution

Record model and provider configuration, prompt and benchmark versions, execution settings and timestamps. Keep each case source in English and unchanged across conditions while varying instruction language and strategy. Conclusions concern instruction-language variation over English source content, not performance on translated source content. Hinglish is code-mixed and variable. Keep task definitions and scoring consistent across conditions; document unavoidable differences and changes. Before an authorized full pilot, run a small authorized smoke test to validate configuration, storage and evaluation. Do not run paid benchmarks without explicit authorization.

## Records and evaluation

Retain raw prompts and responses, request outcomes, errors, latency, configuration and identifiers needed to trace each run. Record provider finish reasons when supplied; distinguish `length` from a missing reason, which remains unknown. A correct answer does not establish normal completion. Record token usage when supplied and explicitly mark it missing otherwise. Report cost only when usage and applicable pricing are verifiable; preserve missing or unknown values rather than guessing. Define and version deterministic evaluation rules and expected answers before analysis. Keep failures and unevaluated responses visible, report their counts and denominators, and document retries rather than silently excluding failures. M4 records format validity separately from correctness; invalid-format responses are scored incorrect, while failures, missing or unfinished responses and unscorable benchmark versions are not scored. Scoring relies on matching benchmark and case version labels and the corresponding file remaining unchanged; no content hash is verified.

## Limitations

A 12-case pilot is small and requires manual review; language variants can still differ in nuance, model and provider behavior can change, and latency or usage may be unavailable or environment-dependent. Findings are exploratory and do not prove that one model is universally better.

The reported `m6_smoke_test` produced six successful attempts, six format-valid and correct evaluations, and usage for all six. In the GPT OSS Hindi/structured QA attempt, output usage was 256 tokens at a 256-token maximum; its answer was correct but its finish reason was not recorded, so truncation cannot be determined. This unbalanced pipeline check is not the full pilot or a model comparison, and no cost is inferred.

A separate one-request finish-reason verification to `openai/gpt-oss-20b` was reported successful; the saved record contains `finish_reason=stop`, 180 input tokens, 82 output tokens and `simulated=0`. This verification is not part of the full pilot. No cost is inferred; the ₹0 budget remains binding.
