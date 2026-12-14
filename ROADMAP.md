# Roadmap

- **M0 — Foundation:** repository and canonical documentation exist; local setup and foundation checks pass; secrets and generated data are excluded.
- **M1 — Benchmark and prompt templates:** 12 versioned cases across the three selected categories and six language/strategy templates pass offline validation and human review for equivalence, correctness and ambiguity. Accepted for the small pilot following the reported review, subject to the documented limitations.
- **M2 — Provider integration and response recording:** two suitable real models are selected, verified and tested (they may use one provider adapter); configurable adapters capture model settings, raw responses, errors, latency and available usage without hard-coded credentials. Complete for M2: offline tests pass and Krish reported a $0 Free plan and successful status-only connectivity tests for both models. Usage and cost for those tests were not captured. Durable experiment history belongs to M3.
- **M3 — Experiment runner:** configurable, traceable runs persist attempts, prompts, settings and outcomes locally; failures are retained. The offline foundation exists without automatic retries; M3 remains in progress until a separately authorized small real runner and persistence smoke test succeeds.
- **M4 — Deterministic evaluation:** versioned scoring rules are implemented and tested against known valid, invalid and missing responses; raw records and failures remain accessible.
- **M5 — Dashboard and exports:** a local dashboard displays traceable summaries with failure denominators and exports records and configuration.
- **M6 — Real pilot and analysis:** an authorized pilot follows the reviewed protocol; accuracy, latency, missing usage and verifiable costs are analyzed with limitations documented.
- **M7 — Testing, documentation and presentation:** relevant tests pass, setup and reproducibility instructions are verified, and a presentation accurately describes methods, results and limitations.
- **M8 — Optional extensions:** separately approved extensions have explicit scope and acceptance criteria; learned soft prompt tuning remains outside the MVP unless separately approved.
