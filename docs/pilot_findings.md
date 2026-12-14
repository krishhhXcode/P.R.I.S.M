# P.R.I.S.M. pilot analysis

## Research question and configuration

How do instruction language and prompting strategy affect performance on equivalent, objectively assessable tasks in this controlled pilot? The saved run contains one repetition of 12 reviewed cases × English, Hindi and Hinglish instructions × direct and structured strategies × two models, for **144 planned requests**. All source content was in English. The provider was Groq; the models were `openai/gpt-oss-20b` and `qwen/qwen3.8-27b`. The recorded setting was `max_completion_tokens=256`; other generation settings were not recorded in the settings field. Benchmark and case labels are version `1.0`; all six template IDs have version `1.0`. The selected evaluation batch used `json_answer_exact_v1`.

The rule requires the complete response to be a JSON object with exactly one string-valued `answer` key matching the expected answer exactly, including case and whitespace. **Format validity and answer correctness are separate measures.** Exact match alone does not measure factual accuracy.

Source: `prism_m6_full_pilot.sqlite3`, run `7c32ecbdb06c4d5898084930e9e895b4`, evaluation batch `f29f6f106546499da01991891520d3b3`. The analysis reads the database without changing attempts or evaluations. Case and benchmark version labels match the local file; a historical content hash was not recorded, so the file's historical contents cannot be cryptographically verified.

## Coverage and overall outcomes

The manifest contains **144 planned combinations**, with 144 unique attempts and 144 uniquely matched evaluation records. All 144 attempts had provider status success, all 144 were evaluated and scored, and there were no provider failures, missing responses, unscorable attempts, missing evaluations, duplicate combinations, or version-label discrepancies. All 144 were marked real (`simulated=0`). These counts do not establish that every response was valid or complete.

| Measure | Count / denominator |
| --- | --- |
| Exact matches | 135 / 144 scored |
| Strict JSON parse validity | 136 / 144 parse-assessed |
| Valid JSON answer format | 136 / 144 format-assessed |
| Invalid JSON | 8 / 144 evaluated |
| Valid format, non-exact answer | 1 / 144 evaluated |
| Finish reason `length` | 5 / 144 attempts |
| Finish reason `stop` | 139 / 144 attempts |

The source records contained no null responses, but six responses were **empty strings**; those six were among the eight invalid JSON responses. The other two invalid JSON responses were nonempty incomplete JSON fragments. The remaining non-exact response was valid JSON whose answer contained the requested fact within a longer string. Its exact-match failure does not establish factual inaccuracy. Of the five `length` outcomes, four were invalid JSON and one was an exact match. A correct answer does not prove that generation completed normally.

## Exact-match counts

Every cell below shows **correct / scored**, not a universal model ranking. Counts are descriptive for this pilot only.

| Dimension | Group | Correct / scored |
| --- | --- | --- |
| Model | openai/gpt-oss-20b | 64 / 72 |
| Model | qwen/qwen3.8-27b | 71 / 72 |
| Language | English | 45 / 48 |
| Language | Hindi | 42 / 48 |
| Language | Hinglish | 48 / 48 |
| Strategy | Direct | 69 / 72 |
| Strategy | Structured | 66 / 72 |
| Category | Structured information extraction | 43 / 48 |
| Category | Classification | 45 / 48 |
| Category | Document-based QA | 47 / 48 |

| Model | English | Hindi | Hinglish |
| --- | --- | --- | --- |
| openai/gpt-oss-20b | 22 / 24 | 18 / 24 | 24 / 24 |
| qwen/qwen3.8-27b | 23 / 24 | 24 / 24 | 24 / 24 |

| Model | Direct | Structured |
| --- | --- | --- |
| openai/gpt-oss-20b | 33 / 36 | 31 / 36 |
| qwen/qwen3.8-27b | 36 / 36 | 35 / 36 |

The [machine-readable tables](pilot_summary.json) also contain format-valid counts, outcome categories, finish reasons, and usage and latency summaries for each requested grouping.

## Usage and latency

Input tokens, output tokens and latency were available for **144 / 144 attempts**; each measure had zero missing values. Across the run, recorded input tokens totalled 29,602 (median 211.5 per attempt), output tokens totalled 9,371 (median 32.5), and median recorded latency was approximately 379.1 ms. These are descriptive observed values, not normalized speed or cost comparisons. No cost is calculated because applicable pricing was not independently verified; the ₹0 budget remains binding.

## Interpretation and limitations

**Observed:** the saved records show the counts above, including five provider-reported `length` reasons under a 256-token completion maximum. The strict evaluator rejected eight invalid JSON responses and one valid but non-exact answer. The machine-readable summary retains separate outcome and denominator counts; it does not include raw prompts or responses.

**Possible explanations, not established causes:** the output cap could have contributed to some incomplete responses, but a `length` reason does not by itself explain all invalid JSON, and four invalid responses reported `stop`. Model behavior, response formatting, instruction translation and prompt strategy may also interact. The records do not establish why individual outputs occurred.

The benchmark contains only 12 cases and one repetition. Instructions vary while source content stays English; Hinglish is variable and code-mixed, and reviewed prompt variants may still differ in nuance or difficulty. Model configurations and availability can change, and latency depends on the environment and provider. The 256-token cap and length-limited outcomes constrain interpretation. Do not infer a universal model ranking, generalize accuracy beyond these cases, or make a causal claim beyond this controlled pilot.

## Reproduction

The source SQLite database and its raw records are not distributed in the repository. Independent recomputation requires access to the original saved database and evaluation batch, plus the matching unchanged benchmark file. From the repository root, after the README setup, use the following commands with that database available at the indicated path. The output is written separately from the published summary and may overwrite an earlier file at the same output path:

```powershell
.\.venv\Scripts\python.exe -m prism.pilot_analysis --database prism_m6_full_pilot.sqlite3 --run-id 7c32ecbdb06c4d5898084930e9e895b4 --batch-id f29f6f106546499da01991891520d3b3 --output results/pilot_summary.reproduced.json
(Get-FileHash -Algorithm SHA256 docs/pilot_summary.json).Hash -eq (Get-FileHash -Algorithm SHA256 results/pilot_summary.reproduced.json).Hash
```

The command opens SQLite read-only, selects the named batch, checks matrix and version labels, compares saved evaluation outcomes with the current deterministic rule, and writes aggregate JSON. It does not make model calls. A nonzero exit indicates a detected discrepancy or an error; investigate rather than silently excluding records. The hash comparison returns `True` for a byte-identical reproduction; check the command exit status before interpreting it. It cannot reproduce the observations without the saved database and benchmark or prove historical content integrity without a recorded hash. Do not commit the database, credentials, virtual environment or raw exports.
