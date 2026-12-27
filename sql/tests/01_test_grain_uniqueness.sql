-- Purpose: Assert PK/grain uniqueness across all dwh tables and 1-per-order views (returns 0 rows on PASS).
-- Grain: One row per failing table/view.

SELECT table_name, total_rows, distinct_grain_rows
FROM (
    SELECT 'dwh.dim_date' AS table_name, COUNT(*) AS total_rows, COUNT(DISTINCT date_key) AS distinct_grain_rows FROM dwh.dim_date
    UNION ALL
    SELECT 'dwh.dim_geography', COUNT(*), COUNT(DISTINCT zip_code_prefix) FROM dwh.dim_geography
    UNION ALL
    SELECT 'dwh.dim_customer', COUNT(*), COUNT(DISTINCT customer_unique_id) FROM dwh.dim_customer
    UNION ALL
    SELECT 'dwh.dim_product', COUNT(*), COUNT(DISTINCT product_id) FROM dwh.dim_product
    UNION ALL
    SELECT 'dwh.dim_seller', COUNT(*), COUNT(DISTINCT seller_id) FROM dwh.dim_seller
    UNION ALL
    SELECT 'dwh.fact_orders', COUNT(*), COUNT(DISTINCT order_id) FROM dwh.fact_orders
    UNION ALL
    SELECT 'dwh.fact_order_items', COUNT(*), COUNT(DISTINCT (order_id, order_item_id)) FROM dwh.fact_order_items
    UNION ALL
    SELECT 'dwh.fact_payments', COUNT(*), COUNT(DISTINCT (order_id, payment_sequential)) FROM dwh.fact_payments
    UNION ALL
    SELECT 'dwh.fact_reviews', COUNT(*), COUNT(DISTINCT (review_id, order_id)) FROM dwh.fact_reviews
    UNION ALL
    SELECT 'dwh.fact_reviews(latest_flag)', COUNT(*) FILTER (WHERE is_latest_order_review), COUNT(DISTINCT order_id) FROM dwh.fact_reviews
    UNION ALL
    SELECT 'dwh.v_order_payments_agg', COUNT(*), COUNT(DISTINCT order_id) FROM dwh.v_order_payments_agg
    UNION ALL
    SELECT 'dwh.v_order_reviews_latest', COUNT(*), COUNT(DISTINCT order_id) FROM dwh.v_order_reviews_latest
) AS checks
WHERE total_rows <> distinct_grain_rows OR total_rows = 0;
