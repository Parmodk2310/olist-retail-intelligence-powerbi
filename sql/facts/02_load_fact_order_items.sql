-- Purpose: Load dwh.fact_order_items (with is_delivered from dwh.fact_orders) and assert zero fan-out.
-- GRAIN: One row per order item (order_id, order_item_id).

INSERT INTO dwh.fact_order_items (
    order_id,
    order_item_id,
    customer_key,
    product_key,
    seller_key,
    purchase_date_key,
    customer_geography_key,
    seller_geography_key,
    shipping_limit_date,
    price,
    freight_value,
    is_revenue_order,
    is_delivered
)
SELECT
    oi.order_id,
    oi.order_item_id,
    fo.customer_key,
    dp.product_key,
    ds.seller_key,
    fo.purchase_date_key,
    fo.customer_geography_key,
    ds.seller_geography_key,
    oi.shipping_limit_date,
    oi.price,
    oi.freight_value,
    fo.is_revenue_order,
    fo.is_delivered
FROM stg.order_items AS oi
JOIN dwh.fact_orders AS fo
  ON fo.order_id = oi.order_id
JOIN dwh.dim_product AS dp
  ON dp.product_id = oi.product_id
JOIN dwh.dim_seller AS ds
  ON ds.seller_id = oi.seller_id;

DO $$
DECLARE
    stg_cnt BIGINT;
    dwh_cnt BIGINT;
    stg_rev NUMERIC(14, 2);
    dwh_rev NUMERIC(14, 2);
BEGIN
    SELECT COUNT(*) INTO stg_cnt FROM stg.order_items;
    SELECT COUNT(*) INTO dwh_cnt FROM dwh.fact_order_items;
    IF stg_cnt <> dwh_cnt THEN
        RAISE EXCEPTION 'Row-count mismatch in fact_order_items: stg=%, dwh=%', stg_cnt, dwh_cnt;
    END IF;

    SELECT COALESCE(ROUND(SUM(oi.price), 2), 0.00)
    INTO stg_rev
    FROM stg.order_items AS oi
    JOIN stg.orders AS o
      ON o.order_id = oi.order_id
    WHERE o.is_revenue_order;

    SELECT COALESCE(ROUND(SUM(price) FILTER (WHERE is_revenue_order), 2), 0.00)
    INTO dwh_rev
    FROM dwh.fact_order_items;

    IF ABS(stg_rev - dwh_rev) > 0.01 THEN
        RAISE EXCEPTION 'Revenue mismatch in fact_order_items: stg=%, dwh=%', stg_rev, dwh_rev;
    END IF;
END $$;
