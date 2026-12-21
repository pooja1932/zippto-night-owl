import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto | Night Owl", layout="wide")

@st.cache_data
def load():
    import analysis as a
    # Allocate one fixed charge across each store-night before filtering.
    frame = pd.read_sql_query("""
    SELECT customer_id, store_id, city, experiment_group, band, hr,
           date(ist,'weekday 0','-6 days') AS week, gmv, refund, timely,
           before_store - CASE WHEN hr<4 THEN
           night_cost/count(*) OVER (PARTITION BY store_id,date(ist),band)
           ELSE 0 END AS margin
    FROM launch JOIN assignment USING(customer_id) CROSS JOIN costs
    """, a.db)
    # v1.1 has orders in every enabled store-night. Catch any future gaps.
    assert abs(frame.margin.sum()-a.query('SELECT sum(cm) FROM margins')[0][0]) < .01
    answers = [(title,sql,a.query(sql)) for title,sql in a.questions]
    return frame, answers, a.setup

data, answers, setup = load()
st.caption("Zippto   /   OPERATIONS     •     28 SEP – 22 NOV 2026     •     IST")
st.title("Night Owl")
overview, queries = st.tabs(["Performance", "12 answers & SQL"])
with overview:
    cols = st.columns(4)
    for col,key,label in zip(cols,['city','band','week','experiment_group'],
                            ['City','Hour band','Week starting','Experiment group']):
        selected = col.selectbox(label,['All']+sorted(data[key].unique()))
        if selected != 'All':
            data = data[data[key]==selected]
    if data.empty:
        st.info("No deliveries match these filters.")
    else:
        repeat = (data.customer_id.value_counts()>=2).mean()
        for col,(label,value) in zip(st.columns(3)*2,[
            ('Delivered orders', f'{len(data):,}'), ('GMV',f'₹{data.gmv.sum():,.0f}'),
            ('Average order value',f'₹{data.gmv.mean():,.2f}'),
            ('Margin / order',f'₹{data.margin.mean():,.2f}'),
            ('Repeat customers',f'{repeat:.2%}'), ('On time',f'{data.timely.mean():.2%}')]):
            col.metric(label,value,border=True)
        st.caption("Repeat customers placed at least two orders in the selection. Night covers 00:00–03:59 IST. GMV is before refunds.")
        left,right=st.columns(2)
        left.subheader("Orders by week")
        left.bar_chart(data.groupby(['week','band']).size().unstack(fill_value=0),height=260)
        right.subheader("Margin per order by city (₹)")
        right.bar_chart(data.groupby('city').margin.mean(),height=260)
        st.subheader("Explore the breakdown")
        detail=st.radio("Group by",['City','Store','Hour'],horizontal=True)
        keys={'City':['city'],'Store':['city','store_id'],'Hour':['city','hr']}[detail]
        breakdown=data.groupby(keys+['band']).agg(orders=('gmv','size'),GMV=('gmv','sum'),
                  refunds=('refund','sum'),AOV=('gmv','mean'),margin_per_order=('margin','mean')).reset_index()
        st.dataframe(breakdown.round(2),hide_index=True)
        st.download_button("Download breakdown",breakdown.to_csv(index=False),'breakdown.csv')
        st.caption("Store costs are allocated before filtering. Group margins describe delivered orders. Use all assigned users for experiment lift.")
with queries:
    st.write("Competition answers use the original question periods, independent of dashboard filters.")
    for i,(title,sql,rows) in enumerate(answers,1):
        with st.expander(f'{i}. {title}'):
            for row in rows:
                st.write(' · '.join(map(str,row)))
            st.code(sql,language='sql')
    with st.expander("Cleaning and shared SQL"):
        st.code(setup,language='sql')
