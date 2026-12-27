-- Purpose: Load dwh.fact_reviews at review-submission grain (with purchase_date_key, is_delivered, is_late from fact_orders).
-- GRAIN: One row per review submission per order (review_id, order_id).

INSERT INTO dwh.fact_reviews (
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
    is_latest_order_review,
    is_delivered,
    is_late_known,
    is_late
)
SELECT
    r.review_id,
    r.order_id,
    fo.customer_key,
    fo.purchase_date_key,
    TO_CHAR(r.review_creation_date, 'YYYYMMDD')::INTEGER AS creation_date_key,
    r.review_score,
    r.has_comment,
    EXTRACT(EPOCH FROM (r.review_answer_timestamp - r.review_creation_date)) / 3600.0
        AS response_hours,
    r.review_creation_date,
    r.review_answer_timestamp,
    r.is_latest_order_review,
    fo.is_delivered,
    fo.is_late_known,
    fo.is_late
FROM stg.order_reviews AS r
JOIN dwh.fact_orders AS fo
  ON fo.order_id = r.order_id;

DO $$
DECLARE
    stg_cnt BIGINT;
    dwh_cnt BIGINT;
BEGIN
    SELECT COUNT(*) INTO stg_cnt FROM stg.order_reviews;
    SELECT COUNT(*) INTO dwh_cnt FROM dwh.fact_reviews;
    IF stg_cnt <> dwh_cnt THEN
        RAISE EXCEPTION 'Row-count mismatch in fact_reviews: stg=%, dwh=%', stg_cnt, dwh_cnt;
    END IF;
END $$;
