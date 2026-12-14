# Project state

## M0 — foundation

Complete and committed. Local repository, documentation, setup and foundation checks exist.

## M1 — benchmark and prompt design

Accepted for this small pilot. Krish reported reviewing all 12 cases and six templates; the master architect also reviewed the revised cases and templates. The two ambiguous extraction tasks were corrected. See `data/benchmark/REVIEW.md` for the record and its limits. The pilot uses English source content throughout, variable code-mixed Hinglish and a modest direct-versus-structured contrast. No professional translation validation is claimed.

## M2 — provider integration foundation

In progress. A validated provider contract and deterministic fake provider support offline development only; fake responses and timing are simulated, not experimental results. No real provider or model has been selected or verified; no credentials or network calls are needed. Two suitable real model integrations must be selected, verified and tested before M2 can be complete. There is no experiment runner, persistent response history, production evaluator, dashboard or results export.

Next action: choose and authorize suitable real integrations in a later task, then implement and test them. Actual model experiments require explicit authorization.
