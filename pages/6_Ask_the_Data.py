import pandas as pd
import streamlit as st
from ask_data import SCHEMA_VERSION, SUGGESTIONS_DEFAULT, ask
from design import bars, build_forecast_figure, shell

st.set_page_config(page_title="Night Owl | Ask the data", layout="wide")
shell()

# Purge any stale session state left behind by earlier chatbot versions.
if st.session_state.get('chat_schema_version') != SCHEMA_VERSION:
    st.session_state['data_history_v2'] = []
    st.session_state['chat_schema_version'] = SCHEMA_VERSION

history = st.session_state.setdefault('data_history_v2', [])

st.caption("ZIPPTO   /   LOCAL ANALYTICS ASSISTANT")
st.title("Ask the data")
st.markdown(
    '<div class="chat-welcome">'
    '<div class="chat-welcome-title">Explore launch economics, experiments, and demand forecasts</div>'
    'Ask in plain English about delivered orders (<b>28 Sep – 22 Nov 2026 IST</b>), unit economics, '
    'city profitability, the free-delivery experiment, data cleaning, four-week night demand forecasts, '
    'business recommendations, or competition questions <b>Q1–Q12</b>.<br>'
    '<span style="font-size:0.84rem;color:#b9cde6;">'
    'Powered by local intent matching, shared Python analytics modules, and approved read-only SQLite templates '
    '(not a generative LLM). Follow-up questions remember your last city, band, and metric.'
    '</span></div>',
    unsafe_allow_html=True,
)

# Suggested questions laid out cleanly so complete button text always fits without clipping.
st.caption("Suggested questions")
prompt = None
for row_start in range(0, len(SUGGESTIONS_DEFAULT), 3):
    cols = st.columns(3)
    for col, choice in zip(cols, SUGGESTIONS_DEFAULT[row_start:row_start + 3]):
        if col.button(choice, key=f'sugg_{row_start}_{choice}', width='stretch'):
            prompt = choice

util_left, util_right = st.columns([3, 1])
with util_left:
    with st.expander("What can I ask?"):
        st.markdown(
            "- **Forecasts:** *night forecast*, *predict next 4 weeks*, *expected orders next month*\n"
            "- **Profitability & losses:** *is night delivery profitable?*, *what is the total night loss?*, *why are night orders losing money?*\n"
            "- **City comparisons:** *which city is losing the most money?*, *compare Bengaluru and Hyderabad*\n"
            "- **Metrics:** orders, GMV, Net GMV, AOV, on-time %, refund rate, repeat rate, night share\n"
            "- **Experiment & strategy:** *free delivery impact*, *should Zippto continue night delivery?*\n"
            "- **Data quality & official answers:** *how many duplicates were removed?*, *Q1* through *Q12*\n"
            "- **Follow-ups:** ask *What is the night margin in Hyderabad?*, then *What about Mumbai?*, then *And during the day?*"
        )
with util_right:
    if st.button("Clear conversation", width='stretch', disabled=not history):
        st.session_state['data_history_v2'] = []
        st.rerun()

typed = st.chat_input('Ask about night forecast, margins, cities, experiment, or Q1–Q12…', max_chars=240)
prompt = typed or prompt

if prompt:
    previous = None
    for entry in reversed(history):
        if entry.get('context') is not None:
            previous = entry['context']
            break
    with st.spinner('Calculating from the dataset…'):
        response = ask(prompt, previous)
    history.append({'question': prompt, 'response': response, 'context': response.get('context')})
    if len(history) > 12:
        del history[:-12]
    st.rerun()

for idx, entry in enumerate(history):
    q = entry['question']
    res = entry['response']
    with st.chat_message('user'):
        st.markdown(q)
    with st.chat_message('assistant'):
        if res['status'] != 'ok':
            st.markdown(f"<div class='chat-meta'>{res['title']}</div>", unsafe_allow_html=True)
            if res['status'] == 'clarify':
                st.info(res['summary'])
            else:
                st.warning(res['summary'])
            continue

        st.markdown(f"<div class='chat-meta'>{res['title']}</div>", unsafe_allow_html=True)
        st.markdown(res['summary'])

        # Headline KPI card(s)
        cards = []
        if res.get('metric'):
            cards.append((res['metric']['label'], res['metric']['value']))
        for extra_label, extra_val in res.get('extra_metrics', []):
            cards.append((extra_label, extra_val))
        if cards:
            per_row = 2 if len(cards) == 4 else min(len(cards), 3)
            for row_start in range(0, len(cards), per_row):
                metric_cols = st.columns(per_row)
                for col, (lbl, val) in zip(metric_cols, cards[row_start:row_start + per_row]):
                    col.metric(lbl, val)

        # Table output (skip single-cell duplicate when KPI card already displays it)
        disp_rows = res.get('display_rows') or []
        disp_cols = res.get('display_columns') or []
        if disp_rows and disp_cols and not (len(disp_cols) == 1 and res.get('metric')):
            df = pd.DataFrame(disp_rows, columns=disp_cols)
            st.dataframe(df, hide_index=True, width='stretch')

        # Optional compact chart
        chart = res.get('chart')
        if chart:
            kind = chart[0]
            chart_key = f'chat_chart_{idx}'
            if kind == 'forecast':
                _, observed, predicted = chart
                fig = build_forecast_figure(observed, predicted, height=270)
                st.plotly_chart(fig, theme=None, config={'displayModeBar': False}, width='stretch', key=chart_key)
            elif kind == 'bars':
                bars(chart[1], height=250, key=chart_key)
            elif kind == 'lines':
                bars(chart[1], lines=True, height=250, key=chart_key)

        # Deep-dive page link
        if res.get('link'):
            path, label = res['link']
            st.page_link(path, label=label, icon=':material/arrow_forward:')

        # Expandable provenance sections
        if res.get('sql'):
            with st.expander("View SQL"):
                st.code(res['sql'], language='sql')
                st.caption("All queries run read-only (`PRAGMA query_only=ON`) using approved templates.")
        if res.get('methodology') or res.get('limitations'):
            with st.expander("How this was calculated"):
                if res.get('methodology'):
                    st.write(res['methodology'])
                if res.get('limitations'):
                    st.caption(f"**Limitations:** {res['limitations']}")
