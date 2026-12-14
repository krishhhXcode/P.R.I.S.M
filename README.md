# P.R.I.S.M. — Multilingual Prompt Intelligence Lab

P.R.I.S.M. is a planned local research platform for studying how instruction language and prompting strategy affect LLM performance on equivalent, objectively assessable tasks. The pilot is planned around 12 manually reviewed cases across three task categories, English, Hindi and Hinglish, direct and structured prompting, and two configurable models. It is exploratory, not a representative comparison of all LLMs.

## Current status

M0 establishes documentation, a local repository and a lightweight foundation check. No benchmark, model integration, experiment runner, evaluation engine or dashboard has been implemented as a production component. M1 cases and templates under `data/` are accepted for a small pilot following the reported review. M2 provides an offline fake provider foundation only; its outputs are not experimental results. Provider, model and pricing choices remain open.

## Local setup (Windows PowerShell)

Prerequisites: Python 3 with `venv` and Git. The foundation was checked using Python 3.14.0 and Git 2.45.1 on Windows. No third-party packages are required for the current check.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The same command also runs the targeted offline M1 validation and M2 fake-provider tests. See `data/benchmark/README.md` and `data/prompts/README.md` for the pilot formats and review checklist.

Using the virtual environment's Python directly avoids requiring activation. `requirements.txt` currently contains no installable dependencies. Future milestones will specify and verify dependencies as needed. `.env.example` contains a placeholder for future local configuration; no provider is selected.

## Offline provider foundation

`prism.providers` defines validated request, response, usage and error records, a `Provider` protocol, and `FakeProvider`. Requests carry the prompt, configurable provider and model identifiers, and scalar settings; responses retain the request, raw text, latency, optional usage and error details. The fake returns configured, explicitly simulated text and latency, without making network calls. Its output is for development only and is not an experimental result. No real provider is selected or integrated.
