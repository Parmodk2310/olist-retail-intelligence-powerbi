-- Purpose: Aggregate payments to order grain before joining items or orders (D-05).
-- GRAIN: One row per order (order_id).

CREATE OR REPLACE VIEW dwh.v_order_payments_agg AS
WITH ranked_types AS (
    SELECT
        order_id,
        payment_type,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY payment_value DESC, payment_sequential ASC
        ) AS rn
    FROM dwh.fact_payments
)
SELECT
    p.order_id,
    COUNT(*)::INTEGER AS payment_row_count,
    SUM(p.payment_value)::NUMERIC(12, 2) AS payment_total,
    MAX(p.payment_installments)::INTEGER AS max_installments,
    BOOL_OR(p.payment_type = 'voucher') AS used_voucher,
    MAX(rt.payment_type) FILTER (WHERE rt.rn = 1) AS primary_payment_type
FROM dwh.fact_payments AS p
LEFT JOIN ranked_types AS rt
  ON rt.order_id = p.order_id
 AND rt.rn = 1
GROUP BY p.order_id;
