-- Purpose: Export monthly revenue, MoM, YoY, YTD, and rolling 3-month series (KPI #7-#12).
-- Grain: One row per active calendar month in dwh.v_monthly_revenue.
-- KPI ID: KPI-07, KPI-08, KPI-09, KPI-10, KPI-11, KPI-12.

SELECT
    year_month,
    is_analysis_window,
    is_dense_month,
    total_revenue,
    gmv,
    delivered_revenue,
    total_orders,
    unique_customers,
    average_order_value,
    revenue_prev_month,
    revenue_next_month,
    revenue_mom_growth,
    revenue_prev_year,
    revenue_yoy_growth,
    ytd_revenue,
    rolling_3m_revenue,
    is_rolling_3m_complete
FROM dwh.v_monthly_revenue
WHERE total_orders > 0 OR is_analysis_window
ORDER BY year_month;
