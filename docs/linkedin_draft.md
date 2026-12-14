# LinkedIn announcement — draft for Krish's review

I built P.R.I.S.M. to explore a practical question: how might instruction language and prompting strategy affect responses to the same objective tasks?

The exploratory pilot covered 12 cases, English, Hindi and code-mixed Hinglish instructions, two prompting strategies and two models: 144 requests in one repetition. The source text stayed in English.

The local Python workflow records attempts in SQLite, evaluates responses against a strict JSON exact-match rule and presents saved results in a Streamlit dashboard. In this pilot, 135 of 144 scored responses matched exactly. That's a result under the project's rule, not a general factual-accuracy score.

This is a small pilot with a 256-token output cap, not a universal ranking of models or languages. It was a useful exercise in keeping the evaluation rule, denominators and limitations visible alongside the results.
