import streamlit as st
from growth import load_bonus

st.set_page_config(page_title="Night Owl | Daytime behaviour",layout="wide")
from design import shell, bars, waterfall
shell()
groups,effect,half,_=load_bonus()
buyers,others=groups.loc['Night buyers'],groups.loc['No night orders']
gap=buyers.After-others.After
st.caption("GROWTH  /  42,000 ASSIGNED CUSTOMERS  /  IST")
st.title("Do night buyers order more during the day?")
st.write("Daytime ordering was almost identical after launch. Night buyers had a small head start before launch, and that gap narrowed.")
st.caption("Day orders per assigned user · eight weeks after launch")
a,b,c=st.columns(3)
a.metric("Night buyers",f"{buyers.After:.3f}")
b.metric("Other users",f"{others.After:.3f}")
c.metric("Gap",f"{gap:+.4f}")
st.subheader("Day orders per customer over eight weeks")
st.caption("Before covers 3 Aug – 27 Sep. After covers 28 Sep – 22 Nov 2026. Day runs from 04:00 to midnight. Each group includes customers with zero day orders.")
bars(groups[['Before','After']])
st.dataframe(groups.round(4))
st.write(f"The gap changed by {buyers.Change-others.Change:+.3f} orders per customer. Groups are defined by ordering at night after launch, so this comparison cannot establish whether nights displaced day orders.")
st.subheader("Did the randomized fee waiver affect daytime demand?")
st.write(f"Free delivery minus control was **{effect:+.3f} daytime orders per assigned user** over eight weeks. The 95% interval runs from {effect-half:+.3f} to {effect+half:+.3f}. It includes zero, so there is no clear evidence of a daytime benefit.")
st.caption("Normal approximation using the two groups’ customer-level variances. Assignment tests the fee waiver. Both groups had access to night delivery.")
st.download_button("Download cohort summary",groups.to_csv(),"daytime.csv")
