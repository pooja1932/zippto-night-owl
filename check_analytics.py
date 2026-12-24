"""Independent analytical regression checks for Zippto Night Owl.

Validates 15 core data-cleaning, boundary-classification, fixed-cost,
experiment, forecasting, and contribution-margin invariants using both the
production modules and independent Python computations over the raw v1.1 zip
archive.

Run from the repository root:
    python check_analytics.py
"""
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
import runpy
import sqlite3
import zipfile

import pandas as pd

from ask_data import _unrounded_q12
from audit_metrics import metrics
from dataset import source
from design import build_forecast_figure, pct
from experiment import calculate
from growth import candidates, forecast, load_bonus

ROOT = Path(__file__).resolve().parent


def _read_raw_archive():
    """Load raw tables from the verified zip archive using Python stdlib only."""
    with zipfile.ZipFile(source(ROOT)) as archive:
        def load_csv(name):
            with io.TextIOWrapper(archive.open(f'{name}.csv'), encoding='utf-8-sig', newline='') as f:
                return list(csv.DictReader(f))

        raw_orders = load_csv('orders')
        stores = load_csv('stores')
        assignments = load_csv('experiment_assignment')
        rates = {int(row['hour']): float(row['rider_cost_per_order']) for row in load_csv('cost_rider_by_hour')}
        cost_sheet = json.loads(archive.read('cost_sheet.json'))
    return raw_orders, stores, assignments, rates, cost_sheet


def _make_synthetic_db(setup_sql, raw_rows, store_rows, assignment_rows, rate_rows, cost_tuple):
    """Run the production ``setup`` SQL against a small synthetic dataset."""
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE raw (order_id,customer_id,store_id,city,status,is_test,created_at,gmv,discount,delivery_fee,delivered_minutes,promised_minutes)')
    db.executemany('INSERT INTO raw VALUES (?,?,?,?,?,?,?,?,?,?,?,?)', raw_rows)
    db.execute('CREATE TABLE stores (store_id,city,night_enabled)')
    db.executemany('INSERT INTO stores VALUES (?,?,?)', store_rows)
    db.execute('CREATE TABLE assignment (customer_id,experiment_group)')
    db.executemany('INSERT INTO assignment VALUES (?,?)', assignment_rows)
    db.execute('CREATE TABLE rates (hour,rider_cost_per_order)')
    db.executemany('INSERT INTO rates VALUES (?,?)', rate_rows)
    db.execute('CREATE TABLE costs (goods,pack,night_cost)')
    db.execute('INSERT INTO costs VALUES (?,?,?)', cost_tuple)
    db.executescript(setup_sql)
    return db


def _normalize_ist(ts_str):
    """Independently convert ISO timestamps ending in Z from UTC to naive IST."""
    ts = pd.Timestamp(ts_str)
    if ts_str.endswith('Z'):
        return (ts + pd.Timedelta(minutes=330)).tz_localize(None)
    return ts.tz_localize(None) if ts.tzinfo is not None else ts


