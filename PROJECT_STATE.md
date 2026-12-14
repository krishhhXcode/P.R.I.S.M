# Project state

## M0 — foundation

Complete and committed. Local repository, documentation, setup and foundation checks exist.

## M1 — benchmark and prompt design

Accepted for this small pilot. Krish reported reviewing all 12 cases and six templates; the master architect also reviewed the revised cases and templates. The two ambiguous extraction tasks were corrected. See `data/benchmark/REVIEW.md` for the record and its limits. The pilot uses English source content throughout, variable code-mixed Hinglish and a modest direct-versus-structured contrast. No professional translation validation is claimed.

## M2 — provider integration and response recording

Complete for the stated M2 criteria. The configurable Groq adapter returns request configuration, response text, measured latency, optional usage and error records; offline mock tests cover its behavior. Two models share this adapter. Durable experiment history and persistence belong to M3 and are not implemented.

Krish reported that the Groq billing page showed the $0 Free plan as current. The organization limits page listed `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` at 1,000 requests/day and 200,000 tokens/day each at the time checked; limits may change. Earlier requests encountered Cloudflare 1010. After the descriptive User-Agent fix, a manual one-request connectivity test for each model returned adapter status `success`. The tests printed status only: response text was not inspected or saved as experimental evidence, no benchmark was run, and token usage, actual costs and timings were not captured and remain unknown. These are reported observations, not independently inspected records or proof of future availability. The hard budget remains ₹0.

Next action: begin M3 only when assigned. Future live tests and experiments require appropriate authorization and must respect the ₹0 budget. There is no experiment runner, persistent response history, production evaluator, dashboard or results export.
