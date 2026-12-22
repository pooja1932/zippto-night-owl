import streamlit as st
from audit_metrics import metrics

st.set_page_config(page_title="Unit economics",layout="wide")
from design import shell, bars, waterfall
shell()
st.caption("NIGHT OWL   /   28 SEP – 22 NOV 2026   /   IST")
st.title("Are nights paying for themselves?")
_,_,_,frame,stores,days,cost,active=metrics()
city=st.selectbox("City",["All cities"]+sorted(frame.city.unique()))
part=frame if city=="All cities" else frame[frame.city==city]
totals=part.groupby("band").sum(numeric_only=True)
unit=totals.div(totals.orders,axis=0)
night=unit.loc["Night"]
a,b,c=st.columns(3)
a.metric("Day · ₹ per order",f"{unit.loc['Day','contribution']:.2f}")
b.metric("Night · ₹ per order",f"{night.contribution:.2f}")
c.metric("Night · total contribution",f"₹{totals.loc['Night','contribution']:,.0f}")
st.write(f"Each night order contributes ₹{night.variable_margin:.2f} before fixed costs. Its share of store costs is ₹{night.store_cost:.2f}.")
st.subheader("Where each rupee goes")
st.caption("₹ per order • Night is midnight to before 04:00. Costs are shown as positive deductions.")
band=st.radio("Waterfall · ₹ per order",["Night","Day"],horizontal=True)
waterfall(unit.loc[band])
bridge=unit.drop(columns='orders').T
bridge.index=['GMV','Less discounts','22% of discounted GMV','Add delivery fees','Net revenue','Less rider cost','Less packaging','Before store costs','Less night store cost','Contribution']
st.dataframe(bridge.style.format('{:,.2f}'),height=390)
st.caption("The cost sheet applies 22% to GMV after discounts. Refunds reduce net GMV in Q2 and are tracked separately in Q9.")
st.subheader("City comparison · all cities")
frame['margin_per_order']=frame.contribution/frame.orders
bars(frame.pivot(index='city',columns='band',values='margin_per_order'))
st.write(f"Across all cities, {stores} enabled stores × {days} nights × ₹{cost:,.0f} = ₹{stores*days*cost:,.0f}. The schedule includes every enabled store-night. {stores*days-active} had no deliveries.")
st.dataframe(frame[['city','band','orders','contribution','margin_per_order']].round(2),hide_index=True)
st.download_button("Download all city totals",frame.to_csv(index=False),"economics.csv")
