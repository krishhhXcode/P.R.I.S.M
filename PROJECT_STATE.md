# Project state

## M0 — foundation

Complete and committed. Local repository, documentation, setup and foundation checks exist.

## M1 — benchmark and prompt design

Accepted for this small pilot. Krish reported reviewing all 12 cases and six templates; the master architect also reviewed the revised cases and templates. The two ambiguous extraction tasks were corrected. See `data/benchmark/REVIEW.md` for the record and its limits. The pilot uses English source content throughout, variable code-mixed Hinglish and a modest direct-versus-structured contrast. No professional translation validation is claimed.

## M2 — provider integration and response recording

Complete for the stated M2 criteria. The configurable Groq adapter returns request configuration, response text, measured latency, optional usage and error records; offline mock tests cover its behavior. Two models share this adapter. Durable experiment history and persistence belong to M3.

Krish reported that the Groq billing page showed the $0 Free plan as current. The organization limits page listed `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` at 1,000 requests/day and 200,000 tokens/day each at the time checked; limits may change. Earlier requests encountered Cloudflare 1010. After the descriptive User-Agent fix, a manual one-request connectivity test for each model returned adapter status `success`. The tests printed status only: response text was not inspected or saved as experimental evidence, no benchmark was run, and token usage, actual costs and timings were not captured and remain unknown. These are reported observations, not independently inspected records or proof of future availability. The hard budget remains ₹0.

## M3 — runner and local persistence

Complete for runner and persistence. Krish reported a one-request real Groq smoke test for `extract-01`, English/direct, model `openai/gpt-oss-20b`, planned and saved successfully in `prism_smoke.sqlite3`. The record had `simulated=0`; the response `{"answer":"Cedar"}` was manually inspected and matched the expected answer. This was a runner/persistence smoke test, not the full benchmark or an automated evaluation. No cost or other metrics are asserted. A later end-to-end storage-and-evaluation smoke test remains pending.

## M4 — deterministic evaluation

In progress, pending review of the implementation and tests. Offline evaluation implements `json_answer_exact_v1` and appends separately identifiable batches without changing attempts. Legacy draft evaluation tables without batch identifiers are refused without modification and require explicit migration. It separates JSON format validity from answer correctness, provider failures, unfinished attempts, missing responses and version mismatches. The expected answer is read from a version-labelled benchmark file; labels are checked but content hashes are not, so the matching file must remain unchanged. No benchmark has run. The hard budget remains ₹0.

Next action: review M4 and its tests; a later end-to-end storage-and-evaluation smoke test requires separate authorization. M5 dashboard and exports are not implemented.
