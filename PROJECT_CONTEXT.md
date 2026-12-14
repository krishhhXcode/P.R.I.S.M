# Project context

## Research question

How do instruction language and prompting strategy affect model performance on equivalent, objectively assessable tasks in a controlled pilot?

## Planned MVP

The initial pilot plans 12 manually reviewed cases in three task categories, with English, Hindi and Hinglish instructions, direct and structured prompting, and two configurable models. The selected categories are structured information extraction, classification, and document-based question answering (including answerable and unanswerable cases). The cases and templates have been accepted for this small pilot following the reported reviews; see `data/benchmark/REVIEW.md`. Hinglish is a code-mixed condition, not a standardized language. The platform is intended to support controlled execution, deterministic evaluation, accuracy and latency comparisons, token usage and verifiable cost analysis, exploratory analysis, an interactive dashboard and results export. It is a local Python application using SQLite and appropriate libraries as needed.

Controls include equivalent tasks and expected answers across languages, versioned prompts and benchmark cases, documented model configurations, raw responses and errors, reproducible scoring, and explicit missing usage and cost information. See EXPERIMENT_PROTOCOL.md for the planned protocol.

Prompt engineering changes instructions supplied to a model. Learned soft prompt tuning modifies trainable prompt representations and is a separate future research extension, outside this MVP. This pilot cannot establish universal model superiority.
