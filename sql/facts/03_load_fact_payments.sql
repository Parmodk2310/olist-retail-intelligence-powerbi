-- Purpose: Load dwh.fact_payments at payment-row grain (D-05) and assert row count.
-- GRAIN: One row per payment instrument per order (order_id, payment_sequential).

INSERT INTO dwh.fact_payments (
    order_id,
    payment_sequential,
    customer_key,
    purchase_date_key,
    payment_type,
    payment_installments,
    payment_value,
    is_revenue_order
)
SELECT
    p.order_id,
    p.payment_sequential,
    dc.customer_key,
    TO_CHAR(o.order_purchase_timestamp, 'YYYYMMDD')::INTEGER AS purchase_date_key,
    p.payment_type,
    p.payment_installments,
    p.payment_value,
    o.is_revenue_order
FROM stg.order_payments AS p
JOIN stg.orders AS o
  ON o.order_id = p.order_id
JOIN stg.customers AS sc
  ON sc.customer_id = o.customer_id
JOIN dwh.dim_customer AS dc
  ON dc.customer_unique_id = sc.customer_unique_id;

DO $$
DECLARE
    stg_cnt BIGINT;
    dwh_cnt BIGINT;
BEGIN
    SELECT COUNT(*) INTO stg_cnt FROM stg.order_payments;
    SELECT COUNT(*) INTO dwh_cnt FROM dwh.fact_payments;
    IF stg_cnt <> dwh_cnt THEN
        RAISE EXCEPTION 'Row-count mismatch in fact_payments: stg=%, dwh=%', stg_cnt, dwh_cnt;
    END IF;
END $$;
