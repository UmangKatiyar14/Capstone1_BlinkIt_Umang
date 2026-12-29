-- B2

WITH cluster_stats AS (
    SELECT
        city,
        cluster,
        COUNT(*) AS orders,
        SUM(CASE WHEN delivery_minutes > 10 THEN 1 ELSE 0 END) AS late_orders,
        1.0 * SUM(CASE WHEN delivery_minutes > 10 THEN 1 ELSE 0 END) / COUNT(*) AS late_rate,
        100.0 * SUM(CASE WHEN delivery_minutes <= 10 THEN 1 ELSE 0 END) / COUNT(*) AS compliance_pct,
        AVG(distance_km) AS avg_distance_km,
        AVG(delivery_minutes) AS avg_minutes
    FROM orders_clean
    WHERE status = 'delivered'
    GROUP BY city, cluster
)
SELECT
    city,
    cluster,
    orders,
    late_orders,
    ROUND(100.0 * late_rate, 2) AS late_rate_pct,
    ROUND(compliance_pct, 2) AS compliance_pct,
    ROUND(avg_distance_km, 2) AS avg_distance_km,
    ROUND(avg_minutes, 2) AS avg_minutes,
    DENSE_RANK() OVER (PARTITION BY city ORDER BY late_rate DESC) AS city_worst_rank
FROM cluster_stats
ORDER BY city ASC, city_worst_rank ASC;
