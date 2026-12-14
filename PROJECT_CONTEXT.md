# Project context

## Research question

How do instruction language and prompting strategy affect model performance on equivalent, objectively assessable tasks in a controlled pilot?

## Pilot scope

The completed pilot used 12 reviewed cases in three task categories, with English, Hindi and Hinglish instructions, direct and structured prompting, and two models. The selected categories are structured information extraction, classification, and document-based question answering (including answerable and unanswerable cases). The cases and templates were accepted for this small pilot following the reported reviews; see `data/benchmark/REVIEW.md`. Hinglish is a code-mixed condition, not a standardized language. The local Python application uses SQLite and supports controlled execution, deterministic evaluation, exploratory analysis, and a dashboard for saved results and export. It displays recorded latency and token usage; it does not calculate cost. The dashboard does not configure or execute experiments.

Controls include equivalent tasks and expected answers across languages, versioned prompts and benchmark cases, documented model configurations, raw responses and errors, reproducible scoring, and explicit missing usage information. See EXPERIMENT_PROTOCOL.md for the protocol.

Prompt engineering changes instructions supplied to a model. Learned soft prompt tuning modifies trainable prompt representations and is a separate future research extension, outside this MVP. This pilot cannot establish universal model superiority.
