-- Purpose: Monthly first-purchase cohort retention matrix across valid orders (KPI #22).
-- Grain: One row per (cohort_month, month_offset).
-- KPI ID: KPI-22.

CREATE OR REPLACE VIEW dwh.v_cohort_retention AS
WITH customer_cohorts AS (
    SELECT
        customer_key,
        DATE_TRUNC('month', MIN(order_purchase_timestamp))::DATE AS cohort_month
    FROM dwh.fact_orders
    WHERE is_revenue_order
    GROUP BY customer_key
),
customer_activity AS (
    SELECT DISTINCT
        fo.customer_key,
        cc.cohort_month,
        DATE_TRUNC('month', fo.order_purchase_timestamp)::DATE AS activity_month
    FROM dwh.fact_orders AS fo
    JOIN customer_cohorts AS cc
      ON cc.customer_key = fo.customer_key
    WHERE fo.is_revenue_order
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*)::BIGINT AS cohort_size
    FROM customer_cohorts
    GROUP BY cohort_month
),
retention_counts AS (
    SELECT
        ca.cohort_month,
        (
            (EXTRACT(YEAR FROM ca.activity_month)::INTEGER - EXTRACT(YEAR FROM ca.cohort_month)::INTEGER) * 12
            + (EXTRACT(MONTH FROM ca.activity_month)::INTEGER - EXTRACT(MONTH FROM ca.cohort_month)::INTEGER)
        )::INTEGER AS month_offset,
        COUNT(DISTINCT ca.customer_key)::BIGINT AS active_customers
    FROM customer_activity AS ca
    GROUP BY ca.cohort_month, month_offset
)
SELECT
    TO_CHAR(rc.cohort_month, 'YYYY-MM') AS cohort_month,
    rc.month_offset,
    cs.cohort_size,
    rc.active_customers,
    ROUND(rc.active_customers::NUMERIC / cs.cohort_size, 6) AS retention_rate
FROM retention_counts AS rc
JOIN cohort_sizes AS cs
  ON cs.cohort_month = rc.cohort_month
ORDER BY rc.cohort_month, rc.month_offset;
