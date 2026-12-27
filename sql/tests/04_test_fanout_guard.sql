-- Purpose: Assert joining fact_order_items to payment/review aggregate views causes zero fan-out and fact_reviews matches stg (returns 0 rows on PASS).
-- Grain: One row per failing fan-out or count check.

WITH base AS (
    SELECT
        COUNT(*) AS item_rows,
        ROUND(SUM(price) FILTER (WHERE is_revenue_order), 2) AS valid_rev
    FROM dwh.fact_order_items
),
joined_payments AS (
    SELECT
        COUNT(*) AS item_rows,
        ROUND(SUM(fi.price) FILTER (WHERE fi.is_revenue_order), 2) AS valid_rev
    FROM dwh.fact_order_items AS fi
    LEFT JOIN dwh.v_order_payments_agg AS pa
      ON pa.order_id = fi.order_id
),
joined_reviews AS (
    SELECT
        COUNT(*) AS item_rows,
        ROUND(SUM(fi.price) FILTER (WHERE fi.is_revenue_order), 2) AS valid_rev
    FROM dwh.fact_order_items AS fi
    LEFT JOIN dwh.v_order_reviews_latest AS rv
      ON rv.order_id = fi.order_id
),
review_counts AS (
    SELECT
        (SELECT COUNT(*) FROM stg.order_reviews) AS stg_reviews,
        (SELECT COUNT(*) FROM dwh.fact_reviews) AS dwh_reviews
)
SELECT check_name, base_val, joined_val
FROM (
    SELECT 'payments_view_rows' AS check_name, base.item_rows::TEXT AS base_val, jp.item_rows::TEXT AS joined_val
    FROM base, joined_payments AS jp
    WHERE base.item_rows <> jp.item_rows
    UNION ALL
    SELECT 'payments_view_revenue', base.valid_rev::TEXT, jp.valid_rev::TEXT
    FROM base, joined_payments AS jp
    WHERE ABS(base.valid_rev - jp.valid_rev) > 0.01
    UNION ALL
    SELECT 'reviews_view_rows', base.item_rows::TEXT, jr.item_rows::TEXT
    FROM base, joined_reviews AS jr
    WHERE base.item_rows <> jr.item_rows
    UNION ALL
    SELECT 'reviews_view_revenue', base.valid_rev::TEXT, jr.valid_rev::TEXT
    FROM base, joined_reviews AS jr
    WHERE ABS(base.valid_rev - jr.valid_rev) > 0.01
    UNION ALL
    SELECT 'fact_reviews_vs_stg_count', rc.stg_reviews::TEXT, rc.dwh_reviews::TEXT
    FROM review_counts AS rc
    WHERE rc.stg_reviews <> rc.dwh_reviews
) AS failures;
