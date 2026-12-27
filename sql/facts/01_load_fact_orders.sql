-- Purpose: Load dwh.fact_orders with pre-aggregated item and payment totals (D-05, D-13).
-- GRAIN: One row per order (order_id).

-- Fan-out guard: order_items and order_payments are 1:N to orders, so both are aggregated
-- to order_id grain in CTEs BEFORE joining to stg.orders, verified by row-count assertion below.
WITH item_agg AS (
    SELECT
        order_id,
        COUNT(*)::INTEGER AS item_count,
        COALESCE(SUM(price), 0.00)::NUMERIC(12, 2) AS order_price_total,
        COALESCE(SUM(freight_value), 0.00)::NUMERIC(12, 2) AS order_freight_total
    FROM stg.order_items
    GROUP BY order_id
),
pay_agg AS (
    SELECT
        order_id,
        COALESCE(SUM(payment_value), 0.00)::NUMERIC(12, 2) AS payment_total
    FROM stg.order_payments
    GROUP BY order_id
)
INSERT INTO dwh.fact_orders (
    order_id,
    customer_key,
    purchase_date_key,
    customer_geography_key,
    order_status,
    order_purchase_timestamp,
    order_approved_at,
    order_delivered_carrier_date,
    order_delivered_customer_date,
    order_estimated_delivery_date,
    delivery_days,
    delay_days,
    is_revenue_order,
    is_delivered,
    is_late_known,
    is_late,
    has_date_anomaly,
    item_count,
    order_price_total,
    order_freight_total,
    payment_total
)
SELECT
    o.order_id,
    dc.customer_key,
    TO_CHAR(o.order_purchase_timestamp, 'YYYYMMDD')::INTEGER AS purchase_date_key,
    cg.geography_key AS customer_geography_key,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    CASE
        WHEN o.is_delivered
             AND o.order_delivered_customer_date IS NOT NULL
             AND o.order_delivered_customer_date >= o.order_purchase_timestamp
        THEN EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_purchase_timestamp)) / 86400.0
        ELSE NULL
    END AS delivery_days,
    CASE
        WHEN o.is_delivered
             AND o.order_delivered_customer_date IS NOT NULL
        THEN (o.order_delivered_customer_date::date - o.order_estimated_delivery_date::date)
        ELSE NULL
    END AS delay_days,
    o.is_revenue_order,
    o.is_delivered,
    -- D-16: TRUE iff delivered AND delivery timestamp is present; avoids BLANK() = FALSE() traps.
    (o.is_delivered AND o.order_delivered_customer_date IS NOT NULL) AS is_late_known,
    -- D-13: late delivery judged at calendar-date level (delivered::date > estimated::date);
    -- NULL when not delivered or delivery date is missing so unknown dates are not treated as on-time.
    CASE
        WHEN o.is_delivered AND o.order_delivered_customer_date IS NOT NULL
        THEN (o.order_delivered_customer_date::date > o.order_estimated_delivery_date::date)
        ELSE NULL
    END AS is_late,
    o.has_date_anomaly,
    COALESCE(ia.item_count, 0) AS item_count,
    COALESCE(ia.order_price_total, 0.00) AS order_price_total,
    COALESCE(ia.order_freight_total, 0.00) AS order_freight_total,
    COALESCE(pa.payment_total, 0.00) AS payment_total
FROM stg.orders AS o
JOIN stg.customers AS sc
  ON sc.customer_id = o.customer_id
JOIN dwh.dim_customer AS dc
  ON dc.customer_unique_id = sc.customer_unique_id
JOIN dwh.dim_geography AS cg
  ON cg.zip_code_prefix = sc.customer_zip_code_prefix
LEFT JOIN item_agg AS ia
  ON ia.order_id = o.order_id
LEFT JOIN pay_agg AS pa
  ON pa.order_id = o.order_id;

DO $$
DECLARE
    stg_cnt BIGINT;
    dwh_cnt BIGINT;
BEGIN
    SELECT COUNT(*) INTO stg_cnt FROM stg.orders;
    SELECT COUNT(*) INTO dwh_cnt FROM dwh.fact_orders;
    IF stg_cnt <> dwh_cnt THEN
        RAISE EXCEPTION 'Row-count mismatch in fact_orders: stg=%, dwh=%', stg_cnt, dwh_cnt;
    END IF;
END $$;
