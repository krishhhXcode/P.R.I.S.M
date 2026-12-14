# Project state

## M0 — foundation

Complete and committed. Local repository, documentation, setup and foundation checks exist.

## M1 — benchmark and prompt design

Accepted for this small pilot. Krish reported reviewing all 12 cases and six templates; the master architect also reviewed the revised cases and templates. The two ambiguous extraction tasks were corrected. See `data/benchmark/REVIEW.md` for the record and its limits. The pilot uses English source content throughout, variable code-mixed Hinglish and a modest direct-versus-structured contrast. No professional translation validation is claimed.

## M2 — provider integration and response recording

Complete for the stated M2 criteria. The configurable Groq adapter returns request configuration, response text, measured latency, optional usage and error records; offline mock tests cover its behavior. Two models share this adapter. Durable experiment history and persistence belong to M3.

Krish reported that the Groq billing page showed the $0 Free plan as current. The organization limits page listed `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` at 1,000 requests/day and 200,000 tokens/day each at the time checked; limits may change. Earlier requests encountered Cloudflare 1010. After the descriptive User-Agent fix, a manual one-request connectivity test for each model returned adapter status `success`. The tests printed status only: response text was not inspected or saved as experimental evidence, no benchmark was run, and token usage, actual costs and timings were not captured and remain unknown. These are reported observations, not independently inspected records or proof of future availability. The hard budget remains ₹0.

## M3 — offline runner and local persistence

In progress. A sequential runner plans and renders selected cases, enforces an explicit request limit, and stores individual attempts in SQLite. Offline tests use the fake provider, mocked Groq transport and temporary databases; fake outputs are simulated and are not experimental results. Authentication, rate-limit and Cloudflare-block errors stop the run after recording, and outcomes without a validated provider response retain unknown simulation provenance. Expected-answer lookup depends on the matching unchanged benchmark file. No benchmark has run. A separately authorized small real smoke test of the runner and persistence is still required before M3 is complete. The hard budget remains ₹0.

Next action: review the offline implementation and, only when separately authorized and feasible within the budget, run a small real smoke test. M4 deterministic evaluation, M5 dashboard and exports are not implemented.
