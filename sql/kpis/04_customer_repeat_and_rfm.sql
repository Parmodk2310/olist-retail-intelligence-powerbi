-- Purpose: Summarize RFM segments and rule-based frequency bands (KPI #13, #21).
-- Grain: One row per RFM segment.
-- KPI ID: KPI-13, KPI-21.

WITH overall AS (
    SELECT
        COUNT(*)::BIGINT AS total_customers,
        SUM(monetary_revenue)::NUMERIC(14, 2) AS total_revenue,
        COUNT(*) FILTER (WHERE frequency_orders >= 2)::BIGINT AS repeat_customers
    FROM dwh.v_customer_rfm_base
)
SELECT
    r.rfm_segment,
    COUNT(*)::BIGINT AS customers,
    ROUND(COUNT(*)::NUMERIC / o.total_customers, 6) AS customer_share,
    SUM(r.frequency_orders)::BIGINT AS orders,
    SUM(r.monetary_revenue)::NUMERIC(14, 2) AS revenue,
    ROUND(SUM(r.monetary_revenue) / o.total_revenue, 6) AS revenue_share,
    ROUND(AVG(r.recency_days)::NUMERIC, 2) AS avg_recency_days,
    ROUND(AVG(r.frequency_orders)::NUMERIC, 4) AS avg_frequency_orders,
    ROUND(AVG(r.monetary_revenue)::NUMERIC, 2) AS avg_monetary_brl,
    ROUND(o.repeat_customers::NUMERIC / o.total_customers, 6) AS overall_repeat_rate
FROM dwh.v_customer_rfm_base AS r
CROSS JOIN overall AS o
GROUP BY r.rfm_segment, o.total_customers, o.total_revenue, o.repeat_customers
ORDER BY revenue DESC;
