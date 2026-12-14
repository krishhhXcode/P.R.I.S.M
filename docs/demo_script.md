# Demo script — draft for Krish's review

Target length: 60–90 seconds. This draft has not been rehearsed or recorded, and nothing has been published. It requires the local pilot database and an existing evaluation batch; those records are not distributed with the repository.

**0–15 seconds — CLI plan.** In a terminal, run:

```powershell
.\.venv\Scripts\python.exe -m prism.pilot_dry_run | Select-Object -First 6
```

> “PRISM explores how instruction language and prompt strategy affect a small set of objective tasks. This offline preview shows the 144-request plan. It cannot make requests.”

**15–40 seconds — dashboard.** From the repository root, start the dashboard with the command below. Enter `prism_m6_full_pilot.sqlite3` as the relative database path, select its saved run and evaluation batch, and show **Selected records** and the model, language, strategy and case filters.

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address localhost
```

> “The dashboard reads saved results. It shows attempts, scoring and format denominators, and can filter or compare the recorded cases. It doesn't launch experiments.”

**40–70 seconds — findings.** Show the unfiltered totals and, if useful, the comparison table.

> “In this pilot, 135 of 144 responses were exact matches under a strict JSON answer rule. That's not a general factual-accuracy score. There were 12 cases, one repetition, English source text and a 256-token output cap. Five responses reported a length limit.”

**70–85 seconds — close.**

> “The aggregate findings are reproducible from the original local database and matching benchmark. This is a small exploratory pilot, not a universal model ranking.”

Before recording, review the screen and any attempt details for sensitive content. Don't expose credentials, raw responses or database paths unnecessarily. No new experiment is needed.
