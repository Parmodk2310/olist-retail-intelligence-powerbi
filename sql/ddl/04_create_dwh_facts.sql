-- Purpose: Create star-schema fact tables in dwh with documented grain, PKs, and FKs.

-- GRAIN: One row per order item (order_id, order_item_id).
CREATE TABLE IF NOT EXISTS dwh.fact_order_items (
    order_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    customer_key INTEGER NOT NULL REFERENCES dwh.dim_customer (customer_key),
    product_key INTEGER NOT NULL REFERENCES dwh.dim_product (product_key),
    seller_key INTEGER NOT NULL REFERENCES dwh.dim_seller (seller_key),
    purchase_date_key INTEGER NOT NULL REFERENCES dwh.dim_date (date_key),
    customer_geography_key INTEGER NOT NULL REFERENCES dwh.dim_geography (geography_key),
    seller_geography_key INTEGER NOT NULL REFERENCES dwh.dim_geography (geography_key),
    shipping_limit_date TIMESTAMP NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    freight_value NUMERIC(12, 2) NOT NULL,
    is_revenue_order BOOLEAN NOT NULL,
    is_delivered BOOLEAN NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

-- GRAIN: One row per order (order_id).
CREATE TABLE IF NOT EXISTS dwh.fact_orders (
    order_id TEXT PRIMARY KEY,
    customer_key INTEGER NOT NULL REFERENCES dwh.dim_customer (customer_key),
    purchase_date_key INTEGER NOT NULL REFERENCES dwh.dim_date (date_key),
    customer_geography_key INTEGER NOT NULL REFERENCES dwh.dim_geography (geography_key),
    order_status TEXT NOT NULL,
    order_purchase_timestamp TIMESTAMP NOT NULL,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP NOT NULL,
    delivery_days DOUBLE PRECISION,
    delay_days INTEGER,
    is_revenue_order BOOLEAN NOT NULL,
    is_delivered BOOLEAN NOT NULL,
    -- NOT NULL flag: TRUE iff is_delivered AND order_delivered_customer_date IS NOT NULL (D-16)
    is_late_known BOOLEAN NOT NULL,
    -- NULL when not delivered or delivery date is missing (prevents misclassifying unknown as on-time)
    is_late BOOLEAN,
    has_date_anomaly BOOLEAN NOT NULL,
    item_count INTEGER NOT NULL,
    order_price_total NUMERIC(12, 2) NOT NULL,
    order_freight_total NUMERIC(12, 2) NOT NULL,
    payment_total NUMERIC(12, 2) NOT NULL
);

-- GRAIN: One row per payment instrument per order (order_id, payment_sequential).
CREATE TABLE IF NOT EXISTS dwh.fact_payments (
    order_id TEXT NOT NULL,
    payment_sequential INTEGER NOT NULL,
    customer_key INTEGER NOT NULL REFERENCES dwh.dim_customer (customer_key),
    purchase_date_key INTEGER NOT NULL REFERENCES dwh.dim_date (date_key),
    payment_type TEXT NOT NULL,
    payment_installments INTEGER NOT NULL,
    payment_value NUMERIC(12, 2) NOT NULL,
    is_revenue_order BOOLEAN NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

-- GRAIN: One row per review submission per order (review_id, order_id).
CREATE TABLE IF NOT EXISTS dwh.fact_reviews (
    review_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_key INTEGER NOT NULL REFERENCES dwh.dim_customer (customer_key),
    purchase_date_key INTEGER NOT NULL REFERENCES dwh.dim_date (date_key),
    creation_date_key INTEGER NOT NULL REFERENCES dwh.dim_date (date_key),
    review_score SMALLINT NOT NULL,
    has_comment BOOLEAN NOT NULL,
    response_hours DOUBLE PRECISION,
    review_creation_date TIMESTAMP NOT NULL,
    review_answer_timestamp TIMESTAMP NOT NULL,
    is_latest_order_review BOOLEAN NOT NULL,
    is_delivered BOOLEAN NOT NULL,
    -- NOT NULL flag propagated from fact_orders (D-16)
    is_late_known BOOLEAN NOT NULL,
    -- NULL when not delivered or delivery date is missing
    is_late BOOLEAN,
    PRIMARY KEY (review_id, order_id)
);

-- Idempotent column evolution for existing databases without dropping tables
ALTER TABLE dwh.fact_order_items
    ADD COLUMN IF NOT EXISTS is_delivered BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE dwh.fact_orders
    ADD COLUMN IF NOT EXISTS is_late_known BOOLEAN NOT NULL DEFAULT FALSE,
    ALTER COLUMN is_late DROP NOT NULL;

ALTER TABLE dwh.fact_reviews
    ADD COLUMN IF NOT EXISTS purchase_date_key INTEGER REFERENCES dwh.dim_date (date_key),
    ADD COLUMN IF NOT EXISTS is_delivered BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS is_late_known BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS is_late BOOLEAN;
