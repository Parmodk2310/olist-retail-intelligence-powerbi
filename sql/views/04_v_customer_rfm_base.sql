-- Purpose: Compute customer-level RFM metrics with rule-based frequency bands (KPI #21).
-- Grain: One row per unique customer (customer_key) with at least one valid order.
-- KPI ID: KPI-21.

CREATE OR REPLACE VIEW dwh.v_customer_rfm_base AS
WITH ref AS (
    SELECT (MAX(order_purchase_timestamp)::date + 1) AS reference_date
    FROM dwh.fact_orders
    WHERE is_revenue_order
),
cust_orders AS (
    SELECT
        fo.customer_key,
        dc.customer_unique_id,
        dc.customer_state,
        MAX(fo.order_purchase_timestamp)::date AS last_purchase_date,
        COUNT(DISTINCT fo.order_id) AS frequency_orders,
        SUM(fo.order_price_total)::NUMERIC(14, 2) AS monetary_revenue
    FROM dwh.fact_orders AS fo
    JOIN dwh.dim_customer AS dc
      ON dc.customer_key = fo.customer_key
    WHERE fo.is_revenue_order
    GROUP BY fo.customer_key, dc.customer_unique_id, dc.customer_state
),
scored AS (
    SELECT
        co.customer_key,
        co.customer_unique_id,
        co.customer_state,
        (ref.reference_date - co.last_purchase_date)::INTEGER AS recency_days,
        co.frequency_orders::INTEGER AS frequency_orders,
        co.monetary_revenue,
        -- Lower recency_days gets higher R score (5 = most recent)
        NTILE(5) OVER (ORDER BY (ref.reference_date - co.last_purchase_date) DESC, co.customer_key ASC)
            AS r_score,
        -- Frequency collapses under NTILE because ~97% of customers have 1 order (KPI #21 rule)
        CASE
            WHEN co.frequency_orders = 1 THEN 1
            WHEN co.frequency_orders = 2 THEN 3
            ELSE 5
        END AS f_score,
        CASE
            WHEN co.frequency_orders = 1 THEN '1_order'
            WHEN co.frequency_orders = 2 THEN '2_orders'
            ELSE '3plus_orders'
        END AS frequency_band,
        NTILE(5) OVER (ORDER BY co.monetary_revenue ASC, co.customer_key ASC) AS m_score
    FROM cust_orders AS co
    CROSS JOIN ref
)
SELECT
    customer_key,
    customer_unique_id,
    customer_state,
    recency_days,
    frequency_orders,
    frequency_band,
    monetary_revenue,
    r_score,
    f_score,
    m_score,
    CASE
        WHEN r_score >= 4 AND frequency_orders >= 2 AND m_score >= 4 THEN 'Champions / Loyal Repeaters'
        WHEN frequency_orders >= 2 THEN 'Repeat Customers'
        WHEN r_score >= 4 AND m_score >= 4 THEN 'Recent High-Spend One-Time'
        WHEN r_score >= 4 THEN 'Recent One-Time'
        WHEN r_score <= 2 AND m_score >= 4 THEN 'At-Risk High-Spend'
        WHEN r_score <= 2 THEN 'Dormant One-Time'
        ELSE 'Mid-Recency One-Time'
    END AS rfm_segment
FROM scored;
