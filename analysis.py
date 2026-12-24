"""Core SQLite data pipeline and official Q1–Q12 queries for Zippto Night Owl.

Importing or executing this module loads the raw v1.1 archive into an in-memory
SQLite database and builds three cleaned analytical layers:

1. ``events``: Raw rows with canonical city names from the store master, UTC
   timestamps (ending in ``Z``) converted to IST (+05:30), and duplicates
   collapsed *after* normalization. Normalizing first ensures identical orders
   written with city aliases or different timezone encodings merge cleanly, and
   prevents UTC orders from being misclassified across the 00:00–03:59 IST night
   window or the 28 September 2026 launch boundary.
2. ``clean``: Delivered, non-test orders with separate negative refund rows
   (``*-R``) linked back to their original parent order ID. Linking refunds as
   an attribute keeps delivered order counts accurate while letting Net GMV and
   refund rate reflect refunded value.
3. ``launch`` + ``fixed`` + ``margins``: Post-launch orders joined with hourly
   rider rates and the cost sheet. Contribution margin is computed as
   ``goods_margin * (gmv - discount) + delivery_fee - rider_cost - packaging``.
   Nightly fixed dark-store charges are aggregated in the ``fixed`` view across
   every night-enabled store and every scheduled launch date—including nights
   with zero orders—so fixed costs are neither dropped nor double-counted.

When executed directly (``python analysis.py``), this script also writes
``sql/00_setup.sql``, ``sql/q01.sql``–``sql/q12.sql``, and
``reports/Zippto-answers.md``.
"""
import csv, json, sqlite3
from pathlib import Path
import io, zipfile
root=Path(__file__).resolve().parent
from dataset import source

# Load raw CSV tables and cost-sheet JSON into an in-memory SQLite database.
# Using utf-8-sig safely strips any UTF-8 BOM from exported CSV headers.
archive=zipfile.ZipFile(source(root))
db = sqlite3.connect(':memory:')
def query(sql):
    """Execute a SQL statement on the shared in-memory database and return all rows."""
    return db.execute(sql).fetchall()
for name,table in [('orders','raw'),('stores','stores'),('experiment_assignment','assignment'),('cost_rider_by_hour','rates')]:
    with io.TextIOWrapper(archive.open(name+'.csv'),encoding='utf-8-sig',newline='') as f:
        rows=csv.reader(f)
        cols=next(rows)
        db.execute(f"create table {table} ({','.join(cols)})")
        db.executemany(f"insert into {table} values ({','.join('?' for _ in cols)})",rows)
cost=json.loads(archive.read('cost_sheet.json'))
archive.close()
db.execute("create table costs(goods,pack,night_cost)")
db.execute("insert into costs values(?,?,?)",tuple(cost[k] for k in
    ['gross_margin_on_goods','packaging_cost_per_order','night_store_cost_per_store_per_night_inr']))

