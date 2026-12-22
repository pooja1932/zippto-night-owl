# Zippto Night Owl | 12 business answers

SQLite • v1.1 • All times IST. Night covers midnight up to but excluding 04:00. Q1 covers all weeks. Q10–11 use raw rows. Other results start on 28 September 2026.

| # | Metric | Answer | SQLite query |
|---|---|---|---|
| 1 | Delivered orders • all 16 weeks | 316981 | `SELECT count(*) FROM clean` |
| 2 | Net GMV by city • INR | Bengaluru 32123771.74 · Mumbai 29164027.49 · Gurugram 17017372.66 · Hyderabad 16815852.52 | `SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM launch GROUP BY city ORDER BY net_gmv DESC` |
| 3 | Night share • % | 16.8904 | `SELECT round(100.0*avg(hr<4),4) FROM launch` |
| 4 | AOV • INR | Day 575.3 · Night 475.08 | `SELECT band, round(avg(gmv),2) FROM launch GROUP BY band` |
| 5 | On time • % | Day 66.584 · Night 80.3122 | `SELECT band, round(100*avg(timely),4) FROM launch GROUP BY band` |
| 6 | Contribution per order • INR | Day 97.17 · Night -21.52 | `SELECT band, round(sum(cm)/sum(n),2) FROM margins GROUP BY band` |
| 7 | Lowest night contribution per order • INR | Hyderabad -52.14 | `SELECT city, round(cm/n,2) FROM margins WHERE band='Night' ORDER BY cm/n LIMIT 1` |
| 8 | Night repeat • % | 85.7159 | `SELECT round(100*avg(n>=2),4) FROM (SELECT customer_id,count(*) AS n FROM launch WHERE hr<4 GROUP BY customer_id)` |
| 9 | Refunded GMV • % | Day 1.8104 · Night 2.7188 | `SELECT band, round(100*sum(refund)/sum(gmv),4) FROM launch GROUP BY band` |
| 10 | Duplicate rows • all statuses | 3702 | `SELECT count(*)-count(DISTINCT order_id) FROM raw` |
| 11 | Raw UTC rows | 102224 | `SELECT count(*) FROM raw WHERE created_at LIKE '%Z'` |
| 12 | Orders per assigned user • free, control, lift % | 0.746706 0.650129 14.8550% | `WITH rates_by_group AS ( SELECT experiment_group, 1.0*count(l.order_id)/count(DISTINCT a.customer_id) AS rate FROM assignment a LEFT JOIN launch l ON a.customer_id=l.customer_id AND l.hr<4 GROUP BY experiment_group) SELECT round(f.rate,6), round(c.rate,6), round(100*(f.rate/c.rate-1),4) FROM rates_by_group f CROSS JOIN rates_by_group c WHERE f.experiment_group='free_delivery' AND c.experiment_group='control'` |

## How to reproduce

Run `python analysis.py` from the project folder with data/source.zip present. The script loads the raw tables and rebuilds this report. Refunds reduce net GMV. The cost sheet defines revenue as 22% of (GMV − discount) plus delivery fee. Q12 includes assigned users with zero orders and uses unrounded rates for lift.

## Shared SQL setup

```sql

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

```