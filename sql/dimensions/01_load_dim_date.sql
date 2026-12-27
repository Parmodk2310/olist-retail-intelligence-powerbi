-- Purpose: Populate continuous dwh.dim_date covering all order and review dates (D-04, D-08).

WITH bounds AS (
    SELECT
        LEAST(
            (SELECT MIN(order_purchase_timestamp)::date FROM stg.orders),
            (SELECT MIN(review_creation_date)::date FROM stg.order_reviews)
        ) AS min_date,
        GREATEST(
            (SELECT MAX(order_purchase_timestamp)::date FROM stg.orders),
            (SELECT MAX(order_estimated_delivery_date)::date FROM stg.orders),
            (SELECT MAX(review_creation_date)::date FROM stg.order_reviews)
        ) AS max_date
),
calendar AS (
    SELECT gs::date AS cal_date
    FROM bounds
    CROSS JOIN LATERAL generate_series(bounds.min_date, bounds.max_date, INTERVAL '1 day') AS gs
)
INSERT INTO dwh.dim_date (
    date_key,
    date,
    year,
    quarter,
    month,
    month_name,
    year_month,
    day_of_month,
    day_of_week,
    day_name,
    is_weekend,
    is_analysis_window,
    is_dense_month
)
SELECT
    TO_CHAR(cal_date, 'YYYYMMDD')::INTEGER AS date_key,
    cal_date AS date,
    EXTRACT(YEAR FROM cal_date)::SMALLINT AS year,
    EXTRACT(QUARTER FROM cal_date)::SMALLINT AS quarter,
    EXTRACT(MONTH FROM cal_date)::SMALLINT AS month,
    TRIM(TO_CHAR(cal_date, 'Month')) AS month_name,
    TO_CHAR(cal_date, 'YYYY-MM') AS year_month,
    EXTRACT(DAY FROM cal_date)::SMALLINT AS day_of_month,
    EXTRACT(ISODOW FROM cal_date)::SMALLINT AS day_of_week,
    TRIM(TO_CHAR(cal_date, 'Day')) AS day_name,
    EXTRACT(ISODOW FROM cal_date) IN (6, 7) AS is_weekend,
    TO_CHAR(cal_date, 'YYYY-MM') BETWEEN '2017-01' AND '2018-08' AS is_analysis_window,
    TO_CHAR(cal_date, 'YYYY-MM') BETWEEN '2017-02' AND '2018-08' AS is_dense_month
FROM calendar
ORDER BY cal_date;
