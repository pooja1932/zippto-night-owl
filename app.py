"""Overview page for the Zippto Night Owl Streamlit dashboard.

Displays filterable post-launch performance metrics and the fixed-period SQL
answers for competition questions Q1–Q12.
"""
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto | Night Owl", layout="wide")
from design import bars, inr, num, pct, shell

shell()


@st.cache_data
def load():
    """Load post-launch delivered orders, Q1–Q12 answers, and shared setup SQL.

    Fixed nightly store costs are allocated across each store-night's deliveries
    *before* dashboard filters apply so selecting a subset of cities, weeks, or
    experiment groups preserves the original per-order store cost burden.
    """
    import runpy
    from pathlib import Path

    source = runpy.run_path(str(Path(__file__).with_name('analysis.py')))
    # Allocate one fixed charge across each store-night before filtering.
    frame = pd.read_sql_query("""
    SELECT customer_id, store_id, city, experiment_group, band, hr,
           date(ist,'weekday 0','-6 days') AS week, gmv, refund, timely,
           before_store - CASE WHEN hr<4 THEN
           night_cost/count(*) OVER (PARTITION BY store_id,date(ist),band)
           ELSE 0 END AS margin
    FROM launch JOIN assignment USING(customer_id) CROSS JOIN costs
    """, source['db'])
    # v1.1 has orders in every enabled store-night. Catch any future gaps.
    assert abs(frame.margin.sum() - source['query']('SELECT sum(cm) FROM margins')[0][0]) < 0.01
    answers = [(title, sql, source['query'](sql)) for title, sql in source['questions']]
    source['db'].close()
    return frame, answers, source['setup']


full_data, answers, setup = load()
night_all = full_data.loc[full_data['band'] == 'Night', 'margin'].mean()
day_all = full_data.loc[full_data['band'] == 'Day', 'margin'].mean()

st.caption("ZIPPTO   /   OPERATIONS   •   28 SEP – 22 NOV 2026   •   IST")
st.title("Night delivery performance")
st.markdown(
    f'<div class="decision"><b>Launch review · All cities</b><br>'
    f'Pause expansion. Night orders averaged <b>{inr(night_all, 2)}</b> each after fixed store costs, '
    f'while day orders earned <b>{inr(day_all, 2)}</b>. Test a narrower fee offer before extending free delivery.</div>',
    unsafe_allow_html=True,
)

overview, queries = st.tabs(["Performance", "12 answers & SQL"])
with overview:
    data = full_data
    cols = st.columns(4)
    for col, key, label in zip(
        cols,
        ['city', 'band', 'week', 'experiment_group'],
        ['City', 'Hour band', 'Week starting', 'Experiment group'],
    ):
        selected = col.selectbox(label, ['All'] + sorted(data[key].unique()))
        if selected != 'All':
            data = data[data[key] == selected]
    if data.empty:
        st.info("No deliveries match these filters.")
    else:
        repeat = (data.customer_id.value_counts() >= 2).mean() * 100
        margin_avg = data.margin.mean()
        kpi_items = [
            ('Delivered orders', num(len(data), 0), None),
            ('GMV', inr(data.gmv.sum(), 0), None),
            ('Average order value', inr(data.gmv.mean(), 2), None),
            (
                'Margin / order',
                inr(margin_avg, 2),
                'Profitable' if margin_avg > 0 else '- Loss making' if margin_avg < 0 else 'Break-even',
            ),
            ('Repeat customers', pct(repeat, 2), None),
            ('On-time delivery', pct(data.timely.mean() * 100, 2), None),
        ]
        for row_idx in (0, 3):
            row_cols = st.columns(3)
            for col, (label, value, delta) in zip(row_cols, kpi_items[row_idx:row_idx + 3]):
                if delta is not None:
                    col.metric(label, value, delta=delta)
                else:
                    col.metric(label, value)
        st.caption(
            "Repeat customers placed at least two orders in the selection. "
            "Night covers 00:00–03:59 IST. GMV is before refunds."
        )
        left, right = st.columns(2)
        with left:
            st.subheader("Orders by week")
            weekly = data.groupby(['week', 'band']).size().unstack(fill_value=0)
            weekly.index = pd.to_datetime(weekly.index)
            weekly = weekly.sort_index()
            weekly.index = weekly.index.strftime('%d %b')
            bars(weekly, 'stack')
        with right:
            st.subheader("Margin per order by city (₹)")
            city_margin = data.groupby(['city', 'band']).margin.mean().unstack()
            bars(city_margin)

        st.subheader("Explore the breakdown")
        detail = st.radio("Group by", ['City', 'Store', 'Hour'], horizontal=True)
        keys = {'City': ['city'], 'Store': ['city', 'store_id'], 'Hour': ['city', 'hr']}[detail]
        raw_breakdown = (
            data.groupby(keys + ['band'])
            .agg(
                orders=('gmv', 'size'),
                gmv=('gmv', 'sum'),
                refunds=('refund', 'sum'),
                aov=('gmv', 'mean'),
                margin_per_order=('margin', 'mean'),
            )
            .reset_index()
        )
        rename_map = {
            'city': 'City',
            'store_id': 'Store',
            'hr': 'Hour (IST)',
            'band': 'Hour band',
            'orders': 'Orders',
            'gmv': 'GMV (₹)',
            'refunds': 'Refunds (₹)',
            'aov': 'AOV (₹)',
            'margin_per_order': 'Margin / order (₹)',
        }
        display_breakdown = raw_breakdown.rename(columns=rename_map).copy()
        display_breakdown['Orders'] = display_breakdown['Orders'].map(lambda v: num(v, 0))
        display_breakdown['GMV (₹)'] = display_breakdown['GMV (₹)'].map(lambda v: inr(v, 0))
        display_breakdown['Refunds (₹)'] = display_breakdown['Refunds (₹)'].map(lambda v: inr(v, 2))
        display_breakdown['AOV (₹)'] = display_breakdown['AOV (₹)'].map(lambda v: inr(v, 2))
        display_breakdown['Margin / order (₹)'] = display_breakdown['Margin / order (₹)'].map(lambda v: inr(v, 2))
        st.dataframe(display_breakdown, hide_index=True, width='stretch')
        st.download_button(
            "Download breakdown (CSV)",
            raw_breakdown.rename(columns=rename_map).to_csv(index=False),
            'breakdown.csv',
        )
        st.caption(
            "Store costs are allocated before filtering. Group margins describe delivered orders. "
            "Use all assigned users for experiment lift."
        )

with queries:
    st.write("Competition answers use the original question periods, independent of dashboard filters.")
    for i, (title, sql, rows) in enumerate(answers, 1):
        with st.expander(f'{i}. {title}'):
            for row in rows:
                if i == 12:
                    st.write(f'{row[0]:.6f} · {row[1]:.6f} · {row[2]:.4f}%')
                else:
                    st.write(' · '.join(map(str, row)))
            st.code(sql, language='sql')
    with st.expander("Cleaning and shared SQL"):
        st.code(setup, language='sql')
