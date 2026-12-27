-- Purpose: Create staging tables 1:1 with data/processed/*.csv (idempotent).

CREATE TABLE IF NOT EXISTS stg.orders (
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    order_status TEXT NOT NULL,
    order_purchase_timestamp TIMESTAMP NOT NULL,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP NOT NULL,
    is_revenue_order BOOLEAN NOT NULL,
    is_delivered BOOLEAN NOT NULL,
    is_valid_delivery_duration BOOLEAN NOT NULL,
    has_date_anomaly BOOLEAN NOT NULL,
    is_analysis_window BOOLEAN NOT NULL,
    is_dense_month BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.customers (
    customer_id TEXT NOT NULL,
    customer_unique_id TEXT NOT NULL,
    customer_zip_code_prefix CHAR(5) NOT NULL,
    customer_city TEXT NOT NULL,
    customer_state CHAR(2) NOT NULL,
    customer_city_normalized TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.order_items (
    order_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    seller_id TEXT NOT NULL,
    shipping_limit_date TIMESTAMP NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    freight_value NUMERIC(12, 2) NOT NULL,
    has_nonpositive_price BOOLEAN NOT NULL,
    has_negative_freight BOOLEAN NOT NULL,
    is_orphan_order BOOLEAN NOT NULL,
    is_orphan_product BOOLEAN NOT NULL,
    is_orphan_seller BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.order_payments (
    order_id TEXT NOT NULL,
    payment_sequential INTEGER NOT NULL,
    payment_type TEXT NOT NULL,
    payment_installments INTEGER NOT NULL,
    payment_value NUMERIC(12, 2) NOT NULL,
    has_zero_installments BOOLEAN NOT NULL,
    has_negative_value BOOLEAN NOT NULL,
    is_not_defined_payment BOOLEAN NOT NULL,
    is_orphan_order BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.order_reviews (
    review_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    review_score SMALLINT NOT NULL,
    review_comment_title TEXT,
    review_comment_message TEXT,
    review_creation_date TIMESTAMP NOT NULL,
    review_answer_timestamp TIMESTAMP NOT NULL,
    is_duplicate_review_id BOOLEAN NOT NULL,
    is_multi_review_order BOOLEAN NOT NULL,
    has_comment BOOLEAN NOT NULL,
    is_orphan_order BOOLEAN NOT NULL,
    is_latest_order_review BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.products (
    product_id TEXT NOT NULL,
    product_category_name TEXT,
    product_name_length INTEGER,
    product_description_length INTEGER,
    product_photos_qty INTEGER,
    product_weight_g DOUBLE PRECISION,
    product_length_cm DOUBLE PRECISION,
    product_height_cm DOUBLE PRECISION,
    product_width_cm DOUBLE PRECISION,
    is_category_missing BOOLEAN NOT NULL,
    is_category_untranslated BOOLEAN NOT NULL,
    product_category_name_english TEXT NOT NULL,
    has_missing_dimensions BOOLEAN NOT NULL,
    has_nonpositive_dimensions BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.sellers (
    seller_id TEXT NOT NULL,
    seller_zip_code_prefix CHAR(5) NOT NULL,
    seller_city TEXT NOT NULL,
    seller_state CHAR(2) NOT NULL,
    seller_city_normalized TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.geolocation (
    geolocation_zip_code_prefix CHAR(5) NOT NULL,
    geolocation_lat DOUBLE PRECISION NOT NULL,
    geolocation_lng DOUBLE PRECISION NOT NULL,
    geolocation_city TEXT NOT NULL,
    geolocation_state CHAR(2) NOT NULL,
    geolocation_city_normalized TEXT NOT NULL,
    is_out_of_brazil_bounds BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.category_translation (
    product_category_name TEXT NOT NULL,
    product_category_name_english TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stg.cleaning_log (
    rule_id TEXT NOT NULL,
    table_name TEXT NOT NULL,
    description TEXT NOT NULL,
    rows_affected INTEGER NOT NULL,
    action TEXT NOT NULL,
    rationale TEXT NOT NULL
);
