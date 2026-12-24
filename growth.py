"""Daytime spillover analysis and four-week night demand forecasting.

All dates use cleaned IST timestamps. Forecasting compares simple baseline
models with expanding-window rolling validation so each prediction only ever
sees past weeks and never leaks future observations.
"""
from pathlib import Path
import runpy
import pandas as pd
import streamlit as st


def candidates(train):
    """Return baseline one-to-four-week level forecasts fit strictly on ``train``.

    Parameters
    ----------
    train:
        Chronologically ordered weekly night order counts available at a cutoff.
    """
    return {'Last week':train.iloc[-1], 'Recent four':train.tail(4).mean(),
            'All available':train.mean()}


def forecast(y):
    """Evaluate baseline models via rolling validation and forecast the next 4 weeks.

    At each cutoff ``end`` (training on the first 4, 5, 6, or 7 weeks), every
    candidate predicts the next available 1–4 future weeks. Comparing models on
    out-of-sample rolling MAE avoids picking a model based on in-sample fit and
    captures multi-week drift after launch. Horizons H1–H4 receive equal weight
    in ``Mean MAE`` so the selected baseline performs well across the entire
    four-week planning window.

    Returns
    -------
    tuple
        ``(scores, tests, out)`` containing horizon MAE summary sorted ascending
        by ``Mean MAE``, row-level backtest errors, and the 4-week forecast frame
        starting immediately after the last observed week.
    """
    # Equal weight per forecast horizon. Never fit on future weeks.
    errors=[]
    for end in range(4,len(y)):
        for model,pred in candidates(y.iloc[:end]).items():
            for h,actual in enumerate(y.iloc[end:end+4],1):
                errors.append([model,end,h,actual,pred,abs(actual-pred)])
    tests=pd.DataFrame(errors,columns=['Model','Training weeks','Horizon','Actual','Prediction','Absolute error'])
    scores=tests.groupby(['Model','Horizon'])['Absolute error'].mean().unstack()
    scores.columns=['H1','H2','H3','H4']
    scores['Mean MAE']=scores.mean(axis=1)
    scores=scores.sort_values('Mean MAE')

    # Refit the winning baseline on the full 8-week history for the next 4 weeks.
    estimates=candidates(y)
    chosen=scores.index[0]
    dates=pd.date_range(y.index[-1]+pd.Timedelta(days=7),periods=4,freq='7D')
    out=pd.DataFrame({'Forecast':[round(estimates[chosen])]*4},index=dates)
    return scores,tests,out


@st.cache_data
def load_bonus():
    """Load daytime spillover summaries and weekly post-launch night order counts.

    Retains all 42,000 assigned users via ``LEFT JOIN`` (including zero-order
    users). Reports both descriptive self-selected cohorts (night buyers vs
    non-buyers, which cannot establish causality) and the randomized waiver
    difference in daytime orders with a 95% confidence interval half-width.
    """
    db=runpy.run_path(str(Path(__file__).with_name('analysis.py')))['db']
    users=pd.read_sql_query("""
    SELECT a.customer_id, a.experiment_group,
      count(CASE WHEN ist<'2026-09-28' AND hr>=4 THEN 1 END) AS prior,
      count(CASE WHEN ist>='2026-09-28' AND hr>=4 THEN 1 END) AS daytime,
      count(CASE WHEN ist>='2026-09-28' AND hr<4 THEN 1 END) AS nights
    FROM assignment a LEFT JOIN clean c USING(customer_id)
    GROUP BY a.customer_id,a.experiment_group""",db)
    users['Change']=users.daytime-users.prior
    users['Cohort']=users.nights.gt(0).map({True:'Night buyers',False:'No night orders'})
    cohorts=users.groupby('Cohort').agg(Customers=('prior','size'),Before=('prior','mean'),
        After=('daytime','mean'),Change=('Change','mean'))

    # Randomized waiver effect on daytime orders with a two-sample normal 95% CI.
    arms=users.groupby('experiment_group').daytime.agg(['mean','var','size'])
    diff=arms.loc['free_delivery','mean']-arms.loc['control','mean']
    half=1.96*(arms['var']/arms['size']).sum()**0.5
    weekly=pd.read_sql_query("""
    SELECT date(ist,'weekday 0','-6 days') AS monday,count(*) AS orders
    FROM launch WHERE hr<4 GROUP BY monday ORDER BY monday""",db,parse_dates=['monday']).set_index('monday').orders
    db.close()
    assert len(users)==42000 and users.daytime.sum()==144383
    assert weekly.sum()==users.nights.sum()==29343
    assert weekly.index.equals(pd.date_range('2026-09-28',periods=8,freq='7D'))
    return cohorts,diff,half,weekly

if __name__=='__main__':
    cohorts,diff,half,y=load_bonus()
    scores,tests,out=forecast(y)
    print(cohorts,diff,half,y,scores,out,sep='\n')
