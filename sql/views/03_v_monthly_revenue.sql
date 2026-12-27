-- Purpose: Monthly revenue, orders, AOV, MoM/YoY/YTD, and rolling 3-month metrics (KPI #1-#12).
-- Grain: One row per calendar purchase month present in fact_order_items (D-04, D-08).
-- KPI ID: KPI-01, KPI-02, KPI-03, KPI-04, KPI-05, KPI-06, KPI-07, KPI-08, KPI-09, KPI-10, KPI-11, KPI-12.

CREATE OR REPLACE VIEW dwh.v_monthly_revenue AS
WITH calendar_months AS (
    SELECT DISTINCT
        DATE_TRUNC('month', date)::DATE AS month_start,
        year_month,
        year,
        month,
        is_analysis_window,
        is_dense_month
    FROM dwh.dim_date
),
monthly_agg AS (
    SELECT
        DATE_TRUNC('month', dd.date)::DATE AS month_start,
        COALESCE(SUM(fi.price) FILTER (WHERE fi.is_revenue_order), 0.00)::NUMERIC(14, 2)
            AS total_revenue,
        COALESCE(SUM(fi.price + fi.freight_value) FILTER (WHERE fi.is_revenue_order), 0.00)::NUMERIC(14, 2)
            AS gmv,
        COALESCE(SUM(fi.price) FILTER (WHERE fo.is_delivered), 0.00)::NUMERIC(14, 2)
            AS delivered_revenue,
        COUNT(DISTINCT fi.order_id) FILTER (WHERE fi.is_revenue_order)::BIGINT AS total_orders,
        COUNT(DISTINCT fi.customer_key) FILTER (WHERE fi.is_revenue_order)::BIGINT
            AS unique_customers
    FROM dwh.fact_order_items AS fi
    JOIN dwh.dim_date AS dd
      ON dd.date_key = fi.purchase_date_key
    JOIN dwh.fact_orders AS fo
      ON fo.order_id = fi.order_id
    GROUP BY DATE_TRUNC('month', dd.date)::DATE
),
full_series AS (
    SELECT
        cm.month_start,
        cm.year_month,
        cm.year,
        cm.month,
        cm.is_analysis_window,
        cm.is_dense_month,
        COALESCE(ma.total_revenue, 0.00)::NUMERIC(14, 2) AS total_revenue,
        COALESCE(ma.gmv, 0.00)::NUMERIC(14, 2) AS gmv,
        COALESCE(ma.delivered_revenue, 0.00)::NUMERIC(14, 2) AS delivered_revenue,
        COALESCE(ma.total_orders, 0)::BIGINT AS total_orders,
        COALESCE(ma.unique_customers, 0)::BIGINT AS unique_customers,
        CASE
            WHEN COALESCE(ma.total_orders, 0) > 0
            THEN ROUND(ma.total_revenue / ma.total_orders, 2)
            ELSE NULL
        END AS average_order_value
    FROM calendar_months AS cm
    LEFT JOIN monthly_agg AS ma
      ON ma.month_start = cm.month_start
)
SELECT
    month_start,
    year_month,
    year,
    month,
    is_analysis_window,
    is_dense_month,
    total_revenue,
    gmv,
    delivered_revenue,
    total_orders,
    unique_customers,
    average_order_value,
    LAG(total_revenue, 1) OVER (ORDER BY month_start) AS revenue_prev_month,
    LEAD(total_revenue, 1) OVER (ORDER BY month_start) AS revenue_next_month,
    CASE
        WHEN LAG(total_revenue, 1) OVER (ORDER BY month_start) > 0
        THEN ROUND(
            (total_revenue - LAG(total_revenue, 1) OVER (ORDER BY month_start))
            / LAG(total_revenue, 1) OVER (ORDER BY month_start),
            6
        )
        ELSE NULL
    END AS revenue_mom_growth,
    LAG(total_revenue, 12) OVER (ORDER BY month_start) AS revenue_prev_year,
    CASE
        WHEN LAG(total_revenue, 12) OVER (ORDER BY month_start) > 0
             AND LAG(is_analysis_window, 12) OVER (ORDER BY month_start) IS TRUE
        THEN ROUND(
            (total_revenue - LAG(total_revenue, 12) OVER (ORDER BY month_start))
            / LAG(total_revenue, 12) OVER (ORDER BY month_start),
            6
        )
        ELSE NULL
    END AS revenue_yoy_growth,
    SUM(total_revenue) OVER (
        PARTITION BY year
        ORDER BY month_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )::NUMERIC(14, 2) AS ytd_revenue,
    SUM(total_revenue) OVER (
        ORDER BY month_start
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    )::NUMERIC(14, 2) AS rolling_3m_revenue,
    (ROW_NUMBER() OVER (ORDER BY month_start) >= 3) AS is_rolling_3m_complete
FROM full_series
ORDER BY month_start;
