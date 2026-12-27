-- Purpose: Compute every KPI #1-#22 across all 4 filter contexts (all, month_2018_05, state_SP, category_health_beauty).
-- Grain: One row per (kpi_id, filter_context), 22 * 4 = 88 rows.
-- KPI ID: KPI-01..KPI-22.

WITH item_base AS (
    SELECT
        fi.order_id,
        fi.product_key,
        fi.customer_key,
        fi.price,
        fi.freight_value,
        fi.is_revenue_order,
        fo.is_delivered,
        dd.year_month,
        dd.year,
        dd.is_analysis_window,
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
hb_orders AS (
    SELECT DISTINCT order_id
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
        fo.order_price_total,
        fo.order_freight_total,
        fo.payment_total,
        dd.year_month,
        dc.customer_state,
        rv.review_score,
        (hb.order_id IS NOT NULL) AS has_hb_item
    FROM dwh.fact_orders AS fo
    JOIN dwh.dim_date AS dd
      ON dd.date_key = fo.purchase_date_key
    JOIN dwh.dim_customer AS dc
      ON dc.customer_key = fo.customer_key
    LEFT JOIN dwh.v_order_reviews_latest AS rv
      ON rv.order_id = fo.order_id
    LEFT JOIN hb_orders AS hb
      ON hb.order_id = fo.order_id
),
item_ctx AS (
    SELECT 'all' AS filter_context, * FROM item_base
    UNION ALL
    SELECT 'month_2018_05', * FROM item_base WHERE year_month = '2018-05'
    UNION ALL
    SELECT 'state_SP', * FROM item_base WHERE customer_state = 'SP'
    UNION ALL
    SELECT 'category_health_beauty', * FROM item_base WHERE category_english = 'health_beauty'
),
order_ctx AS (
    SELECT 'all' AS filter_context, * FROM order_base
    UNION ALL
    SELECT 'month_2018_05', * FROM order_base WHERE year_month = '2018-05'
    UNION ALL
    SELECT 'state_SP', * FROM order_base WHERE customer_state = 'SP'
    UNION ALL
    SELECT 'category_health_beauty', * FROM order_base WHERE has_hb_item
),
item_agg AS (
    SELECT
        filter_context,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2) AS total_revenue,
        COALESCE(SUM(price + freight_value) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2) AS gmv,
        COALESCE(SUM(price) FILTER (WHERE is_delivered), 0.00)::NUMERIC(14, 2) AS delivered_revenue,
        COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order)::BIGINT AS total_orders,
        COUNT(DISTINCT customer_key) FILTER (WHERE is_revenue_order)::BIGINT AS unique_customers,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order AND category_english = 'health_beauty'), 0.00)::NUMERIC(14, 2) AS hb_revenue
    FROM item_ctx
    GROUP BY filter_context
),
monthly_by_ctx AS (
    -- For month_2018_05 time-intelligence, compute over all months then select 2018-05 (matching DAX DATEADD/TOTALYTD)
    SELECT
        'all' AS filter_context,
        year_month,
        year,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2) AS rev
    FROM item_base
    WHERE is_analysis_window
    GROUP BY year_month, year
    UNION ALL
    SELECT
        'month_2018_05',
        year_month,
        year,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2)
    FROM item_base
    WHERE is_analysis_window
    GROUP BY year_month, year
    UNION ALL
    SELECT
        'state_SP',
        year_month,
        year,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2)
    FROM item_base
    WHERE is_analysis_window AND customer_state = 'SP'
    GROUP BY year_month, year
    UNION ALL
    SELECT
        'category_health_beauty',
        year_month,
        year,
        COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::NUMERIC(14, 2)
    FROM item_base
    WHERE is_analysis_window AND category_english = 'health_beauty'
    GROUP BY year_month, year
),
monthly_win AS (
    SELECT
        filter_context,
        year_month,
        rev,
        LAG(rev, 1) OVER (PARTITION BY filter_context ORDER BY year_month) AS rev_prev_month,
        LAG(rev, 12) OVER (PARTITION BY filter_context ORDER BY year_month) AS rev_prev_year,
        SUM(rev) OVER (
            PARTITION BY filter_context, year
            ORDER BY year_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        )::NUMERIC(14, 2) AS ytd_rev,
        SUM(rev) OVER (
            PARTITION BY filter_context
            ORDER BY year_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        )::NUMERIC(14, 2) AS rolling_3m_rev
    FROM monthly_by_ctx
),
time_intel AS (
    SELECT
        filter_context,
        rev_prev_month,
        CASE
            WHEN rev_prev_month > 0
            THEN ROUND((rev - rev_prev_month) / rev_prev_month, 6)
            ELSE NULL
        END AS mom_growth,
        rev_prev_year,
        CASE
            WHEN rev_prev_year > 0
            THEN ROUND((rev - rev_prev_year) / rev_prev_year, 6)
            ELSE NULL
        END AS yoy_growth,
        ytd_rev,
        rolling_3m_rev
    FROM monthly_win
    WHERE (filter_context = 'month_2018_05' AND year_month = '2018-05')
       OR (filter_context <> 'month_2018_05' AND year_month = '2018-08')
),
prod_ranked AS (
    SELECT
        filter_context,
        product_key,
        SUM(price) AS prod_rev,
        ROW_NUMBER() OVER (
            PARTITION BY filter_context
            ORDER BY SUM(price) DESC, product_key ASC
        ) AS rn
    FROM item_ctx
    WHERE is_revenue_order
    GROUP BY filter_context, product_key
),
top10_prod AS (
    SELECT
        pr.filter_context,
        ROUND(SUM(pr.prod_rev) FILTER (WHERE pr.rn <= 10) / NULLIF(ia.total_revenue, 0), 6) AS top10_share
    FROM prod_ranked AS pr
    JOIN item_agg AS ia
      ON ia.filter_context = pr.filter_context
    GROUP BY pr.filter_context, ia.total_revenue
),
cust_counts AS (
    SELECT
        filter_context,
        customer_key,
        COUNT(*) AS order_cnt
    FROM order_ctx
    WHERE is_revenue_order
    GROUP BY filter_context, customer_key
),
repeat_and_rfm AS (
    SELECT
        filter_context,
        COUNT(*)::BIGINT AS rfm_customers,
        ROUND(COUNT(*) FILTER (WHERE order_cnt >= 2)::NUMERIC / NULLIF(COUNT(*), 0), 6) AS repeat_rate
    FROM cust_counts
    GROUP BY filter_context
),
review_base AS (
    -- Review KPIs use Dim Date on purchase_date_key (D-04, active Power BI relationship)
    -- and filter is_latest_order_review = TRUE (D-06).
    SELECT
        fr.order_id,
        fr.review_score,
        fr.is_delivered,
        fr.is_late_known,
        fr.is_late,
        dd.year_month,
        dc.customer_state,
        (hb.order_id IS NOT NULL) AS has_hb_item
    FROM dwh.fact_reviews AS fr
    JOIN dwh.dim_date AS dd
      ON dd.date_key = fr.purchase_date_key
    JOIN dwh.dim_customer AS dc
      ON dc.customer_key = fr.customer_key
    LEFT JOIN hb_orders AS hb
      ON hb.order_id = fr.order_id
    WHERE fr.is_latest_order_review = TRUE
),
review_ctx AS (
    SELECT 'all' AS filter_context, * FROM review_base
    UNION ALL
    SELECT 'month_2018_05', * FROM review_base WHERE year_month = '2018-05'
    UNION ALL
    SELECT 'state_SP', * FROM review_base WHERE customer_state = 'SP'
    UNION ALL
    SELECT 'category_health_beauty', * FROM review_base WHERE has_hb_item
),
review_metrics AS (
    SELECT
        filter_context,
        ROUND(AVG(review_score)::NUMERIC, 6) AS avg_review_score,
        ROUND(AVG(review_score) FILTER (WHERE is_late_known AND is_late IS FALSE)::NUMERIC, 6)
            AS ontime_review_score,
        ROUND(AVG(review_score) FILTER (WHERE is_late_known AND is_late IS TRUE)::NUMERIC, 6)
            AS late_review_score
    FROM review_ctx
    GROUP BY filter_context
),
order_metrics AS (
    SELECT
        filter_context,
        ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 6) AS avg_delivery_days,
        ROUND(
            COUNT(*) FILTER (WHERE is_late_known AND is_late IS TRUE)::NUMERIC
            / NULLIF(COUNT(*) FILTER (WHERE is_late_known), 0),
            6
        ) AS late_delivery_rate,
        ROUND(AVG(delay_days) FILTER (WHERE is_delivered)::NUMERIC, 6) AS avg_delay_days,
        SUM(payment_total - (order_price_total + order_freight_total))::NUMERIC(14, 2) AS payment_gap_brl
    FROM order_ctx
    GROUP BY filter_context
),
cohort_first AS (
    SELECT
        filter_context,
        customer_key,
        DATE_TRUNC('month', MIN(fo_ts))::DATE AS cohort_month
    FROM (
        SELECT
            oc.filter_context,
            oc.customer_key,
            fo.order_purchase_timestamp AS fo_ts
        FROM order_ctx AS oc
        JOIN dwh.fact_orders AS fo
          ON fo.order_id = oc.order_id
        WHERE oc.is_revenue_order
    ) AS x
    GROUP BY filter_context, customer_key
),
cohort_act AS (
    SELECT DISTINCT
        cf.filter_context,
        cf.customer_key,
        cf.cohort_month,
        DATE_TRUNC('month', fo.order_purchase_timestamp)::DATE AS activity_month
    FROM cohort_first AS cf
    JOIN order_ctx AS oc
      ON oc.filter_context = cf.filter_context
     AND oc.customer_key = cf.customer_key
    JOIN dwh.fact_orders AS fo
      ON fo.order_id = oc.order_id
    WHERE oc.is_revenue_order
),
cohort_m1 AS (
    SELECT
        ca.filter_context,
        COUNT(DISTINCT ca.customer_key) FILTER (
            WHERE (
                (EXTRACT(YEAR FROM ca.activity_month)::INT - EXTRACT(YEAR FROM ca.cohort_month)::INT) * 12
                + (EXTRACT(MONTH FROM ca.activity_month)::INT - EXTRACT(MONTH FROM ca.cohort_month)::INT)
            ) = 1
        )::NUMERIC AS m1_retained,
        COUNT(DISTINCT cf.customer_key)::NUMERIC AS cohort_total
    FROM cohort_first AS cf
    LEFT JOIN cohort_act AS ca
      ON ca.filter_context = cf.filter_context
     AND ca.customer_key = cf.customer_key
    GROUP BY ca.filter_context, cf.filter_context
),
cohort_fixed AS (
    SELECT
        cf.filter_context,
        ROUND(
            COUNT(DISTINCT ca.customer_key) FILTER (
                WHERE (
                    (EXTRACT(YEAR FROM ca.activity_month)::INT - EXTRACT(YEAR FROM ca.cohort_month)::INT) * 12
                    + (EXTRACT(MONTH FROM ca.activity_month)::INT - EXTRACT(MONTH FROM ca.cohort_month)::INT)
                ) = 1
            )::NUMERIC / NULLIF(COUNT(DISTINCT cf.customer_key), 0),
            6
        ) AS m1_retention_rate
    FROM cohort_first AS cf
    LEFT JOIN cohort_act AS ca
      ON ca.filter_context = cf.filter_context
     AND ca.customer_key = cf.customer_key
    GROUP BY cf.filter_context
),
may_cohort_m1 AS (
    -- For month_2018_05, measure M1 retention of customers whose first global purchase was 2018-05
    SELECT
        'month_2018_05' AS filter_context,
        ROUND(active_customers::NUMERIC / NULLIF(cohort_size, 0), 6) AS m1_retention_rate
    FROM dwh.v_cohort_retention
    WHERE cohort_month = '2018-05' AND month_offset = 1
),
cohort_final AS (
    SELECT filter_context, m1_retention_rate
    FROM cohort_fixed
    WHERE filter_context <> 'month_2018_05'
    UNION ALL
    SELECT filter_context, m1_retention_rate FROM may_cohort_m1
)
SELECT kpi_id, kpi_name, filter_context, sql_value, unit, notes
FROM (
    SELECT 'KPI-01' AS kpi_id, 'Total Revenue' AS kpi_name, filter_context, total_revenue::TEXT AS sql_value, 'BRL' AS unit, 'Sum of item price for valid orders' AS notes FROM item_agg
    UNION ALL
    SELECT 'KPI-02', 'GMV', filter_context, gmv::TEXT, 'BRL', 'Sum of price + freight for valid orders' FROM item_agg
    UNION ALL
    SELECT 'KPI-03', 'Delivered Revenue', filter_context, delivered_revenue::TEXT, 'BRL', 'Sum of item price where status=delivered' FROM item_agg
    UNION ALL
    SELECT 'KPI-04', 'Total Orders', filter_context, total_orders::TEXT, 'orders', 'Distinct valid order_id in fact_order_items (D-14)' FROM item_agg
    UNION ALL
    SELECT 'KPI-05', 'Average Order Value', filter_context, ROUND(total_revenue / NULLIF(total_orders, 0), 2)::TEXT, 'BRL', 'Total Revenue / Total Orders' FROM item_agg
    UNION ALL
    SELECT 'KPI-06', 'Unique Customers', filter_context, unique_customers::TEXT, 'customers', 'Distinct customer_unique_id in fact_order_items' FROM item_agg
    UNION ALL
    SELECT 'KPI-07', 'Revenue Previous Month', filter_context, rev_prev_month::TEXT, 'BRL', 'Prior month within context (ref 2018-08 except month_2018_05)' FROM time_intel
    UNION ALL
    SELECT 'KPI-08', 'Revenue MoM Growth', filter_context, mom_growth::TEXT, 'ratio', '(Rev - PrevMonth) / PrevMonth' FROM time_intel
    UNION ALL
    SELECT 'KPI-09', 'Revenue Previous Year', filter_context, rev_prev_year::TEXT, 'BRL', 'Same month prior year within context' FROM time_intel
    UNION ALL
    SELECT 'KPI-10', 'Revenue YoY Growth', filter_context, yoy_growth::TEXT, 'ratio', '(Rev - PrevYear) / PrevYear' FROM time_intel
    UNION ALL
    SELECT 'KPI-11', 'YTD Revenue', filter_context, ytd_rev::TEXT, 'BRL', 'Cumulative Jan-ref_month revenue within context' FROM time_intel
    UNION ALL
    SELECT 'KPI-12', 'Rolling 3-Month Revenue', filter_context, rolling_3m_rev::TEXT, 'BRL', 'Trailing 3-month revenue ending at ref_month' FROM time_intel
    UNION ALL
    SELECT 'KPI-13', 'Repeat Customer Rate', filter_context, repeat_rate::TEXT, 'ratio', 'Customers >=2 valid orders / >=1 valid order (orders in context)' FROM repeat_and_rfm
    UNION ALL
    SELECT 'KPI-14', 'Average Delivery Days', filter_context, avg_delivery_days::TEXT, 'days', 'Mean delivered-purchase days (excludes null/negative)' FROM order_metrics
    UNION ALL
    SELECT 'KPI-15', 'Late Delivery Rate', filter_context, late_delivery_rate::TEXT, 'ratio', 'delivered::date > estimated::date among known delivery dates (D-13, D-16)' FROM order_metrics
    UNION ALL
    SELECT 'KPI-16', 'Delivery Delay Days', filter_context, avg_delay_days::TEXT, 'days', 'Mean delivered::date - estimated::date (D-13)' FROM order_metrics
    UNION ALL
    SELECT 'KPI-17', 'Average Review Score', filter_context, avg_review_score::TEXT, 'score_1_to_5', 'Mean latest review score per order (D-06; purchase date basis)' FROM review_metrics
    UNION ALL
    SELECT 'KPI-17b', 'On-Time Review Score', filter_context, ontime_review_score::TEXT, 'score_1_to_5', 'Mean latest review score where is_delivered and is_late=FALSE (purchase date basis)' FROM review_metrics
    UNION ALL
    SELECT 'KPI-17c', 'Late Delivery Review Score', filter_context, late_review_score::TEXT, 'score_1_to_5', 'Mean latest review score where is_delivered and is_late=TRUE (purchase date basis)' FROM review_metrics
    UNION ALL
    SELECT 'KPI-18', 'Category Revenue Contribution', filter_context, ROUND(hb_revenue / NULLIF(total_revenue, 0), 6)::TEXT, 'ratio', 'health_beauty share of context revenue (1.0 when sliced to category)' FROM item_agg
    UNION ALL
    SELECT 'KPI-19', 'Top-10 Products Revenue Share', filter_context, top10_share::TEXT, 'ratio', 'Top-10 products share within filter context' FROM top10_prod
    UNION ALL
    SELECT 'KPI-20', 'Payment Reconciliation Net Gap', filter_context, payment_gap_brl::TEXT, 'BRL', 'Sum(payment_total - (price+freight)) over orders in context' FROM order_metrics
    UNION ALL
    SELECT 'KPI-21', 'RFM Scored Valid Customers', filter_context, rfm_customers::TEXT, 'customers', 'Unique valid customers in context (fact_orders)' FROM repeat_and_rfm
    UNION ALL
    SELECT 'KPI-22', 'Cohort Month-1 Retention', filter_context, m1_retention_rate::TEXT, 'ratio', 'Weighted M1 retention in context (2018-05 cohort for month_2018_05)' FROM cohort_final
) AS all_kpis
ORDER BY kpi_id, filter_context;
