-- Purpose: Delivery performance by state and review score comparison by lateness (KPI #14-#17).
-- Grain: One row per customer state (plus national benchmark columns).
-- KPI ID: KPI-14, KPI-15, KPI-16, KPI-17.

WITH delivered_orders AS (
    SELECT
        fo.order_id,
        dc.customer_state,
        fo.delivery_days,
        fo.delay_days,
        fo.is_late_known,
        fo.is_late,
        rv.review_score
    FROM dwh.fact_orders AS fo
    JOIN dwh.dim_customer AS dc
      ON dc.customer_key = fo.customer_key
    LEFT JOIN dwh.fact_reviews AS rv
      ON rv.order_id = fo.order_id
     AND rv.is_latest_order_review = TRUE
    WHERE fo.is_delivered
),
overall AS (
    SELECT
        ROUND(AVG(review_score) FILTER (WHERE is_late_known AND is_late IS FALSE)::NUMERIC, 6) AS overall_ontime_review,
        ROUND(AVG(review_score) FILTER (WHERE is_late_known AND is_late IS TRUE)::NUMERIC, 6) AS overall_late_review
    FROM delivered_orders
)
SELECT
    d.customer_state,
    COUNT(*) FILTER (WHERE d.is_late_known)::BIGINT AS delivered_orders,
    COUNT(*) FILTER (WHERE d.is_late_known AND d.is_late IS TRUE)::BIGINT AS late_orders,
    ROUND(
        COUNT(*) FILTER (WHERE d.is_late_known AND d.is_late IS TRUE)::NUMERIC
        / NULLIF(COUNT(*) FILTER (WHERE d.is_late_known), 0),
        6
    ) AS late_delivery_rate,
    ROUND(AVG(d.delivery_days)::NUMERIC, 4) AS avg_delivery_days,
    ROUND(AVG(d.delay_days)::NUMERIC, 4) AS avg_delay_days,
    ROUND(AVG(d.review_score)::NUMERIC, 4) AS avg_review_score,
    ROUND(AVG(d.review_score) FILTER (WHERE d.is_late_known AND d.is_late IS FALSE)::NUMERIC, 4) AS ontime_avg_review,
    ROUND(AVG(d.review_score) FILTER (WHERE d.is_late_known AND d.is_late IS TRUE)::NUMERIC, 4) AS late_avg_review,
    o.overall_ontime_review,
    o.overall_late_review
FROM delivered_orders AS d
CROSS JOIN overall AS o
GROUP BY d.customer_state, o.overall_ontime_review, o.overall_late_review
ORDER BY delivered_orders DESC;
