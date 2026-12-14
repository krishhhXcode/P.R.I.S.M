# Planned pilot protocol

This protocol is a plan, not evidence of an implemented or executed experiment.

## Matrix and review

The planned full matrix is 12 cases × 3 instruction languages (English, Hindi, Hinglish) × 2 strategies (direct, structured) × 2 configurable models = 144 planned requests per complete single repetition, before retries. The draft allocates four cases each to structured information extraction, classification, and document-based question answering, including answerable and unanswerable QA. All cases and language variants require human review; none is approved. Model identifiers, provider choices, repetitions and retry rules are not yet decided. Manually review each language variant for equivalent task content, difficulty and a consistent expected answer before any run; version benchmark cases and prompt templates.

## Controls and execution

Record model and provider configuration, prompt and benchmark versions, execution settings and timestamps. Keep each case source in English and unchanged across conditions while varying instruction language and strategy. Conclusions concern instruction-language variation over English source content, not performance on translated source content. Hinglish is code-mixed and variable. Keep task definitions and scoring consistent across conditions; document unavoidable differences and changes. Before an authorized full pilot, run a small authorized smoke test to validate configuration, storage and evaluation. Do not run paid benchmarks without explicit authorization.

## Records and evaluation

Retain raw prompts and responses, request outcomes, errors, latency, configuration and identifiers needed to trace each run. Record token usage when supplied and explicitly mark it missing otherwise. Report cost only when usage and applicable pricing are verifiable; preserve missing or unknown values rather than guessing. Define and version deterministic evaluation rules and expected answers before analysis. Keep failures and unevaluated responses visible, report their counts and denominators, and document retries rather than silently excluding failures.

## Limitations

A 12-case pilot is small and requires manual review; language variants can still differ in nuance, model and provider behavior can change, and latency or usage may be unavailable or environment-dependent. Findings are exploratory and do not prove that one model is universally better.
