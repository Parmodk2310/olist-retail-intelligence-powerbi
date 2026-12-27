-- Purpose: Assert date-table continuity and delivery metric invariants (returns 0 rows on PASS).
-- Grain: One row per failing invariant.

SELECT invariant_name, detail
FROM (
    SELECT
        'dim_date_continuous' AS invariant_name,
        format('span_days=%s actual_rows=%s', (MAX(date) - MIN(date) + 1), COUNT(*)) AS detail
    FROM dwh.dim_date
    HAVING (MAX(date) - MIN(date) + 1) <> COUNT(*)
    UNION ALL
    SELECT
        'no_negative_delivery_days',
        format('count=%s', COUNT(*))
    FROM dwh.fact_orders
    WHERE delivery_days < 0
    HAVING COUNT(*) > 0
    UNION ALL
    SELECT
        'late_implies_delivered',
        format('count=%s', COUNT(*))
    FROM dwh.fact_orders
    WHERE is_late IS TRUE AND NOT is_delivered
    HAVING COUNT(*) > 0
    UNION ALL
    SELECT
        'null_delivery_date_implies_null_is_late',
        format('count=%s', COUNT(*))
    FROM dwh.fact_orders
    WHERE (NOT is_delivered OR order_delivered_customer_date IS NULL) AND is_late IS NOT NULL
    HAVING COUNT(*) > 0
    UNION ALL
    SELECT
        'missing_delivery_date_must_have_is_late_known_false',
        format('count=%s', COUNT(*))
    FROM dwh.fact_orders
    WHERE (NOT is_delivered OR order_delivered_customer_date IS NULL) AND is_late_known IS NOT FALSE
    HAVING COUNT(*) > 0
    UNION ALL
    SELECT
        'fact_orders_is_late_known_matches_is_late_not_null',
        format('count=%s', COUNT(*))
    FROM dwh.fact_orders
    WHERE is_late_known IS DISTINCT FROM (is_late IS NOT NULL)
    HAVING COUNT(*) > 0
    UNION ALL
    SELECT
        'fact_reviews_is_late_known_matches_is_late_not_null',
        format('count=%s', COUNT(*))
    FROM dwh.fact_reviews
    WHERE is_late_known IS DISTINCT FROM (is_late IS NOT NULL)
    HAVING COUNT(*) > 0
    UNION ALL
    SELECT
        'late_matches_date_rule_D13',
        format('count=%s', COUNT(*))
    FROM dwh.fact_orders
    WHERE is_late_known
      AND is_late IS DISTINCT FROM (order_delivered_customer_date::date > order_estimated_delivery_date::date)
    HAVING COUNT(*) > 0
) AS failures;
