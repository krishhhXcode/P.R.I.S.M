"""Local read-only PRISM results dashboard."""

import streamlit as st
from prism.dashboard_data import DashboardDataError, export_json, filter_records, list_batches, list_runs, load_records, summarize

st.set_page_config(page_title='PRISM results', layout='wide')
st.title('PRISM results')
st.caption('Local records only. Simulated results are not experimental results. No cost is calculated.')
path = st.text_input('SQLite database path', value='')
if not path.strip():
    st.info('Enter the path to an existing local SQLite database.')
    st.stop()
try:
    runs = list_runs(path.strip())
    if not runs:
        st.info('This database has no recorded runs.')
        st.stop()
    run_id = st.selectbox('Run', [row['run_id'] for row in runs])
    batches = list_batches(path.strip(), run_id)
    if not batches:
        st.info('This run has no evaluation batches. The dashboard does not create evaluations.')
        st.stop()
    batch_id = st.selectbox('Evaluation batch', [row['batch_id'] for row in batches])
    records = load_records(path.strip(), run_id, batch_id)
    purpose = records[0]['run_purpose'] if records else None
    st.text('Run purpose: ' + (purpose if purpose is not None else 'unknown (not recorded)'))
    selections = {}
    cols = st.columns(4)
    for col, (field, label) in zip(cols, [('model', 'Model'), ('language', 'Language'),
                                            ('strategy', 'Strategy'), ('case_id', 'Case')]):
        values = sorted({row[field] for row in records if row[field] is not None})
        choice = col.selectbox(label, [None] + values, format_func=lambda x: 'All' if x is None else x)
        selections[field] = choice
    filtered = filter_records(records, **selections)
    stats = summarize(filtered)
    st.subheader('Selected records')
    st.write(f"Attempts: {stats['attempts']} | Scored: {stats['scored']} / {stats['attempts']} | "
             f"Correct: {stats['correct']} / {stats['scored']} scored")
    st.write(f"Valid format: {stats['format_valid']} / {stats['format_assessed']} assessed | "
             f"Provider failures: {stats['provider_failures']} | Unfinished: {stats['unfinished']} | "
             f"Unscorable: {stats['unscorable']} | Not evaluated: {stats['not_evaluated']}")
    st.write('Simulation provenance', stats['provenance_counts'])
    st.write('Evaluation status counts', stats['status_counts'])
    st.caption('Missing values are null; latency is milliseconds. Token usage is shown only when recorded.')
    display_fields = ['id', 'model', 'language', 'strategy', 'case_id', 'status', 'evaluation_status',
                      'format_valid', 'correct', 'simulated', 'finish_reason', 'error_code', 'error_message', 'latency_ms', 'usage_present', 'input_tokens', 'output_tokens']
    st.dataframe([{key: row[key] for key in display_fields} for row in filtered], hide_index=True)
    st.subheader('Comparison within the selected records')
    dimension = st.selectbox('Compare by', ['model', 'language', 'strategy', 'case_id'])
    comparison = []
    for value in sorted({row[dimension] for row in filtered if row[dimension] is not None}):
        group = [row for row in filtered if row[dimension] == value]
        counts = summarize(group)
        comparison.append({dimension: value, 'attempts': counts['attempts'], 'scored': counts['scored'],
                           'correct': counts['correct'], 'format_assessed': counts['format_assessed'],
                           'format_valid': counts['format_valid'], 'provider_failures': counts['provider_failures'],
                           'unfinished': counts['unfinished'], 'unscorable': counts['unscorable'],
                           'simulated': counts['provenance_counts']['simulated'],
                           'real': counts['provenance_counts']['real'], 'unknown': counts['provenance_counts']['unknown']})
    st.dataframe(comparison, hide_index=True)
    st.download_button('Download selected records as JSON', export_json(filtered, run_id=run_id, batch_id=batch_id, filters=selections, purpose=purpose),
                       file_name='prism-selected-records.json', mime='application/json')
    for row in filtered:
        with st.expander(f"Attempt {row['id']} — {row['model']} / {row['case_id']} / {row['language']} / {row['strategy']}"):
            st.text('Prompt')
            st.text(row['prompt'])
            st.text('Raw response')
            st.text(row['raw_response'] if row['raw_response'] is not None else '(missing)')
            st.text('Finish reason (length = output limit; missing = unknown)')
            st.text(row['finish_reason'] if row['finish_reason'] is not None else '(unknown)')
            st.text('Error code')
            st.text(row['error_code'] if row['error_code'] is not None else '(missing)')
            st.text('Error message')
            st.text(row['error_message'] if row['error_message'] is not None else '(missing)')
            st.text('Raw error details')
            st.text(row['raw_error'] if row['raw_error'] is not None else '(missing)')
except DashboardDataError as exc:
    st.error(str(exc))
