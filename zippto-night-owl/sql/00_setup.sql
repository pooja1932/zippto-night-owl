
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
