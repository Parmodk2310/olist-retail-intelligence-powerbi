-- Purpose: Compute headline KPIs (#1-#6, #13-#17) across 4 filter contexts for Power BI reconciliation.
-- Grain: One row per (kpi_id, filter_context).
-- KPI ID: KPI-01, KPI-02, KPI-03, KPI-04, KPI-05, KPI-06, KPI-13, KPI-14, KPI-15, KPI-16, KPI-17.

WITH item_base AS (
    SELECT
        fi.order_id,
        fi.customer_key,
        fi.price,
        fi.freight_value,
        fi.is_revenue_order,
        fo.is_delivered,
        dd.year_month,
        dc.customer_state,
        dp.category_english
    FROM dwh.fact_order_items AS fi
    JOIN dwh.fact_orders AS fo
      ON fo.order_id = fi.order_id
    JOIN dwh.dim_date AS dd
      ON dd.date_key = fi.purchase_date_key
    JOIN dwh.dim_customer AS dc
      ON dc.customer_key = fi.customer_key
    JOIN dwh.dim_product AS dp
      ON dp.product_key = fi.product_key
),
item_kpis AS (
    SELECT
        'all' AS filter_context,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2) AS total_revenue,
        COALESCE(SUM(price + freight_value) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2) AS gmv,
        COALESCE(SUM(price) FILTER (WHERE is_delivered), 0.00)::NUMERIC(14, 2) AS delivered_revenue,
        COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order)::BIGINT AS total_orders,
        COUNT(DISTINCT customer_key) FILTER (WHERE is_revenue_order)::BIGINT AS unique_customers
    FROM item_base
    UNION ALL
    SELECT
        'month_2018_05',
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2),
        COALESCE(SUM(price + freight_value) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2),
        COALESCE(SUM(price) FILTER (WHERE is_delivered), 0.00)::NUMERIC(14, 2),
        COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order)::BIGINT,
        COUNT(DISTINCT customer_key) FILTER (WHERE is_revenue_order)::BIGINT
    FROM item_base
    WHERE year_month = '2018-05'
    UNION ALL
    SELECT
        'state_SP',
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2),
        COALESCE(SUM(price + freight_value) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2),
        COALESCE(SUM(price) FILTER (WHERE is_delivered), 0.00)::NUMERIC(14, 2),
        COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order)::BIGINT,
        COUNT(DISTINCT customer_key) FILTER (WHERE is_revenue_order)::BIGINT
    FROM item_base
    WHERE customer_state = 'SP'
    UNION ALL
    SELECT
        'category_health_beauty',
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2),
        COALESCE(SUM(price + freight_value) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2),
        COALESCE(SUM(price) FILTER (WHERE is_delivered), 0.00)::NUMERIC(14, 2),
        COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order)::BIGINT,
        COUNT(DISTINCT customer_key) FILTER (WHERE is_revenue_order)::BIGINT
    FROM item_base
    WHERE category_english = 'health_beauty'
),
order_base AS (
    SELECT
        fo.order_id,
        fo.customer_key,
        fo.is_revenue_order,
        fo.is_delivered,
        fo.is_late_known,
        fo.is_late,
        fo.delivery_days,
        fo.delay_days,
        dd.year_month,
        dc.customer_state,
        rv.review_score
    FROM dwh.fact_orders AS fo
    JOIN dwh.dim_date AS dd
      ON dd.date_key = fo.purchase_date_key
    JOIN dwh.dim_customer AS dc
      ON dc.customer_key = fo.customer_key
    LEFT JOIN dwh.fact_reviews AS rv
      ON rv.order_id = fo.order_id
     AND rv.is_latest_order_review
),
repeat_all AS (
    SELECT customer_key, COUNT(*) AS order_cnt
    FROM order_base
    WHERE is_revenue_order
    GROUP BY customer_key
),
repeat_may AS (
    SELECT customer_key, COUNT(*) AS order_cnt
    FROM order_base
    WHERE is_revenue_order AND year_month = '2018-05'
    GROUP BY customer_key
),
repeat_sp AS (
    SELECT customer_key, COUNT(*) AS order_cnt
    FROM order_base
    WHERE is_revenue_order AND customer_state = 'SP'
    GROUP BY customer_key
),
order_kpis AS (
    SELECT
        'all' AS filter_context,
        ROUND(COUNT(*) FILTER (WHERE order_cnt >= 2)::NUMERIC / NULLIF(COUNT(*), 0), 6) AS repeat_customer_rate
    FROM repeat_all
    UNION ALL
    SELECT
        'month_2018_05',
        ROUND(COUNT(*) FILTER (WHERE order_cnt >= 2)::NUMERIC / NULLIF(COUNT(*), 0), 6)
    FROM repeat_may
    UNION ALL
    SELECT
        'state_SP',
        ROUND(COUNT(*) FILTER (WHERE order_cnt >= 2)::NUMERIC / NULLIF(COUNT(*), 0), 6)
    FROM repeat_sp
),
delivery_review_kpis AS (
    SELECT
        'all' AS filter_context,
        ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 6) AS avg_delivery_days,
        ROUND(
            COUNT(*) FILTER (WHERE is_late_known AND is_late IS TRUE)::NUMERIC
            / NULLIF(COUNT(*) FILTER (WHERE is_late_known), 0),
            6
        ) AS late_delivery_rate,
        ROUND(AVG(delay_days) FILTER (WHERE is_delivered)::NUMERIC, 6) AS avg_delay_days,
        ROUND(AVG(review_score)::NUMERIC, 6) AS avg_review_score
    FROM order_base
    UNION ALL
    SELECT
        'month_2018_05',
        ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 6),
        ROUND(
            COUNT(*) FILTER (WHERE is_late_known AND is_late IS TRUE)::NUMERIC
            / NULLIF(COUNT(*) FILTER (WHERE is_late_known), 0),
            6
        ),
        ROUND(AVG(delay_days) FILTER (WHERE is_delivered)::NUMERIC, 6),
        ROUND(AVG(review_score)::NUMERIC, 6)
    FROM order_base
    WHERE year_month = '2018-05'
    UNION ALL
    SELECT
        'state_SP',
        ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 6),
        ROUND(
            COUNT(*) FILTER (WHERE is_late_known AND is_late IS TRUE)::NUMERIC
            / NULLIF(COUNT(*) FILTER (WHERE is_late_known), 0),
            6
        ),
        ROUND(AVG(delay_days) FILTER (WHERE is_delivered)::NUMERIC, 6),
        ROUND(AVG(review_score)::NUMERIC, 6)
    FROM order_base
    WHERE customer_state = 'SP'
)
SELECT kpi_id, kpi_name, filter_context, sql_value, unit
FROM (
    SELECT 'KPI-01' AS kpi_id, 'Total Revenue' AS kpi_name, filter_context, total_revenue::TEXT AS sql_value, 'BRL' AS unit FROM item_kpis
    UNION ALL
    SELECT 'KPI-02', 'GMV', filter_context, gmv::TEXT, 'BRL' FROM item_kpis
    UNION ALL
    SELECT 'KPI-03', 'Delivered Revenue', filter_context, delivered_revenue::TEXT, 'BRL' FROM item_kpis
    UNION ALL
    SELECT 'KPI-04', 'Total Orders', filter_context, total_orders::TEXT, 'orders' FROM item_kpis
    UNION ALL
    SELECT 'KPI-05', 'Average Order Value', filter_context, ROUND(total_revenue / NULLIF(total_orders, 0), 2)::TEXT, 'BRL' FROM item_kpis
    UNION ALL
    SELECT 'KPI-06', 'Unique Customers', filter_context, unique_customers::TEXT, 'customers' FROM item_kpis
    UNION ALL
    SELECT 'KPI-13', 'Repeat Customer Rate', filter_context, repeat_customer_rate::TEXT, 'ratio' FROM order_kpis
    UNION ALL
    SELECT 'KPI-14', 'Average Delivery Days', filter_context, avg_delivery_days::TEXT, 'days' FROM delivery_review_kpis
    UNION ALL
    SELECT 'KPI-15', 'Late Delivery Rate', filter_context, late_delivery_rate::TEXT, 'ratio' FROM delivery_review_kpis
    UNION ALL
    SELECT 'KPI-16', 'Delivery Delay Days', filter_context, avg_delay_days::TEXT, 'days' FROM delivery_review_kpis
    UNION ALL
    -- KPI-17 uses purchase date basis (fact_reviews.purchase_date_key -> dim_date.date_key)
    SELECT 'KPI-17', 'Average Review Score', filter_context, avg_review_score::TEXT, 'score_1_to_5' FROM delivery_review_kpis
) AS all_rows
ORDER BY kpi_id, filter_context;
