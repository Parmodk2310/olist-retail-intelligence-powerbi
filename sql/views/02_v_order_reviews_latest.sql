-- Purpose: Expose one deterministic latest review per order (D-06), excluding comment text.
-- GRAIN: One row per reviewed order (order_id).

DROP VIEW IF EXISTS dwh.v_order_reviews_latest;
CREATE VIEW dwh.v_order_reviews_latest AS
WITH ranked_reviews AS (
    SELECT
        review_id,
        order_id,
        customer_key,
        purchase_date_key,
        creation_date_key,
        review_score,
        has_comment,
        response_hours,
        review_creation_date,
        review_answer_timestamp,
        is_delivered,
        is_late_known,
        is_late,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY review_answer_timestamp DESC, review_creation_date DESC, review_id ASC
        ) AS rn
    FROM dwh.fact_reviews
)
SELECT
    review_id,
    order_id,
    customer_key,
    purchase_date_key,
    creation_date_key,
    review_score,
    has_comment,
    response_hours,
    review_creation_date,
    review_answer_timestamp,
    is_delivered,
    is_late_known,
    is_late,
    TRUE AS is_latest_order_review
FROM ranked_reviews
WHERE rn = 1;
