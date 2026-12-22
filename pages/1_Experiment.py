import streamlit as st
from experiment import calculate

st.set_page_config(page_title="Night Owl | Experiment",layout="wide")
from design import shell, bars, waterfall
shell()
st.title("Did free delivery pay off?")
st.caption("Night deliveries • 28 September – 22 November 2026 • Full experiment, independent of overview filters")
@st.cache_data
def load_results():
    return calculate()
c,f,p,r=load_results()
a,b,d=st.columns(3)
a.metric("Orders per user · lift",f"{r.iloc[2]['Difference']/r.iloc[2]['Control']:+.2%}")
b.metric("Conversion change",f"{r.iloc[1]['Difference']:+.2f} pp")
d.metric("Before store costs / user",f"₹{r.iloc[4]['Difference']:+.2f}")
st.write("Free delivery increased frequency but reduced contribution even before store costs. The conversion and basket value intervals include zero. Keep standard fees while testing narrower offers.")
st.subheader("Assignment checks")
st.write(f"Control {c:,} · Free delivery {f:,} · 50/50 split test p = {p:.3f}. Neither the split nor pre-launch order counts show a clear imbalance. These checks cannot prove randomization.")
st.subheader("Free delivery minus control")
st.caption("Conversion means at least one night order. Differences in conversion are percentage points. All user averages include zero-order assignments.")
def table(frame):
    st.dataframe(frame.style.format({k:'{:.5f}' for k in frame.columns[1:-1]} | {'p':'{:.3g}'}),hide_index=True)
table(r.iloc[:6])
st.subheader("Did the lift last?")
weekly=r.iloc[7:].set_index('Measure')
st.caption('Night orders per assigned user')
bars(weekly[['Control','Free delivery']],lines=True)
st.write("The weekly gap shrank. The first row below compares weeks 5–8 with weeks 1–4 using each user’s change. This is consistent with novelty fading. Eight weeks cannot establish the reason or long-term retention.")
table(r.iloc[6:])
with st.expander("Methods and limitations"):
    st.write("Two-sided normal tests and 95% intervals use independent assigned users. AOV is total GMV divided by total orders, with user-level delta-method errors. The 50/50 check uses a binomial normal approximation. Weekly tests are exploratory without multiple-testing adjustment.")
    st.write("Allocated margin spreads fixed store costs across each store-night’s deliveries. Its interval treats allocations as fixed. Shared store costs can link customers, so use before-store contribution for the incremental fee decision. The experiment tests the waiver only, not whether to open stores at night.")
st.download_button("Download results",r.to_csv(index=False),"experiment.csv")
