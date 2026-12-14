# Project state

## M0 — foundation

Complete and committed. Local repository, documentation, setup and foundation checks exist.

## M1 — benchmark and prompt design

Accepted for this small pilot. Krish reported reviewing all 12 cases and six templates; the master architect also reviewed the revised cases and templates. The two ambiguous extraction tasks were corrected. See `data/benchmark/REVIEW.md` for the record and its limits. The pilot uses English source content throughout, variable code-mixed Hinglish and a modest direct-versus-structured contrast. No professional translation validation is claimed.

## M2 — provider integration foundation

In progress. The validated provider contract, deterministic fake provider and Groq chat-completions adapter have offline tests; fake responses and timing are simulated, not experimental results. No live Groq call has been made. Krish reported candidate model IDs `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` and account-page limits of 1,000 requests/day and 200,000 tokens/day for each at the time checked; these reports do not verify current availability, access, billing or cost. Both IDs remain configurable. The budget is ₹0. M2 remains in progress until billing status and live access to both models are verified and a small smoke test is separately authorized and completed within the budget. There is no experiment runner, persistent response history, production evaluator, dashboard or results export.

Next action: verify billing status and account access without enabling billing or adding payment details; obtain authorization before any live smoke test. Actual model experiments require explicit authorization.
