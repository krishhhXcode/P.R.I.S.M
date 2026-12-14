# Decisions

## 2026-12-14 — Local Python foundation

Use a simple local Python architecture, with SQLite and the stated MVP libraries as needed. This fits a small controlled pilot without a server or deployment infrastructure. M0 uses the standard-library unittest runner, so its check requires no third-party installation.

## 2026-12-14 — Provider, models and pricing deferred

Provider selection, model identifiers and pricing are not verified. Keep them configurable and defer selection and cost claims until evidence and an implementation task are available.

## 2026-12-14 — Pilot scope and experimental integrity

Plan for 12 manually reviewed cases in three categories, three instruction languages, two prompt strategies and two configurable models. The categories and cases are not yet selected. Keep prompt engineering in scope; learned soft prompt tuning is a separate future extension. Preserve failures, missing usage and cost, raw records and reproducible scoring.