# Shared SQL pipeline defining normalized events, cleaned delivered orders,
# post-launch economics, fixed store-night charges, and contribution margins.
# Note: All calculations keep full floating-point precision until display/final rounding.
setup="""
-- Store master supplies canonical city. Only Z timestamps need the offset.
CREATE TABLE events AS
SELECT DISTINCT order_id, customer_id, store_id, s.city, status, is_test,
 CASE WHEN created_at LIKE '%Z' THEN datetime(created_at,'+330 minutes')
 ELSE datetime(created_at) END AS ist,
 CAST(gmv AS REAL) AS gmv, discount, delivery_fee,
 CAST(delivered_minutes AS REAL)<=CAST(promised_minutes AS REAL) AS timely
FROM raw JOIN stores s USING(store_id);
CREATE UNIQUE INDEX event_id ON events(order_id);
CREATE UNIQUE INDEX user_id ON assignment(customer_id);

CREATE TABLE clean AS
WITH refunds AS (
 SELECT substr(order_id,1,length(order_id)-2) AS parent, -sum(gmv) AS refunded
 FROM events WHERE status='REFUNDED' AND is_test='False' AND order_id LIKE '%-R'
 GROUP BY parent)
SELECT e.*, coalesce(refunded,0) AS refund,
 CAST(strftime('%H',ist) AS INTEGER) AS hr
FROM events e LEFT JOIN refunds ON e.order_id=parent
WHERE status='DELIVERED' AND is_test='False';

CREATE TABLE launch AS
SELECT c.*, CASE WHEN hr<4 THEN 'Night' ELSE 'Day' END AS band,
 goods*(gmv-discount)+delivery_fee-rider_cost_per_order-pack AS before_store
FROM clean c JOIN rates ON hr=CAST(hour AS INTEGER) CROSS JOIN costs
WHERE ist>='2026-09-28';

-- Charge every enabled store every night, even with zero deliveries.
-- Aggregating costs separately avoids dropping or multiplying fixed charges.
CREATE VIEW fixed AS
SELECT city, count(*)*(julianday((SELECT date(max(ist)) FROM launch))
 -julianday('2026-09-28')+1)*night_cost AS charge
FROM stores CROSS JOIN costs WHERE night_enabled='True' GROUP BY city,night_cost;

CREATE VIEW margins AS
SELECT band, city, count(*) AS n, sum(before_store)-
 CASE WHEN band='Night' THEN charge ELSE 0 END AS cm
FROM launch JOIN fixed USING(city) GROUP BY band,city,charge;
"""
db.executescript(setup)
assert query("select count(distinct order_id) from raw")==query("select count(*) from events")
assert query("select count(*) from clean where ist>='2026-09-28'")==query("select count(*) from launch")
assert query("select count(*) from launch left join assignment using(customer_id) where experiment_group is null")==[(0,)]
questions=[
("Delivered orders • all 16 weeks","SELECT count(*) FROM clean"),
("Net GMV by city • INR","SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM launch GROUP BY city ORDER BY net_gmv DESC"),
("Night share • %","SELECT round(100.0*avg(hr<4),4) FROM launch"),
("AOV • INR","SELECT band, round(avg(gmv),2) FROM launch GROUP BY band"),
("On time • %","SELECT band, round(100*avg(timely),4) FROM launch GROUP BY band"),
("Contribution per order • INR","SELECT band, round(sum(cm)/sum(n),2) FROM margins GROUP BY band"),
("Lowest night contribution per order • INR","SELECT city, round(cm/n,2) FROM margins WHERE band='Night' ORDER BY cm/n LIMIT 1"),
("Night repeat • %","SELECT round(100*avg(n>=2),4) FROM (SELECT customer_id,count(*) AS n FROM launch WHERE hr<4 GROUP BY customer_id)"),
("Refunded GMV • %","SELECT band, round(100*sum(refund)/sum(gmv),4) FROM launch GROUP BY band"),
("Duplicate rows • all statuses","SELECT count(*)-count(DISTINCT order_id) FROM raw"),
("Raw UTC rows","SELECT count(*) FROM raw WHERE created_at LIKE '%Z'"),
("Orders per assigned user • free, control, lift %","""WITH rates_by_group AS (
 SELECT experiment_group, 1.0*count(l.order_id)/count(DISTINCT a.customer_id) AS rate
 FROM assignment a LEFT JOIN launch l ON a.customer_id=l.customer_id AND l.hr<4
 GROUP BY experiment_group)
SELECT round(f.rate,6), round(c.rate,6), round(100*(f.rate/c.rate-1),4)
FROM rates_by_group f CROSS JOIN rates_by_group c
WHERE f.experiment_group='free_delivery' AND c.experiment_group='control'""")]
if __name__ == '__main__':
    (root/'sql/00_setup.sql').write_text(setup,encoding='utf8')
    for number,(_,statement) in enumerate(questions,1):
        (root/f'sql/q{number:02}.sql').write_text(statement+';',encoding='utf8')
    report=['# Zippto Night Owl | 12 business answers','',
    'SQLite • v1.1 • All times IST. Night covers midnight up to but excluding 04:00. Q1 covers all weeks. Q10–11 use raw rows. Other results start on 28 September 2026.',
    '','| # | Metric | Answer | SQLite query |','|---|---|---|---|']
    for i,(title,sql) in enumerate(questions,1):
        result=query(sql)
        print(i,result)
        if i==12:
            answer=' · '.join(f'{r[0]:.6f} {r[1]:.6f} {r[2]:.4f}%' for r in result)
        else:
            answer=' · '.join(' '.join(map(str,row)) for row in result)
        report.append(f"| {i} | {title} | {answer} | `{' '.join(sql.split())}` |")
    report.extend(['','## How to reproduce','',
    'Run `python analysis.py` from the project folder with data/source.zip present. The script loads the raw tables and rebuilds this report. Refunds reduce net GMV. The cost sheet defines revenue as 22% of (GMV − discount) plus delivery fee. Q12 includes assigned users with zero orders and uses unrounded rates for lift.',
    '','## Shared SQL setup','','```sql',setup,'```'])
    (root/'reports/Zippto-answers.md').write_text('\n'.join(report),encoding='utf8')
