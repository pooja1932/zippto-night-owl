WITH rates_by_group AS (
 SELECT experiment_group, 1.0*count(l.order_id)/count(DISTINCT a.customer_id) AS rate
 FROM assignment a LEFT JOIN launch l ON a.customer_id=l.customer_id AND l.hr<4
 GROUP BY experiment_group)
SELECT round(f.rate,6), round(c.rate,6), round(100*(f.rate/c.rate-1),4)
FROM rates_by_group f CROSS JOIN rates_by_group c
WHERE f.experiment_group='free_delivery' AND c.experiment_group='control';