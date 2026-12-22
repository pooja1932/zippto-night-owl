import streamlit as st
from audit_metrics import metrics

st.set_page_config(page_title="Night Owl | Data quality", layout="wide")
from design import num, shell

shell()
st.caption("NIGHT OWL   /   ALL 16 WEEKS")
st.title("From raw rows to delivered orders")
audit, changes, matched, frame, *_ = metrics()

a, b, c = st.columns(3)
a.metric("Raw rows", num(audit['Before'].iloc[0]))
b.metric("Delivered orders (16 wks)", num(audit['After'].iloc[-1]))
c.metric("Delivered since launch", num(frame['orders'].sum()))

st.subheader("Cleaning audit")
audit_display = audit.rename(columns={
    'Action': 'Cleaning step',
    'Before': 'Rows before',
    'Affected': 'Rows affected',
    'After': 'Rows after',
}).copy()
for col in ('Rows before', 'Rows affected', 'Rows after'):
    audit_display[col] = audit_display[col].map(lambda v: num(v))
st.dataframe(audit_display, hide_index=True, width='stretch')
st.caption(
    "The first two fixes retain every row and can overlap. Later counts are sequential. "
    "Refunds reduce net GMV but never increase order count."
)
st.download_button("Download audit (CSV)", audit.to_csv(index=False), "cleaning.csv")

st.subheader("Why the order of steps matters")
st.write(
    f"**Time zones.** {num(changes)} raw UTC rows switch between day and night after conversion. "
    "App timestamps already use IST. We classify orders after conversion, with 04:00 counted as day."
)
st.write(
    "**Cities and duplicates.** Store IDs resolve aliases such as BLR and Bangalore to Bengaluru. "
    "We normalize times and cities before comparing rows. A unique index stops the analysis if an order ID still has conflicting analytical records."
)
st.write(
    f"**Refunds.** Removing the trailing `-R` links each negative row to its original order. "
    f"All {num(matched)} unique refunds matched delivered orders. The original order determines city, date, and hour."
)
