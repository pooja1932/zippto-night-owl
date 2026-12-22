import streamlit as st
import pandas as pd
from growth import load_bonus,forecast

st.set_page_config(page_title="Night Owl | Forecast",layout="wide")
from design import shell, bars, waterfall
shell()
*_,y=load_bonus()
scores,tests,out=forecast(y)
st.caption("OPERATIONS  /  FOUR CITIES  /  00:00–03:59 IST")
st.title("Four weeks of night demand")
st.write("Planning window 23 November – 20 December 2026, immediately after the last observed week. Delivered orders are a proxy for demand.")
a,b,c=st.columns(3)
a.metric("Orders per week",f"{out.Forecast.iloc[0]:,}")
b.metric("Four-week total",f"{out.Forecast.sum():,}")
c.metric("Selected baseline",scores.index[0])
chart=pd.concat([y.rename('Observed'),out.Forecast]).to_frame('Orders')
chart['Period']=['Observed']*len(y)+['Forecast']*len(out)
chart.index=chart.index.strftime('%d %b')
bars(chart.pivot(columns='Period',values='Orders')[['Observed','Forecast']],mode='stack')
out.index=out.index.strftime('%Y-%m-%d')
out.index.name='Monday'
st.dataframe(out)
st.download_button("Download forecast",out.to_csv(),"forecast.csv")
st.subheader("Why a flat forecast?")
st.write("Repeating the last observed week had the smallest average absolute error. Both historical averages carried forward higher launch demand. The forecast assumes no change in store coverage, promotions or customer behaviour.")
st.dataframe(scores.round(2))
st.caption("Mean absolute error in orders. H1–H4 mean one to four weeks ahead. At each cutoff, fit on the first 4, 5, 6 or 7 weeks and score only later observations. Each horizon has equal weight in the final score.")
st.warning("Only eight weeks of history and one four-week test are available. These scores helped select the model and may be optimistic. Refit weekly and allow for holiday or promotion spikes.")
with st.expander("Inspect the rolling tests"):
    st.dataframe(tests.round(2),hide_index=True)
    st.download_button("Download validation rows",tests.to_csv(index=False),"backtest.csv")
