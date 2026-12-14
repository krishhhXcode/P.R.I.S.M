# P.R.I.S.M. — Multilingual Prompt Intelligence Lab

An exploratory local lab for testing how instruction language and prompt strategy affect model responses to the same objective tasks.

**Research question:** How do English, Hindi and code-mixed Hinglish instructions, combined with direct or structured prompting, affect results on equivalent tasks? PRISM makes this an experiment rather than an anecdotal comparison: it fixes the cases and English source content, records each attempt, and applies a versioned deterministic rule.

![PRISM dashboard overview showing 144 saved pilot attempts and evaluation denominators](docs/assets/dashboard-overview.png)

## The pilot at a glance

The completed pilot used 12 reviewed cases × 3 instruction languages × 2 strategies × 2 models = **144 requests**, with one repetition.

| Recorded outcome | Count / denominator |
| --- | ---: |
| Exact matches under `json_answer_exact_v1` | 135 / 144 scored |
| Valid answer format | 136 / 144 format-assessed |
| Invalid JSON | 8 / 144 evaluated |
| Valid format but non-exact answer | 1 / 144 evaluated |
| Provider-reported `finish_reason=length` | 5 / 144 attempts |

**Interpretation:** Exact match is not a general factual-accuracy score. This is a small, single-repetition pilot with English source content, variable Hinglish and a 256-token output cap; prompt translations may differ in nuance. It does not establish a universal model ranking. The rule requires the entire response to be a JSON object with exactly one string-valued `answer` key equal to the expected answer, including capitalization and whitespace. Format validity and exactness are separate measures. See [pilot findings](docs/pilot_findings.md) for denominators and limitations.

![Dashboard comparison table showing saved pilot counts by instruction language](docs/assets/dashboard-language.png)

## What it does

- Plans versioned extraction, classification and document-QA tasks across language/strategy combinations.
- Records attempts, raw responses or errors, settings, latency, available usage and finish reasons in SQLite.
- Evaluates saved attempts in separate, traceable batches; failures and missing values remain visible.
- Provides a **local Streamlit results dashboard** to filter, compare and export saved records. It does not configure or run experiments.
- Includes a fake provider and an offline simulated dashboard demo. Simulated records are labelled and are not experimental results.

```mermaid
flowchart LR
    B[Versioned cases + prompts] --> P[CLI / Python plan]
    P --> R[Provider + SQLite attempts]
    R --> E[Deterministic evaluation batch]
    E --> D[Local dashboard + JSON export]
```

Real experiments use the Python runner or the separately gated `prism.full_pilot` command-line executor, with a configured provider. The detailed [full-pilot plan](M6_FULL_PILOT_PLAN.md) describes pacing, limits and continuation. Future live runs require separate authorization and current free-access and quota checks; the budget is ₹0.

## Quick start: offline simulated dashboard

From the repository root in Windows PowerShell, with Python 3 and Git installed:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m prism.demo
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address localhost
```

Installing Streamlit requires package access. The demo generator and offline tests need only Python's standard library: no API key or network connection. In the dashboard, enter `results/simulated_demo.sqlite3`, then select its run and evaluation batch. The database contains 12 fake responses across two cases, three languages and two strategies; the fixed fake answer deliberately matches one case and not the other. Its purpose and every attempt are marked simulated. IDs and timestamps vary, but the generated responses and outcomes are deterministic.

The generator creates a new database and **refuses to overwrite an existing file**. To generate another, use `.\.venv\Scripts\python.exe -m prism.demo --database results/another_demo.sqlite3`. The ignored `results/` directory is for local data. Dashboard exports may contain raw prompts and responses; keep them local unless reviewed for sharing.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite is offline and uses fake or mocked providers. No API key is needed. The dashboard dependency is pinned in `requirements.txt`.

## Reproduce the pilot analysis

The repository includes reviewed cases, prompt templates, the [findings](docs/pilot_findings.md) and [aggregate summary](docs/pilot_summary.json). The real pilot database and raw export are local and are **not distributed**. Aggregate findings alone do not permit independent recomputation: the original SQLite records, the selected evaluation batch and the matching unchanged benchmark file are required. The analysis command in the findings opens the database read-only. Version labels are checked, but historical content hashes were not recorded; no cost is calculated.

## Project map

| Path | Purpose |
| --- | --- |
| `data/benchmark/`, `data/prompts/` | Reviewed cases, six instruction templates and format documentation |
| `prism/runner.py`, `prism/providers.py`, `prism/groq_provider.py` | Planning, provider contracts and response recording |
| `prism/evaluation.py`, `prism/pilot_analysis.py` | Versioned exact-match evaluation and read-only pilot analysis |
| `prism/demo.py`, `dashboard.py` | Offline simulated dataset generator and results dashboard |
| `tests/`, `docs/` | Offline tests, findings and draft presentation materials |

**Stack:** Python, SQLite, Streamlit and the Python standard-library unittest framework. The Groq adapter uses the standard library and accepts configurable model IDs. See the [experiment protocol](EXPERIMENT_PROTOCOL.md), [project state](PROJECT_STATE.md), [roadmap](ROADMAP.md) and [benchmark review](data/benchmark/REVIEW.md) for context and decisions.
