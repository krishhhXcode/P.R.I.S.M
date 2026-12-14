# Portfolio description — draft for Krish's review

**P.R.I.S.M. — a local multilingual prompting pilot**

P.R.I.S.M. explores how instruction language and prompting strategy affect performance on equivalent, objectively assessable tasks. I built a local Python workflow with versioned benchmark cases and prompts, a command-line experiment workflow, SQLite records, deterministic evaluation and a Streamlit dashboard for inspecting and exporting saved results.

The completed exploratory pilot combined 12 cases across extraction, classification and document-based question answering with English, Hindi and code-mixed Hinglish instructions, direct and structured prompting, and two models: 144 requests in one repetition. The source content remained in English across all conditions.

The evaluator checks the full response against `json_answer_exact_v1`: a JSON object with exactly one string-valued `answer` key, matching the expected answer exactly, including case and whitespace. Of 144 scored responses, 135 were exact matches; 136 of 144 had a valid answer format. Eight responses were invalid JSON and one was valid but non-exact. Exact match under this rule is not a general factual-accuracy score: the valid non-exact answer contained the requested fact in a longer string.

The results describe only this small pilot. Hinglish varies, prompt versions may differ in nuance, and outputs had a 256-token maximum; five responses reported `finish_reason=length`. The matching benchmark file is needed to reproduce evaluation, and historical content hashes were not recorded. The repository includes aggregate findings, while independent recomputation requires the original local database and its evaluation batch. These findings do not establish a universal model ranking.
