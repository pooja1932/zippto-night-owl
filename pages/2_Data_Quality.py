import streamlit as st
from audit_metrics import metrics

st.set_page_config(page_title="Data quality",layout="wide")
from design import shell, bars, waterfall
shell()
st.caption("NIGHT OWL   /   ALL 16 WEEKS")
st.title("From raw rows to delivered orders")
audit,changes,matched,frame,*_=metrics()
a,b,c=st.columns(3)
a.metric("Raw rows",f"{audit.Before.iloc[0]:,}")
b.metric("Delivered orders",f"{audit.After.iloc[-1]:,}")
c.metric("Delivered since launch",f"{frame.orders.sum():,}")
st.subheader("Cleaning audit")
st.dataframe(audit,hide_index=True)
st.caption("The first two fixes retain every row and can overlap. Later counts are sequential. Refunds reduce net GMV but never increase order count.")
st.download_button("Download audit",audit.to_csv(index=False),"cleaning.csv")
st.subheader("Why the order of steps matters")
st.write(f"**Time zones.** {changes:,} raw UTC rows switch between day and night after conversion. App timestamps already use IST. We classify orders after conversion, with 04:00 counted as day.")
st.write("**Cities and duplicates.** Store IDs resolve aliases such as BLR and Bangalore to Bengaluru. We normalize times and cities before comparing rows. A unique index stops the analysis if an order ID still has conflicting analytical records.")
st.write(f"**Refunds.** Removing the trailing -R links each negative row to its original order. All {matched:,} unique refunds matched delivered orders. The original order determines city, date and hour.")
