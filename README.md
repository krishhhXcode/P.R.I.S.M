# P.R.I.S.M. — Multilingual Prompt Intelligence Lab

P.R.I.S.M. is a planned local research platform for studying how instruction language and prompting strategy affect LLM performance on equivalent, objectively assessable tasks. The pilot is planned around 12 manually reviewed cases across three task categories, English, Hindi and Hinglish, direct and structured prompting, and two configurable models. It is exploratory, not a representative comparison of all LLMs.

## Current status

M0 establishes documentation, a local repository and a lightweight foundation check. No benchmark, model integration, experiment runner, evaluation engine or dashboard has been implemented as a production component. M1 cases and templates under `data/` are accepted for a small pilot following the reported review. M2 includes an offline-tested Groq adapter and fake provider; fake outputs are not experimental results. Live access, billing status and model availability remain unverified.

## Local setup (Windows PowerShell)

Prerequisites: Python 3 with `venv` and Git. The foundation was checked using Python 3.14.0 and Git 2.45.1 on Windows. No third-party packages are required for the current check.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The same command also runs the targeted offline M1 validation and M2 mocked provider tests. See `data/benchmark/README.md` and `data/prompts/README.md` for the pilot formats and review checklist.

Using the virtual environment's Python directly avoids requiring activation. `requirements.txt` currently contains no installable dependencies. Future milestones will specify and verify dependencies as needed. `.env.example` names the Groq key variable; it contains no credential and is not loaded automatically.

## Offline provider foundation

`prism.providers` defines validated request, response, usage and error records, a `Provider` protocol, and `FakeProvider`. Requests carry the prompt, configurable provider and model identifiers, and scalar settings; responses retain the request, raw text, latency, optional usage and error details. The fake returns configured, explicitly simulated text and latency, without making network calls. Its output is for development only and is not an experimental result. A Groq chat-completions adapter is implemented using the Python standard library and offline mock tests; no live call has been made.

## Groq adapter status

`prism.groq_provider.GroqProvider` reads `GROQ_API_KEY` from the process environment and accepts a `ProviderRequest` with provider `groq` and a caller-supplied model ID. Supported scalar settings are `temperature`, `top_p`, `max_completion_tokens`, and `seed`; individual model support is unverified. Do not put a key in source, command history, test fixtures, or tracked files. The `.env` files are ignored but are not automatically loaded. No additional Python dependency is needed. If a response or error contains the exact API key, that substring is redacted before it enters a response record; otherwise returned model text is preserved.

The budget is ₹0. No live call or smoke test is authorized by this setup. M2 remains in progress until account billing status and access to both candidate models are verified and a small smoke test is separately authorized and completed without exceeding the budget. No payment setup or paid fallback is included. The adapter has no automatic retries. `temperature=0` is converted by Groq to a very small positive value according to its compatibility documentation.
