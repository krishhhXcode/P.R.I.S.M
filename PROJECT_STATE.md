# Project state

## M0 — foundation

Complete and committed. Local repository, documentation, setup and foundation checks exist.

## M1 — benchmark and prompt design

Accepted for this small pilot. Krish reported reviewing all 12 cases and six templates; the master architect also reviewed the revised cases and templates. The two ambiguous extraction tasks were corrected. See `data/benchmark/REVIEW.md` for the record and its limits. The pilot uses English source content throughout, variable code-mixed Hinglish and a modest direct-versus-structured contrast. No professional translation validation is claimed.

## M2 — provider integration and response recording

Complete for the stated M2 criteria. The configurable Groq adapter returns request configuration, response text, measured latency, optional usage and error records; offline mock tests cover its behavior. Two models share this adapter. Durable experiment history and persistence belong to M3.

Krish reported that the Groq billing page showed the $0 Free plan as current. The organization limits page listed `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` at 1,000 requests/day and 200,000 tokens/day each at the time checked; limits may change. Earlier requests encountered Cloudflare 1010. After the descriptive User-Agent fix, a manual one-request connectivity test for each model returned adapter status `success`. The tests printed status only: response text was not inspected or saved as experimental evidence, no benchmark was run, and token usage, actual costs and timings were not captured and remain unknown. These are reported observations, not independently inspected records or proof of future availability. The hard budget remains ₹0.

## M3 — runner and local persistence

Complete for runner and persistence. Krish reported a one-request real Groq smoke test for `extract-01`, English/direct, model `openai/gpt-oss-20b`, planned and saved successfully in `prism_smoke.sqlite3`. The record had `simulated=0`; the response `{"answer":"Cedar"}` was manually inspected and matched the expected answer. This was a runner/persistence smoke test, not the full benchmark or an automated evaluation. No cost or other metrics are asserted. A later evaluator check on a temporary copy is recorded under M4.

## M4 — deterministic evaluation

Complete for the stated deterministic evaluator criteria. The 36-test offline suite passed. The master architect reported evaluating a temporary copy of the one-case real smoke database: `json_answer_exact_v1` returned correct and format-valid for `{"answer":"Cedar"}`, and SQLite readback summarized one correct out of one scored attempt with `simulated=0`. The original smoke database was unchanged and no API call was made. This is neither a full benchmark nor a representative accuracy result. Benchmark version labels are checked but content hashes are not; legacy draft evaluation tables without batch IDs require explicit migration.

## M5 — local dashboard and export

Complete for the stated dashboard and export criteria. A read-only local Streamlit dashboard selects one run and one evaluation batch, filters and compares selected records, displays counts and recorded usage, and exports selected records as JSON. Streamlit 1.59.1 was installed in the project virtual environment, and the 44-test offline suite passed during master review. A prior headless check used system Python.

Krish opened the local dashboard and downloaded JSON from a copy of the one-case smoke-test database. The master architect inspected the download and reported run and batch context, filters, and one real `extract-01` record marked format-valid and correct. No API call occurred during this dashboard check, and the original smoke database was unchanged. This one case is not a full benchmark or evidence of general model performance. Evaluation requires the matching unchanged versioned benchmark file; content hashes are not verified, and the dashboard does not calculate cost. The ₹0 budget remains binding.

## M6 — pilot and analysis

Complete for pilot execution and offline analysis, after the independent review findings were corrected and checked. The reported six-request run is labelled `m6_smoke_test`: all six attempts succeeded, all six responses were format-valid and evaluated correct against the two selected cases, and usage was present for all six. The GPT OSS Hindi/structured QA attempt recorded 256 output tokens against a 256-token maximum. Its answer was correct, but the finish reason was not saved, so normal completion versus truncation cannot be established. These are smoke-test observations, not a full pilot or model comparison. No cost is inferred. The six-request matrix is unbalanced and separate from the subsequent full pilot; the ₹0 budget remains binding.

Future provider responses retain finish reasons when supplied, including `length`; missing reasons remain unknown. If Groq returns null or non-text content, the attempt remains an error while any valid finish reason and available usage are preserved. New databases record the field. Existing databases without it are readable with unknown finish reasons, but the runner refuses new attempts in them without an explicit future migration; no historical values are invented. The existing smoke database was not modified by this implementation.

A full-pilot dry run and execution design are documented in `M6_FULL_PILOT_PLAN.md`: 144 requests, 72 per model. An offline-tested full-pilot executor implements a manifest, configurable model IDs, bounded attempts, pacing, fail-fast behavior, explicit continuation without retries and distinct complete/partial/failed/ambiguous outcomes. Its existence is not authorization to execute again. One separate live finish-reason verification request to `openai/gpt-oss-20b` was reported successful: its saved SQLite record contains `finish_reason=stop`, 180 input tokens, 82 output tokens and `simulated=0`. This single verification was not part of the full pilot; no cost is inferred. The dry run reports that verification and the pilot as completed, and its separate one-request reserve models a hypothetical additional check. Latest user-reported limits are 10 requests/minute and 100/day per model plus token limits; current access and remaining quotas are unverified.

The saved full pilot contains 144 planned combinations, 144 provider-success attempts and 144 evaluated and scored responses: 135 exact matches, 136 valid answer formats, eight invalid JSON responses and one valid but non-exact response. Five attempts have `finish_reason=length`. Offline analysis and aggregate tables are in `docs/pilot_findings.md` and `docs/pilot_summary.json`. The review corrections were checked with 85 offline tests and a byte-identical summary reproduction. The benchmark version labels match, but historical content hashes are unavailable. The 12 cases, one repetition, English source content, variable Hinglish, potential prompt differences and 256-token cap limit interpretation. No cost is inferred.

Do not run further experiments without separate authorization; the ₹0 budget remains binding.

## M7 — reproducibility, documentation and presentation

In progress. The portfolio landing page documents the CLI, local dashboard, offline tests and analysis reproduction. It includes two reviewed aggregate screenshot copies at `docs/assets/dashboard-overview.png` and `docs/assets/dashboard-language.png`, and a simulated offline demo generated through the fake provider, runner and evaluator. Krish's three original root screenshots remain local and untracked; no approval to share them is claimed. After an earlier installation attempt failed, Krish successfully installed `requirements.txt` in the separate `results/m7-clean-venv` environment. The master review verified Streamlit 1.59.1 and all 87 offline tests passing there, and a headless dashboard check loaded the simulated demo with its label and download control. The first headless attempt timed out after three seconds; a retry with a longer timeout passed. No new browser check was performed. Earlier, the 85-test suite passed in the existing project environment, and the analysis reproduced the published summary byte-for-byte without changing the original pilot database. That database is local and not distributed; independent recomputation requires its records and the matching unchanged benchmark. Historical benchmark content hashes are unavailable, and the M6 interpretation limits remain in force. Draft demo, portfolio, LinkedIn and screenshot materials are under `docs/` and await Krish's review. The demo has not been rehearsed or recorded, and nothing has been published. Presentation and final review remain outstanding.
