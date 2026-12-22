from datetime import date
import pandas as pd
import streamlit as st
from growth import forecast, load_bonus

st.set_page_config(page_title="Night Owl | Forecast", layout="wide")
from design import build_forecast_figure, num, shell

shell()
*_, y = load_bonus()
scores, tests, out = forecast(y)

start_dt = out.index[0]
end_dt = out.index[-1] + pd.Timedelta(days=6)
last_obs = y.index[-1] + pd.Timedelta(days=6)
today = date.today()

st.caption("OPERATIONS   /   FOUR CITIES   /   00:00–03:59 IST")
st.title("Four weeks of night demand")
st.write(
    f"Planning window **{start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}**, "
    f"immediately following the last observed week (ending {last_obs.strftime('%d %b %Y')}). "
    f"Note that this is the four weeks after the dataset, not the four weeks after today ({today.strftime('%d %b %Y')})."
)

a, b, c = st.columns(3)
a.metric("Orders / week", num(out['Forecast'].iloc[0], 0))
b.metric("Four-week total", num(out['Forecast'].sum(), 0))
c.metric("Selected model", scores.index[0])

# Strictly sort actual datetimes before formatting display labels.
fig = build_forecast_figure(y, out['Forecast'], height=325)
st.plotly_chart(fig, theme=None, config={'displayModeBar': False}, width='stretch')
st.caption("Observed weekly night orders (blue) appear chronologically before the four predicted weeks (gold).")

forecast_table = pd.DataFrame({
    'Week starting': out.index.strftime('%d %b %Y'),
    'Week ending': (out.index + pd.Timedelta(days=6)).strftime('%d %b %Y'),
    'Predicted orders': out['Forecast'].astype(int).values,
})
st.dataframe(
    forecast_table.assign(**{'Predicted orders': forecast_table['Predicted orders'].map(lambda v: num(v, 0))}),
    hide_index=True,
    width='stretch',
)
st.download_button(
    "Download forecast (CSV)",
    forecast_table.to_csv(index=False),
    "forecast.csv",
)

st.subheader("Why a flat forecast?")
st.write(
    "Repeating the last observed week produced the lowest rolling mean absolute error (MAE). "
    "Both historical averages carried forward higher launch-week demand. "
    "The forecast assumes no change in store coverage, promotions, or customer behaviour."
)
scores_display = scores.reset_index().rename(columns={
    'Model': 'Forecasting model',
    'H1': 'H1 MAE',
    'H2': 'H2 MAE',
    'H3': 'H3 MAE',
    'H4': 'H4 MAE',
    'Mean MAE': 'Mean MAE',
})
st.dataframe(scores_display.round(2), hide_index=True, width='stretch')
st.caption(
    "Mean absolute error in orders. H1–H4 mean one to four weeks ahead. "
    "At each cutoff, models fit on the first 4, 5, 6, or 7 weeks and score only later observations. "
    "Each horizon has equal weight in Mean MAE."
)
st.warning(
    "Only eight weeks of history and one full four-week test window are available. "
    "Validation error may be optimistic; refit weekly and adjust for holidays or promotions."
)
with st.expander("Inspect the rolling backtest rows"):
    st.dataframe(tests.round(2), hide_index=True, width='stretch')
    st.download_button("Download validation rows (CSV)", tests.to_csv(index=False), "backtest.csv")
