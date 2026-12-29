-- A3

SELECT
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) AS on_time_orders,
    SUM(CASE WHEN delivery_minutes > 10 THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) / COUNT(*), 2) AS compliance_pct,
    ROUND(AVG(delivery_minutes), 2) AS avg_delivery_minutes
FROM orders_clean
WHERE status = 'delivered';

SELECT
    city,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) AS on_time_orders,
    SUM(CASE WHEN delivery_minutes > 10 THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) / COUNT(*), 2) AS compliance_pct,
    ROUND(AVG(delivery_minutes), 2) AS avg_delivery_minutes
FROM orders_clean
WHERE status = 'delivered'
GROUP BY city
ORDER BY compliance_pct ASC;

SELECT
    CAST(STRFTIME('%W', order_ts) AS INTEGER) AS iso_like_week,
    CAST(STRFTIME('%W', order_ts) AS INTEGER) - 43 AS week_num,
    'Week ' || (CAST(STRFTIME('%W', order_ts) AS INTEGER) - 43) AS week_label,
    MIN(DATE(order_ts)) AS week_start,
    MAX(DATE(order_ts)) AS week_end,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) AS on_time_orders,
    SUM(CASE WHEN delivery_minutes > 10 THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) / COUNT(*), 2) AS compliance_pct
FROM orders_clean
WHERE status = 'delivered'
GROUP BY CAST(STRFTIME('%W', order_ts) AS INTEGER)
ORDER BY week_num ASC;

SELECT
    city,
    CAST(STRFTIME('%W', order_ts) AS INTEGER) - 43 AS week_num,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivery_minutes > 10 THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) / COUNT(*), 2) AS compliance_pct
FROM orders_clean
WHERE status = 'delivered'
GROUP BY city, CAST(STRFTIME('%W', order_ts) AS INTEGER)
ORDER BY city ASC, week_num ASC;
