-- Purpose: Payment reconciliation gap (KPI #20) and Observed test of whether payment gap grows with payment_installments.
-- Grain: One row per max_installments bucket (for orders with items and payments).
-- KPI ID: KPI-20.

WITH order_recon AS (
    SELECT
        fo.order_id,
        fo.item_count,
        (fo.order_price_total + fo.order_freight_total)::NUMERIC(12, 2) AS item_gmv,
        COALESCE(pa.payment_total, 0.00)::NUMERIC(12, 2) AS payment_total,
        (COALESCE(pa.payment_total, 0.00) - (fo.order_price_total + fo.order_freight_total))::NUMERIC(12, 2)
            AS payment_gap,
        pa.max_installments,
        pa.payment_row_count,
        pa.used_voucher
    FROM dwh.fact_orders AS fo
    LEFT JOIN dwh.v_order_payments_agg AS pa
      ON pa.order_id = fo.order_id
),
global_summary AS (
    SELECT
        COUNT(*) FILTER (WHERE ABS(payment_gap) > 0.00)::BIGINT AS orders_nonzero_gap_all,
        COUNT(*) FILTER (WHERE ABS(payment_gap) > 0.05)::BIGINT AS orders_gt_5c_gap_all,
        SUM(payment_gap)::NUMERIC(14, 2) AS net_gap_all_brl,
        COUNT(*) FILTER (WHERE item_count > 0 AND ABS(payment_gap) > 0.05)::BIGINT
            AS orders_gt_5c_gap_with_items,
        SUM(payment_gap) FILTER (WHERE item_count > 0)::NUMERIC(14, 2) AS net_gap_with_items_brl,
        ROUND(
            CORR(max_installments::DOUBLE PRECISION, payment_gap::DOUBLE PRECISION)
                FILTER (WHERE item_count > 0 AND max_installments IS NOT NULL)::NUMERIC,
            6
        ) AS corr_installments_vs_gap
    FROM order_recon
)
SELECT
    r.max_installments,
    COUNT(*)::BIGINT AS orders_with_items,
    SUM(r.item_gmv)::NUMERIC(14, 2) AS total_item_gmv,
    SUM(r.payment_total)::NUMERIC(14, 2) AS total_payment_value,
    SUM(r.payment_gap)::NUMERIC(14, 2) AS total_gap_brl,
    ROUND(AVG(r.item_gmv)::NUMERIC, 2) AS avg_item_gmv,
    ROUND(AVG(r.payment_total)::NUMERIC, 2) AS avg_payment_value,
    ROUND(AVG(r.payment_gap)::NUMERIC, 4) AS avg_gap_brl,
    ROUND(
        (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY r.payment_gap))::NUMERIC,
        4
    ) AS median_gap_brl,
    COUNT(*) FILTER (WHERE ABS(r.payment_gap) > 0.05)::BIGINT AS orders_gt_5c_gap,
    ROUND(
        COUNT(*) FILTER (WHERE ABS(r.payment_gap) > 0.05)::NUMERIC / NULLIF(COUNT(*), 0),
        6
    ) AS share_gt_5c_gap,
    ROUND(
        SUM(r.payment_gap) / NULLIF(SUM(r.item_gmv), 0),
        6
    ) AS gap_pct_of_item_gmv,
    gs.orders_nonzero_gap_all,
    gs.orders_gt_5c_gap_all,
    gs.net_gap_all_brl,
    gs.orders_gt_5c_gap_with_items,
    gs.net_gap_with_items_brl,
    gs.corr_installments_vs_gap
FROM order_recon AS r
CROSS JOIN global_summary AS gs
WHERE r.item_count > 0
  AND r.max_installments IS NOT NULL
GROUP BY
    r.max_installments,
    gs.orders_nonzero_gap_all,
    gs.orders_gt_5c_gap_all,
    gs.net_gap_all_brl,
    gs.orders_gt_5c_gap_with_items,
    gs.net_gap_with_items_brl,
    gs.corr_installments_vs_gap
ORDER BY r.max_installments;
