"""Data-quality audit trail and city-level unit economics summary.

Builds an auditable step-by-step cleaning ledger from raw rows to delivered
orders and aggregates post-launch revenue, variable costs, fixed dark-store
charges, and contribution margin by city and hour band.
"""
from pathlib import Path
import runpy
import pandas as pd
import streamlit as st


@st.cache_data
def metrics():
    """Return the cleaning audit table and post-launch unit-economics breakdown.

    Creates a fresh SQLite connection on the calling thread (SQLite connections
    cannot be shared safely across Streamlit worker threads) and caches only the
    compact summary objects.

    Returns
    -------
    tuple
        ``(audit, changes, matched, frame, enabled, days, cost, active)`` where:
        - ``audit``: DataFrame tracing row counts from raw rows to ``clean``.
        - ``changes``: Raw UTC rows whose Day/Night band flips after +05:30 IST.
        - ``matched``: Distinct refunded rows linked back to delivered orders.
        - ``frame``: City x band revenue, cost, and contribution margin totals.
        - ``enabled``: Number of dark stores with ``night_enabled='True'``.
        - ``days``: Number of scheduled launch nights (inclusive).
        - ``cost``: Fixed nightly store cost in INR from ``cost_sheet.json``.
        - ``active``: Distinct enabled store-nights that recorded >= 1 delivery.
    """
    # Build a local SQLite connection on the calling thread. Cache only summaries.
    db=runpy.run_path(str(Path(__file__).with_name("analysis.py")))["db"]
    def count(sql):
        return db.execute(sql).fetchone()[0]

    total=count("SELECT count(*) FROM raw")
    cities=count("SELECT count(*) FROM raw r JOIN stores s USING(store_id) WHERE r.city<>s.city")
    utc=count("SELECT count(*) FROM raw WHERE created_at LIKE '%Z'")
    # Measure how many UTC-stamped rows cross the 04:00 IST Night/Day cutoff once shifted.
    changes=count("""SELECT count(*) FROM raw WHERE created_at LIKE '%Z' AND
      (time(created_at)<'04:00:00')<>(time(created_at,'+330 minutes')<'04:00:00')""")

    # First two steps normalize values in place (preserving row count and potentially
    # overlapping). Subsequent steps sequentially drop duplicates, tests,
    # cancellations, and separate refund rows after attaching them to parent orders.
    steps=[]
    n=total
    for label,k in [
        ("Use store city for spelling variants",cities),
        ("Convert Z timestamps to IST (+5h30)",utc),
        ("Remove repeated normalized order IDs",total-count("SELECT count(*) FROM events")),
        ("Exclude tests",count("SELECT count(*) FROM events WHERE is_test='True'")),
        ("Exclude non-test cancellations",count("SELECT count(*) FROM events WHERE is_test='False' AND status='CANCELLED'")),
        ("Attach negative refunds to parent IDs",count("SELECT count(*) FROM events WHERE is_test='False' AND status='REFUNDED'"))]:
        after=n if len(steps)<2 else n-k
        steps.append([label,n,k,after])
        n=after
    audit=pd.DataFrame(steps,columns=['Action','Before','Affected','After'])

    # Verify every eligible refund linked to a delivered order with no orphan rows.
    matched=count("SELECT count(*) FROM clean WHERE refund>0")
    assert n==count("SELECT count(*) FROM clean") and matched==steps[-1][2]

    # Join `fixed` (aggregated per city across all enabled store-nights, including
    # zero-order nights) so fixed charges are deducted exactly once per city.
    # Revenue follows the cost sheet: 22% of (GMV - discount) + delivery fee.
    frame=pd.read_sql_query("""
      SELECT city,band,count(*) AS orders,sum(gmv) AS GMV,sum(discount) AS discount,
      sum(goods*(gmv-discount)) AS goods_margin,sum(delivery_fee) AS fees,
      sum(goods*(gmv-discount)+delivery_fee) AS revenue,
      sum(rider_cost_per_order) AS rider,sum(pack) AS packaging,
      sum(before_store) AS variable_margin,
      CASE WHEN band='Night' THEN charge ELSE 0 END AS store_cost,
      sum(before_store)-CASE WHEN band='Night' THEN charge ELSE 0 END AS contribution
      FROM launch JOIN rates ON hr=CAST(hour AS INTEGER)
      JOIN fixed USING(city) CROSS JOIN costs
      GROUP BY city,band,charge ORDER BY city,band""",db)

    active=count("SELECT count(*) FROM (SELECT DISTINCT store_id,date(ist) FROM launch WHERE hr<4)")
    enabled=count("SELECT count(*) FROM stores WHERE night_enabled='True'")
    days=count("SELECT 1+julianday(date(max(ist)))-julianday('2026-09-28') FROM launch")
    cost=count("SELECT night_cost FROM costs")
    assert frame.orders.sum()==count("SELECT count(*) FROM launch")
    assert abs(frame.store_cost.sum()-enabled*days*cost)<0.01
    assert abs(frame.contribution.sum()-count("SELECT sum(cm) FROM margins"))<0.01
    db.close()
    return audit,changes,matched,frame,enabled,int(days),cost,active
