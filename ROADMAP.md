# Roadmap

All milestones beyond the foundation are planned; their ordering and scope may be refined by the Master Architect.

- **M0 — Foundation:** local Git repository and canonical documentation exist; setup and lightweight verification run; ignore rules are checked; no secrets or results are committed.
- **M1 — Benchmark design:** three task categories and 12 objectively assessable cases are specified, reviewed for language equivalence and consistent expected answers, and versioned.
- **M2 — Prompt design:** direct and structured templates for English, Hindi and Hinglish are versioned and reviewed for comparable intent and task content.
- **M3 — Provider adapters:** two configurable model selections can be invoked through tested adapters; configuration, errors, usage availability and raw responses are captured without hard-coded credentials.
- **M4 — Execution and storage:** a small authorized smoke test and controlled runs can be configured, persisted in local SQLite and traced to versions and model settings; failures are retained.
- **M5 — Evaluation:** versioned deterministic scoring is tested against known cases, preserves raw responses and reports failures and missing evaluations separately.
- **M6 — Analysis:** accuracy and latency summaries expose denominators and failures; usage and cost are reported only where supported by recorded usage and verified pricing.
- **M7 — Dashboard and export:** a local interactive interface displays documented analysis and exports results with traceable configuration and limitations.
- **M8 — Pilot validation:** reviewed pilot runs and reproducibility checks are documented; limitations and missing data are disclosed, with no universal ranking claims.