def run_checks():
    """Execute all 15 analytical regression checks and report each result."""
    analysis_ns = runpy.run_path(str(ROOT / 'analysis.py'))
    db = analysis_ns['db']
    setup_sql = analysis_ns['setup']
    query = analysis_ns['query']

    raw_orders, stores, assignments, rates, cost_sheet = _read_raw_archive()
    audit, changes, matched, frame, enabled, days, night_cost, active = metrics()

    # 1. No duplicate cleaned order IDs.
    events_total, events_unique = query('SELECT count(*), count(DISTINCT order_id) FROM events')[0]
    clean_total, clean_unique = query('SELECT count(*), count(DISTINCT order_id) FROM clean')[0]
    raw_unique = len({r['order_id'] for r in raw_orders})
    assert events_total == events_unique == raw_unique, (events_total, events_unique, raw_unique)
    assert clean_total == clean_unique, (clean_total, clean_unique)
    print('PASS 01: No duplicate cleaned order IDs')

    # 2. No test or cancelled orders in cleaned data.
    bad_rows = query("SELECT count(*) FROM clean WHERE is_test<>'False' OR status<>'DELIVERED'")[0][0]
    test_or_cancelled_ids = {
        r['order_id'] for r in raw_orders if r['is_test'] != 'False' or r['status'] == 'CANCELLED'
    }
    clean_ids = {row[0] for row in query('SELECT order_id FROM clean')}
    assert bad_rows == 0, bad_rows
    assert clean_ids.isdisjoint(test_or_cancelled_ids), len(clean_ids & test_or_cancelled_ids)
    print('PASS 02: No test or cancelled orders in cleaned data')

    # 3. All eligible refunds are correctly linked (independent stdlib check).
    seen_refunds = {}
    for row in raw_orders:
        oid = row['order_id']
        if row['status'] == 'REFUNDED' and row['is_test'] == 'False' and oid.endswith('-R'):
            seen_refunds[oid] = (oid[:-2], -float(row['gmv']))
    expected_refund_by_parent = {}
    for parent_id, amount in seen_refunds.values():
        expected_refund_by_parent[parent_id] = expected_refund_by_parent.get(parent_id, 0.0) + amount

    db_refunds = dict(query('SELECT order_id, refund FROM clean WHERE refund>0'))
    assert len(seen_refunds) == matched == len(db_refunds), (len(seen_refunds), matched, len(db_refunds))
    assert set(expected_refund_by_parent) == set(db_refunds), 'Parent refund ID mismatch'
    for parent_id, exp_amt in expected_refund_by_parent.items():
        assert abs(db_refunds[parent_id] - exp_amt) < 1e-6, (parent_id, db_refunds[parent_id], exp_amt)
    assert all(not oid.endswith('-R') for oid in clean_ids), 'Refund row leaked into delivered count'
    print('PASS 03: All eligible refunds are correctly linked')

    # 4. Day and night orders sum to total post-launch orders.
    day_orders = int(frame.loc[frame['band'] == 'Day', 'orders'].sum())
    night_orders = int(frame.loc[frame['band'] == 'Night', 'orders'].sum())
    launch_count = query('SELECT count(*) FROM launch')[0][0]
    post_launch_clean = query("SELECT count(*) FROM clean WHERE ist>='2026-09-28'")[0][0]
    assert day_orders + night_orders == int(frame['orders'].sum()) == launch_count == post_launch_clean
    print('PASS 04: Day and night orders sum to total post-launch orders')

    # Prepare synthetic rates and cost sheet for boundary & zero-order store tests (Checks 5, 6, 7, 9).
    synth_rates = [(str(h), 50.0) for h in range(24)]
    synth_stores = [
        ('S1', 'Alpha', 'True'),
        ('S2', 'Alpha', 'True'),
        ('S3', 'Alpha', 'False'),
    ]
    synth_cost = (0.22, 7.0, 2300.0)
    synth_assign = [('C1', 'control')]

    # 5, 6, 7. Midnight=Night, 04:00=Day, and launch-date boundary (IST and UTC Z).
    boundary_rows = [
        ('B_PRE_IST', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-27 23:59:59', '500', 0.0, 20.0, '25', '30'),
        ('B_PRE_UTC', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-27T18:29:59Z', '500', 0.0, 20.0, '25', '30'),
        ('B_MID_IST', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-28 00:00:00', '500', 0.0, 20.0, '25', '30'),
        ('B_MID_UTC', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-27T18:30:00Z', '500', 0.0, 20.0, '25', '30'),
        ('B_359_IST', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-28 03:59:59', '500', 0.0, 20.0, '25', '30'),
        ('B_400_IST', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-28 04:00:00', '500', 0.0, 20.0, '25', '30'),
        ('B_400_UTC', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-27T22:30:00Z', '500', 0.0, 20.0, '25', '30'),
    ]
    synth_db = _make_synthetic_db(setup_sql, boundary_rows, synth_stores, synth_assign, synth_rates, synth_cost)
    classified = dict(synth_db.execute('SELECT order_id, band FROM launch').fetchall())
    synth_db.close()

    # 5. Midnight is classified as night.
    assert classified.get('B_MID_IST') == 'Night', classified
    assert classified.get('B_MID_UTC') == 'Night', classified
    assert classified.get('B_359_IST') == 'Night', classified
    print('PASS 05: Midnight (IST & UTC) is classified as Night')

    # 6. 04:00 AM is classified as day.
    assert classified.get('B_400_IST') == 'Day', classified
    assert classified.get('B_400_UTC') == 'Day', classified
    print('PASS 06: 04:00 AM (IST & UTC) is classified as Day')

    # 7. Launch date boundary is handled correctly (synthetic + production check).
    assert 'B_PRE_IST' not in classified and 'B_PRE_UTC' not in classified, classified
    assert len(classified) == 5, classified
    min_launch_ist, max_clean_ist = query("SELECT min(ist), max(ist) FROM launch")[0]
    pre_in_launch = query("SELECT count(*) FROM launch WHERE ist<'2026-09-28'")[0][0]
    assert min_launch_ist >= '2026-09-28 00:00:00' and pre_in_launch == 0, (min_launch_ist, pre_in_launch)
    assert max_clean_ist is not None
    print('PASS 07: Launch date boundary is handled correctly')

    # 8. Fixed store costs include all enabled store-nights (independent raw check).
    enabled_stores = [s for s in stores if s['night_enabled'] == 'True']
    max_ist_date = pd.Timestamp(query('SELECT date(max(ist)) FROM launch')[0][0])
    expected_nights = int((max_ist_date - pd.Timestamp('2026-09-28')).days + 1)
    expected_night_cost = float(cost_sheet['night_store_cost_per_store_per_night_inr'])
    expected_fixed_total = len(enabled_stores) * expected_nights * expected_night_cost
    sql_fixed_total = query('SELECT sum(charge) FROM fixed')[0][0]
    assert len(enabled_stores) == enabled
    assert expected_nights == days
    assert abs(expected_fixed_total - sql_fixed_total) < 1e-6
    assert abs(expected_fixed_total - frame['store_cost'].sum()) < 1e-6
    # Verify per-city fixed cost includes only enabled stores.
    enabled_by_city = {}
    for s in enabled_stores:
        enabled_by_city[s['city']] = enabled_by_city.get(s['city'], 0) + 1
    db_fixed_by_city = dict(query('SELECT city, charge FROM fixed'))
    assert set(enabled_by_city) == set(db_fixed_by_city)
    for city, count_en in enabled_by_city.items():
        assert abs(db_fixed_by_city[city] - count_en * expected_nights * expected_night_cost) < 1e-6
    print('PASS 08: Fixed store costs include all enabled store-nights')

    # 9. A synthetic zero-order store-night is charged correctly.
    # Store S1 (enabled) has 1 night order on 2026-09-28 and 0 on 2026-09-29.
    # Store S2 (enabled) has 0 orders on both nights.
    # Store S3 (disabled) has 0 orders.
    # Expected fixed charge = 2 enabled stores * 2 nights * 2300 = 9200.
    zero_night_rows = [
        ('Z1', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-28 01:00:00', '500', 0.0, 20.0, '25', '30'),
        ('Z2', 'C1', 'S1', 'Alpha', 'DELIVERED', 'False', '2026-09-29 12:00:00', '500', 0.0, 20.0, '25', '30'),
    ]
    zdb = _make_synthetic_db(setup_sql, zero_night_rows, synth_stores, synth_assign, synth_rates, synth_cost)
    z_charge = zdb.execute("SELECT charge FROM fixed WHERE city='Alpha'").fetchone()[0]
    z_night_n, z_night_cm = zdb.execute("SELECT n, cm FROM margins WHERE band='Night' AND city='Alpha'").fetchone()
    zdb.close()
    expected_z_before_store = 0.22 * (500.0 - 0.0) + 20.0 - 50.0 - 7.0
    expected_z_charge = 2 * 2 * 2300.0
    assert abs(z_charge - expected_z_charge) < 1e-6, (z_charge, expected_z_charge)
    assert z_night_n == 1
    assert abs(z_night_cm - (expected_z_before_store - expected_z_charge)) < 1e-6, (z_night_cm, expected_z_before_store - expected_z_charge)
    print('PASS 09: Synthetic zero-order store-nights are charged correctly')

    # 10. Experiment groups do not overlap.
    seen_assign_ids = set()
    groups = {'control': set(), 'free_delivery': set()}
    for row in assignments:
        cid, grp = row['customer_id'], row['experiment_group']
        assert cid not in seen_assign_ids, f'Duplicate assignment for {cid}'
        seen_assign_ids.add(cid)
        assert grp in groups, f'Unexpected experiment group: {grp}'
        groups[grp].add(cid)
    assert groups['control'].isdisjoint(groups['free_delivery'])
    launch_customers = {row[0] for row in query('SELECT DISTINCT customer_id FROM launch')}
    assert launch_customers.issubset(seen_assign_ids)
    print('PASS 10: Experiment groups are unique and non-overlapping')

    # 11. Zero-order assigned customers remain included.
    ctrl_n, free_n, _, exp_df = calculate()
    assert ctrl_n == len(groups['control']) and free_n == len(groups['free_delivery'])
    assert ctrl_n + free_n == len(assignments) == 42000
    night_orders_by_group = dict(query("""
        SELECT experiment_group, count(*)
        FROM launch JOIN assignment USING(customer_id)
        WHERE hr<4 GROUP BY experiment_group
    """))
    night_buyers_by_group = dict(query("""
        SELECT experiment_group, count(DISTINCT customer_id)
        FROM launch JOIN assignment USING(customer_id)
        WHERE hr<4 GROUP BY experiment_group
    """))
    assert night_buyers_by_group['control'] < ctrl_n
    assert night_buyers_by_group['free_delivery'] < free_n
    ord_row = exp_df.loc[exp_df['Measure'] == 'Night orders / user'].iloc[0]
    assert abs(ord_row['Control'] - night_orders_by_group['control'] / ctrl_n) < 1e-12
    assert abs(ord_row['Free delivery'] - night_orders_by_group['free_delivery'] / free_n) < 1e-12
    print('PASS 11: Zero-order assigned customers remain included in denominators')

    # 12. Experiment lift is calculated without double rounding.
    free_rate_dec = Decimal(night_orders_by_group['free_delivery']) / Decimal(free_n)
    ctrl_rate_dec = Decimal(night_orders_by_group['control']) / Decimal(ctrl_n)
    exact_lift_pct = float((free_rate_dec / ctrl_rate_dec - Decimal(1)) * Decimal(100))
    free_unr, ctrl_unr, lift_unr = _unrounded_q12()
    exp_lift = float(ord_row['Difference'] / ord_row['Control'] * 100.0)
    assert abs(free_unr - float(free_rate_dec)) < 1e-12
    assert abs(ctrl_unr - float(ctrl_rate_dec)) < 1e-12
    assert abs(lift_unr - exact_lift_pct) < 1e-10
    assert abs(exp_lift - exact_lift_pct) < 1e-10
    # Guard against the classic double-rounding bug: 14.8549978% -> 14.8550% -> 14.86%.
    assert pct(lift_unr, 2) == '14.85%', pct(lift_unr, 2)
    q12_sql_row = query(analysis_ns['questions'][11][1])[0]
    assert q12_sql_row[2] == round(exact_lift_pct, 4)
    print('PASS 12: Experiment lift avoids double rounding (14.8549978% -> 14.85%)')

    # 13. Forecast dates are chronological.
    *_, weekly = load_bonus()
    scores, tests, out = forecast(weekly)
    assert weekly.index.is_monotonic_increasing and weekly.index.is_unique
    assert out.index.is_monotonic_increasing and out.index.is_unique
    assert (weekly.index[1:] - weekly.index[:-1] == pd.Timedelta(days=7)).all()
    assert (out.index[1:] - out.index[:-1] == pd.Timedelta(days=7)).all()
    assert out.index[0] == weekly.index[-1] + pd.Timedelta(days=7)
    fig = build_forecast_figure(weekly, out['Forecast'])
    expected_labels = pd.date_range(weekly.index[0], periods=len(weekly) + len(out), freq='7D').strftime('%d %b').tolist()
    assert list(fig.layout.xaxis.categoryarray) == expected_labels
    print('PASS 13: Forecast dates and chart order are strictly chronological')

    # 14. Forecast validation does not use future observations (leakage perturbation test).
    # Verify every backtest prediction matches candidates(weekly.iloc[:end]) exactly,
    # AND mutating week index 6 does not alter any prediction made at cutoffs end <= 6.
    for _, trow in tests.iterrows():
        end = int(trow['Training weeks'])
        model = trow['Model']
        expected_pred = candidates(weekly.iloc[:end])[model]
        assert abs(trow['Prediction'] - expected_pred) < 1e-12, trow
    weekly_perturbed = weekly.copy()
    weekly_perturbed.iloc[6] += 10000
    _, tests_perturbed, _ = forecast(weekly_perturbed)
    for end in range(4, 7):
        orig_slice = tests[tests['Training weeks'] == end]['Prediction'].reset_index(drop=True)
        pert_slice = tests_perturbed[tests_perturbed['Training weeks'] == end]['Prediction'].reset_index(drop=True)
        assert orig_slice.equals(pert_slice), f'Future leakage detected at cutoff {end}'
    print('PASS 14: Forecast rolling validation uses no future observations')

    # 15. Contribution margin reconciles with revenue and costs (independent raw check).
    store_city = {s['store_id']: s['city'] for s in stores}
    dedup_raw = {}
    for row in raw_orders:
        oid = row['order_id']
        if row['status'] == 'DELIVERED' and row['is_test'] == 'False':
            ist_ts = _normalize_ist(row['created_at'])
            if ist_ts >= pd.Timestamp('2026-09-28 00:00:00'):
                dedup_raw[oid] = (
                    store_city[row['store_id']],
                    'Night' if ist_ts.hour < 4 else 'Day',
                    ist_ts.hour,
                    float(row['gmv']),
                    float(row['discount']),
                    float(row['delivery_fee']),
                )
    goods_rate = float(cost_sheet['gross_margin_on_goods'])
    pack_cost = float(cost_sheet['packaging_cost_per_order'])
    indep = {}
    for city, band, hr, gmv, discount, fee in dedup_raw.values():
        key = (city, band)
        bucket = indep.setdefault(key, [0, 0.0, 0.0, 0.0, 0.0])
        bucket[0] += 1
        bucket[1] += goods_rate * (gmv - discount)
        bucket[2] += fee
        bucket[3] += rates[hr]
        bucket[4] += pack_cost

    for _, r in frame.iterrows():
        key = (r['city'], r['band'])
        n_ord, g_margin, fees, rider, pack = indep[key]
        revenue = g_margin + fees
        fixed_ch = enabled_by_city[r['city']] * expected_nights * expected_night_cost if r['band'] == 'Night' else 0.0
        exp_cm = revenue - rider - pack - fixed_ch
        assert int(r['orders']) == n_ord, (key, r['orders'], n_ord)
        assert abs(r['goods_margin'] - g_margin) < 1e-2, key
        assert abs(r['fees'] - fees) < 1e-2, key
        assert abs(r['revenue'] - revenue) < 1e-2, key
        assert abs(r['rider'] - rider) < 1e-2, key
        assert abs(r['packaging'] - pack) < 1e-2, key
        assert abs(r['store_cost'] - fixed_ch) < 1e-2, key
        assert abs(r['contribution'] - exp_cm) < 1e-2, (key, r['contribution'], exp_cm)
    db_cm_total = query('SELECT sum(cm) FROM margins')[0][0]
    assert abs(frame['contribution'].sum() - db_cm_total) < 1e-2
    print('PASS 15: Contribution margin reconciles with revenue and costs')

    db.close()
    print('\nAll 15 analytical regression checks passed.')


if __name__ == '__main__':
    run_checks()
