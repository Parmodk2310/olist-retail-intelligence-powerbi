-- Purpose: Reconcile revenue, delivered revenue, and order counts between fact_order_items and fact_orders (returns 0 rows on PASS).
-- Grain: One row per failing reconciliation assertion.

WITH item_totals AS (
    SELECT
        ROUND(SUM(price) FILTER (WHERE is_revenue_order), 2) AS items_valid_revenue,
        ROUND(SUM(price) FILTER (WHERE is_delivered), 2) AS items_delivered_revenue,
        ROUND(SUM(price + freight_value) FILTER (WHERE is_revenue_order), 2) AS items_valid_gmv,
        COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order) AS items_valid_orders
    FROM dwh.fact_order_items
),
order_totals AS (
    SELECT
        ROUND(SUM(order_price_total) FILTER (WHERE is_revenue_order), 2) AS orders_valid_revenue,
        ROUND(SUM(order_price_total) FILTER (WHERE is_delivered), 2) AS orders_delivered_revenue,
        ROUND(SUM(order_price_total + order_freight_total) FILTER (WHERE is_revenue_order), 2) AS orders_valid_gmv,
        COUNT(*) FILTER (WHERE is_revenue_order AND item_count > 0) AS orders_valid_with_items
    FROM dwh.fact_orders
)
SELECT check_name, expected_val, actual_val
FROM (
    SELECT
        'valid_revenue_items_vs_orders' AS check_name,
        it.items_valid_revenue::TEXT AS expected_val,
        ot.orders_valid_revenue::TEXT AS actual_val
    FROM item_totals AS it, order_totals AS ot
    WHERE ABS(it.items_valid_revenue - ot.orders_valid_revenue) > 0.01
    UNION ALL
    SELECT
        'delivered_revenue_items_vs_orders',
        it.items_delivered_revenue::TEXT,
        ot.orders_delivered_revenue::TEXT
    FROM item_totals AS it, order_totals AS ot
    WHERE ABS(it.items_delivered_revenue - ot.orders_delivered_revenue) > 0.01
    UNION ALL
    SELECT
        'valid_gmv_items_vs_orders',
        it.items_valid_gmv::TEXT,
        ot.orders_valid_gmv::TEXT
    FROM item_totals AS it, order_totals AS ot
    WHERE ABS(it.items_valid_gmv - ot.orders_valid_gmv) > 0.01
    UNION ALL
    SELECT
        'valid_orders_with_items_count',
        it.items_valid_orders::TEXT,
        ot.orders_valid_with_items::TEXT
    FROM item_totals AS it, order_totals AS ot
    WHERE it.items_valid_orders <> ot.orders_valid_with_items
) AS failures;
