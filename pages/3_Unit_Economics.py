import streamlit as st
from audit_metrics import metrics

st.set_page_config(page_title="Night Owl | Unit economics", layout="wide")
from design import bars, inr, num, shell, waterfall

shell()
st.caption("NIGHT OWL   /   28 SEP – 22 NOV 2026   /   IST")
st.title("Are nights paying for themselves?")
_, _, _, frame, stores, days, cost, active = metrics()

city = st.selectbox("City", ["All cities"] + sorted(frame['city'].unique()))
part = frame if city == "All cities" else frame[frame['city'] == city]
totals = part.groupby("band").sum(numeric_only=True)
unit = totals.div(totals['orders'], axis=0)
night = unit.loc["Night"]
day = unit.loc["Day"]

a, b, c = st.columns(3)
a.metric("Day · margin / order", inr(day['contribution'], 2))
b.metric("Night · margin / order", inr(night['contribution'], 2))
c.metric("Night · total contribution", inr(totals.loc['Night', 'contribution'], 0))

st.write(
    f"Each night order contributes **{inr(night['variable_margin'], 2)}** before fixed costs. "
    f"Its share of fixed store costs is **{inr(night['store_cost'], 2)}**."
)

st.subheader("Where each rupee goes")
st.caption("₹ per order • Night is midnight to before 04:00 IST. Costs are shown as deductions.")
band = st.radio("Waterfall · ₹ per order", ["Night", "Day"], horizontal=True)
waterfall(unit.loc[band])

bridge = unit.drop(columns='orders').T
bridge.index = [
    'GMV',
    'Less discounts',
    '22% of discounted GMV',
    'Add delivery fees',
    'Net revenue',
    'Less rider cost',
    'Less packaging',
    'Before store costs',
    'Less night store cost',
    'Contribution',
]
bridge.index.name = 'Line item'
bridge_display = bridge.reset_index().copy()
for col in bridge.columns:
    bridge_display[col] = bridge_display[col].map(lambda v: inr(v, 2))
st.dataframe(bridge_display, hide_index=True, width='stretch', height=392)
st.caption("The cost sheet applies 22% to GMV after discounts. Refunds reduce Net GMV in Q2 and are tracked separately in Q9.")

st.subheader("City comparison · all cities")
city_frame = frame.copy()
city_frame['margin_per_order'] = city_frame['contribution'] / city_frame['orders']
bars(city_frame.pivot(index='city', columns='band', values='margin_per_order'))
st.write(
    f"Across all cities, **{stores} enabled stores × {days} nights × {inr(cost, 0)} = {inr(stores * days * cost, 0)}**. "
    f"The schedule includes every enabled store-night ({stores * days - active} had no deliveries)."
)

city_display = city_frame[['city', 'band', 'orders', 'contribution', 'margin_per_order']].rename(columns={
    'city': 'City',
    'band': 'Hour band',
    'orders': 'Orders',
    'contribution': 'Total contribution (₹)',
    'margin_per_order': 'Margin / order (₹)',
}).copy()
city_display['Orders'] = city_display['Orders'].map(lambda v: num(v))
city_display['Total contribution (₹)'] = city_display['Total contribution (₹)'].map(lambda v: inr(v, 0))
city_display['Margin / order (₹)'] = city_display['Margin / order (₹)'].map(lambda v: inr(v, 2))
st.dataframe(city_display, hide_index=True, width='stretch')
st.download_button(
    "Download all city totals (CSV)",
    city_frame.to_csv(index=False),
    "economics.csv",
)
