# P.R.I.S.M. — Multilingual Prompt Intelligence Lab

P.R.I.S.M. is a planned local research platform for studying how instruction language and prompting strategy affect LLM performance on equivalent, objectively assessable tasks. The pilot is planned around 12 manually reviewed cases across three task categories, English, Hindi and Hinglish, direct and structured prompting, and two configurable models. It is exploratory, not a representative comparison of all LLMs.

## Current status

M0 establishes documentation, a local repository and a lightweight foundation check. No benchmark, model integration, experiment runner, evaluation engine or dashboard has been implemented. Provider, model and pricing choices remain open.

## Local setup (Windows PowerShell)

Prerequisites: Python 3 with `venv` and Git. The foundation was checked using Python 3.14.0 and Git 2.45.1 on Windows. No third-party packages are required for the current check.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Using the virtual environment's Python directly avoids requiring activation. `requirements.txt` currently contains no installable dependencies. Future milestones will specify and verify dependencies as needed. `.env.example` contains a placeholder for future local configuration; no provider is selected.
